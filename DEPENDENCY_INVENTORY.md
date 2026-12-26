# HYDRA Dependency Inventory (`v3.2-oss-integration`)

## Core Python Runtime (`.venv`, Python `3.14.6`)
* `httpx==0.28.1` (BSD-3-Clause) — Async HTTP/SSE transport
* `openai==2.43.0` (Apache-2.0) — OpenAI-compatible SDK
* `langgraph==1.2.11`, `langchain-core==1.6.0` (MIT) — Graph orchestration
* `pydantic==2.13.4` (MIT) — Schema validation
* `PyYAML==6.0.3` (MIT) — Config & skill YAML parsing
* `uvicorn==0.52.4` (BSD-3-Clause) — ASGI server
* `bcrypt==5.0.0` (Apache-2.0) — Password hashing
* `chromadb==1.5.9` (Apache-2.0), `numpy==2.5.2` (BSD-3-Clause) — Vector/numeric ops
* `sympy==1.14.0` (BSD-3-Clause) — Symbolic mathematics (added in V3.2)
* `z3-solver==5.4.1` (MIT) — Formal SMT constraint/counterexample solver (added in V3.2)

## Optional External Tools (Not Bundled)
* Node.js `v26.2.0` / `npx` (`@playwright/mcp@latest`, Apache-2.0)
* Upstash Context7 API (`https://context7.com/api/v1`, MIT)
* OpenAlex & arXiv public APIs (free REST/Atom)
