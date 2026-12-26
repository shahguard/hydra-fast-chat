# HYDRA V3.2 — Source-Grounded Research Engine Specification (`core/research_engine.py`)

## 1. Supported Retrieval Channels
* **OpenAlex REST API** (`search_openalex`): Live academic paper metadata (DOI, title, authors, `publication_date`, reconstructed abstract).
* **arXiv Atom API** (`search_arxiv`): Live preprint retrieval (arXiv ID, `published` date, authors, summary, URL).
* **Workspace Technical Documentation** (`search_local_docs`): Sandboxed via `McpSecurityPolicy` with file modification timestamps.

## 2. Provenance & Conflicting-Source Rules
* Every `SourceRecord` records `source_id`, `source_type`, `url`, `publication_date`, `version`, and `retrieved_at_utc`.
* **Never invent references or citations**: `compile_research_report()` populates `verified_facts` strictly from retrieved `SourceRecord` objects and flags `unknowns` when `sources_count == 0`.
* **Conflicting-Source Detection**: Flags multi-year/version spans in `conflicts` and checks opposing source stances (`supports` vs `refutes`) in `detect_contradictions()`.

## 3. Report Structure
Every research report explicitly separates:
1. `verified_facts` (grounded in retrieved primary/local sources)
2. `interpretations` (synthesis tied to cited sources)
3. `hypotheses` (unverified extrapolations)
4. `unknowns` (evidence gaps)
