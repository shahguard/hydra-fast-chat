# HYDRA V3 Baseline Integrity Report (`v3.0.0-rc2`)

**Date:** 2026-12-01  
**Version File (`VERSION`):** `3.0.0-rc2`

---

## 1. Git & Tag Integrity
* **`v3.0.0-rc1` Commit:** `44fd1bd1a4c9fc43a8b5a36b97da9dad167eb4aa`
* **`v3.0.0-rc2` Commit:** `8ab882dd91223b6524a41f593e2ca3153b06f5de`
* **Changes from `v3.0.0-rc1` to `v3.0.0-rc2` (`git diff v3.0.0-rc1..v3.0.0-rc2 --stat`):**
  * `23 files changed, 675 insertions(+), 47 deletions(-)`
  * Key fixes in `rc2`: OpenRouter Cloudflare WAF `User-Agent` removal (`core/providers/http_transport.py`), live OpenRouter slugs (`config/providers.yaml`, `core/architecture_router.py`, `frontend/index.html`, `frontend/librechat.yaml`), `register` privilege escalation & 2 MB chunked body limit + rate limiter + `revoke_api_key` (`platform_api/server.py`, `platform_api/auth.py`), `read_only=True` Python sandbox hardening (`core/tools/filesystem_tools.py`), calculator verification fix (`core/agent.py`), `.gitignore` exclusion of `*.db` and `backups/`.

---

## 2. Backup & Release Archive Verification
* **Legacy `backups/hydra_v3.0.0-rc1_backup.zip` (629 files, 910,218 bytes)**:
  * *Audit Finding*: Accidentally included runtime SQLite databases (`data/hydra_memory.db`, `data/hydra_platform.db`) and preceded the `rc2` security/provider fixes.
* **Final `backups/hydra_v3.0.0-rc2_release.zip` (657 files, 857,228 bytes, generated via `git archive v3.0.0-rc2`)**:
  * Contains all source code, `config/*.yaml`, `tests/`, `docs`, and `data/sample_quotation_schedule.txt`.
  * **Excludes**: `.env`, API keys, passwords, JWT secrets, `.venv`, `__pycache__`, `*.db` user databases, and `*.gguf` model weights (`0` sensitive matches).
  * **Extraction Startup Check**: Extracted to a clean temporary directory and verified `import platform_api.server, core.providers, core.architecture_router, core.collaboration, core.memory, core.agents` exited with code `0`.

---

## 3. Final Readiness Verdict
1. **Local Demo Ready:** **YES (READY)**
2. **Private External Pilot Ready:** **CONDITIONAL** (requires persistent `HYDRA_JWT_SECRET`, HTTPS reverse proxy, and `read_only=True` enforcement)
3. **Public Multi-Tenant Launch Ready:** **NO (NOT READY)** (requires Docker/container code-execution isolation, Redis/PostgreSQL scaling, Inkling endpoint, and upstream agent runtimes)
