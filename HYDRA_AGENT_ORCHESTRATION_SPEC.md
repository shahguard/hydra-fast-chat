# HYDRA Agent Orchestration Specification (`core/orchestrator.py`)

## Specialized Agent Registry (`SPECIALIZED_AGENTS`)
| Agent Role | Responsibility | Allowed Tools | Preferred Provider | Acceptance Criteria |
| :--- | :--- | :--- | :---: | :--- |
| `architect` | Design, requirements, decomposition | `semantic_code`, `memory_store` | `qwen` | Explicit subtasks + acceptance criteria |
| `software_engineer` | TDD coding & test execution | `semantic_code`, `context7_docs`, `sandboxed_python_runner` | `qwen` | Valid AST + passing tests |
| `debugger` | Failure reproduction & root-cause fix | `semantic_code`, `sandboxed_python_runner` | `qwen` | Reproduction test passes |
| `researcher` | OpenAlex/arXiv/local doc retrieval | `research_engine`, `context7_docs` | `qwen` | Citations match retrieved `SourceRecord`s |
| `mathematician` | SymPy, Z3 SMT, numeric checks | `math_engine`, `calculator` | `deepseek` | Checked with explicit `evidence_level` |
| `verifier` | Claim extraction, contradiction, abstention | `verification_engine`, `math_engine` | `qwen` | `checks_performed` recorded |
| `security_auditor` | Auth, RBAC, traversal, redaction | `semantic_code`, `security_policy` | `qwen` | Zero secret leaks; boundaries verified |
| `browser_tester` | Isolated Playwright MCP DOM/UI checks | `playwright_mcp` | `qwen` | Zero console errors; DOM verified |
