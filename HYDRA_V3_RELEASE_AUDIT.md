# HYDRA V3 Release Candidate Audit (`v3.0.0-rc2`)

**Date:** 2026-12-01  
**Version:** `3.0.0-rc2`  

---

## 1. Readiness Verdict (Evidence-Based)

| Deployment Tier | Verdict | Rationale |
| :--- | :---: | :--- |
| **1. Local Demo Ready** | **READY** | Live Qwen & DeepSeek inference/streaming, live 2-model collaboration, 8/8 live UI/API flows, 33/33 regression tests, 7/7 integration tests, and independent security tests all pass on this host. |
| **2. Private External Pilot Ready** | **CONDITIONAL (WITH GUARDRAILS)** | Ready for trusted invite-only pilot *if* `HYDRA_JWT_SECRET` is set in `.env`, HTTPS reverse proxy is placed in front of `uvicorn`, and `read_only=True` is kept enforced for pilot users. |
| **3. Public Multi-Tenant Launch Ready** | **NOT READY** | Blocked by lack of OS/container isolation (no Docker), single-process SQLite/rate-limiter, unconfigured Inkling 2 Mini endpoint, and absent upstream OpenHands/Goose runtimes. |

---

## 2. Separation of Functionality
* **Confirmed Live**: Qwen (`qwen/qwen3.8-flash`), DeepSeek (`deepseek/deepseek-v4.1-flash`), 50-task live collaboration benchmark, Uvicorn ASGI + Web UI (`8/8` flows), SQLite auth/RBAC/quotas/API-key revocation, user/project memory isolation, real `.txt`/`.docx` extraction, OpenCode CLI wrapper, MCP path allowlist.
* **Mocked / Offline-Only**: `run_all_tests.py` offline/mocked E2E & independent suites; `test_platform_v3.py` collaboration unit test (`invoke_override`).
* **Fallback / Incomplete**: OpenHands & Goose adapters delegate to HYDRA native fallbacks; containerized LibreChat requires Docker; `train_qlora.py` requires GPU/PyTorch.
* **Unavailable External Dependencies**: `INKLING_API_BASE` (Inkling 2 Mini), `NVIDIA_API_KEY` (vision), Docker, local Ollama (`localhost:11434`).
