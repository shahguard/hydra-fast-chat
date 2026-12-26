# HYDRA V3 Provider Live Status (`v3.0.0-rc2`)

**Verification Timestamp (UTC):** `2026-12-01T11:26:35Z`  
**Endpoint:** `https://openrouter.ai/api/v1/chat/completions` (via `OPENROUTER_API_KEY` in `.env`, redacted from all logs/reports).

| Provider | Architecture | Model Identifier | Generate | SSE Stream | Latency | Tokens (In / Out / Total) | Status |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Qwen** | `standard_transformer` | `qwen/qwen3.8-flash` | `PASS` | `PASS` (`2` chunks) | `1154.53 ms` | `70 / 36 / 106` | **LIVE** |
| **DeepSeek** | `reasoning_moe` | `deepseek/deepseek-v4.1-flash` | `PASS` | `PASS` (`2` chunks) | `714.06 ms` | `39 / 28 / 67` | **LIVE** |
| **Inkling 2 Mini** | `looped_transformer` | `inkling-2-mini` | `FAIL` | `NOT RUN` | `0.05 ms` | `0 / 0 / 0` | **UNAVAILABLE** (`INKLING_API_BASE` unset) |

### Technical Notes
* Removed custom `"User-Agent": "HYDRA-Platform/3.0"` from `core/providers/http_transport.py` because OpenRouter's Cloudflare WAF returned HTTP 403.
* Updated `config/providers.yaml`, `core/architecture_router.py`, `frontend/index.html`, and `frontend/librechat.yaml` to live OpenRouter slugs (`qwen/qwen3.8-flash`, `qwen/qwen3.8-max-0902`, `deepseek/deepseek-v4.1-flash`).
* **Inkling 2 Mini** remains marked **UNAVAILABLE** until a hosted/Colab OpenAI-compatible endpoint is deployed (`notebooks/HYDRA_Colab_GPU_Lab.ipynb`) and `INKLING_API_BASE` is configured.
