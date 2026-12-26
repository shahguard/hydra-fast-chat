# HYDRA Test Suite Audit (Phase 5)

## Classification Legend
- **LIVE**: Hits real external networks, live model endpoints, or live hardware devices.
- **MOCKED**: Uses Python mock/override objects in place of external dependencies.
- **FIXTURE-BASED**: Evaluates static files, test corpora, or predefined datasets.
- **SYNTHETIC**: Generates dynamic in-memory inputs, synthetic tokens, or stress strings.
- **DRY-RUN**: Executes validation/schema logic with remote execution bypassed.
- **PARTIAL**: Mixes live deterministic code with mocked external services.

---

## Comprehensive Audit of 23 Master Test Suites

### 1. System Health & Diagnostics (`tests/test_system_health.py`)
- **Classification**: `FIXTURE-BASED` & `PARTIAL`
- **Purpose**: Validates local directory structure, model YAML schema, virtual environment, and optional ChromaDB.
- **External Dependencies**: Local Python runtime, filesystem.
- **Real Model Used**: None.
- **Mock Model Used**: None.
- **Real Filesystem**: Yes (reads `config/models.yaml`, checks directory presence).
- **Network Required**: No.
- **What it proves**: Local workspace and configuration files are valid and parseable.
- **What it does NOT prove**: That remote API keys or LLM provider endpoints are currently online.

---

### 2. OpenCode Smoke Tests (`test_opencode.py`)
- **Classification**: `FIXTURE-BASED`
- **Purpose**: Validates CLI command registration, help flags, and config management.
- **What it proves**: CLI entrypoints do not crash on `--help` or version inspection.
- **What it does NOT prove**: Autonomous task completion on real engineering blueprints.

---

### 3. HYDRA Intent Router Dry-Run (`test_hydra_router.py`)
- **Classification**: `DRY-RUN` / `FIXTURE-BASED`
- **Purpose**: Evaluates intent classification across benchmark prompt queries in `--dry-run` heuristic mode.
- **Real Model Used**: None.
- **What it proves**: Heuristic rule tables correctly map common engineering keywords to target experts.
- **What it does NOT prove**: LLM classifier generalization on noisy, unseen, or paraphrased prompts.

---

### 4. Adversarial Router Ambiguity & Confidence (`tests/adversarial/test_router_adversarial.py`)
- **Classification**: `SYNTHETIC`
- **Purpose**: Tests ambiguous prompts that bridge multiple domains and checks bounded confidence ratings.
- **What it proves**: Confidence ratings are bounded (<95%) and alternative candidate routes are returned.
- **What it does NOT prove**: Live open-ended multi-turn dialog understanding.

---

### 5. Provider Failure & Resilient Cascade (`tests/adversarial/test_provider_failures.py`)
- **Classification**: `MOCKED`
- **Purpose**: Simulates HTTP 500/429/timeout errors on Provider A and asserts automatic failover to Provider B.
- **Real Model Used**: None (mocked HTTP responses).
- **Network Required**: No.
- **What it proves**: Fallback state machine logic transitions correctly without hanging or infinite loops.
- **What it does NOT prove**: Live OpenRouter or Google Gemini latency and rate limit behaviors under heavy load.

---

### 6. MCP Runtime & Security Sandboxing (`core/mcp_runtime.py`)
- **Classification**: `PARTIAL` / `SYNTHETIC`
- **Purpose**: Validates stdio MCP protocol encoding, JSON-RPC handling, and tool conversion.
- **What it proves**: In-memory MCP message serialization and security policy path checks work.
- **What it does NOT prove**: External third-party MCP subprocess stability under operating system memory pressure.

---

