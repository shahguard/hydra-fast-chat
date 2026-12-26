"""HYDRA APEX Benchmark Registry & Integrity Guard (Section 5.2).

Registers versioned benchmarks with SHA-256 integrity hashes, separates
development, validation, and protected hidden cases, preserves immutable
baselines, and prevents candidate modification of evaluation ground truth.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from memory.apex_db import ApexDatabase


class BenchmarkIntegrityError(ValueError):
    """Raised on tampered benchmark definitions or invalid operations."""


@dataclass
class BenchmarkDefinition:
    benchmark_id: str
    goal_id: str
    version: str
    task_type: str
    development_cases: List[Dict[str, Any]]
    validation_cases: List[Dict[str, Any]]
    hidden_cases: List[Dict[str, Any]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    resource_limits: Dict[str, Any] = field(default_factory=dict)
    evaluator_type: str = "independent_deterministic"

    @property
    def hidden_case_count(self) -> int:
        return len(self.hidden_cases)

    def public_view(self) -> Dict[str, Any]:
        """Return benchmark metadata WITHOUT revealing hidden case answers."""
        return {
            "benchmark_id": self.benchmark_id,
            "goal_id": self.goal_id,
            "version": self.version,
            "task_type": self.task_type,
            "development_cases": self.development_cases,
            "validation_cases": self.validation_cases,
            "hidden_case_count": self.hidden_case_count,
            "metrics": self.metrics,
            "resource_limits": self.resource_limits,
            "evaluator_type": self.evaluator_type,
        }

    def full_payload_json(self) -> str:
        return json.dumps(
            {
                "benchmark_id": self.benchmark_id,
                "goal_id": self.goal_id,
                "version": self.version,
                "task_type": self.task_type,
                "development_cases": self.development_cases,
                "validation_cases": self.validation_cases,
                "hidden_cases": self.hidden_cases,
                "metrics": self.metrics,
                "resource_limits": self.resource_limits,
                "evaluator_type": self.evaluator_type,
            },
            sort_keys=True,
        )


def compute_integrity_hash(payload_json: str) -> str:
    return hashlib.sha256(payload_json.encode("utf-8")).hexdigest()


class BenchmarkRegistry:
    """Versioned benchmark store with tamper detection and immutable baselines."""

    def __init__(self, db: Optional[ApexDatabase] = None) -> None:
        self.db = db or ApexDatabase()

    def register(self, definition: BenchmarkDefinition) -> str:
        if not definition.benchmark_id or not definition.version:
            raise BenchmarkIntegrityError("benchmark_id and version are required")
        if not definition.development_cases:
            raise BenchmarkIntegrityError("At least one development_case is required")
        payload_json = definition.full_payload_json()
        integrity_hash = compute_integrity_hash(payload_json)
        now = time.time()
        with self.db.connect() as conn:
            existing = conn.execute(
                "SELECT integrity_hash FROM benchmarks WHERE id = ? AND version = ?",
                (definition.benchmark_id, definition.version),
            ).fetchone()
            if existing:
                raise BenchmarkIntegrityError(
                    f"Benchmark {definition.benchmark_id} v{definition.version} already exists; register a new version instead."
                )
            conn.execute(
                """
                INSERT INTO benchmarks(id, goal_id, version, definition_json, integrity_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    definition.benchmark_id,
                    definition.goal_id,
                    definition.version,
                    payload_json,
                    integrity_hash,
                    now,
                ),
            )
        return integrity_hash

    def get(self, benchmark_id: str, version: str) -> Optional[BenchmarkDefinition]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT definition_json, integrity_hash FROM benchmarks WHERE id = ? AND version = ?",
                (benchmark_id, version),
            ).fetchone()
            if not row:
                return None
            actual_hash = compute_integrity_hash(row["definition_json"])
            if actual_hash != row["integrity_hash"]:
                raise BenchmarkIntegrityError(
                    f"Benchmark {benchmark_id} v{version} failed SHA-256 integrity check!"
                )
            data = json.loads(row["definition_json"])
            return BenchmarkDefinition(**data)

    def record_run(
        self,
        benchmark_id: str,
        benchmark_version: str,
        split: str,
        metrics: Dict[str, Any],
        reward: float,
        passed: bool,
        candidate_id: Optional[str] = None,
        is_baseline: bool = False,
    ) -> str:
        if split not in {"development", "validation", "hidden"}:
            raise BenchmarkIntegrityError(f"Invalid split: {split}")
        # Verify benchmark exists and is untampered
        bm = self.get(benchmark_id, benchmark_version)
        if bm is None:
            raise BenchmarkIntegrityError(f"Benchmark {benchmark_id} v{benchmark_version} not found")
        run_id = f"BMRUN-{uuid.uuid4().hex[:10].upper()}"
        with self.db.connect() as conn:
            if is_baseline:
                existing_base = conn.execute(
                    "SELECT id FROM benchmark_runs WHERE benchmark_id = ? AND benchmark_version = ? AND split = ? AND is_baseline = 1",
                    (benchmark_id, benchmark_version, split),
                ).fetchone()
                if existing_base:
                    raise BenchmarkIntegrityError(
                        f"Baseline already recorded for {benchmark_id} v{benchmark_version} ({split}); baselines are immutable."
                    )
            conn.execute(
                """
                INSERT INTO benchmark_runs(id, benchmark_id, benchmark_version, candidate_id, split, metrics_json, reward, passed, is_baseline, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    benchmark_id,
                    benchmark_version,
                    candidate_id,
                    split,
                    json.dumps(metrics, sort_keys=True),
                    float(reward),
                    1 if passed else 0,
                    1 if is_baseline else 0,
                    time.time(),
                ),
            )
        return run_id

    def get_baseline(self, benchmark_id: str, benchmark_version: str, split: str = "development") -> Optional[Dict[str, Any]]:
        with self.db.connect() as conn:
            row = conn.execute(
                """
                SELECT id, metrics_json, reward, passed, created_at
                FROM benchmark_runs
                WHERE benchmark_id = ? AND benchmark_version = ? AND split = ? AND is_baseline = 1
                """,
                (benchmark_id, benchmark_version, split),
            ).fetchone()
            if not row:
                return None
            return {
                "run_id": row["id"],
                "metrics": json.loads(row["metrics_json"]),
                "reward": row["reward"],
                "passed": bool(row["passed"]),
                "created_at": row["created_at"],
            }

    def evaluate_split(
        self,
        benchmark_id: str,
        benchmark_version: str,
        split: str,
        evaluator_fn: Callable[[List[Dict[str, Any]]], Dict[str, Any]],
        candidate_id: Optional[str] = None,
        is_baseline: bool = False,
    ) -> Dict[str, Any]:
        """Independent evaluator entrypoint: hidden_cases never leave this boundary."""
        bm = self.get(benchmark_id, benchmark_version)
        if bm is None:
            raise BenchmarkIntegrityError(f"Benchmark {benchmark_id} v{benchmark_version} not found")
        cases = (
            bm.development_cases
            if split == "development"
            else bm.validation_cases
            if split == "validation"
            else bm.hidden_cases
        )
        metrics = evaluator_fn(cases)
        reward = float(metrics.get("reward", metrics.get("accuracy", 0.0)))
        passed = bool(metrics.get("passed", False))
        run_id = self.record_run(
            benchmark_id=benchmark_id,
            benchmark_version=benchmark_version,
            split=split,
            metrics=metrics,
            reward=reward,
            passed=passed,
            candidate_id=candidate_id,
            is_baseline=is_baseline,
        )
        return {"run_id": run_id, "split": split, "metrics": metrics, "reward": reward, "passed": passed}
