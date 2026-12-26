"""HYDRA ONE Specialist Handoff Protocol (Section 4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class SpecialistRequest:
    task_id: str
    objective: str
    task_type: str
    relevant_context: str
    constraints: List[str]
    expected_output: str
    verification_requirements: List[str]
    primary_model: str
    max_output_tokens: int = 1200


@dataclass
class SpecialistResponse:
    task_id: str
    model: str
    result: str
    assumptions: List[str]
    uncertainties: List[str]
    suggested_checks: List[str]
    status: str


class HandoffValidationError(ValueError):
    """Raised when a specialist response fails task_id or format/safety validation."""


def validate_specialist_response(req: SpecialistRequest, resp: SpecialistResponse) -> None:
    if resp.task_id != req.task_id:
        raise HandoffValidationError(f"Mismatched task_id: expected '{req.task_id}', got '{resp.task_id}'")
    if not resp.result or not str(resp.result).strip():
        raise HandoffValidationError("Specialist returned empty result")
    if resp.status not in ("COMPLETED", "PARTIAL", "FAILED"):
        raise HandoffValidationError(f"Invalid specialist status: {resp.status}")
