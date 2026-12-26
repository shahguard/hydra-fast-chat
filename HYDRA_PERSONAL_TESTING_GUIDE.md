# HYDRA V3.2 — Personal Live Testing Guide

## 1. Exact Local URL
Open in your browser right now:
**`http://127.0.0.1:8000/lab`**

*(Both `llama-server.exe` on `127.0.0.1:8080` and HYDRA API on `127.0.0.1:8000` are already running in `OFFLINE_ONLY=true` mode.)*

## 2. How to Start and Stop HYDRA Manually

### Start (2 Terminals)
1. **Terminal 1 — Local Model (`llama-server.exe`, 1 model, 2048 ctx, 4 CPU threads)**:
   ```powershell
   .\bin\llama-server.exe -m models\Qwen3-1.7B-Q4_K_M.gguf -c 2048 -t 4 -ngl 0 --reasoning off --host 127.0.0.1 --port 8080
   ```
2. **Terminal 2 — HYDRA API + Testing Lab UI (`OFFLINE_ONLY=true`)**:
   ```powershell
   $env:OFFLINE_ONLY="true"
   $env:NO_PROXY="127.0.0.1,localhost,::1"
   .\.venv\Scripts\python.exe -m uvicorn platform_api.server:app --host 127.0.0.1 --port 8000
   ```

### Stop
Press `Ctrl+C` in both terminals (or run `Get-Process llama-server, python | Stop-Process`).

## 3. Selectable Testing Modes (`http://127.0.0.1:8000/lab`)
* **`AUTO`**: Routes via `MultiArchitectureRouter` (`llamacpp` in `OFFLINE_ONLY` mode) and selects the best mode.
* **`NORMAL_CHAT`**: Direct conversation with `Qwen3-1.7B-Instruct-Q4_K_M` + local SQLite history.
* **`DEEP_REASONING`**: `TaskLedger` plan-gate + step-by-step explanation (no fabricated hidden reasoning traces).
* **`MATHEMATICS`**: Local Qwen + independent `SymPy` / `Z3` symbolic & SMT verification.
* **`CODING`**: Local Qwen + `ast.parse` + local `execute_python_sandboxed(read_only=True)` execution output.
* **`AGENT_WORKFLOW`**: Sequential `HydraV32Orchestrator` with `TaskLedger` and `SkillRegistry`.
* **`RESEARCH`**: Local workspace documents only (`include_online=False`); explicitly discloses external research is unavailable offline.
* **`VERIFICATION`**: Strict `IndependentVerificationEngine` (`require_evidence=True`) with 5-tier badges (`VERIFIED`, `SOURCE-SUPPORTED`, `REASONED`, `DISPUTED`, `UNKNOWN`).
