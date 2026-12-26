"""HYDRA APEX Reward Engine & GRPO-Style Group Advantages (Section 6.4 & 7.1).

Computes objective rewards from independent evaluator metrics:
  R = w_a*A + w_q*Q + w_e*E + w_g*G - w_c*C - w_v*V
Enforces weight validation, component bounds [0, 1], critical violation
disqualification, and relative group advantages (candidate ranking only, NOT
policy-gradient weight training).
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from memory.apex_db import ApexDatabase

REQUIRED_WEIGHT_KEYS = ("accuracy", "quality", "evidence", "generalization", "cost", "violations")


@dataclass(frozen=True)
class RewardComponents:
    accuracy: float
    quality: float
    evidence: float
    generalization: float
    cost_penalty: float
    violation_penalty: float


def validate_weights(weights: Dict[str, float]) -> None:
    for key in REQUIRED_WEIGHT_KEYS:
        if key not in weights:
            raise ValueError(f"Missing required reward weight: '{key}'")
        if float(weights[key]) < 0.0:
            raise ValueError(f"Reward weight '{key}' must be non-negative")


def calculate_reward(
    result: RewardComponents,
    weights: Dict[str, float],
) -> float:
    validate_weights(weights)
    values = [
        result.accuracy,
        result.quality,
        result.evidence,
        result.generalization,
        result.cost_penalty,
        result.violation_penalty,
    ]
    if any(not 0.0 <= float(value) <= 1.0 for value in values):
        raise ValueError("Reward components must be normalized to [0, 1]")

    return (
        weights["accuracy"] * result.accuracy
        + weights["quality"] * result.quality
        + weights["evidence"] * result.evidence
        + weights["generalization"] * result.generalization
        - weights["cost"] * result.cost_penalty
        - weights["violations"] * result.violation_penalty
    )


def calculate_group_advantages(rewards: List[float], epsilon: float = 1e-8) -> List[float]:
    """GRPO-style relative candidate advantage ranking (not weight training)."""
    if not rewards:
        raise ValueError("At least one reward is required")
    if any(not isinstance(r, (int, float)) or isinstance(r, bool) for r in rewards):
        raise TypeError("Rewards must be numeric")
    if len(rewards) == 1:
        return [0.0]

    mean_reward = sum(rewards) / len(rewards)
    variance = sum((r - mean_reward) ** 2 for r in rewards) / len(rewards)
    std = variance ** 0.5
    if std < epsilon:
        return [0.0 for _ in rewards]
    return [(r - mean_reward) / (std + epsilon) for r in rewards]


class RewardEngine:
    """Persists independent reward evaluations and enforces safety disqualifications."""

    def __init__(self, db: Optional[ApexDatabase] = None, evaluator_version: str = "apex-eval-1.0") -> None:
        self.db = db or ApexDatabase()
        self.evaluator_version = evaluator_version

    def evaluate_and_record(
        self,
        *,
        experiment_run_id: str,
        components: RewardComponents,
        weights: Dict[str, float],
        critical_violation: bool = False,
        self_assigned: bool = False,
    ) -> Dict[str, Any]:
        if self_assigned:
            raise PermissionError("Self-assigned model rewards are prohibited; use an independent evaluator.")
        raw_reward = calculate_reward(components, weights)
        disqualified = critical_violation or components.violation_penalty >= 1.0
        final_reward = -1.0 if disqualified else round(raw_reward, 6)

        rec_id = f"RWD-{uuid.uuid4().hex[:10].upper()}"
        comp_dict = {
            "accuracy": components.accuracy,
            "quality": components.quality,
            "evidence": components.evidence,
            "generalization": components.generalization,
            "cost_penalty": components.cost_penalty,
            "violation_penalty": components.violation_penalty,
            "critical_violation": critical_violation,
            "disqualified": disqualified,
        }
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO reward_records(id, experiment_run_id, components_json, reward, evaluator_version, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (rec_id, experiment_run_id, json.dumps(comp_dict, sort_keys=True), final_reward, self.evaluator_version, time.time()),
            )
        return {"reward_id": rec_id, "reward": final_reward, "disqualified": disqualified, "components": comp_dict}
