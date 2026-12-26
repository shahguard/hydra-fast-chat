"""HYDRA ONE Staged Escalation Router (`hydra_one/models/router.py`)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class EscalationDecision:
    route: str  # deterministic | primary_only | primary_then_specialist
    task_type: str
    reason: str


def decide_escalation(objective: str, *, force_specialist: bool = False) -> EscalationDecision:
    low = objective.lower()
    if force_specialist:
        return EscalationDecision("primary_then_specialist", "specialist_requested", "Explicit specialist escalation requested.")
    if any(k in low for k in ("proof", "derivation", "complex code review", "deep research", "difficult debugging")):
        return EscalationDecision("primary_then_specialist", "complex_reasoning", "Task complexity justifies specialist handoff.")
    if any(k in low for k in ("calculate", "solve", "equation", "2 + 2")):
        return EscalationDecision("deterministic", "math", "Deterministic computation candidate.")
    return EscalationDecision("primary_only", "general", "Handled directly by primary model.")
