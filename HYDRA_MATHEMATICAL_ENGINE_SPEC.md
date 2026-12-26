# HYDRA V3.2 — Mathematical Engine Specification (`core/math_engine.py`)

## 1. Tool Audit & Integration Status
| Tool | Status on Host | Role in `core/math_engine.py` | Epistemic Level |
| :--- | :---: | :--- | :--- |
| **SymPy (`1.14.0`)** | **INSTALLED** | Equation solving (`solve_equation`), algebraic identity simplification (`verify_algebraic_identity`) | `symbolic_identity` |
| **Z3 (`5.4.1`)** | **INSTALLED** | Universal property proofs (UNSAT) & counterexample search (SAT) (`check_universal_inequality_z3`) | `formally_verified_smt` |
| **NumPy (`2.5.2`) & AST Calculator** | **INSTALLED** | Safe deterministic numeric evaluation (`evaluate_numeric`) | `numerical_evidence` |
| **Lean 4 (`lean`)** | **UNAVAILABLE** | `check_lean4_proof()` detects binary and reports `unavailable` honestly | `unavailable` |
| **SciPy / SageMath** | **UNAVAILABLE** | Not installed on Windows host (`capabilities()` reports `False`) | `unavailable` |

## 2. Epistemic Distinction
1. **`symbolic_identity`**: Exact symbolic proof via SymPy (`simplify(lhs - rhs) == 0`).
2. **`formally_verified_smt`**: Formal SMT proof (negation is `UNSAT`) or explicit counterexample (`SAT` model) via Z3.
3. **`numerical_evidence`**: Finite floating-point or AST arithmetic evaluation.
4. **`unavailable`**: Open problems or Lean 4 proofs when `lean` is absent — never claimed solved from LLM prose alone.
