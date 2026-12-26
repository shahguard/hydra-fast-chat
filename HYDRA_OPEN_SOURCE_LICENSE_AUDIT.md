# HYDRA Open-Source License Audit

| Component / Repo | Exact License | Copyleft? | Commercial Redistribution Obligation | HYDRA Integration Decision |
| :--- | :--- | :---: | :--- | :--- |
| `cozytab/fable5-mode` | `MIT` | No | Preserve MIT notice if source copied | Methodology adapted cleanly in `core/task_ledger.py` |
| `EvoLinkAI/awesome-claude-fable-5-2-use-cases` | `CC-BY-4.0` | Attribution | Attribution required if curated text reused | Reference catalogue only |
| `obra/superpowers` | `MIT` | No | Preserve MIT notice if source copied | Workflows adapted into `hydra_skills/` |
| `affaan-m/ECC` | `MIT` | No | Preserve MIT notice if source copied | Agent patterns adapted in `core/orchestrator.py` |
| `anthropics/skills` | `Custom / Mixed` (`THIRD_PARTY_NOTICES.md` includes `BSD-2-Clause`) | Mixed | Per-skill license & third-party notices apply | Did not copy skill code; built original `hydra_skills/` |
| `upstash/context7` | `MIT` | No | Optional external HTTP/MCP service | Integrated as optional client (`context7_client.py`) |
| `microsoft/playwright-mcp` | `Apache-2.0` | No | Preserve Apache-2.0 notice + PATENT clause if redistributed | Invoked as optional external `npx @playwright/mcp` subprocess |
| `oraios/serena` | `SolidLSP: MIT` / `Serena App: GPL-3.0-or-later` | **YES (GPL-3.0)** | Embedding Serena triggers GPL-3.0 source disclosure | **Excluded from HYDRA codebase**; original AST engine built in `core/semantic_code.py` |
