# HYDRA APEX v1.0 — Phase 0 Repository Audit & Compatibility Report

**Branch:** `apex-v1.0` (branched from `v3.2.1-fixes` @ `944b8c5`)  
**Hardware:** Intel(R) Core(TM) i5-6600 CPU @ 3.30GHz (4 cores / 4 logical processors), 8 GB DDR4 RAM (`8069.9 MB`), Windows  
**Local Inference Runtime:** `bin/llama-server.exe` (`llama.cpp` Windows x64 CPU build) + `models/Qwen3-1.7B-Q4_K_M.gguf`  
**Python Environment:** `.venv` (Python 3.14, `httpx 0.28.1`, `sympy 1.14.0`, `z3-solver 5.4.1.0`, `numpy 2.5.2`, `uvicorn 0.52.4`, `chromadb 1.5.9`, `pydantic 2.13.4`)

---

## 1. Repository Structure Comparison

The specification references an IE-01 directory layout (`memory/database.py`, `memory/knowledge_graph.py`, `research/paper_ingestion.py`, `intelligence/`, `verification/claim_validator.py`, `council/router.py`, `tests/test_ie01.py`).  
The actual repository uses the HYDRA V3.2 modular layout:

| Spec Reference | Actual Repository Module | Compatibility Plan |
|---|---|---|
| `memory/database.py` | `core/memory/memory_store.py` (`data/hydra_memory.db`: `user_memory`, `project_memory`, `conversations`, `repo_index`) | Preserve `MemoryStore` untouched; add `apex_db.py` (`data/hydra_apex.db` or versioned migration) with all 10 APEX tables (`goals`, `benchmarks`, `benchmark_runs`, `candidates`, `experiment_runs`, `reward_records`, `research_sources`, `acquired_resources`, `research_findings`, `model_checkpoints`) plus epistemic state tracking (`EXPLORATION`, `CANDIDATE`, `VERIFIED`, `REJECTED`). |
| `research/paper_ingestion.py` | `core/research_engine.py` | Preserve `ResearchEngine`; add `sources/` (`source_registry.py`, `web_discovery.py`, `content_fetcher.py`) and `research/research_agent.py` integrating with `core.research_engine`. |
| `verification/claim_validator.py` | `core/verification_engine.py` | Preserve `IndependentVerificationEngine`; integrate into APEX `reward_engine.py` and `research/research_agent.py`. |
| `council/router.py` | `core/architecture_router.py`, `core/model_registry.py`, `core/providers/` | Preserve existing router & providers; add `council/router.py` as a clean role-based facade (`PLANNER`, `RESEARCHER`, `EXTRACTOR`, `CANDIDATE_GENERATOR`, `CRITIC`, `CODE_GENERATOR`, `VERIFIER`, `REFLECTOR`) over `core.providers` and `core.model_registry`. |
| `hydra.py` | `hydra.py`, `platform_api/server.py`, `platform_api/lab_router.py` | Preserve `hydra.py` and existing ASGI/Lab routes; mount `platform_api/apex_router.py` on `platform_api/server.py` and serve `frontend/apex.html`. |
| `tests/test_ie01.py` | `tests/integration/test_v32_oss_capabilities.py`, `tests/independent/test_offline_acceptance.py`, `run_all_tests.py` | Preserve all existing test suites (`unittest` / standalone runners); add comprehensive `tests/test_apex.py` covering all 45+ spec test requirements using `unittest` + local mock HTTP server. |

---

## 2. Existing Test & Dependency Audit

- **Test Runner:** `pytest` is not installed in `.venv`; tests execute via `.\.venv\Scripts\python.exe` (`unittest` / `run_all_tests.py`).
- **Observed Passing Suites:**
  - `tests/integration/test_v32_oss_capabilities.py`: **PASS** (TaskLedger, SkillRegistry, SemanticCodeEngine, Playwright guards, HydraV32Orchestrator).
  - `tests/independent/test_offline_acceptance.py`: **PASS** (strict `OFFLINE_ONLY` isolation, math, coding, local research, SQLite memory, ASGI server).
- **Missing Optional Packages:** `sqlalchemy`, `beautifulsoup4`, `pymupdf` are not installed in `.venv`. APEX v1.0 uses Python stdlib `sqlite3` (explicit transactional migrations), `html.parser` (zero extra dependencies), and `httpx` (`0.28.1` already installed) so no unpinned or unnecessary dependencies are required.

---

## 3. Existing Files to Modify (Minimal & Additive)

1. `platform_api/server.py` — mount `/api/apex/*` routes from `platform_api/apex_router.py` and serve `/apex` dashboard (`frontend/apex.html`).
2. All new APEX subsystems live in dedicated packages (`goal/`, `sources/`, `research/`, `improvement/`, `learning/`, `council/`, `training/`, `memory/`, `platform_api/apex_router.py`, `frontend/apex.html`, `tests/test_apex.py`) without rewriting working `core/` modules.
