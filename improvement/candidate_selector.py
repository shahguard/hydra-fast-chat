"""HYDRA APEX Candidate Selection & Pareto Frontier (Section 6.5)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class EvaluatedCandidate:
    candidate_id: str
    reward: float
    accuracy: float
    memory_mb: float
    runtime_seconds: float
    constraints_ok: bool
    disqualified: bool = False


class CandidateSelector:
    """Selects constraint-compliant winners and maintains a Pareto frontier."""

    @staticmethod
    def select_best(candidates: List[EvaluatedCandidate]) -> Optional[EvaluatedCandidate]:
        eligible = [c for c in candidates if c.constraints_ok and not c.disqualified]
        if not eligible:
            return None
        return max(eligible, key=lambda c: (c.reward, c.accuracy, -c.memory_mb, -c.runtime_seconds))

    @staticmethod
    def pareto_frontier(candidates: List[EvaluatedCandidate]) -> List[EvaluatedCandidate]:
        eligible = [c for c in candidates if c.constraints_ok and not c.disqualified]
        frontier: List[EvaluatedCandidate] = []
        for cand in eligible:
            dominated = False
            for other in eligible:
                if other.candidate_id == cand.candidate_id:
                    continue
                better_or_eq = (
                    other.accuracy >= cand.accuracy
                    and other.memory_mb <= cand.memory_mb
                    and other.runtime_seconds <= cand.runtime_seconds
                )
                strictly_better = (
                    other.accuracy > cand.accuracy
                    or other.memory_mb < cand.memory_mb
                    or other.runtime_seconds < cand.runtime_seconds
                )
                if better_or_eq and strictly_better:
                    dominated = True
                    break
            if not dominated:
                frontier.append(cand)
        return sorted(frontier, key=lambda c: c.accuracy, reverse=True)
