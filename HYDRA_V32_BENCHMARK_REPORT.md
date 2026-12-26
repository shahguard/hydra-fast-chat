# HYDRA V3.2 Comparative Benchmark Report (`evaluation/v32_oss_comparative_benchmark.py`)

**Results File:** `evaluation/v32_oss_comparative_results.json`  
**Timestamp (UTC):** `2026-12-01T14:27:55Z`

## V3.1 Baseline vs. V3.2 Complete (Identical 6-Dimension Task Set)
| Metric | HYDRA V3.1 Baseline (Raw Qwen) | HYDRA V3.2 Complete (Orchestrator + Oracles) |
| :--- | :---: | :---: |
| **Task Success Rate** | `50.0%` (3/6) | **66.7%** (4/6) |
| **Independently Verified Rate** | `0.0%` (0/6) | **66.7%** (4/6) |
| **Avg Latency (Secondary)** | `3326.0 ms` | `5922.2 ms` |

### Task-Level Breakdown
| Task | Category | V3.1 Correct | V3.2 Correct | V3.2 Independently Verified | Notes |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `CMP-1` | Coding (`lcm`) | `FAIL` | `PASS` | `YES` | `execute_python_sandboxed` unit assertions passed |
| `CMP-2` | Repo Understanding | `FAIL` | `PASS` | `YES` | `SemanticCodeEngine.find_definition('MultiArchitectureRouter')` |
| `CMP-3` | Math Counterexample | `PASS` | `PASS` | `YES` | Z3 SMT found counterexample `{'x': '1'}` |
| `CMP-4` | Research Citation | `FAIL` | `FAIL` | `NO` | `_select_agent` missed `"cite"` keyword; routed to `architect` instead of `researcher` |
| `CMP-5` | Contradiction | `PASS` | `FAIL` | `NO` | Error-correction pass altered `contradict` phrasing |
| `CMP-6` | Abstention | `PASS` | `PASS` | `YES` | `IndependentVerificationEngine` set `abstained=True` |
