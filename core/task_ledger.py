#!/usr/bin/env python3
"""
HYDRA V3.2 Planning & Execution Discipline (Phase 2 — Fable5-Inspired)
======================================================================
Implements:
  - Plan-gate mechanism (requires explicit objective, subtasks, and acceptance criteria)
  - TaskLedger with 7 statuses: pending, in_progress, blocked, completed, verified, failed, deferred
  - Evidence-gated verification (cannot mark VERIFIED without concrete evidence)
  - Failure-streak detection (halts/escalates after consecutive failures)
  - Quality-first routing guard (prevents downgrading reasoning/verification models)
"""

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class LedgerStatus:
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    VERIFIED = "verified"
    FAILED = "failed"
    DEFERRED = "deferred"


@dataclass
class LedgerTask:
    task_id: str
    title: str
    acceptance_criteria: str
    assigned_agent: str = "software_engineer"
    required_tools: List[str] = field(default_factory=list)
    depends_on: List[str] = field(default_factory=list)
    status: str = LedgerStatus.PENDING
    evidence: List[str] = field(default_factory=list)
    error: str = ""
    attempts: int = 0
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "acceptance_criteria": self.acceptance_criteria,
            "assigned_agent": self.assigned_agent,
            "required_tools": self.required_tools,
            "depends_on": self.depends_on,
            "status": self.status,
            "evidence": self.evidence,
            "error": self.error,
            "attempts": self.attempts,
        }


class TaskLedger:
    """Tracks subtasks with plan-gate, failure-streak, and evidence-gated verification."""

    def __init__(self, objective: str, constraints: Optional[List[str]] = None, max_failure_streak: int = 2):
        self.objective = objective.strip()
        self.constraints = constraints or []
        self.tasks: List[LedgerTask] = []
        self.max_failure_streak = max_failure_streak
        self.consecutive_failures = 0
        self.plan_approved = False

    def add_task(self, task: LedgerTask):
        if not task.acceptance_criteria.strip():
            raise ValueError(f"Task '{task.task_id}' must define non-empty acceptance_criteria.")
        self.tasks.append(task)

    def validate_plan_gate(self) -> tuple[bool, str]:
        """Plan-gate: prevents execution unless objective, subtasks, and criteria exist."""
        if not self.objective:
            return False, "Plan-gate blocked: missing objective."
        if not self.tasks:
            return False, "Plan-gate blocked: at least one independently testable subtask is required."
        for t in self.tasks:
            if not t.acceptance_criteria.strip():
                return False, f"Plan-gate blocked: task '{t.task_id}' lacks acceptance_criteria."
        self.plan_approved = True
        return True, f"Plan-gate passed ({len(self.tasks)} subtasks)."

    def _get(self, task_id: str) -> LedgerTask:
        for t in self.tasks:
            if t.task_id == task_id:
                return t
        raise KeyError(f"Unknown task_id: {task_id}")

    def start_task(self, task_id: str) -> bool:
        if not self.plan_approved:
            ok, msg = self.validate_plan_gate()
            if not ok:
                raise RuntimeError(msg)
        if self.consecutive_failures >= self.max_failure_streak:
            t = self._get(task_id)
            t.status = LedgerStatus.BLOCKED
            t.error = f"Halted by failure-streak guard ({self.consecutive_failures} consecutive failures)."
            return False
        t = self._get(task_id)
        for dep in t.depends_on:
            if self._get(dep).status not in (LedgerStatus.COMPLETED, LedgerStatus.VERIFIED):
                t.status = LedgerStatus.BLOCKED
                t.error = f"Dependency '{dep}' not completed."
                return False
        t.status = LedgerStatus.IN_PROGRESS
        t.attempts += 1
        t.updated_at = time.time()
        return True

    def complete_task(self, task_id: str, evidence: Optional[List[str]] = None, verified: bool = False):
        """
        Mark task COMPLETED or VERIFIED.
        Rule: A task CANNOT be marked VERIFIED without concrete evidence.
        """
        t = self._get(task_id)
        t.evidence.extend(evidence or [])
        t.updated_at = time.time()
        self.consecutive_failures = 0

        if verified:
            if not t.evidence:
                raise ValueError(f"Completion guard: cannot mark '{task_id}' VERIFIED without evidence.")
            t.status = LedgerStatus.VERIFIED
        else:
            t.status = LedgerStatus.COMPLETED

    def fail_task(self, task_id: str, error: str):
        t = self._get(task_id)
        t.status = LedgerStatus.FAILED
        t.error = error
        t.updated_at = time.time()
        self.consecutive_failures += 1

    def defer_task(self, task_id: str, reason: str):
        t = self._get(task_id)
        t.status = LedgerStatus.DEFERRED
        t.error = reason
        t.updated_at = time.time()

    def completion_summary(self) -> Dict[str, Any]:
        counts: Dict[str, int] = {}
        for t in self.tasks:
            counts[t.status] = counts.get(t.status, 0) + 1
        incomplete = [t.task_id for t in self.tasks if t.status not in (LedgerStatus.VERIFIED, LedgerStatus.COMPLETED)]
        return {
            "objective": self.objective,
            "total_tasks": len(self.tasks),
            "status_counts": counts,
            "all_verified": all(t.status == LedgerStatus.VERIFIED for t in self.tasks) and bool(self.tasks),
            "incomplete_tasks": incomplete,
            "failure_streak": self.consecutive_failures,
        }


def enforce_quality_first_model(task_role: str, requested_provider: str) -> str:
    """
    Quality-first routing guard: never downgrade complex reasoning, architecture,
    or verification tasks merely to save tokens.
    """
    high_stakes_roles = {"architect", "mathematician", "verifier", "security_auditor", "code_reviewer"}
    if task_role in high_stakes_roles and requested_provider == "local_python":
        return "local_python"  # deterministic oracle is always preferred over LLM
    return requested_provider if requested_provider in ("qwen", "deepseek") else "qwen"