### 7. Filesystem Path Traversal Red-Team (`tests/adversarial/test_mcp_security.py`)
- **Classification**: `SYNTHETIC` / `REAL FILESYSTEM`
- **Purpose**: Injects 10 path traversal attacks (`..`, UNC paths, `.env`, `.ssh`, Windows system dirs).
- **Real Filesystem**: Yes (evaluates actual resolved OS paths against workspace boundary).
- **What it proves**: Sandbox strictly blocks all traversal attempts outside permitted roots.
- **What it does NOT prove**: Kernel-level or OS ring-0 privilege escalations.

---

### 8. Telemetry Secret Redaction (`tests/adversarial/test_telemetry_security.py`)
- **Classification**: `SYNTHETIC` / `REAL FILESYSTEM`
- **Purpose**: Injects synthetic API keys into logs and asserts regex scrubbing in `data/telemetry.jsonl`.
- **What it proves**: Raw credentials (`sk-or-v1-...`, `AQ....`, passwords) are replaced with `[REDACTED_SECRET]`.
- **What it does NOT prove**: Zero-day side-channel exfiltration through third-party telemetry sinks.

---

### 9. Context Optimizer & Compression (`tests/test_context_optimizer.py`)
- **Classification**: `REAL FILESYSTEM` / `DETERMINISTIC`
- **Purpose**: Compresses Python AST code into XML skeletons and measures token savings.
- **What it proves**: Achieves 48–56% token reduction while preserving valid syntax.
- **What it does NOT prove**: Whether smaller LLMs reason accurately with skeletonized code vs full code.

---

### 10. Context Recall & Structural Stress (`tests/adversarial/test_context_adversarial.py`)
- **Classification**: `SYNTHETIC`
- **Purpose**: Tests symbol preservation on 10 structural elements and parses corrupted binaries/syntax errors.
- **What it proves**: 100% symbol recall on test module; AST extractor does not crash on malformed files.
- **What it does NOT prove**: Semantic preservation of non-standard metaprogramming or dynamic `exec()` blocks.

---

### 11. Input Validation & Injection Defense (`tests/adversarial/test_input_validation.py`)
- **Classification**: `SYNTHETIC`
- **Purpose**: Fuzzes input with empty strings, 20KB buffers, prompt injections, and control characters.
- **What it proves**: Input processing does not raise unhandled exceptions or crash.
- **What it does NOT prove**: Complete defense against advanced multi-turn social engineering prompts.

---

### 12. Output Verification & AST Validation (`tests/adversarial/test_output_validation.py`)
- **Classification**: `DETERMINISTIC` / `SYNTHETIC`
- **Purpose**: Tests `ast.parse` and JSON schema verifier against invalid Python code and malformed JSON.
- **What it proves**: Statically detects syntax errors, missing keys, and raw error payloads.
- **What it does NOT prove**: Runtime logical bugs in valid syntax (e.g., semantic off-by-one errors).

---

### 13. Synthetic Data Distiller Dry-Run (`run_data_generation.py`)
- **Classification**: `DRY-RUN` / `SYNTHETIC`
- **Purpose**: Tests dataset extraction, schema mapping, and bootstrapping.
- **What it proves**: Generates valid JSONL training records.
- **What it does NOT prove**: High model benchmark improvement when trained with these records.

---

### 14. QLoRA Training Gate & Diagnostics (`train_qlora.py`)
- **Classification**: `DRY-RUN` / `DETERMINISTIC`
- **Purpose**: Validates dataset schema, deduplication, train/val 80/20 split, and LoRA hyperparameters.
- **What it proves**: Data provenance and pre-training gate prevent invalid data ingestion.
- **What it does NOT prove**: Real gradient descent convergence on physical GPU hardware.

---

### 15. Benchmark Evaluation Framework (`evaluation/evaluate_hydra.py`)
- **Classification**: `FIXTURE-BASED` / `DRY-RUN`
- **Purpose**: Evaluates GSM8K, MATH, StrategyQA, ProofWriter problem schemas.
- **What it proves**: Evaluation harness correctly formats prompts and scores answers.
- **What it does NOT prove**: Live frontier model performance on thousands of benchmark problems.

