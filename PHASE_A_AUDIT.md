# Phase A — Complete Repository Audit & Dependency/Integration Map

**Repository:** `d:\code 1\Project bot\VS code Bot opencode`  
**Audit Date:** 2026-12-01  
**Baseline Test Status:** `run_all_tests.py` — 33 / 33 suites PASS (`133.39s`)  
**Host Environment:** Windows PC (8 GB RAM, 1 TB storage), Python `3.14.6` (`.venv`), Node.js `v26.2.0`, npm `11.13.0`, Git `2.54.0`, **Docker not installed**.

---

## 1. Completed vs. Incomplete Modules

### Completed & Verified Modules (Preserve & Reuse)
| Module | Responsibility | Status |
| :--- | :--- | :--- |
| `opencode.py`, `heman.py` | Claude Code → OpenRouter redirect wrapper & maintenance daemon | Complete |
| `hydra.py` | Unified CLI (`doctor`, `plan`, `run`, `trace`, `replay`, `models`, `mcp`, `benchmark`, `chaos`, `evaluate`, `telemetry`) | Complete |
| `core/router_node.py`, `core/semantic_matcher.py`, `core/task_features.py`, `core/router_classifier.py` | Hybrid V2 7-domain router (80.0% primary holdout, 93.8% secondary holdout, ECE 0.1420) | Functional (Offline V2); lacks architecture-aware scoring & LLM escalation |
| `core/hydra_graph.py`, `core/expert_nodes.py` | LangGraph 7-expert state machine | Complete |
| `core/fallback_engine.py`, `core/model_registry.py` | Async multi-provider cascade (OpenRouter, Google, Ollama, NVIDIA) + YAML registry | Functional; needs streaming, capability metadata, context-window management, & dedicated Qwen/DeepSeek/Inkling adapters |
| `core/calculator.py`, `core/verifier.py` | Deterministic AST arithmetic, unit/glass schedules, AST/JSON/sanity verifiers | Complete |
| `core/context_optimizer.py` | AST skeleton compressor & Repomix XML packer (50 source files indexed) | Complete |
| `core/mcp_runtime.py`, `core/plugin_registry.py` | JSON-RPC 2.0 stdio MCP client + path allowlisting sandbox | Complete |
| `core/telemetry.py`, `core/cost_estimator.py`, `core/artifacts.py` | Secret-redacted JSONL telemetry, cost estimator, `TaskState` persistence | Complete |

### Incomplete / Mocked / Unavailable Modules
| Module | Gap / Issue | Target Phase |
| :--- | :--- | :--- |
| `core/agent.py` | `plan_task()` uses 4 hardcoded `if/elif/else` templates; `_dispatch_step_action()` hardcodes `document_extractor` to a static 2-item glass schedule; `McpStdioClient` not wired into execution | Phase H, F |
| `core/router_node.py` | `classify_intent_detailed()` bypasses LLM escalation completely; `long_context` (50.0% recall) and `tool_use` (56.7% recall) need improvement; no architecture awareness (transformer vs reasoning vs looped-transformer) | Phase D |
| `mcp.json` | `filesystem` server points to stale path `d:/Project bot/VS code Bot opencode` instead of `d:/code 1/Project bot/VS code Bot opencode` | Phase H |
| `core/data_distiller.py`, `data/synthetic_train/hydra_core_alpha.jsonl` | Only 3 synthetic records; `vector_index.json` has 12 records | Phase G |
| `train_qlora.py`, `unsloth/GLM-5.2-GGUF` | PyTorch/CUDA/PEFT not installed in `.venv`; GGUF directory has only a 9.4 MB partial shard | Phase J (Colab/Kaggle) |
| Frontend / Commercial API | No LibreChat-compatible HTTP/SSE server, no multi-user auth/quotas/RBAC, no web UI | Phase I, B |
| Agent Ecosystem | No OpenHands or Goose adapters | Phase F |

---

## 2. Dependency & Integration Map

```text
  [Phase B: LibreChat-Compatible Web UI (React/Vite + LibreChat config)]
                         │  (HTTP/SSE OpenAI-compatible API + Auth/Quotas)
                         ▼
  [Phase I: Commercial Platform Server (platform/server.py + auth + quotas)]
                         │
        ┌────────────────┼────────────────┬────────────────┐
        ▼                ▼                ▼                ▼
  [Phase D: Router V3] [Phase E: Collab] [Phase F: Agents] [Phase G: Memory]
  (Arch-aware + LLM)   (Review/Verify)   (OpenHands/Goose  (User/Project/
        │                                 /OpenCode/MCP)    Repo Index)
        ▼                                       │
  [Phase C: Provider Adapters]                  ▼
  (Qwen | DeepSeek | Inkling 2 Mini)     [Phase H: Real-World Tools]
  (Streaming, Tokens, Context, Retry)    (FS, PDF/DOCX, Code Sandbox, MCP)
```

---

## 3. Environment & Compatibility Findings

1. **Docker Unavailable**: Docker is not installed on this Windows host (8 GB RAM). Full containerized LibreChat (MongoDB + Meilisearch + RAG API) and containerized OpenHands cannot run locally without Docker.
   * **Resolution**: Implement a **LibreChat-compatible OpenAI `/v1/chat/completions` + SSE streaming backend** in Python (`uvicorn` + ASGI) paired with a lightweight **HYDRA Web UI** (Node/React or static/Vite served directly) **plus** a valid `librechat.yaml` & `docker-compose.override.yml` so users with Docker can attach upstream LibreChat directly.
2. **Inkling 2 Mini & Local GPU Weights**: Local 8 GB RAM Windows PC cannot run large local weights or QLoRA training.
   * **Resolution**: Build a production `InklingProvider` adapter supporting OpenAI-compatible hosted inference (`INKLING_API_BASE`, `INKLING_API_KEY`) and local OpenAI-compatible/Ollama endpoints (`http://localhost:11434` / Colab tunnel), plus a Colab GPU notebook (`notebooks/HYDRA_Colab_GPU_Lab.ipynb`) for looped-transformer & QLoRA experiments.
3. **Security Weaknesses Found**:
   * Stale `mcp.json` filesystem root path.
   * `core/agent.py` `document_extractor` returns fabricated static data instead of reading workspace files.
   * No per-user API key/JWT authentication or workspace isolation for multi-user API access yet.
