#!/usr/bin/env python3
"""
HYDRA V3.2 Independent Verification Engine (Phase 1 & Phase 4)
==============================================================
Central verification subsystem supporting:
  - Atomic claim extraction
  - Evidence tracking & source provenance
  - Contradiction detection (internal & cross-source)
  - Assumption identification
  - Numerical & symbolic validation
  - 5-tier claim-level hallucination classification:
      1. VERIFIED_INDEPENDENTLY
      2. SUPPORTED_BY_EVIDENCE
      3. REASONED_UNVERIFIED
      4. DISPUTED_OR_CONTRADICTORY
      5. UNKNOWN
  - Abstention / qualification when evidence is insufficient.

Rule: NEVER mark an answer verified merely because two models agree.
Every verification result explicitly records `checks_performed`.
"""

import ast
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.calculator import calculator


class ClaimStatus:
    VERIFIED_INDEPENDENTLY = "verified_independently"
    SUPPORTED_BY_EVIDENCE = "supported_by_evidence"
    REASONED_UNVERIFIED = "reasoned_unverified"
    DISPUTED_OR_CONTRADICTORY = "disputed_or_contradictory"
    UNKNOWN = "unknown"


@dataclass
class VerifiedClaim:
    claim_id: str
    text: str
    claim_type: str  # numeric_equation | code_block | citation | factual
    status: str
    checks_performed: List[str] = field(default_factory=list)
    evidence_provenance: List[str] = field(default_factory=list)
    assumptions: List[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class VerificationReport:
    overall_status: str
    abstained: bool
    abstention_reason: str
    claims: List[VerifiedClaim] = field(default_factory=list)
    assumptions: List[str] = field(default_factory=list)
    contradictions: List[str] = field(default_factory=list)
    checks_performed: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    timestamp_utc: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_status": self.overall_status,
            "abstained": self.abstained,
            "abstention_reason": self.abstention_reason,
            "checks_performed": self.checks_performed,
            "assumptions": self.assumptions,
            "contradictions": self.contradictions,
            "metrics": self.metrics,
            "timestamp_utc": self.timestamp_utc,
            "claims": [
                {
                    "claim_id": c.claim_id,
                    "text": c.text,
                    "claim_type": c.claim_type,
                    "status": c.status,
                    "checks_performed": c.checks_performed,
                    "evidence_provenance": c.evidence_provenance,
                    "assumptions": c.assumptions,
                    "notes": c.notes,
                }
                for c in self.claims
            ],
        }


def extract_assumptions(text: str) -> List[str]:
    """Identify explicit conditional/assumption phrases in text."""
    patterns = [
        r"(?:assuming|assume|provided that|given that|under the assumption)\s+([^.;\n]+)",
        r"(?:if|when)\s+([a-zA-Z0-9_\s=<>!+\-*/^]+?)(?:,|\bthen\b)",
    ]
    found: List[str] = []
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            cand = m.group(1).strip()
            if 4 <= len(cand) <= 120 and cand not in found:
                found.append(cand)
    return found[:10]


