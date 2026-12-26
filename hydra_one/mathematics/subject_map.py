"""HYDRA ONE Mathematics Complete Subject Map (MATH-1).

Covers:
  01. Foundations (Class 1-8)
  02. School Mathematics (Class 9-12)
  03. University Mathematics
  04. Advanced Mathematics
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class SubjectSpec:
    subject_id: str
    level: str  # foundations | school | university | advanced
    class_range: str
    title: str
    topics: List[str]
    prerequisites: List[str]


SUBJECT_MAP: Dict[str, SubjectSpec] = {
    # 01. Foundations (Class 1-8)
    "arithmetic": SubjectSpec(
        "arithmetic", "foundations", "Class 1-8", "Numbers & Arithmetic",
        ["whole_numbers", "integers", "fractions", "decimals", "ratios", "percentages", "simple_interest"],
        [],
    ),
    "foundations_geometry": SubjectSpec(
        "foundations_geometry", "foundations", "Class 1-8", "Basic Geometry & Mensuration",
        ["lines_angles", "triangles", "area_perimeter", "volume_surface_area"],
        ["arithmetic"],
    ),
    "pre_algebra": SubjectSpec(
        "pre_algebra", "foundations", "Class 6-8", "Linear Equations & Expressions",
        ["algebraic_expressions", "linear_equations_one_var", "exponents"],
        ["arithmetic"],
    ),

    # 02. School Mathematics (Class 9-12)
    "algebra": SubjectSpec(
        "algebra", "school", "Class 9-12", "School Algebra",
        ["polynomials", "quadratic_equations", "arithmetic_progressions", "complex_numbers", "inequalities"],
        ["pre_algebra"],
    ),
    "trigonometry": SubjectSpec(
        "trigonometry", "school", "Class 10-12", "Trigonometry",
        ["trig_ratios", "trig_identities", "inverse_trig"],
        ["foundations_geometry", "algebra"],
    ),
    "coordinate_geometry": SubjectSpec(
        "coordinate_geometry", "school", "Class 9-12", "Coordinate Geometry & Vectors",
        ["straight_lines", "circles", "conic_sections", "vectors_3d"],
        ["algebra", "trigonometry"],
    ),
    "calculus": SubjectSpec(
        "calculus", "school", "Class 11-12", "Differential & Integral Calculus",
        ["limits", "continuity", "derivatives", "applications_of_derivatives", "integrals", "differential_equations_basic"],
        ["algebra", "trigonometry"],
    ),
    "probability_statistics": SubjectSpec(
        "probability_statistics", "school", "Class 9-12", "Probability & Statistics",
        ["mean_median_mode", "variance", "conditional_probability", "bayes_theorem"],
        ["arithmetic", "algebra"],
    ),

    # 03. University Mathematics
    "linear_algebra": SubjectSpec(
        "linear_algebra", "university", "Undergraduate", "Linear Algebra",
        ["vector_spaces", "matrices", "eigenvalues", "svd"],
        ["algebra", "coordinate_geometry"],
    ),
    "real_analysis": SubjectSpec(
        "real_analysis", "university", "Undergraduate", "Real Analysis",
        ["sequences_series", "metric_spaces", "riemann_integration"],
        ["calculus"],
    ),
    "abstract_algebra": SubjectSpec(
        "abstract_algebra", "university", "Undergraduate", "Abstract Algebra",
        ["groups", "rings", "fields"],
        ["algebra"],
    ),
    "number_theory": SubjectSpec(
        "number_theory", "university", "Undergraduate", "Number Theory",
        ["divisibility", "modular_arithmetic", "primes", "diophantine_equations"],
        ["arithmetic", "algebra"],
    ),
    "discrete_mathematics": SubjectSpec(
        "discrete_mathematics", "university", "Undergraduate", "Discrete Mathematics",
        ["combinatorics", "graph_theory_intro", "propositional_logic", "recurrence_relations"],
        ["algebra", "probability_statistics"],
    ),
    "differential_equations": SubjectSpec(
        "differential_equations", "university", "Undergraduate", "Ordinary & Partial Differential Equations",
        ["first_order_ode", "linear_ode", "laplace_transforms"],
        ["calculus", "linear_algebra"],
    ),

    # 04. Advanced Mathematics
    "optimization": SubjectSpec(
        "optimization", "advanced", "Graduate/Research", "Mathematical Optimization",
        ["convex_optimization", "kkt_conditions", "linear_programming"],
        ["linear_algebra", "calculus"],
    ),
    "numerical_analysis": SubjectSpec(
        "numerical_analysis", "advanced", "Graduate/Research", "Numerical Analysis",
        ["root_finding", "numerical_integration", "error_analysis"],
        ["linear_algebra", "real_analysis"],
    ),
    "mathematical_logic": SubjectSpec(
        "mathematical_logic", "advanced", "Graduate/Research", "Mathematical Logic & Formal Proof",
        ["first_order_logic", "smt_constraints", "proof_checking"],
        ["discrete_mathematics"],
    ),
}


def validate_subject_map(subject_map: Dict[str, SubjectSpec] = SUBJECT_MAP) -> None:
    """Verify all prerequisite references exist and form a cycle-free DAG."""
    for key, spec in subject_map.items():
        if key != spec.subject_id:
            raise ValueError(f"Subject key '{key}' does not match subject_id '{spec.subject_id}'")
        for prereq in spec.prerequisites:
            if prereq not in subject_map:
                raise ValueError(f"Subject '{key}' references unknown prerequisite '{prereq}'")
            if prereq == key:
                raise ValueError(f"Subject '{key}' cannot depend on itself")

    # 3-color DFS cycle detection: 0=unvisited, 1=visiting, 2=visited
    state: Dict[str, int] = {}

    def _dfs(node: str) -> None:
        state[node] = 1
        for prereq in subject_map[node].prerequisites:
            st = state.get(prereq, 0)
            if st == 1:
                raise ValueError(f"Circular prerequisite detected involving '{node}' and '{prereq}'")
            if st == 0:
                _dfs(prereq)
        state[node] = 2

    for key in subject_map:
        if state.get(key, 0) == 0:
            _dfs(key)
