# HYDRA Open-Source Repository Audit (8 Repositories)

**Audit Date:** 2026-12-01  
**Method:** Direct inspection via GitHub REST API (`api.github.com/repos/*`) and raw `LICENSE` / `README` files.

| # | Repository | Commit SHA | License | Language | Strongest Features | Disposition |
| :-: | :--- | :---: | :---: | :---: | :--- | :--- |
| 1 | `cozytab/fable5-mode` | `893b772fb5` | `MIT` | Python | Plan-gate, task ledger, per-task acceptance criteria, failure-streak guard, quality-first routing | **Methodology Adapted** in `core/task_ledger.py` |
| 2 | `EvoLinkAI/awesome-claude-fable-5-2-use-cases` | `a56b96aa57` | `CC-BY-4.0` | Python | Curated use cases & benchmark links | **Research Catalogue Only** (claims not treated as verified) |
| 3 | `obra/superpowers` | `22f0b463e7` | `MIT` | Shell | Brainstorming, TDD, systematic debugging, 2-stage code review, completion discipline | **Adapted as HYDRA Skills** in `hydra_skills/` |
| 4 | `affaan-m/ECC` (`everything-claude-code`) | `4adeee6732` | `MIT` | Multi | Specialized agent roles, hooks, memory, security scanning | **Adapted** into `core/orchestrator.py` (`SPECIALIZED_AGENTS`) |
| 5 | `anthropics/skills` | `e4bb5d960d` | `Custom / Per-Skill` | Python | Dynamic skill discovery & metadata structure | **Structure Adapted** in `core/skill_registry.py` (zero proprietary code copied) |
| 6 | `upstash/context7` | `51ccead2e7` | `MIT` | TypeScript | Versioned library documentation lookup | **Optional Client** in `core/integrations/context7_client.py` |
| 7 | `microsoft/playwright-mcp` | `5acc195d2e` | `Apache-2.0` | TypeScript | Isolated browser DOM/screenshot/console MCP server | **Optional Guarded Bridge** in `core/integrations/playwright_bridge.py` |
| 8 | `oraios/serena` | `46f5dca7a0` | `MIT (SolidLSP) / GPL-3.0-or-later (Serena)` | Python | Symbol/definition/reference lookup & semantic navigation | **Rejected for Embedding** (GPL-3.0-or-later); built MIT-clean `core/semantic_code.py` |