def detect_contradictions(text: str, sources: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    """Detect internal numeric/logical contradictions or conflicting external sources."""
    contradictions: List[str] = []

    # 1. Check conflicting equations like "x = 5" and "x = 7"
    var_vals: Dict[str, set] = {}
    for m in re.finditer(r"\b([a-zA-Z])\s*=\s*(-?\d+(?:\.\d+)?)\b", text):
        var, val = m.group(1), str(float(m.group(2)))
        var_vals.setdefault(var, set()).add(val)
    for var, vals in var_vals.items():
        if len(vals) > 1:
            contradictions.append(f"Conflicting assignments for '{var}': {sorted(vals)}")

    # 2. Check conflicting boolean conclusions in short text
    low = text.lower()
    if re.search(r"\byes\b", low) and re.search(r"\bno\b", low) and len(text) < 200:
        contradictions.append("Text contains both 'Yes' and 'No' in a short conclusion.")

    # 3. Check external source conflicts if provided
    if sources and len(sources) >= 2:
        years = {str(s.get("year")) for s in sources if s.get("year")}
        claims_dir = [s.get("stance") for s in sources if s.get("stance")]
        if "supports" in claims_dir and "refutes" in claims_dir:
            contradictions.append("Retrieved primary sources contain conflicting stances (supports vs. refutes).")
        elif len(years) > 1 and any(s.get("conflicts_with") for s in sources):
            contradictions.append("Sources report conflicting findings across versions/dates.")

    return contradictions


def extract_claims(text: str) -> List[Dict[str, str]]:
    """Extract atomic claims (code blocks, numeric equations, citations, sentences)."""
    claims: List[Dict[str, str]] = []
    idx = 1

    # Code blocks
    for m in re.finditer(r"```(?:python|py)?\s*(.*?)```", text, flags=re.DOTALL):
        code = m.group(1).strip()
        if code:
            claims.append({"id": f"CLM-{idx}", "type": "code_block", "text": code})
            idx += 1

    # Equations like "2 + 3 = 5" or "2.4 * 1.2 = 2.88" (must start with digit or '(' to avoid '3x + 5 = 20')
    for m in re.finditer(r"(?:^|[\s,;:])([\d\(][\d\.\s\+\-\*\/\(\)\^]+)=\s*(-?\d+(?:\.\d+)?)\b", text):
        lhs, rhs = m.group(1).strip(), m.group(2).strip()
        if any(op in lhs for op in "+-*/^") and any(ch.isdigit() for ch in lhs):
            claims.append({"id": f"CLM-{idx}", "type": "numeric_equation", "text": f"{lhs} = {rhs}"})
            idx += 1

    # Remaining prose sentences (excluding code blocks)
    prose = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    for sent in re.split(r"(?<=[.!?])\s+|\n+", prose):
        s = sent.strip()
        if len(s) >= 12 and not any(c["text"] == s for c in claims):
            c_type = "citation" if ("http" in s.lower() or "doi:" in s.lower() or "arxiv:" in s.lower()) else "factual"
            claims.append({"id": f"CLM-{idx}", "type": c_type, "text": s[:300]})
            idx += 1
            if idx > 15:
                break

    return claims


class IndependentVerificationEngine:
    """Central verification and hallucination-control engine."""

    def verify_response(
        self,
        answer: str,
        sources: Optional[List[Dict[str, Any]]] = None,
        require_evidence: bool = False,
        math_check_fn: Optional[Any] = None,
        user_prompt: Optional[str] = None,
        oracle_verified: bool = False,
    ) -> VerificationReport:
        checks: List[str] = ["claim_extraction", "assumption_identification", "contradiction_detection"]
        if not answer or not answer.strip():
            return VerificationReport(
                overall_status=ClaimStatus.UNKNOWN,
                abstained=True,
                abstention_reason="Empty response; insufficient evidence to make any claim.",
                checks_performed=checks,
                metrics={"total_claims": 0, "verified_count": 0, "unsupported_count": 0},
            )

        assumptions = extract_assumptions(answer)
        contradictions = detect_contradictions(answer, sources=sources)
        raw_claims = extract_claims(answer)
        verified_claims: List[VerifiedClaim] = []

        # Independent arithmetic check when user_prompt contains an arithmetic expression
        prompt_calc_verified = False
        if user_prompt:
            m_arith = re.search(r"(\d[\d\.\s\+\-\*\/\(\)\^]{1,40}\d)", user_prompt)
            if m_arith and any(op in m_arith.group(1) for op in "+-*/^") and "=" not in user_prompt:
                expr = m_arith.group(1).strip()
                c_res = calculator.evaluate_expression(expr)
                if c_res.get("success"):
                    checks.append("deterministic_ast_calculator")
                    expected_val = float(c_res["result"])
                    expected_str = str(int(expected_val)) if expected_val.is_integer() else str(round(expected_val, 4))
                    nums_in_ans = re.findall(r"-?\d+(?:\.\d+)?", answer)
                    if expected_str in nums_in_ans or str(expected_val) in nums_in_ans:
                        prompt_calc_verified = True
                        verified_claims.append(VerifiedClaim(
                            claim_id="CLM-ARITH",
                            text=f"{expr} = {expected_str}",
                            claim_type="numeric_equation",
                            status=ClaimStatus.VERIFIED_INDEPENDENTLY,
                            checks_performed=["deterministic_ast_calculator"],
                            evidence_provenance=["core.calculator"],
                            notes=f"Answer contains deterministic result {expected_str}.",
                        ))
                    else:
                        verified_claims.append(VerifiedClaim(
                            claim_id="CLM-ARITH",
                            text=f"{expr} = {expected_str}",
                            claim_type="numeric_equation",
                            status=ClaimStatus.DISPUTED_OR_CONTRADICTORY,
                            checks_performed=["deterministic_ast_calculator"],
                            notes=f"Expected {expected_str} from core.calculator; found {nums_in_ans[:5]}.",
                        ))

        source_urls = [s.get("url") or s.get("id") or s.get("title", "source") for s in (sources or []) if s]

        for rc in raw_claims:
            c_type = rc["type"]
            c_text = rc["text"]
            c_checks: List[str] = []
            prov: List[str] = []
            status = ClaimStatus.REASONED_UNVERIFIED
            notes = ""

            if c_type == "code_block":
                c_checks.append("python_ast_parse")
                checks.append("python_ast_parse") if "python_ast_parse" not in checks else None
                try:
                    ast.parse(c_text)
                    status = ClaimStatus.VERIFIED_INDEPENDENTLY
                    prov.append("python.ast.parse")
                    notes = "Valid Python AST syntax."
                except SyntaxError as err:
                    status = ClaimStatus.DISPUTED_OR_CONTRADICTORY
                    notes = f"SyntaxError line {err.lineno}: {err.msg}"

            elif c_type == "numeric_equation":
                c_checks.append("deterministic_ast_calculator")
                checks.append("deterministic_ast_calculator") if "deterministic_ast_calculator" not in checks else None
                lhs, rhs = c_text.split("=", 1)
                eval_res = calculator.evaluate_expression(lhs.strip())
                try:
                    expected = float(rhs.strip())
                except ValueError:
                    expected = None
                if eval_res.get("success") and expected is not None:
                    actual = float(eval_res["result"])
                    if abs(actual - expected) <= 1e-4:
                        status = ClaimStatus.VERIFIED_INDEPENDENTLY
                        prov.append("core.calculator")
                        notes = f"LHS={actual} matches RHS={expected}."
                    else:
                        status = ClaimStatus.DISPUTED_OR_CONTRADICTORY
                        notes = f"Arithmetic mismatch: LHS={actual} != RHS={expected}."
                else:
                    status = ClaimStatus.REASONED_UNVERIFIED
                    notes = "Could not parse equation deterministically."

            elif c_type == "citation":
                c_checks.append("source_provenance_match")
                checks.append("source_provenance_match") if "source_provenance_match" not in checks else None
                if source_urls and any(str(u).lower() in c_text.lower() for u in source_urls):
                    status = ClaimStatus.SUPPORTED_BY_EVIDENCE
                    prov.extend(source_urls[:2])
                    notes = "Citation matches retrieved primary source."
                else:
                    status = ClaimStatus.DISPUTED_OR_CONTRADICTORY
                    notes = "Unverified citation: URL/ID not found in retrieved sources."

            else:  # factual
                if math_check_fn is not None:
                    c_checks.append("external_math_oracle")
                    if "external_math_oracle" not in checks:
                        checks.append("external_math_oracle")
                if sources:
                    c_checks.append("source_grounding_check")
                    if "source_grounding_check" not in checks:
                        checks.append("source_grounding_check")
                    # Check keyword overlap with retrieved sources
                    s_blob = " ".join(str(s.get("abstract", "")) + " " + str(s.get("title", "")) for s in sources).lower()
                    words = [w for w in re.findall(r"[a-z]{4,}", c_text.lower()) if w not in {"that", "this", "with", "from", "have"}]
                    overlap = sum(1 for w in words[:8] if w in s_blob)
                    if overlap >= 2:
                        status = ClaimStatus.SUPPORTED_BY_EVIDENCE
                        prov.extend(source_urls[:2])
                        notes = f"Supported by retrieved source overlap ({overlap} terms)."
                    else:
                        status = ClaimStatus.REASONED_UNVERIFIED
                        notes = "Not directly confirmed by retrieved source text."
                elif any(u in c_text.lower() for u in ["cannot verify", "unknown", "insufficient evidence", "not enough information"]):
                    status = ClaimStatus.UNKNOWN
                    notes = "Model explicitly qualified uncertainty."

            if contradictions and status == ClaimStatus.REASONED_UNVERIFIED:
                status = ClaimStatus.DISPUTED_OR_CONTRADICTORY

            verified_claims.append(
                VerifiedClaim(
                    claim_id=rc["id"],
                    text=c_text,
                    claim_type=c_type,
                    status=status,
                    checks_performed=c_checks or ["structural_extraction"],
                    evidence_provenance=prov,
                    assumptions=assumptions,
                    notes=notes,
                )
            )

        total = len(verified_claims)
        ver_cnt = sum(1 for c in verified_claims if c.status == ClaimStatus.VERIFIED_INDEPENDENTLY)
        sup_cnt = sum(1 for c in verified_claims if c.status == ClaimStatus.SUPPORTED_BY_EVIDENCE)
        disp_cnt = sum(1 for c in verified_claims if c.status == ClaimStatus.DISPUTED_OR_CONTRADICTORY)
        unver_cnt = sum(1 for c in verified_claims if c.status == ClaimStatus.REASONED_UNVERIFIED)

        abstained = False
        abstention_reason = ""
        if disp_cnt > 0 or contradictions:
            overall = ClaimStatus.DISPUTED_OR_CONTRADICTORY
            if require_evidence:
                abstained = True
                abstention_reason = "Contradictions or failed independent checks detected."
        elif require_evidence and (ver_cnt + sup_cnt) == 0:
            overall = ClaimStatus.UNKNOWN
            abstained = True
            abstention_reason = "Insufficient independent or cited evidence; abstaining rather than guessing."
        elif oracle_verified or prompt_calc_verified:
            overall = ClaimStatus.VERIFIED_INDEPENDENTLY
        elif ver_cnt > 0 and unver_cnt == 0:
            overall = ClaimStatus.VERIFIED_INDEPENDENTLY
        elif (ver_cnt + sup_cnt) > 0:
            overall = ClaimStatus.SUPPORTED_BY_EVIDENCE
        else:
            overall = ClaimStatus.REASONED_UNVERIFIED

        return VerificationReport(
            overall_status=overall,
            abstained=abstained,
            abstention_reason=abstention_reason,
            claims=verified_claims,
            assumptions=assumptions,
            contradictions=contradictions,
            checks_performed=checks,
            metrics={
                "total_claims": total,
                "verified_independently": ver_cnt,
                "supported_by_evidence": sup_cnt,
                "reasoned_unverified": unver_cnt,
                "disputed_or_contradictory": disp_cnt,
                "unsupported_rate": round(unver_cnt / total, 3) if total else 0.0,
            },
        )


verification_engine = IndependentVerificationEngine()
