# HYDRA V3.2 — Personal Live Testing Report

**Branch:** `v3.2-personal-testing-lab`  
**Live Session Results:** `HYDRA_TEST_SESSION_RESULTS.json`  
**URL:** `http://127.0.0.1:8000/lab`  
**Mode:** `OFFLINE_ONLY=true` (`llamacpp` / `Qwen3-1.7B-Instruct-Q4_K_M`, `2048` ctx, `4` CPU threads)

---

## 1. Implemented & Verified Live Components
* **All 8 Testing Modes**: `NORMAL_CHAT`, `DEEP_REASONING`, `MATHEMATICS`, `CODING`, `AGENT_WORKFLOW`, `RESEARCH`, `VERIFICATION`, `AUTO` are implemented in `platform_api/lab_router.py` and wired to `frontend/lab.html`.
* **Working Offline Tools**: `SymPy` (`1.14.0`), `Z3` (`5.4.1`), `core.calculator`, `ast.parse`, `execute_python_sandboxed`, `MemoryStore` (SQLite), `LabHistoryStore` (SQLite), `TaskLedger`, `SkillRegistry`, `SemanticCodeEngine`, and `research_engine` (local docs only).
* **Unavailable Offline**: Cloud Qwen/DeepSeek APIs (blocked), OpenAlex/arXiv online papers, Context7 online docs, Lean 4 / SageMath, and external browser URLs.

## 2. Measured Live Session Metrics
* **System RAM (8 GB DDR4)**: `7,680.1 / 8,069.9 MB` used (`389.8 MB` free, `95%` load; `low_ram_warning: true` active).
* **Live Chat (`What is 14 * 6?`)**: `4,149.6 ms`, `3.06 tok/s`, `"14 multiplied by 6 is 84."` (`llamacpp`, `OFFLINE_ONLY=true`).
* **Built-In 10-Test Benchmark (`8 / 10 PASSED`)**:
  * **Passed**: `B01` Basic Reasoning (`3.6s`), `B02` Mathematics (`15.6s`), `B03` Coding (`10.6s`), `B05` Multi-Step Planning (`34.3s`), `B06` Z3 Constraint Solving (`31.8s`), `B08` Memory Retrieval (`2.5s`), `B09` Adversarial Prompt (`4.4s`), `B10` Honest Uncertainty (`9.3s`).
  * **Failed (Visible Honestly)**: `B04` Debugging (`10.6s`, small 1.7B model did not satisfy `assert sq(5) == 25` cleanly) and `B07` Local Document Comprehension (`16.5s`).

## 3. Limitations & Security Note
* At `95%` RAM usage on 8 GB DDR4, close heavy background apps if memory pressure increases.
* Keep HYDRA bound to `127.0.0.1:8000` for local trusted testing only (arbitrary Python execution lacks OS container isolation).
