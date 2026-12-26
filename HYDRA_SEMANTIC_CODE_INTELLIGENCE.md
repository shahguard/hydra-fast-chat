# HYDRA Semantic Code Intelligence (`core/semantic_code.py`)

* **License Decision**: `oraios/serena` is `GPL-3.0-or-later` for the Serena application (`SolidLSP` is `MIT`). To preserve HYDRA's commercial licensing, Serena's code was **NOT** embedded.
* **HYDRA-Native Implementation**: `SemanticCodeEngine` (`core/semantic_code.py`) is 100% original Python `ast` code indexing **111 files / 667 symbols** in this repository and supporting `find_definition`, `find_references`, `class_dependents`, `impact_analysis`, `find_duplicate_functions`, and `covering_tests` lookup.
* **Optional External Service**: Serena may still be run as an isolated optional external MCP process if desired, subject to GPL-3.0 terms.
