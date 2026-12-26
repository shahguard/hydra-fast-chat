# HYDRA Testing & Quality Assurance Guide

This document describes how to execute, interpret, and extend the test suites in HYDRA.

---

## 1. Running the Master Test Suite

To run all 8 diagnostic suites in a single unified execution:

```bash
# Full test suite execution
.venv\Scripts\python run_all_tests.py

# Dry-run / structural test execution
.venv\Scripts\python run_all_tests.py --dry-run
```

---

## 2. Individual Test Suites

### 2.1 System Health Diagnostics
Inspects environment runtime, package dependencies, `.env` config, local Ollama, MCP schemas, vector indexes, and hardware acceleration:

```bash
.venv\Scripts\python tests/test_system_health.py
# Or via CLI:
.venv\Scripts\python hydra.py doctor
```

**Status Codes**:
- `PASS`: Operational, tested, and working.
- `FAIL`: Broken dependency or invalid syntax.
- `UNAVAILABLE`: External service or hardware (e.g. Ollama, GPU) not detected.
- `MOCKED`: Simulation fallback active.
- `SKIPPED`: Preconditions not met.

---

### 2.2 Context Optimizer & Token Compression Benchmarks
Tests AST skeleton extraction and measures token reduction percentages:

```bash
.venv\Scripts\python tests/test_context_optimizer.py
# Or via CLI:
.venv\Scripts\python hydra.py benchmark
```

---

### 2.3 Intent Router Verification
Tests 7-way intent classification (`math`, `code`, `long_context`, `local`, `general`, `vision`, `tool_use`) in dry-run heuristic mode and live mode:

```bash
# Dry-run heuristic classification
.venv\Scripts\python test_hydra_router.py --dry-run

# Live classification with OpenRouter API
.venv\Scripts\python test_hydra_router.py
```

---

### 2.4 MCP Runtime & Security Tests
Spawns stdio MCP client, verifies JSON-RPC handshakes, validates schemas, and checks path allowlist guards:

```bash
.venv\Scripts\python core/mcp_runtime.py
# Or via CLI:
.venv\Scripts\python hydra.py mcp
```

---

### 2.5 Standardized Benchmark Evaluation
Evaluates GSM8K, MATH, StrategyQA, and ProofWriter reasoning benchmarks:

```bash
# Offline simulation
.venv\Scripts\python evaluation/evaluate_hydra.py --dry-run

# Live evaluation
.venv\Scripts\python evaluation/evaluate_hydra.py --live
```

---

### 2.6 QLoRA Fine-Tuning Pipeline Diagnostics
Validates dataset formatting, tokenization, hardware detection, and adapter export:

```bash
.venv\Scripts\python train_qlora.py --dry-run
```
