"""HYDRA APEX Isolated Experiment Runner (Section 6.3).

Executes candidate experiments in isolated temporary working directories via
subprocess, enforces timeouts, strips credentials from environment variables,
records stdout/stderr/exit_code/runtime/memory, and cleans up temp artifacts.
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional

from memory.apex_db import ApexDatabase

CREDENTIAL_ENV_KEYS = (
    "OPENAI_API_KEY",
    "DEEPSEEK_API_KEY",
    "QWEN_API_KEY",
    "OPENROUTER_API_KEY",
    "HF_TOKEN",
    "GITHUB_TOKEN",
    "AWS_SECRET_ACCESS_KEY",
)


@dataclass
class ExperimentResult:
    experiment_run_id: str
    candidate_id: str
    status: str  # SUCCEEDED | FAILED | TIMEOUT
    stdout: str
    stderr: str
    exit_code: int
    runtime_seconds: float
    memory_peak_mb: float
    output_json: Optional[Dict[str, Any]] = None


class ExperimentRunner:
    """Subprocess-isolated experiment runner with credential stripping."""

    def __init__(self, db: Optional[ApexDatabase] = None, *, default_timeout_sec: float = 30.0) -> None:
        self.db = db or ApexDatabase()
        self.default_timeout_sec = default_timeout_sec

    def _safe_env(self) -> Dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k not in CREDENTIAL_ENV_KEYS and "SECRET" not in k and "TOKEN" not in k}
        env["HYDRA_ISOLATED_EXPERIMENT"] = "1"
        env["OFFLINE_ONLY"] = "true"
        return env

    def run_python_experiment(
        self,
        candidate_id: str,
        script_code: str,
        *,
        config: Optional[Dict[str, Any]] = None,
        timeout_seconds: Optional[float] = None,
        extra_files: Optional[Dict[str, str]] = None,
    ) -> ExperimentResult:
        timeout = float(timeout_seconds or self.default_timeout_sec)
        run_id = f"EXP-{uuid.uuid4().hex[:10].upper()}"
        cfg = config or {}
        t0 = time.perf_counter()
        stdout = ""
        stderr = ""
        exit_code = -1
        status = "FAILED"
        mem_peak_mb = 0.0
        parsed_json: Optional[Dict[str, Any]] = None

        with tempfile.TemporaryDirectory(prefix=f"hydra_exp_{run_id}_") as tmpdir:
            tmp_path = pathlib.Path(tmpdir)
            if extra_files:
                for rel_name, content in extra_files.items():
                    target = (tmp_path / rel_name).resolve()
                    if not str(target).startswith(str(tmp_path.resolve())):
                        raise PermissionError(f"Path traversal blocked in extra_files: {rel_name}")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(content, encoding="utf-8")

            script_path = tmp_path / "run_experiment.py"
            script_path.write_text(script_code, encoding="utf-8")
            (tmp_path / "config.json").write_text(json.dumps(cfg), encoding="utf-8")

            try:
                proc = subprocess.run(
                    [sys.executable, str(script_path)],
                    cwd=str(tmp_path),
                    env=self._safe_env(),
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
                stdout = proc.stdout
                stderr = proc.stderr
                exit_code = proc.returncode
                status = "SUCCEEDED" if exit_code == 0 else "FAILED"
                if stdout.strip().startswith("{"):
                    try:
                        parsed_json = json.loads(stdout.strip().splitlines()[-1])
                        mem_peak_mb = float(parsed_json.get("memory_peak_mb", 0.0))
                    except Exception:
                        parsed_json = None
            except subprocess.TimeoutExpired as exc:
                stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", errors="replace")
                stderr = f"Experiment timed out after {timeout}s"
                exit_code = -9
                status = "TIMEOUT"

        runtime = round(time.perf_counter() - t0, 4)

        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO experiment_runs(
                    id, candidate_id, configuration_json, status, stdout, stderr,
                    exit_code, runtime_seconds, memory_peak_mb, failure_category, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?)
                """,
                (
                    run_id,
                    candidate_id,
                    json.dumps(cfg, sort_keys=True),
                    status,
                    stdout[:8000],
                    stderr[:8000],
                    exit_code,
                    runtime,
                    mem_peak_mb,
                    time.time(),
                ),
            )

        return ExperimentResult(
            experiment_run_id=run_id,
            candidate_id=candidate_id,
            status=status,
            stdout=stdout,
            stderr=stderr,
            exit_code=exit_code,
            runtime_seconds=runtime,
            memory_peak_mb=mem_peak_mb,
            output_json=parsed_json,
        )
