# HYDRA V3 Product Demo Guide (`v3.0.0-rc2`)

## Start the Platform Server
```powershell
.\.venv\Scripts\uvicorn.exe platform_api.server:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000/` in your browser.

## Verified Demo Flows (All 8 Confirmed Live over HTTP)
1. **Register & Login**: Enter email/password in the left sidebar and click **Register**. Public registration enforces `role="user"` and `tier="free"`. Quota badge updates (`0 / 50000`).
2. **Model Selection & Live SSE Streaming**: Select `Qwen 3.8 Flash (Transformer)` (`qwen/qwen/qwen3.8-flash`) or `DeepSeek V4.1 Flash (Reasoning MoE)` (`deepseek/deepseek/deepseek-v4.1-flash`), keep **Stream** checked, and send a prompt.
3. **HYDRA Auto-Router & Deterministic Math**: Select `HYDRA Auto-Router (Multi-Arch)` and ask `"Calculate 4381 * 2946"`. Routed to `core.calculator` (`$0.00`, deterministic).
4. **Multi-Model Collaboration (Live)**: Check **Collaborate** and ask an engineering calculation question. Qwen and DeepSeek generate independent answers, cross-review, and synthesize.
5. **Document Upload & Extraction**: Attach `data/sample_quotation_schedule.txt` via the file picker (`2 items extracted`).
6. **Agent Selection**: Select `OpenCode` or `MCP Sandbox` in **Tools & Agents** and click **Run** (executes in `read_only=True` mode; mutating runs require `admin`/`developer` + `approved_by_human=True`).
7. **Memory Persistence**: Refresh or click a conversation in **Conversations** to reload persisted turns from `data/hydra_memory.db`.
8. **API Keys & Usage Tracking**: Click **Settings & API Keys** → **Generate New HYDRA API Key** (`hydra-sk-...`). Quota badge increments with every call.
