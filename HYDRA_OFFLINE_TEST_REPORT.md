# HYDRA Offline Test Report

**Acceptance Suite:** `tests/independent/test_offline_acceptance.py` (`OFFLINE_ONLY=true`)

| Check | Status | Verified Behavior |
| :--- | :---: | :--- |
| **Outbound Socket Isolation** | `PASS` | `8.8.8.8:53`, `openrouter.ai:443`, `api.openalex.org:443` raised `OfflineModeViolationError` |
| **Cloud Provider Blocking** | `PASS` | `qwen` and `deepseek` returned `offline_blocked` with zero outbound traffic |
| **Offline Router** | `PASS` | `multi_arch_router.route()` forced `llamacpp` (`Qwen3-1.7B-Instruct-Q4_K_M`, 2048 ctx) |
| **Browser Localhost Guard** | `PASS` | Blocked `https://example.com`; permitted `http://127.0.0.1:8000/` |
| **Context7 Blocking** | `PASS` | Returned `fallback_used=True` without network call |
| **Offline Local Research** | `PASS` | `research_engine` returned `technical_doc` sources only |
| **Planning, Skills, Math, Coding** | `PASS` | `TaskLedger`, `SkillRegistry`, `SymPy`, `execute_python_sandboxed`, `IndependentVerificationEngine` |
| **SQLite Memory Persistence** | `PASS` | Project memory persisted across separate `MemoryStore` instances |
| **Local ASGI Server** | `PASS` | `/health` (`offline_only: true`) and `/v1/chat/completions` deterministic math |
| **Live `llama.cpp` Chat** | `NOT_RUN` | `llama-server.exe` and `Qwen3-1.7B-Q4_K_M.gguf` not yet present on host |
