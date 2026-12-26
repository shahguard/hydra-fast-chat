# HYDRA V3.2 Open-Source Capability Integration — Implementation Report

**Branch:** `v3.2-oss-integration` (`v3.1.0-rc1` preserved untouched at `e9ec2e1`)  
**Date:** 2026-12-01

## 1. Inspected Repositories & Dispositions
* **Adopted Methodology / Native Implementation**: `cozytab/fable5-mode` (`MIT` -> `core/task_ledger.py`), `obra/superpowers` (`MIT` -> `hydra_skills/`), `affaan-m/ECC` (`MIT` -> `core/orchestrator.py`), `anthropics/skills` (`Custom` -> `core/skill_registry.py` structure).
* **Optional External Integrations**: `upstash/context7` (`MIT` -> `core/integrations/context7_client.py`), `microsoft/playwright-mcp` (`Apache-2.0` -> `core/integrations/playwright_bridge.py`).
* **Research Catalogue Only**: `EvoLinkAI/awesome-claude-fable-5-2-use-cases` (`CC-BY-4.0`).
* **Rejected for Embedding**: `oraios/serena` (`GPL-3.0-or-later` app); built original MIT-clean `core/semantic_code.py` instead.

## 2. Files Added / Modified
* `core/task_ledger.py`, `core/skill_registry.py`, `core/semantic_code.py`, `core/orchestrator.py`
* `core/integrations/__init__.py`, `core/integrations/context7_client.py`, `core/integrations/playwright_bridge.py`
* `hydra_skills/` (11 YAML skills across 10 categories)
* `tests/integration/test_v32_oss_capabilities.py`, `evaluation/v32_oss_comparative_benchmark.py`
* All 13+ audit, license, notice, dependency, and spec documents.

## 3. Dependencies Added
* `sympy==1.14.0` (BSD-3-Clause), `z3-solver==5.4.1` (MIT).

## 4. Tests & Remaining Limitations
* `tests/integration/test_v32_oss_capabilities.py`: **ALL PASSED**
* `evaluation/v32_oss_comparative_benchmark.py`: V3.2 **66.7%** verified vs V3.1 **50.0%** (`0.0%` verified).
* `run_all_tests.py`: 33-suite regression harness executed (see final summary).
* **Remaining Limitations**: `Lean 4`, `SageMath`, `OpenHands`, `Goose`, and `Docker` are not installed on this Windows host; `_select_agent` keyword routing missed `"cite"` on `CMP-4`.