---

### 16. E2E: Project File Analysis (`tests/end_to_end/test_project_file_analysis.py`)
- **Classification**: `REAL FILESYSTEM` / `DETERMINISTIC`
- **Purpose**: Scans workspace files and extracts file manifests under read-only sandboxing.
- **What it proves**: Agent can search workspace and generate file manifest artifacts safely.
- **What it does NOT prove**: Deep semantic OCR indexing on multi-gigabyte project directories.

---

### 17. E2E: Deterministic Dimension & Unit Calculations (`tests/end_to_end/test_dimension_calculation.py`)
- **Classification**: `DETERMINISTIC` (Authoritative Python)
- **Purpose**: Tests unit conversions (`mm`, `cm`, `in`, `ft`, `sqm`, `sqft`) and architectural glass weight math.
- **What it proves**: Authoritative mathematical calculations without LLM floating point hallucinations.
- **What it does NOT prove**: Structural load capacity under dynamic wind/seismic pressure.

---

### 18. E2E: Document Extraction to Calculation (`tests/end_to_end/test_document_to_calculation.py`)
- **Classification**: `PARTIAL` (Synthetic Document -> Deterministic Math)
- **Purpose**: Ingests dimensional schedules and computes total area and weight.
- **What it proves**: Coordinated pipeline from structured schedule to verified dimensional output.
- **What it does NOT prove**: Parsing heavily corrupted, handwritten, or scanned PDFs.

---

### 19. E2E: Vision Extraction to Engineering Calculation (`tests/end_to_end/test_vision_to_calculation.py`)
- **Classification**: `PARTIAL` (Synthetic Vision Output -> Deterministic Math)
- **Purpose**: Parses raw vision strings, marks items as AI-detected, and calculates schedule totals.
- **What it proves**: Distinguishes AI-detected data from verified measurements and computes totals.
- **What it does NOT prove**: Real computer vision object detection on noisy camera photos.

---

### 20. E2E: Code Generation & AST Verification (`tests/end_to_end/test_code_generation_verification.py`)
- **Classification**: `MOCKED` Model -> `DETERMINISTIC` Verifier
- **Purpose**: Generates Python code and validates syntax with `ast.parse`.
- **What it proves**: Generated code passes static syntax validation before acceptance.
- **What it does NOT prove**: Runtime performance, execution sandbox isolation, or algorithm efficiency.

---

### 21. E2E: Multi-Tool Orchestration Pipeline (`tests/end_to_end/test_multi_tool_workflow.py`)
- **Classification**: `MOCKED` & `DETERMINISTIC`
- **Purpose**: Coordinated execution: Filesystem -> Extractor -> Calculator -> Verifier.
- **What it proves**: Multi-step tool DAG resolves dependencies and passes outputs forward.
- **What it does NOT prove**: Behavior when tools experience unpredictable external latency spikes.

---

### 22. E2E: Multi-Model Collaborative Workflow (`tests/end_to_end/test_multi_model_workflow.py`)
- **Classification**: `PARTIAL` (Simulated multi-expert collaboration)
- **Purpose**: Document extraction -> formula derivation -> code generation -> calculation -> verification.
- **What it proves**: Orchestrator state transitions across specialized cognitive roles.
- **What it does NOT prove**: Latency and cost overhead when 5 frontier LLMs are called live in series.

---

### 23. E2E: Flagship Full-Stack Autonomous Execution (`tests/end_to_end/test_hydra_full_stack.py`)
- **Classification**: `PARTIAL` & `SYNTHETIC FAULT INJECTION`
- **Purpose**: Executes nominal full-stack task, then injects filesystem fault and asserts graceful failure/replanning.
- **What it proves**: System records explicit error diagnostics and does not crash or fabricate missing data.
- **What it does NOT prove**: Autonomous self-healing of hardware/network physical disconnections.
