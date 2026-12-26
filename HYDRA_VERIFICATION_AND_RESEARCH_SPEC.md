# HYDRA Verification & Research Specification

* **Verification (`core/verification_engine.py`)**: 5-tier claim status (`verified_independently`, `supported_by_evidence`, `reasoned_unverified`, `disputed_or_contradictory`, `unknown`), assumption extraction, contradiction detection, and `require_evidence` abstention.
* **Mathematics (`core/math_engine.py`)**: SymPy (`1.14.0`) + Z3 (`5.4.1`) + NumPy (`2.5.2`) + AST calculator; distinguishes `symbolic_identity`, `formally_verified_smt`, `numerical_evidence`, and `unavailable` (`Lean 4`/`SageMath` absent).
* **Research (`core/research_engine.py`)**: Live OpenAlex + arXiv + sandboxed local docs with publication dates, version conflict detection, and `verified_facts` / `interpretations` / `hypotheses` / `unknowns` separation.
