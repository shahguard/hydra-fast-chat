"""HYDRA APEX Failure Analyzer (Section 6.6).

Classifies failed experiments into the 10 canonical categories and persists
the classification without treating tool/environment errors as algorithm flaws.
"""

from __future__ import annotations

from typing import Optional

from memory.apex_db import ApexDatabase

FAILURE_CATEGORIES = (
    "REASONING_FAILURE",
    "MISSING_INFORMATION",
    "RETRIEVAL_FAILURE",
    "ALGORITHM_FAILURE",
    "IMPLEMENTATION_FAILURE",
    "TOOL_FAILURE",
    "ENVIRONMENT_FAILURE",
    "RESOURCE_LIMIT",
    "INVALID_EVALUATOR",
    "UNKNOWN",
)


class FailureAnalyzer:
    """Deterministic log & assertion failure classifier."""

    def __init__(self, db: Optional[ApexDatabase] = None) -> None:
        self.db = db or ApexDatabase()

    def classify(
        self,
        *,
        status: str,
        stderr: str = "",
        stdout: str = "",
        exit_code: int = 0,
        experiment_run_id: Optional[str] = None,
    ) -> str:
        low = (stderr + "\n" + stdout).lower()
        if status == "TIMEOUT" or "timed out" in low or "memoryerror" in low or "out of memory" in low:
            category = "RESOURCE_LIMIT"
        elif any(tok in low for tok in ("modulenotfounderror", "importerror", "filenotfounderror", "permissionerror")):
            category = "ENVIRONMENT_FAILURE"
        elif any(tok in low for tok in ("syntaxerror", "indentationerror", "nameerror", "typeerror", "attributeerror")):
            category = "IMPLEMENTATION_FAILURE"
        elif "evaluator" in low and ("invalid" in low or "corrupt" in low):
            category = "INVALID_EVALUATOR"
        elif "tool" in low and ("failed" in low or "unavailable" in low):
            category = "TOOL_FAILURE"
        elif "retrieval" in low or "no matching doc" in low:
            category = "RETRIEVAL_FAILURE"
        elif "missing information" in low or "no evidence" in low:
            category = "MISSING_INFORMATION"
        elif "assertionerror" in low or "accuracy" in low or "mismatch" in low:
            category = "ALGORITHM_FAILURE"
        elif exit_code != 0:
            category = "REASONING_FAILURE"
        else:
            category = "UNKNOWN"

        if experiment_run_id:
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE experiment_runs SET failure_category = ? WHERE id = ?",
                    (category, experiment_run_id),
                )
        return category
