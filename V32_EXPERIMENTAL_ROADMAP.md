# HYDRA V3.2 — Experimental Preparation & Technical Roadmap

**Constraint:** Do **not** integrate Inkling into V3.1 production runtime yet. This document is the technical assessment for V3.2 experimental development.

---

## 1. Existing Provider Interface (`core/providers/base.py`)
* `BaseProviderAdapter` already provides `ModelCapabilities` (`architecture`, `context_window`, `supports_reasoning_trace`, `extra`), `fit_messages_to_context()`, `generate()`, and `stream()`.
* **Gap for V3.2**: Update `core/providers/http_transport.py` to capture provider-reported `usage.cost` and handle reasoning-only responses when `content` is empty.

## 2. Inkling Inference & Colab GPU Compatibility
* `core/providers/inkling_adapter.py` (archived in `v3.0.0-rc2`, excluded from `v3.1.0-rc1`) targets OpenAI-compatible endpoints (`INKLING_API_BASE` + `INKLING_API_KEY`) and tracks `loop_steps` metadata.
* `notebooks/HYDRA_Colab_GPU_Lab.ipynb` provides the vLLM / QLoRA GPU harness for hosting Inkling 2 Mini on Colab/Kaggle and tunneling via `ngrok`/`cloudflared` to the Windows host.
* **License Action**: Verify upstream Inkling 2 Mini model weights license before any commercial pilot exposure.

## 3. OpenHands Integration & Cline-Style Checkpoints
* **OpenHands (MIT)**: Currently `core/agents/openhands_adapter.py` falls back to `HydraAutonomousAgent` because Docker/WSL2 is absent on Windows. In V3.2, deploy OpenHands in a Linux/Docker sidecar (`OPENHANDS_API_BASE`) for isolated SWE container execution.
* **Cline-Style Checkpoints & Permissions**: Extend `core/artifacts.py` (`TaskState`) with pre-edit git/file snapshots (`checkpoint_id` + `rollback()`) and per-tool interactive approval prompts in `frontend/index.html`.

## 4. Repomix-Inspired Project Indexing (`core/context_optimizer.py`)
* `RepomixPacker` and `_SkeletonVisitor` already exist in `core/context_optimizer.py` and `core/memory/memory_store.py` (`index_repository()`).
* **V3.2 Opportunity**: Add token-budgeted incremental file-tree diffing and symbol-level retrieval into `MemoryStore.get_compressed_context()`.

## 5. Required Dependencies & Licenses
* **Docker / Containerd** (Apache-2.0) — required for untrusted code execution & OpenHands container isolation.
* **Redis** (BSD/RSALv2 — prefer Valkey BSD-3-Clause) + **PostgreSQL** (PostgreSQL License) — required for multi-worker rate limiting and multi-tenant persistence.
* **PyPDF / PyMuPDF** (BSD / AGPL — prefer `pypdf` BSD-3-Clause for commercial compatibility).
