# HYDRA V3.2 — Quality Benchmark Report (`evaluation/quality_benchmark_v32.py`)

**Results File:** `evaluation/v32_quality_results.json`  
**Timestamp (UTC):** `2026-12-01T14:07:56Z`

## 1. Cross-Provider & Verified Pipeline Comparison
| System | Status | Correctness | False Verification | Avg Unsupported Rate | Proof / Symbolic Success | Avg Latency | Total Tokens |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Qwen (`qwen3.8-flash`)** | **LIVE** | **100.0%** (9/9) | `0.0%` | `0.389` | — | `2140.1 ms` | `2,170` |
| **DeepSeek (`deepseek-v4.1-flash`)** | **LIVE** | **100.0%** (9/9) | `0.0%` | `0.389` | — | `1556.9 ms` | `1,806` |
| **Inkling 2 Mini** | **UNAVAILABLE** | — | — | — | — | — | — |
| **HYDRA V3.2 Verified** | **LIVE** | **100.0%** (9/9) | `0.0%` | — | **100.0%** (SymPy + Z3) | — | — |

## 2. Independent Oracle Verification Highlights
* **SymPy (`MATH-1`)**: `solve_equation('x^2 - 5*x + 6 = 0')` → `['2', '3']` (`symbolic_identity`).
* **Z3 SMT (`PROOF-1`)**: Disproved `∀x ∈ ℤ: x² > x` with explicit counterexample `{'x': '1'}` (`formally_verified_smt`).
* **Sandboxed Code Execution (`CODE-1`, `CODE-2`)**: Both Qwen and DeepSeek generated valid Python passing `ast.parse` and `execute_python_sandboxed` unit assertions (`gcd`, `is_prime`).
* **Research Grounding**: Retrieved `4` real sources for `"Attention Is All You Need"` including `https://doi.org/10.48550/arxiv.1706.03762` and workspace docs.
* **Abstention (`ABSTAIN-1`)**: Both models and `IndependentVerificationEngine` (`abstained: true`, `v_status: "unknown"`) abstained on fictional stock price query.
