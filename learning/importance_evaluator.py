"""HYDRA APEX Importance Evaluator & Research Question Selector (Section 9).

Ranks research opportunities transparently using:
  Priority(x) = w1*T(x) + w2*U(x) + w3*N(x) + w4*I(x) - w5*C(x)
where T=task relevance, U=uncertainty, N=novelty, I=expected improvement, C=cost.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class ResearchOpportunity:
    question: str
    topic: str
    task_relevance: float
    uncertainty: float
    novelty: float
    expected_improvement: float
    investigation_cost: float
    priority: float
    target_source_ids: List[str]


DEFAULT_IMPORTANCE_WEIGHTS = {
    "relevance": 0.30,
    "uncertainty": 0.25,
    "novelty": 0.15,
    "improvement": 0.25,
    "cost": 0.15,
}


def compute_priority(
    *,
    task_relevance: float,
    uncertainty: float,
    novelty: float,
    expected_improvement: float,
    investigation_cost: float,
    weights: Optional[Dict[str, float]] = None,
) -> float:
    w = weights or DEFAULT_IMPORTANCE_WEIGHTS
    vals = [task_relevance, uncertainty, novelty, expected_improvement, investigation_cost]
    if any(not 0.0 <= v <= 1.0 for v in vals):
        raise ValueError("Importance signals must be normalized to [0, 1]")
    return round(
        w["relevance"] * task_relevance
        + w["uncertainty"] * uncertainty
        + w["novelty"] * novelty
        + w["improvement"] * expected_improvement
        - w["cost"] * investigation_cost,
        6,
    )


def generate_research_opportunities(
    *,
    goal: Any,
    benchmark_results: Dict[str, Any],
    knowledge_gaps: List[str],
    available_sources: List[Any],
) -> List[ResearchOpportunity]:
    """Build real, data-driven research opportunities from benchmark weaknesses & gaps."""
    opportunities: List[ResearchOpportunity] = []
    src_ids = [getattr(s, "source_id", str(s)) for s in available_sources] if available_sources else []
    cost = 0.2 if src_ids else 0.7

    # 1. Opportunities derived from failed/weak benchmark categories
    weaknesses = benchmark_results.get("weaknesses", [])
    acc = float(benchmark_results.get("accuracy", 0.0))
    headroom = max(0.05, min(1.0, 1.0 - acc))

    for idx, weak in enumerate(weaknesses):
        topic = str(weak.get("category") or weak.get("case_id") or f"weakness_{idx}")
        q = f"How can {getattr(goal, 'name', 'the system')} improve on {topic}: {weak.get('reason', 'low accuracy')}?"
        prio = compute_priority(
            task_relevance=0.95,
            uncertainty=0.80,
            novelty=0.70,
            expected_improvement=headroom,
            investigation_cost=cost,
        )
        opportunities.append(
            ResearchOpportunity(
                question=q,
                topic=topic,
                task_relevance=0.95,
                uncertainty=0.80,
                novelty=0.70,
                expected_improvement=headroom,
                investigation_cost=cost,
                priority=prio,
                target_source_ids=src_ids,
            )
        )

    # 2. Opportunities derived from explicit knowledge gaps
    for gap in knowledge_gaps:
        q = f"Investigate knowledge gap for {getattr(goal, 'goal_id', 'goal')}: {gap}"
        prio = compute_priority(
            task_relevance=0.85,
            uncertainty=0.90,
            novelty=0.85,
            expected_improvement=max(0.25, headroom * 0.8),
            investigation_cost=cost,
        )
        opportunities.append(
            ResearchOpportunity(
                question=q,
                topic="knowledge_gap",
                task_relevance=0.85,
                uncertainty=0.90,
                novelty=0.85,
                expected_improvement=max(0.25, headroom * 0.8),
                investigation_cost=cost,
                priority=prio,
                target_source_ids=src_ids,
            )
        )

    # 3. Fallback general goal optimization question if no specific weaknesses recorded
    if not opportunities:
        q = f"What proven methods improve {getattr(goal, 'name', 'target task')}?"
        prio = compute_priority(
            task_relevance=0.80,
            uncertainty=0.60,
            novelty=0.50,
            expected_improvement=headroom,
            investigation_cost=cost,
        )
        opportunities.append(
            ResearchOpportunity(
                question=q,
                topic="general_optimization",
                task_relevance=0.80,
                uncertainty=0.60,
                novelty=0.50,
                expected_improvement=headroom,
                investigation_cost=cost,
                priority=prio,
                target_source_ids=src_ids,
            )
        )

    return opportunities


def choose_next_research_question(
    goal: Any,
    benchmark_results: Dict[str, Any],
    knowledge_gaps: List[str],
    available_sources: List[Any],
) -> Optional[ResearchOpportunity]:
    opportunities = generate_research_opportunities(
        goal=goal,
        benchmark_results=benchmark_results,
        knowledge_gaps=knowledge_gaps,
        available_sources=available_sources,
    )
    ranked = sorted(opportunities, key=lambda item: item.priority, reverse=True)
    return ranked[0] if ranked else None
