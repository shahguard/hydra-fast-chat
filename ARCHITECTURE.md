# HYDRA Technical Architecture

## 1. System Overview

HYDRA (**Hierarchical Yielding Dynamic Routing Architecture**) is a sovereign multi-expert AI engineering runtime and cognitive routing framework built on top of OpenCode. It routes engineering tasks dynamically to specialized expert models with zero-latency heuristics, multi-provider fallback cascades, and code/schema verification.

```
                  USER QUERY
                      │
                      ▼
         ┌──────────────────────────┐
         │ HYDRA Router (7 Domains) │
         └────────────┬─────────────┘
                      │
   ┌──────────┬───────┴───┬───────────┬─────────┬─────────┬──────────┐
   ▼          ▼           ▼           ▼         ▼         ▼          ▼
  math       code    long_context   local    general   vision    tool_use
(DeepSeek)  (Qwen)     (Gemini)    (Ollama)  (Llama)   (NIM)      (MCP)
   │          │           │           │         │         │          │
   └──────────┴───────────┼───────────┴─────────┴─────────┴──────────┘
                          ▼
            ┌───────────────────────────┐
            │ Multi-Provider Fallbacks  │
            │ (OpenRouter/Google/Ollama)│
            └─────────────┬─────────────┘
                          ▼
            ┌───────────────────────────┐
            │ Response Verifier         │
            │ (AST / JSON / Math Check) │
            └─────────────┬─────────────┘
                          ▼
            ┌───────────────────────────┐
            │ Execution Telemetry & Cost│
            └─────────────┬─────────────┘
                          ▼
                    FINAL RESPONSE
```

---

## 2. Core Subsystems

### 2.1 Intent Classifier & Router Node (`core/router_node.py`)
- Supports 7 distinct engineering intent categories:
  1. `math`: Mathematical problem solving, symbolic derivation, logic puzzles, statistics.
  2. `code`: Software engineering, SaaS architecture, bug fixing, script writing.
  3. `long_context`: Large documents, contracts, multi-file synthesis.
  4. `local`: Offline, quick lookup, low-latency, private computation.
  5. `general`: Conversational Q&A, definitions, world knowledge.
  6. `vision`: Multimodal visual extraction, site blueprints, dimensional measurements.
  7. `tool_use`: Agentic MCP tool invocation, workspace inspection, shell operations.
- Dynamic primary LLM classification with instant keyword heuristic fallback for offline execution.

### 2.2 Model & Provider Registry (`config/models.yaml`, `core/model_registry.py`)
- Fully decouples model slugs and provider parameters from source code.
- Defines primary and secondary fallback configurations per intent category.

### 2.3 Fallback Engine & Resilient Invocation (`core/fallback_engine.py`)
- Classifies provider errors into recoverable (`timeout`, `rate_limited`, `5xx`) and unrecoverable (`auth_failed`, `invalid_model`).
- Implements exponential backoff retry for transient network and rate-limit errors.
- Seamlessly falls back across OpenRouter, Google AI Studio, and local Ollama instances.

### 2.4 Response Verifier (`core/verifier.py`)
- Python syntax validator using native `ast.parse`.
- JSON schema and required key verifier.
- Mathematical derivation checker.
- Rejects truncated or raw provider error payloads.

### 2.5 MCP Stdio Client & Security Runtime (`core/mcp_runtime.py`)
- Full JSON-RPC 2.0 asynchronous transport over stdio subprocess pipes.
- Workspace tool scanning and dynamic schema mapping to `HydraTool`.
- Security policy sandboxing path operations strictly to project workspace roots while blocking sensitive system files and credentials.

### 2.6 Context Optimizer (`core/context_optimizer.py`)
- AST-driven code skeleton compressor that strips function bodies while preserving signatures, docstrings, classes, and decorators.
- Multi-language regex parsing for Python, TypeScript, JavaScript, and Rust.
- Delivers 50–90% context token reduction for LLM prompts.

### 2.7 Distiller & QLoRA Fine-Tuner (`run_data_generation.py`, `train_qlora.py`)
- Generates synthetic multi-turn reasoning trajectories with provenance metadata (`{problem, thought, output, provenance}`).
- 4-bit NF4 double-quantized fine-tuning via Unsloth and Hugging Face PEFT with full `--dry-run` diagnostics.

---

## 3. Directory Structure

```
├── config/
│   └── models.yaml              # Decoupled model configurations per intent
├── core/
│   ├── config.py                # Core configuration & color utilities
│   ├── model_registry.py        # Model registry & provider specifications
│   ├── router_node.py           # 7-way intent classifier
│   ├── fallback_engine.py       # Cascading provider failovers & retries
│   ├── verifier.py              # AST and JSON output verification
│   ├── telemetry.py             # Structured event & audit logging
│   ├── cost_estimator.py        # Token & cost computation
│   ├── context_optimizer.py     # AST code skeleton compressor
│   ├── mcp_runtime.py           # Model Context Protocol stdio client & sandbox
│   ├── hydra_graph.py           # LangGraph StateGraph state machine
│   ├── expert_nodes.py          # Expert invocation dispatchers
│   └── openrouter.py            # OpenRouter HTTP transport
├── data/
│   ├── synthetic_train/         # Fine-tuning training JSONL datasets
│   ├── benchmarks/              # Benchmark code samples & test files
│   ├── evaluation/              # Benchmark evaluation result runs
│   ├── chroma_db/               # Local vector store & index
│   └── telemetry.jsonl          # Redacted execution telemetry events
├── evaluation/
│   └── evaluate_hydra.py        # Benchmark runner (GSM8K, MATH, StrategyQA)
├── tests/
│   ├── test_system_health.py    # Health & dependency diagnostic suite
│   └── test_context_optimizer.py# Context optimizer & token compression tests
├── hydra.py                     # Single sovereign unified CLI
├── run_all_tests.py             # Master test suite runner
└── train_qlora.py               # Sovereign QLoRA fine-tuning loop
```
