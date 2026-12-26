"""HYDRA APEX Goal Manager (Section 5.1).

Accepts, validates, persists, and versions user-defined objectives.
Prevents HYDRA from silently modifying the official objective without explicit
user approval (`approved_by_user=True`).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from memory.apex_db import ApexDatabase


class GoalValidationError(ValueError):
    """Raised when a goal payload is malformed or violates constraints."""


class ObjectiveLockError(PermissionError):
    """Raised when an unapproved modification to an active goal is attempted."""


@dataclass
class GoalDefinition:
    goal_id: str
    name: str
    description: str
    success_criteria: Dict[str, Any]
    constraints: Dict[str, Any] = field(default_factory=dict)
    prohibited_actions: List[str] = field(default_factory=list)
    version: int = 1
    status: str = "ACTIVE"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal_id": self.goal_id,
            "name": self.name,
            "description": self.description,
            "success_criteria": self.success_criteria,
            "constraints": self.constraints,
            "prohibited_actions": self.prohibited_actions,
            "version": self.version,
            "status": self.status,
        }


class GoalManager:
    """Manages versioned APEX objectives with user-approval guardrails."""

    def __init__(self, db: Optional[ApexDatabase] = None) -> None:
        self.db = db or ApexDatabase()

    @staticmethod
    def validate_payload(payload: Dict[str, Any]) -> GoalDefinition:
        if not isinstance(payload, dict):
            raise GoalValidationError("Goal payload must be a dict")
        gid = str(payload.get("goal_id", "")).strip()
        name = str(payload.get("name", "")).strip()
        desc = str(payload.get("description", "")).strip()
        criteria = payload.get("success_criteria")
        constraints = payload.get("constraints", {})
        prohibited = payload.get("prohibited_actions", [])

        if not gid or not name or not desc:
            raise GoalValidationError("goal_id, name, and description are required non-empty strings")
        if not isinstance(criteria, dict) or not criteria:
            raise GoalValidationError("success_criteria must be a non-empty dict")
        if not isinstance(constraints, dict):
            raise GoalValidationError("constraints must be a dict")
        if not isinstance(prohibited, list):
            raise GoalValidationError("prohibited_actions must be a list")

        return GoalDefinition(
            goal_id=gid,
            name=name,
            description=desc,
            success_criteria=criteria,
            constraints=constraints,
            prohibited_actions=[str(x) for x in prohibited],
            version=int(payload.get("version", 1)),
            status=str(payload.get("status", "ACTIVE")),
        )

    def register_goal(self, payload: Dict[str, Any]) -> GoalDefinition:
        goal = self.validate_payload(payload)
        now = time.time()
        obj_json = json.dumps(goal.to_dict(), sort_keys=True)
        with self.db.connect() as conn:
            existing = conn.execute("SELECT id FROM goals WHERE id = ?", (goal.goal_id,)).fetchone()
            if existing:
                raise GoalValidationError(f"Goal {goal.goal_id} already exists; use update_goal()")
            conn.execute(
                """
                INSERT INTO goals(id, name, description, objective_json, version, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (goal.goal_id, goal.name, goal.description, obj_json, goal.version, goal.status, now, now),
            )
            conn.execute(
                """
                INSERT INTO goal_history(goal_id, version, objective_json, approved_by_user, reason, created_at)
                VALUES (?, ?, ?, 1, 'initial_registration', ?)
                """,
                (goal.goal_id, goal.version, obj_json, now),
            )
        return goal

    def update_goal(
        self,
        goal_id: str,
        updates: Dict[str, Any],
        *,
        approved_by_user: bool = False,
        reason: str = "",
    ) -> GoalDefinition:
        if not approved_by_user:
            raise ObjectiveLockError(
                "HYDRA cannot silently modify an active goal; explicit user approval is required."
            )
        current = self.get_goal(goal_id)
        if current is None:
            raise GoalValidationError(f"Goal {goal_id} not found")
        merged = {**current.to_dict(), **updates, "goal_id": goal_id, "version": current.version + 1}
        updated = self.validate_payload(merged)
        now = time.time()
        obj_json = json.dumps(updated.to_dict(), sort_keys=True)
        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE goals SET name = ?, description = ?, objective_json = ?, version = ?, status = ?, updated_at = ?
                WHERE id = ?
                """,
                (updated.name, updated.description, obj_json, updated.version, updated.status, now, goal_id),
            )
            conn.execute(
                """
                INSERT INTO goal_history(goal_id, version, objective_json, approved_by_user, reason, created_at)
                VALUES (?, ?, ?, 1, ?, ?)
                """,
                (goal_id, updated.version, obj_json, reason or "user_approved_update", now),
            )
        return updated

    def get_goal(self, goal_id: str) -> Optional[GoalDefinition]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT objective_json FROM goals WHERE id = ?", (goal_id,)).fetchone()
            if not row:
                return None
            return self.validate_payload(json.loads(row["objective_json"]))

    def get_history(self, goal_id: str) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT version, objective_json, approved_by_user, reason, created_at FROM goal_history WHERE goal_id = ? ORDER BY version ASC",
                (goal_id,),
            ).fetchall()
            return [
                {
                    "version": r["version"],
                    "objective": json.loads(r["objective_json"]),
                    "approved_by_user": bool(r["approved_by_user"]),
                    "reason": r["reason"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
