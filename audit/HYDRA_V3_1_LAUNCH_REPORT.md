# HYDRA V3.1 Launch Report (`3.1.0-rc1`)

**Product:** HYDRA — Two-Provider AI Orchestration Platform (`Qwen` + `DeepSeek`)  
**Date:** 2026-12-01  

---

## 1. What Is Implemented (Strict Two-Provider Scope)
* **Strict Two-Provider Runtime**: `config/providers.yaml` and `core/providers/__init__.py` expose **only** `qwen` (`qwen/qwen3.8-flash`, `qwen/qwen3.8-max-0902`) and `deepseek` (`deepseek/deepseek-v4.1-flash`). No Google Gemini or Inkling 2 Mini in the V3.1 runtime.
* **Lightweight Two-Provider Router & Fallback**: `core/architecture_router.py` defaults to `qwen` (backed by its `88.0%` vs `70.0%` 50-task correctness baseline), escalates to `deepseek` on high-complexity reasoning, and never auto-triggers collaboration for ordinary requests. `platform_api/server.py` automatically falls back `qwen <-> deepseek` on primary failure.
* **Product & Security Hardening**:
  * API key revocation endpoint (`POST /api/keys/revoke`)
  * Per-user usage & USD cost endpoint (`GET /api/usage`)
  * Strictly isolated user-scoped project memory (`GET/POST /api/projects/{project_id}/memory` keyed by `user_id:project_id`)
  * Optional HTTPS enforcement (`HYDRA_REQUIRE_HTTPS=true` -> `426`)
  * Public registration forced to `role="user"`, `tier="free"`, `2 MB` body cap, sliding-window rate limiter, `read_only=True` sandbox.
* **Frontend**: `frontend/index.html` (`v3.1`) & `frontend/librechat.yaml` scoped strictly to `hydra-auto`, Qwen, and DeepSeek, with usage/cost display in Settings.

## 2. What Is Tested (Observed Results)
* **Integration Suite (`tests/integration/test_platform_v3.py`)**: **7 / 7 PASS** (confirms strict `{"qwen", "deepseek"}` scope, project memory isolation, `/api/usage`, `/api/keys/revoke`, and `HYDRA_REQUIRE_HTTPS=true`).
* **Independent Security Suite (`tests/independent/test_security_audit_v3.py`)**: **ALL PASS**.
* **50-Task Live Benchmark Comparison**:
  * **Qwen Alone**: `88.0%` correctness, `52.0%` verifier pass, `1983.4 ms`, `9,792` tokens, `$0.0`
  * **DeepSeek Alone**: `70.0%` correctness, `30.0%` verifier pass, `1492.5 ms`, `8,491` tokens, `$0.0`
  * **Full Collaboration**: `88.0%` correctness, `54.0%` verifier pass, `4724.8 ms`, `20,444` tokens, `$0.0`
  * **V3.1 Selective Routing**: `86.0%` correctness (`96.0%` API success), **`56.0%` verifier pass**, `3879.8 ms`, `15,081` tokens, `$0.0` (`27` Qwen, `23` selective collab).
* **Original 33-Suite Regression (`run_all_tests.py`)**: Run post-final-edit (see final summary).

## 3. What Remains Incomplete
* Upstream `OpenHands` and `Goose` CLIs are not installed locally (running via HYDRA native fallbacks).
* Arbitrary `read_only=False` Python execution remains blocked for pilot users (requires Docker/container isolation).
* No automated Stripe/billing processor (quotas & usage ledger are enforced without fake billing).

## 4. Invite-Only Pilot Verdict
**READY FOR INVITE-ONLY PILOT** (with `HYDRA_JWT_SECRET` set, `HYDRA_REQUIRE_HTTPS=true` behind a TLS reverse proxy, and `read_only=True` enforced for pilot users).
