"""HYDRA ONE Specialist Runtime (Configurable DeepSeek GGUF).

Never silently downloads a model. If the configured specialist GGUF is missing
in production, raises `SpecialistModelNotFoundError` (`SPECIALIST_MODEL_NOT_FOUND`).
Deterministic mocks may be injected explicitly in tests (`is_mock=True`), and
are never disguised as real model inference.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, Optional

from hydra_one.controller.handoff import SpecialistRequest, SpecialistResponse
from hydra_one.models.loader import LlamaServerProcessManager
from hydra_one.models.registry import ModelEntry


class SpecialistModelNotFoundError(FileNotFoundError):
    """Raised when the configured specialist GGUF file is missing in production."""


class SpecialistRuntime:
    """Configurable specialist runtime (real llama-server GGUF or explicit test mock)."""

    def __init__(
        self,
        entry: ModelEntry,
        loader: LlamaServerProcessManager,
        *,
        mock_handler: Optional[Callable[[SpecialistRequest], SpecialistResponse]] = None,
    ) -> None:
        self.entry = entry
        self.loader = loader
        self.mock_handler = mock_handler

    def check_available(self) -> None:
        if not self.entry.enabled:
            raise SpecialistModelNotFoundError("SPECIALIST_MODEL_DISABLED: specialist is disabled in config.yaml")
        if not self.entry.exists():
            raise SpecialistModelNotFoundError(
                f"SPECIALIST_MODEL_NOT_FOUND: configured specialist GGUF missing at '{self.entry.path}'. "
                "Automatic downloads are disabled."
            )

    def execute_packet(self, req: SpecialistRequest) -> tuple[SpecialistResponse, Dict[str, Any]]:
        if self.mock_handler is not None:
            resp = self.mock_handler(req)
            return resp, {"is_mock": True, "latency_ms": 0.0, "ram_mb": 0.0}

        self.check_available()
        sys_p = (
            f"You are HYDRA ONE specialist ({self.entry.name}). Complete ONLY task_id={req.task_id}. "
            "Do NOT invoke external tools directly. Return concise JSON with keys: "
            "result, assumptions (list), uncertainties (list), suggested_checks (list)."
        )
        user_p = (
            f"Objective: {req.objective}\n"
            f"Task type: {req.task_type}\n"
            f"Context: {req.relevant_context}\n"
            f"Constraints: {req.constraints}\n"
            f"Expected output: {req.expected_output}\n"
            f"Verification requirements: {req.verification_requirements}"
        )
        raw = self.loader.infer(user_p, system=sys_p, max_tokens=req.max_output_tokens, temperature=0.1)
        txt = raw["content"]
        try:
            parsed = json.loads(txt)
            resp = SpecialistResponse(
                task_id=req.task_id,
                model=self.entry.name,
                result=str(parsed.get("result", txt)),
                assumptions=[str(x) for x in parsed.get("assumptions", [])],
                uncertainties=[str(x) for x in parsed.get("uncertainties", [])],
                suggested_checks=[str(x) for x in parsed.get("suggested_checks", [])],
                status="COMPLETED",
            )
        except Exception:
            resp = SpecialistResponse(
                task_id=req.task_id,
                model=self.entry.name,
                result=txt,
                assumptions=[],
                uncertainties=["Specialist did not return strict JSON"],
                suggested_checks=list(req.verification_requirements),
                status="COMPLETED",
            )
        return resp, {"is_mock": False, "latency_ms": raw["latency_ms"], "ram_mb": raw["ram_mb"]}
