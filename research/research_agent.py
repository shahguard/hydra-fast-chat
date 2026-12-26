"""HYDRA APEX Research Agent (Section 5.6 & Section 8).

Investigates goal-relevant questions using ONLY acquired approved sources and
local workspace docs, records source provenance, prevents unacquired citations,
and stores findings with explicit epistemic states:
  EXPLORATION -> CANDIDATE -> VERIFIED / REJECTED
"""

from __future__ import annotations

import json
import pathlib
import time
import uuid
from typing import Any, Dict, List, Optional

from core.research_engine import research_engine
from goal.goal_manager import GoalDefinition
from memory.apex_db import ApexDatabase
from sources.content_fetcher import AcquiredItem

EPISTEMIC_STATES = {"EXPLORATION", "CANDIDATE", "VERIFIED", "REJECTED"}


class ResearchAgent:
    """Evidence-grounded research agent with provenance verification."""

    def __init__(self, db: Optional[ApexDatabase] = None, workspace_root: Optional[pathlib.Path] = None) -> None:
        self.db = db or ApexDatabase()
        self.workspace_root = workspace_root or pathlib.Path(__file__).resolve().parent.parent

    def investigate(
        self,
        goal: GoalDefinition,
        research_question: str,
        acquired_items: Optional[List[AcquiredItem]] = None,
        *,
        include_local_docs: bool = True,
    ) -> Dict[str, Any]:
        acquired_items = acquired_items or []
        acquired_urls = {it.url for it in acquired_items} | {it.canonical_url for it in acquired_items}
        findings: List[Dict[str, Any]] = []
        claims: List[Dict[str, Any]] = []
        source_refs: List[Dict[str, Any]] = []

        q_tokens = {w.lower() for w in research_question.split() if len(w) > 3}

        for item in acquired_items:
            lines = [ln.strip() for ln in item.text.splitlines() if ln.strip()]
            matched = [ln for ln in lines if any(t in ln.lower() for t in q_tokens)]
            excerpt = " ".join(matched[:2])[:400] if matched else item.text[:300]
            if excerpt:
                ref = {
                    "source_id": item.source_id,
                    "resource_id": item.resource_id,
                    "url": item.url,
                    "content_hash": item.content_hash,
                    "snapshot_path": item.snapshot_path,
                }
                source_refs.append(ref)
                findings.append({"summary": excerpt, "source": item.url})
                claims.append(
                    {
                        "claim": excerpt[:220],
                        "source_url": item.url,
                        "content_hash": item.content_hash,
                        "epistemic_state": "CANDIDATE",
                    }
                )

        if include_local_docs:
            local_docs = research_engine.search_local_docs(research_question, self.workspace_root)
            for doc in local_docs[:3]:
                source_refs.append({"source_id": "LOCAL_WORKSPACE", "url": doc.source_id, "content_hash": "local"})
                findings.append({"summary": doc.abstract[:300], "source": doc.source_id})

        # Ensure no unverified/unacquired external citation slips into source_refs
        verified_refs = [
            r
            for r in source_refs
            if r.get("source_id") == "LOCAL_WORKSPACE" or r.get("url") in acquired_urls
        ]

        knowledge_gaps: List[str] = []
        if not findings:
            knowledge_gaps.append(f"No acquired evidence matched: {research_question}")

        output = {
            "research_question": research_question,
            "findings": findings,
            "claims": claims,
            "source_references": verified_refs,
            "limitations": ["Offline/approved-scope only; unacquired external URLs excluded."],
            "knowledge_gaps": knowledge_gaps,
            "proposed_experiments": [
                f"Benchmark candidate strategy informed by {len(verified_refs)} verified references for {goal.goal_id}"
            ],
        }

        finding_id = f"FND-{uuid.uuid4().hex[:10].upper()}"
        epistemic_state = "CANDIDATE" if claims else "EXPLORATION"
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO research_findings(id, goal_id, research_question, finding_json, epistemic_state, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (finding_id, goal.goal_id, research_question, json.dumps(output), epistemic_state, time.time()),
            )
        output["finding_id"] = finding_id
        output["epistemic_state"] = epistemic_state
        return output

    def update_finding_state(self, finding_id: str, new_state: str, *, validated: bool = False) -> None:
        if new_state not in EPISTEMIC_STATES:
            raise ValueError(f"Invalid epistemic state: {new_state}")
        if new_state == "VERIFIED" and not validated:
            raise PermissionError("Cannot promote finding to VERIFIED without explicit validation=True")
        with self.db.connect() as conn:
            conn.execute("UPDATE research_findings SET epistemic_state = ? WHERE id = ?", (new_state, finding_id))
