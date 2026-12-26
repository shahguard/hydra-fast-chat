# Software & Model License Register (HYDRA Platform)

| Component / Model | Upstream Source | License | Attribution & Compliance Notes |
| :--- | :--- | :--- | :--- |
| **HYDRA Core & OpenCode** | This Repository | Project Proprietary / MIT-compatible | Preserve copyright & security notices. |
| **LibreChat** | `danny-avila/LibreChat` | MIT License | Upstream LibreChat MIT attribution preserved in `frontend/librechat.yaml` and `frontend/index.html`. |
| **OpenHands** | `All-Hands-AI/OpenHands` | MIT License | Integrated via `core/agents/openhands_adapter.py` (CLI/REST adapter). |
| **Goose** | `block/goose` | Apache-2.0 | Integrated via `core/agents/goose_adapter.py` (CLI adapter). |
| **Model Context Protocol (MCP)** | `modelcontextprotocol` | MIT License | Integrated via `core/mcp_runtime.py` & `mcp.json`. |
| **Qwen 2.5 (Coder / 72B)** | Alibaba Qwen | Apache-2.0 | Standard transformer models configured in `config/providers.yaml`. |
| **DeepSeek-R1 / Chat** | DeepSeek AI | MIT License | Reasoning MoE models configured in `config/providers.yaml`. |
| **Inkling 2 Mini** | Upstream Inkling Release | **Verify Upstream License** | Looped-transformer adapter in `core/providers/inkling_adapter.py`; verify exact upstream license terms before commercial redistribution. |
| **LangGraph / LangChain Core** | LangChain AI | MIT License | Core graph runtime (`langgraph`, `langchain-core`). |
| **ChromaDB** | Chroma | Apache-2.0 | Local vector store dependency. |
| **Uvicorn / HTTPX / Pydantic / Bcrypt** | PyPI OSS | BSD / MIT / Apache-2.0 | Platform server, HTTP client, validation, password hashing. |
