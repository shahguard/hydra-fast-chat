# HYDRA V3.2 Live Local Model Validation (`Qwen3-1.7B-Q4_K_M.gguf`)

**Script:** `evaluation/live_local_model_validation.py`  
**Results File:** `evaluation/live_local_validation.json`  
**Timestamp (UTC):** `2026-12-02T11:34:11Z`  
**Runtime:** `bin/llama-server.exe` (`b12923`, MIT) + `models/Qwen3-1.7B-Q4_K_M.gguf` (`1,107,409,472` bytes, SHA-256 `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897`, Apache-2.0)  
**Flags:** `-c 2048 -t 4 -ngl 0 --reasoning off --host 127.0.0.1 --port 8080` (`OFFLINE_ONLY=true`)

---

## 1. 10-Test Live Validation Results (**10 / 10 PASSED**)

| # | Test | Result | Latency / Details | Actual Output Excerpt |
| :-: | :--- | :---: | :--- | :--- |
| 1 | **Simple Conversation** | `PASS` | `2679.74 ms` (45 tok) | `"I'm an AI assistant designed to help with information, answer questions..."` |
| 2 | **Multi-Step Planning** | `PASS` | `19080.61 ms` | `"Step 1: Define the API Requirements and Design the Endpoints..."` + `TaskLedger` plan-gate passed |
| 3 | **Python Code Gen** | `PASS` | `7712.86 ms` | Generated `def cube(n: int) -> int: return n ** 3`; passed `execute_python_sandboxed` (`assert cube(3) == 27`) |
| 4 | **Python Debugging** | `PASS` | `12804.17 ms` | Identified syntax error in `def f(x): return x +` and returned fixed `def f(x):` |
| 5 | **Arithmetic & Algebra** | `PASS` | `10123.11 ms` | Solved `3x + 5 = 20` -> `x = 5` |
| 6 | **SymPy Verification** | `PASS` | Deterministic | `math_engine.solve_equation("3*x + 5 = 20")` -> `["5"]` |
| 7 | **Z3 Constraint Solving** | `PASS` | Deterministic | `Z3` proved `x > 0 => x + 1 > 1` (`UNSAT` negation) |
| 8 | **Local Project Memory** | `PASS` | SQLite | Persisted `"Qwen3-1.7B-Q4_K_M"` across separate `MemoryStore` instances |
| 9 | **Sequential Agent Workflow** | `PASS` | `4717.28 ms` | `HydraV32Orchestrator` routed to `llamacpp`, `all_verified: true` (`2/2` ledger tasks verified) |
| 10 | **Independent Verification** | `PASS` | Deterministic | `verification_engine.verify_response(..., require_evidence=True)` abstained (`unknown`) |

## 2. Important Findings Fixed During Testing
1. **System Proxy Interference (`HTTP 400 Direct IP access is not allowed`)**: Windows proxy env vars caused `httpx` to route `127.0.0.1:8080` through the proxy. Fixed by setting `trust_env=False` for loopback URLs in `core/providers/llamacpp_adapter.py` and `core/providers/http_transport.py`.
2. **Thinking Mode Token Exhaustion**: Without `--reasoning off`, `Qwen3-1.7B` spent `120–200` `max_tokens` inside `reasoning_content`, leaving `content` empty (`5/10` pass). Adding `--reasoning off` and `90.0s` CPU timeout in `core/orchestrator.py` yielded `10/10` pass.
