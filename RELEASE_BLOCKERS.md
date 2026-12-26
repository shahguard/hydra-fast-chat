# HYDRA V3 Release Blockers (`v3.0.0-rc2`)

## 1. Local Demo Ready: **YES (0 Blockers)**
All 8 core product flows, live Qwen & DeepSeek inference/streaming, live 50-task collaboration benchmark, memory persistence, and security gates are verified on this Windows host.

## 2. Private External Pilot Blockers
1. **Persistent `HYDRA_JWT_SECRET` & TLS**: Must configure a persistent `HYDRA_JWT_SECRET` in `.env` and terminate HTTPS behind a reverse proxy (Caddy/Nginx/Cloudflare).
2. **Untrusted Code Execution Guard**: Keep `read_only=True` enforced for all pilot users (or deploy Docker/container isolation before allowing `read_only=False` Python execution).
3. **Optional Services**: `INKLING_API_BASE` (Inkling 2 Mini) and `NVIDIA_API_KEY` (vision) are currently unset; pilot users only have live Qwen + DeepSeek unless configured.

## 3. Public Multi-Tenant Launch Blockers
1. **No OS/Container Isolation**: Docker is not installed. Public untrusted code execution and upstream OpenHands/LibreChat containers require Linux/Docker/Firecracker isolation.
2. **Single-Process Rate Limiter & SQLite**: Replace in-memory `_RATE_BUCKETS` with Redis and SQLite with PostgreSQL for multi-worker horizontal scaling.
3. **External Agent Runtimes**: Upstream `OpenHands` and `Goose` CLIs are not installed locally (running via HYDRA native fallbacks).
4. **Inkling 2 Mini**: Marked `UNAVAILABLE` until a real hosted/Colab inference endpoint passes live verification.
