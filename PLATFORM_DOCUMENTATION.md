# HYDRA Multi-Architecture Platform — Installation, Operations & Demo Guide

## 1. Architecture Overview

```text
  [HYDRA Web UI (frontend/index.html) / LibreChat (frontend/librechat.yaml)]
                                │  HTTP / SSE (/v1/chat/completions)
                                ▼
  [Commercial Platform Server (platform_api/server.py + auth.py)]
   • Multi-User Auth (bcrypt + HMAC tokens) • RBAC • Daily Quotas • Usage Ledger
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
  [Router V3]            [Collaboration]        [Agents & Tools]
  core/architecture_     core/collaboration.py  core/agents/* (OpenHands, Goose,
  router.py              (Review & Verify)      OpenCode, MCP) + core/tools/*
        │                                               │
        ▼                                               ▼
  [Provider Adapters (core/providers/)]         [Memory (core/memory/)]
  Qwen | DeepSeek | Inkling 2 Mini              User / Project / Repo Skeleton
```

## 2. Installation & Environment Setup
1. Activate `.venv`: `.\.venv\Scripts\activate`
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and configure credentials:
   - `OPENROUTER_API_KEY` (required for hosted Qwen/DeepSeek via OpenRouter)
   - Optional native keys: `QWEN_API_KEY`, `DEEPSEEK_API_KEY`, `NVIDIA_API_KEY`
   - Inkling 2 Mini: `INKLING_API_BASE` (e.g., Colab/vLLM URL) and `INKLING_API_KEY`
   - Platform auth: `HYDRA_JWT_SECRET` (random 32+ byte hex string)

## 3. Running the Platform Server & Web UI
```powershell
.\.venv\Scripts\uvicorn.exe platform_api.server:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000/` in your browser. For containerized LibreChat (when Docker is available), mount `frontend/librechat.yaml` and set `HYDRA_USER_API_KEY`.

## 4. Investor Demonstration Workflows
1. **Tier-0 Deterministic Accuracy**: Ask `"Calculate 4381 * 2946"` — routes to `core.calculator` (`$0.00`, `<5ms`, zero LLM hallucination).
2. **Real Document Extraction**: Upload `data/sample_quotation_schedule.txt` or a `.docx` schedule — extracts real dimensions and computes area/weight totals.
3. **Multi-Architecture Routing & Collaboration**: Toggle **Collaborate** or submit a complex architectural prompt — routes across Qwen, DeepSeek, and Inkling 2 Mini with bounded cross-model review and disagreement detection.
4. **Human-Approved Agent Governance**: Trigger `OpenHands` or `Goose` from the sidebar — read-only tasks execute safely while mutating tasks require explicit human approval.
