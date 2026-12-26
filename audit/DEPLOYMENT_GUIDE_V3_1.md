# HYDRA V3.1 — Invite-Only Pilot Deployment Guide (`3.1.0-rc1`)

## 1. Prerequisites
* Python `3.10+` with `.venv` (`pip install -r requirements.txt`)
* `OPENROUTER_API_KEY` (or native `QWEN_API_KEY` / `DEEPSEEK_API_KEY`) in `.env`
* Persistent `HYDRA_JWT_SECRET` (32+ random bytes) in `.env`
* Reverse proxy (Caddy / Nginx / Cloudflare Tunnel) for HTTPS termination

## 2. Environment Configuration (`.env`)
```env
OPENROUTER_API_KEY=sk-or-v1-...
HYDRA_JWT_SECRET=<generate-64-char-hex-secret>
HYDRA_REQUIRE_HTTPS=true
HYDRA_CORS_ORIGIN=https://pilot.yourdomain.com
HYDRA_RATE_LIMIT_RPM=120
```

## 3. Start HYDRA V3.1 Server
```powershell
.\.venv\Scripts\uvicorn.exe platform_api.server:app --host 127.0.0.1 --port 8000
```
*Health check:* `GET /health` -> confirms `qwen` and `deepseek` status only.

## 4. Invite-Only Pilot Onboarding
1. Keep `read_only=True` enforced for all `role="user"` accounts (already enforced in `platform_api/server.py`).
2. Users register at `https://pilot.yourdomain.com/` (forced to `role="user"`, `tier="free"`, `50,000` tokens/day).
3. Monitor usage & cost via `/api/usage` (per-user) and `/api/admin/metrics` (admin-only).
4. Back up `data/hydra_platform.db` and `data/hydra_memory.db` daily using `auth_store.export_backup()`.
