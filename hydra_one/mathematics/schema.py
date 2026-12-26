"""HYDRA ONE Mathematics Knowledge & Worked-Example Schemas + Exact Verifiers (MATH-1).

Enforces:
  - Exact rational/symbolic verification (`fractions.Fraction`, `sympy.Rational`)
  - Mandatory recorded `VerificationEvidence` before `VERIFIED` status is permitted
  - Source provenance & license metadata on every knowledge entry and worked example
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Dict, List, Optional

import sympy as sp

VALID_LEVELS = ("foundations", "school", "university", "advanced")
VALID_KNOWLEDGE_TYPES = ("concept", "definition", "formula", "theorem", "method", "common_mistake")
VALID_STATUSES = ("EXPLORATION", "CANDIDATE", "VERIFIED", "REJECTED")


class SchemaValidationError(ValueError):
    """Raised when a mathematics knowledge entry or worked example is malformed."""


class VerificationGateError(PermissionError):
    """Raised on unauthorized promotion to VERIFIED without recorded passing evidence."""


_VERIFIER_SEAL_KEY: bytes = secrets.token_bytes(32)


def _compute_evidence_seal(
    check_method: str,
    passed: bool,
    details: str,
    exact_arithmetic: bool,
    timestamp: float,
) -> str:
    payload = f"{check_method}|{int(passed)}|{details}|{int(exact_arithmetic)}|{timestamp!r}".encode("utf-8")
    return hmac.new(_VERIFIER_SEAL_KEY, payload, hashlib.sha256).hexdigest()


def _issue_verifier_evidence(
    check_method: str,
    passed: bool,
    details: str,
    exact_arithmetic: bool = True,
) -> VerificationEvidence:
    ts = time.time()
    seal = _compute_evidence_seal(check_method, passed, details, exact_arithmetic, ts)
    return VerificationEvidence(
        check_method=check_method,
        passed=passed,
        details=details,
        exact_arithmetic=exact_arithmetic,
        timestamp=ts,
        _verifier_seal=seal,
    )


@dataclass(frozen=True)
class VerificationEvidence:
    check_method: str
    passed: bool
    details: str
    exact_arithmetic: bool = True
    timestamp: float = field(default_factory=time.time)
    _verifier_seal: str = field(default="", repr=False, compare=False)

    def validate(self) -> None:
        if not self.check_method.strip() or not self.details.strip():
            raise VerificationGateError("VerificationEvidence requires non-empty check_method and details.")
        expected_seal = _compute_evidence_seal(
            self.check_method,
            self.passed,
            self.details,
            self.exact_arithmetic,
            self.timestamp,
        )
        if not self._verifier_seal or not hmac.compare_digest(self._verifier_seal, expected_seal):
            raise VerificationGateError(
                "VerificationEvidence was not issued by a trusted verifier execution."
            )
        if not self.passed:
            raise VerificationGateError("Cannot promote to VERIFIED when VerificationEvidence.passed is False.")


@dataclass
class KnowledgeEntry:
    id: str
    level: str
    class_range: str
    subject: str
    topic: str
    knowledge_type: str
    title: str
    statement: str
    assumptions: List[str]
    conditions_of_validity: List[str]
    verification_rule: str
    source: str
    license: str
    verification_status: str = "CANDIDATE"
    verification_evidence: Optional[VerificationEvidence] = None
    prerequisites: List[str] = field(default_factory=list)

    def validate(self) -> None:
        for req in ("id", "class_range", "subject", "topic", "title", "statement", "verification_rule", "source", "license"):
            if not str(getattr(self, req, "")).strip():
                raise SchemaValidationError(f"Missing required field '{req}' on KnowledgeEntry '{self.id}'")
        if self.level not in VALID_LEVELS:
            raise SchemaValidationError(f"Invalid level '{self.level}'; must be one of {VALID_LEVELS}")
        if self.knowledge_type not in VALID_KNOWLEDGE_TYPES:
            raise SchemaValidationError(f"Invalid knowledge_type '{self.knowledge_type}'")
        if self.verification_status not in VALID_STATUSES:
            raise SchemaValidationError(f"Invalid verification_status '{self.verification_status}'")
        if not isinstance(self.assumptions, list) or not isinstance(self.conditions_of_validity, list):
            raise SchemaValidationError("assumptions and conditions_of_validity must be lists")
        if self.verification_status == "VERIFIED":
            if self.verification_evidence is None:
                raise VerificationGateError(f"Entry '{self.id}' cannot be VERIFIED without verification_evidence.")
            self.verification_evidence.validate()

    def promote_to_verified(self, evidence: VerificationEvidence) -> None:
        evidence.validate()
        self.verification_evidence = evidence
        self.verification_status = "VERIFIED"


@dataclass
class WorkedExample:
    id: str
    level: str
    class_range: str
    subject: str
    topic: str
    problem: str
    methods: List[Dict[str, Any]]
    expected_answer: str
    source: str
    license: str
    verification_status: str = "CANDIDATE"
    verification_evidence: Optional[VerificationEvidence] = None

    def validate(self) -> None:
        for req in ("id", "class_range", "subject", "topic", "problem", "expected_answer", "source", "license"):
            if not str(getattr(self, req, "")).strip():
                raise SchemaValidationError(f"Missing required field '{req}' on WorkedExample '{self.id}'")
        if self.level not in VALID_LEVELS:
            raise SchemaValidationError(f"Invalid level '{self.level}'")
        if self.verification_status not in VALID_STATUSES:
            raise SchemaValidationError(f"Invalid verification_status '{self.verification_status}'")
        if not self.methods or not isinstance(self.methods, list):
            raise SchemaValidationError("WorkedExample must include at least one solving method.")
        if self.verification_status == "VERIFIED":
            if self.verification_evidence is None:
                raise VerificationGateError(f"WorkedExample '{self.id}' cannot be VERIFIED without verification_evidence.")
            self.verification_evidence.validate()


def verify_quadratic_roots_exact(a: Fraction, b: Fraction, c: Fraction, candidate_roots: List[Fraction]) -> VerificationEvidence:
    """Exact rational verification of ax^2 + bx + c = 0 by substitution and discriminant check."""
    if a == 0:
        return _issue_verifier_evidence("exact_quadratic_substitution", False, "Coefficient a cannot be 0 for quadratic.")
    if not candidate_roots:
        return _issue_verifier_evidence("exact_quadratic_substitution", False, "No candidate roots supplied.")

    for r in candidate_roots:
        val = a * r * r + b * r + c
        if val != 0:
            return _issue_verifier_evidence(
                "exact_quadratic_substitution",
                False,
                f"Root x={r} failed substitution: {a}*({r})^2 + {b}*({r}) + {c} = {val} != 0",
            )

    # Also verify against SymPy exact Rational solveset over Reals
    x = sp.Symbol("x", real=True)
    expr = sp.Rational(a.numerator, a.denominator) * x**2 + sp.Rational(b.numerator, b.denominator) * x + sp.Rational(c.numerator, c.denominator)
    exact_set = sp.solveset(expr, x, sp.S.Reals)
    cand_set = sp.FiniteSet(*[sp.Rational(r.numerator, r.denominator) for r in candidate_roots])
    if exact_set != cand_set:
        return _issue_verifier_evidence(
            "exact_quadratic_substitution",
            False,
            f"Candidate roots {cand_set} do not match complete exact solution set {exact_set}",
        )

    disc = b * b - 4 * a * c
    return _issue_verifier_evidence(
        "exact_quadratic_substitution",
        True,
        f"Exact substitution == 0 for {candidate_roots}; matches SymPy {exact_set}; discriminant={disc}",
        exact_arithmetic=True,
    )


def verify_completing_the_square_exact(a: Fraction, b: Fraction, c: Fraction) -> VerificationEvidence:
    """Verify completing-the-square algebraic equivalence and exact shift/RHS for ax^2 + bx + c = 0."""
    if a == 0:
        return _issue_verifier_evidence("exact_completing_the_square", False, "Coefficient a cannot be 0.")

    x = sp.Symbol("x", real=True)
    ra = sp.Rational(a.numerator, a.denominator)
    rb = sp.Rational(b.numerator, b.denominator)
    rc = sp.Rational(c.numerator, c.denominator)

    original = ra * x**2 + rb * x + rc
    shift = rb / (2 * ra)
    rhs_norm = (rb**2 - 4 * ra * rc) / (4 * ra**2)
    completed = ra * ((x + shift) ** 2 - rhs_norm)

    if sp.expand(original - completed) != 0:
        return _issue_verifier_evidence(
            "exact_completing_the_square",
            False,
            f"Completed-square form {completed} does not expand to {original}",
        )

    return _issue_verifier_evidence(
        "exact_completing_the_square",
        True,
        f"Verified {ra}*(x + ({shift}))^2 - {ra}*({rhs_norm}) == {original}; (x + ({shift}))^2 = {rhs_norm}",
        exact_arithmetic=True,
    )


def verify_rational_equality(lhs_expr: str, rhs_expr: str) -> VerificationEvidence:
    """Exact symbolic/rational identity check (no floating-point approximation)."""
    try:
        a = sp.nsimplify(sp.sympify(lhs_expr, rational=True), rational=True)
        b = sp.nsimplify(sp.sympify(rhs_expr, rational=True), rational=True)
        diff = sp.simplify(a - b)
        ok = (diff == 0)
        return _issue_verifier_evidence(
            "exact_sympy_rational_identity",
            bool(ok),
            f"simplify(({a}) - ({b})) = {diff}",
            exact_arithmetic=True,
        )
    except Exception as exc:
        return _issue_verifier_evidence("exact_sympy_rational_identity", False, f"Exact parse/check error: {exc}")


def verify_symbolic_rule(rule_name: str) -> VerificationEvidence:
    """Run live SymPy verification for registered foundational/school symbolic rules."""
    x, n, v0, v1, a, b, c = sp.symbols("x n v0 v1 a b c")
    if rule_name == "exact_rational_sympy_identity":
        p = ((v1 - v0) / v0) * 100
        diff = sp.simplify(v0 * (1 + p / 100) - v1)
        ok = diff == 0
        return _issue_verifier_evidence(rule_name, ok, f"SymPy check v0*(1+P/100)-v1 = {diff}")
    if rule_name == "sympy_symbolic_substitution_and_vieta":
        disc = b**2 - 4 * a * c
        r1 = (-b + sp.sqrt(disc)) / (2 * a)
        r2 = (-b - sp.sqrt(disc)) / (2 * a)
        ok = (
            sp.simplify(a * r1**2 + b * r1 + c) == 0
            and sp.simplify(a * r2**2 + b * r2 + c) == 0
            and sp.simplify((r1 + r2) + b / a) == 0
            and sp.simplify((r1 * r2) - c / a) == 0
        )
        return _issue_verifier_evidence(rule_name, ok, "SymPy verified quadratic formula roots & Vieta identities.")
    if rule_name == "sympy_symbolic_diff":
        diff = sp.simplify(sp.diff(x**n, x) - n * x ** (n - 1))
        ok = diff == 0
        return _issue_verifier_evidence(rule_name, ok, f"SymPy check d/dx(x^n) - n*x^(n-1) = {diff}")
    return _issue_verifier_evidence(rule_name, False, f"Unregistered verification check_method '{rule_name}'")
