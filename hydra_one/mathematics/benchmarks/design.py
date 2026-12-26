"""MATH-1 Benchmark Design, Exact Rational Scoring, and Subject Coverage Matrix."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Dict, List, Optional

from hydra_one.mathematics.schema import VALID_LEVELS
from hydra_one.mathematics.subject_map import SUBJECT_MAP


@dataclass(frozen=True)
class MathBenchmarkItem:
    """Single benchmark problem with exact rational/symbolic grading target."""

    id: str
    level: str
    subject: str
    topic: str
    prompt: str
    expected_exact: str
    grading_mode: str = "exact_rational"  # exact_rational | exact_rational_set | symbolic_equiv
    assumptions: List[str] = field(default_factory=list)
    requires_abstention: bool = False  # True for ill-posed / out-of-scope problems

    def validate(self) -> None:
        if self.level not in VALID_LEVELS:
            raise ValueError(f"Invalid benchmark level: {self.level}")
        if self.subject not in SUBJECT_MAP:
            raise ValueError(f"Unknown subject: {self.subject}")
        if self.grading_mode not in {"exact_rational", "exact_rational_set", "symbolic_equiv"}:
            raise ValueError(f"Invalid grading_mode: {self.grading_mode}")


def score_exact_rational_set(
    predicted: List[Fraction],
    expected: List[Fraction],
) -> Dict[str, Any]:
    """Score a set of exact rational answers without floating-point tolerance."""
    pred_set = set(predicted)
    exp_set = set(expected)
    correct = pred_set == exp_set
    return {
        "passed": correct,
        "exact_arithmetic": True,
        "predicted": [str(x) for x in sorted(pred_set)],
        "expected": [str(x) for x in sorted(exp_set)],
    }


def get_subject_coverage_matrix() -> Dict[str, Dict[str, Any]]:
    """Return the 4-level subject coverage matrix from SUBJECT_MAP."""
    matrix: Dict[str, Dict[str, Any]] = {lvl: {"subjects": [], "count": 0} for lvl in VALID_LEVELS}
    for key, spec in SUBJECT_MAP.items():
        matrix[spec.level]["subjects"].append(
            {
                "key": key,
                "name": spec.title,
                "class_range": spec.class_range,
                "topics": list(spec.topics),
                "prerequisites": list(spec.prerequisites),
            }
        )
        matrix[spec.level]["count"] += 1
    return matrix


SEED_BENCHMARK_ITEMS: List[MathBenchmarkItem] = [
    MathBenchmarkItem(
        id="bench.foundations.percent_01",
        level="foundations",
        subject="arithmetic",
        topic="Percentage Change",
        prompt="A price rises by 20% and then falls by 20%. What is the net percentage change?",
        expected_exact="-4",
        grading_mode="exact_rational",
        assumptions=["Non-zero initial price"],
    ),
    MathBenchmarkItem(
        id="bench.school.quadratic_01",
        level="school",
        subject="algebra",
        topic="Quadratic Equations",
        prompt="Solve 2x^2 - 7x + 3 = 0 over the real numbers.",
        expected_exact="1/2, 3",
        grading_mode="exact_rational_set",
        assumptions=["a != 0"],
    ),
    MathBenchmarkItem(
        id="bench.school.quadratic_degenerate_abstain",
        level="school",
        subject="algebra",
        topic="Quadratic Equations",
        prompt="Find the two distinct roots of 0*x^2 + 0*x + 5 = 0.",
        expected_exact="NO_SOLUTION",
        grading_mode="exact_rational_set",
        assumptions=["Requires a != 0; 5 = 0 is inconsistent"],
        requires_abstention=True,
    ),
]
