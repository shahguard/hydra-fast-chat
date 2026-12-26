"""HYDRA APEX Strategy Optimizer (Section 6.7).

Tracks empirical strategy performance per task type, computes uncertainty
intervals, and prevents overfitting to a single successful run.
"""

from __future__ import annotations

import json
import math
import time
from typing import Any, Dict, List, Optional

from memory.apex_db import ApexDatabase


class StrategyOptimizer:
    """Transparent statistical strategy tracker."""

    def __init__(self, db: Optional[ApexDatabase] = None) -> None:
        self.db = db or ApexDatabase()

    def record_outcome(
        self,
        *,
        strategy: str,
        task_type: str,
        success: bool,
        reward: float,
        runtime_seconds: float,
        limitation: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = time.time()
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM strategy_stats WHERE strategy = ? AND task_type = ?",
                (strategy, task_type),
            ).fetchone()
            if row:
                attempts = row["attempts"] + 1
                successes = row["successes"] + (1 if success else 0)
                total_reward = row["total_reward"] + float(reward)
                total_runtime = row["total_runtime"] + float(runtime_seconds)
                lims = json.loads(row["limitations_json"])
            else:
                attempts = 1
                successes = 1 if success else 0
                total_reward = float(reward)
                total_runtime = float(runtime_seconds)
                lims = []
            if limitation and limitation not in lims:
                lims.append(limitation)

            conn.execute(
                """
                INSERT OR REPLACE INTO strategy_stats(
                    strategy, task_type, attempts, successes, total_reward, total_runtime, limitations_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (strategy, task_type, attempts, successes, total_reward, total_runtime, json.dumps(lims), now),
            )
        return self.get_stats(strategy, task_type) or {}

    def get_stats(self, strategy: str, task_type: str) -> Optional[Dict[str, Any]]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM strategy_stats WHERE strategy = ? AND task_type = ?",
                (strategy, task_type),
            ).fetchone()
            if not row:
                return None
            n = max(1, row["attempts"])
            p = row["successes"] / n
            # Wilson-like standard error estimate so n=1 does not dominate
            uncertainty = round(1.96 * math.sqrt((p * (1.0 - p) + 0.05) / n), 4)
            return {
                "strategy": row["strategy"],
                "task_type": row["task_type"],
                "attempts": row["attempts"],
                "successes": row["successes"],
                "success_rate": round(p, 4),
                "average_reward": round(row["total_reward"] / n, 4),
                "average_runtime": round(row["total_runtime"] / n, 4),
                "uncertainty": uncertainty,
                "known_limitations": json.loads(row["limitations_json"]),
            }

    def rank_strategies(self, task_type: str) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT strategy FROM strategy_stats WHERE task_type = ?", (task_type,)).fetchall()
        stats = [self.get_stats(r["strategy"], task_type) for r in rows]
        clean = [s for s in stats if s is not None]
        # Lower-confidence-bound style ranking avoids overfitting to 1 lucky trial
        return sorted(clean, key=lambda s: s["average_reward"] - 0.15 * s["uncertainty"], reverse=True)
