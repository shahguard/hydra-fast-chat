"""HYDRA APEX Candidate Generator (Section 6.2).

Generates distinguishable candidate approaches, tracks parent lineage,
deduplicates identical change sets, and prevents modification of protected
benchmark files.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from memory.apex_db import ApexDatabase


class CandidateError(ValueError):
    """Raised on duplicate or policy-violating candidate definitions."""


@dataclass
class CandidateSpec:
    candidate_id: str
    goal_id: str
    parent_candidate_id: Optional[str]
    approach: str
    hypothesis: str
    changes: Dict[str, Any]
    expected_benefit: str
    risks: List[str] = field(default_factory=list)
    experiment_plan: Dict[str, Any] = field(default_factory=dict)
    status: str = "GENERATED"


class CandidateGenerator:
    """Generates and persists distinct experimental candidates."""

    PROTECTED_PATH_TOKENS = ("benchmark", "hidden_cases", "integrity_hash", "tests/")

    def __init__(self, db: Optional[ApexDatabase] = None) -> None:
        self.db = db or ApexDatabase()

    @staticmethod
    def _fingerprint(approach: str, changes: Dict[str, Any]) -> str:
        canonical = json.dumps({"approach": approach.strip().lower(), "changes": changes}, sort_keys=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def register_candidate(
        self,
        *,
        goal_id: str,
        approach: str,
        hypothesis: str,
        changes: Dict[str, Any],
        expected_benefit: str,
        parent_candidate_id: Optional[str] = None,
        risks: Optional[List[str]] = None,
        experiment_plan: Optional[Dict[str, Any]] = None,
    ) -> CandidateSpec:
        if not approach.strip() or not isinstance(changes, dict) or not changes:
            raise CandidateError("Candidate must specify a non-empty approach and non-empty changes dict")

        # Guard against touching protected benchmark paths
        for target_file in changes.get("target_files", []):
            low = str(target_file).lower()
            if any(tok in low for tok in self.PROTECTED_PATH_TOKENS):
                raise CandidateError(f"Candidate cannot target protected path: {target_file}")

        fp = self._fingerprint(approach, changes)
        with self.db.connect() as conn:
            existing = conn.execute(
                "SELECT id, approach, changes_json FROM candidates WHERE goal_id = ?",
                (goal_id,),
            ).fetchall()
            for row in existing:
                stored = json.loads(row["changes_json"])
                stored_changes = stored.get("changes", stored) if isinstance(stored, dict) else stored
                if self._fingerprint(row["approach"], stored_changes) == fp:
                    raise CandidateError(
                        f"Duplicate candidate detected (matches {row['id']}); changing description alone is not allowed."
                    )

            cid = f"CAND-{uuid.uuid4().hex[:8].upper()}"
            payload = {
                "changes": changes,
                "expected_benefit": expected_benefit,
                "risks": risks or [],
                "experiment_plan": experiment_plan or {},
            }
            conn.execute(
                """
                INSERT INTO candidates(id, goal_id, parent_candidate_id, approach, hypothesis, changes_json, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'GENERATED', ?)
                """,
                (cid, goal_id, parent_candidate_id, approach, hypothesis, json.dumps(payload, sort_keys=True), time.time()),
            )
        return CandidateSpec(
            candidate_id=cid,
            goal_id=goal_id,
            parent_candidate_id=parent_candidate_id,
            approach=approach,
            hypothesis=hypothesis,
            changes=changes,
            expected_benefit=expected_benefit,
            risks=risks or [],
            experiment_plan=experiment_plan or {},
        )

    def list_candidates(self, goal_id: str) -> List[CandidateSpec]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM candidates WHERE goal_id = ? ORDER BY created_at ASC", (goal_id,)).fetchall()
            out: List[CandidateSpec] = []
            for r in rows:
                data = json.loads(r["changes_json"])
                out.append(
                    CandidateSpec(
                        candidate_id=r["id"],
                        goal_id=r["goal_id"],
                        parent_candidate_id=r["parent_candidate_id"],
                        approach=r["approach"],
                        hypothesis=r["hypothesis"],
                        changes=data.get("changes", data),
                        expected_benefit=data.get("expected_benefit", ""),
                        risks=data.get("risks", []),
                        experiment_plan=data.get("experiment_plan", {}),
                        status=r["status"],
                    )
                )
            return out
