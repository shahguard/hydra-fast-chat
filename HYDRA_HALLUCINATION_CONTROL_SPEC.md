# HYDRA V3.2 — Hallucination Control Specification (`core/verification_engine.py`)

## 1. 5-Tier Claim Classification (`ClaimStatus`)
1. **`verified_independently`**: Checked by an independent oracle (`python.ast.parse`, `core.calculator`, SymPy, or Z3).
2. **`supported_by_evidence`**: Grounded in retrieved `SourceRecord` URLs/IDs and abstract/title term overlap.
3. **`reasoned_unverified`**: Plausible model prose without independent or cited verification.
4. **`disputed_or_contradictory`**: Failed arithmetic/AST check, unverified citation, or internal/cross-source contradiction detected.
5. **`unknown`**: Empty response, explicit model uncertainty, or insufficient evidence when `require_evidence=True`.

## 2. Abstention & Qualification Policy
* When `require_evidence=True` and zero claims are independently verified or source-supported (or contradictions exist), `IndependentVerificationEngine.verify_response()` sets `abstained=True` and states `abstention_reason`.
* **No False Promises**: HYDRA V3.2 does not promise zero hallucinations; it measures `false_verification_pct` and `unsupported_rate` per run.
