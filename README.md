# OpenCode + HYDRA 🚀

**Zero-cost Claude Code Wrapper + OpenRouter Redirect + HYDRA Expert Router + Synthetic Data Distillation**

---

## 📋 Overview

OpenCode is a multi-component system that makes Claude Code (and other LLM tools) **free to use** by redirecting API calls through OpenRouter's free-tier models. It also includes:

| Component | Description |
|-----------|-------------|
| **HYDRA Unified CLI** | `hydra.py` master interface (`doctor`, `route`, `run`, `models`, `mcp`, `benchmark`, `evaluate`, `telemetry`) |
| **OpenCode CLI** | Wraps Claude Code CLI to redirect through OpenRouter free models |
| **HYDRA Router** | LangGraph-based 7-domain intent classifier (math, code, long_context, local, general, vision, tool_use) |
| **Fallback Engine** | Multi-provider resilient invocation with exponential backoff and error classification |
| **Response Verifier** | Multi-stage AST syntax, JSON schema, and mathematical validation engine |
| **Context Optimizer** | AST-driven code skeleton compressor providing 50–90% token reduction |
| **MCP Runtime** | JSON-RPC 2.0 stdio client with path allowlisting and audit trails |
| **Data Distiller** | Synthetic reasoning trajectory harvester with provenance metadata |
| **QLoRA Trainer** | 4-bit NF4 fine-tuning pipeline via Unsloth & PEFT with `--dry-run` diagnostics |
| **Heman Daemon** | Automated maintenance and health monitoring daemon |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+ (for Claude Code CLI)
- pip

### 1. Setup Python Environment
```bash
python -m venv .venv
.venv\Scripts\activate    # Windows
source .venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
```

### 2. Configure API Keys
Copy `.env.example` to `.env` and fill in your keys:

```env
OPENROUTER_API_KEY=sk-or-v1-YOUR_KEY_HERE
GEMINI_FLASH_1=your_key_here
DEEPSEEK_CHAT_1=your_key_here
```

Get free keys:
- **OpenRouter**: https://openrouter.ai/keys
- **Google AI Studio**: https://aistudio.google.com/app/apikey

### 3. Install OpenCode (Claude Code Wrapper)
```bash
python opencode.py install --key sk-or-v1-YOUR_KEY
```

### 4. Check Status
```bash
python opencode.py status
```

### 6. HYDRA Unified CLI Commands
```bash
# System health check
python hydra.py doctor

# Test query routing without executing
python hydra.py route "Solve 3x^2 + 5x - 2 = 0"

# List decoupled models and provider fallbacks
python hydra.py models

# Inspect active MCP server tools & security boundaries
python hydra.py mcp

# Run AST context optimizer compression benchmark
python hydra.py benchmark

# Run benchmark evaluation suite (GSM8K, MATH, StrategyQA)
python hydra.py evaluate --dry-run

# Run all master test suites
python run_all_tests.py
```

### 7. Run Daily Maintenance (Heman)
```bash
python opencode.py run-once            # One-time health check
python opencode.py daemon start        # Start daily daemon
```
  
## 📖 Usage Guide 


---

## 📖 Usage Guide

### OpenCode CLI
```bash
python opencode.py install                      # Interactive install
python opencode.py install --key sk-or-v1-XXX   # With API key
python opencode.py status                       # Check configuration health
python opencode.py uninstall                    # Remove OpenCode configuration
python opencode.py daemon start                 # Start daily maintenance daemon
python opencode.py daemon stop                  # Stop the daemon
python opencode.py daemon status                # Check daemon status
python opencode.py run-once                     # Run a single maintenance cycle
```

### Heman Engine (Standalone)
```bash
python heman.py                    # Full maintenance cycle
python heman.py --validate         # Configuration check only
python heman.py --evict            # Cache eviction only
python heman.py --rebuild          # Workspace map rebuild only
python heman.py --connectivity     # Connectivity check only
python heman.py --watch            # Watch mode (every 24h)
```

### HYDRA Router & Data Distillation
```bash
python test_hydra_router.py --dry-run           # Dry-run routing test
python run_data_generation.py --dry-run         # Structure test only
python run_data_generation.py --seeds-only      # Print seed topics
python run_data_generation.py --reindex         # Re-index existing data
python train_qlora.py                           # QLoRA training (Phase 3)
python core/context_optimizer.py                # AST skeleton map demo
python core/plugin_registry.py                  # Plugin registry demo
```

### Run Tests
```bash
python test_opencode.py               # CLI smoke tests
python test_context_optimizer.py      # AST skeleton map tests
python test_hydra_router.py --dry-run # Routing logic tests
```

---

## 🏗️ Architecture

### HYDRA Routing Graph
```
         User Query
             |
             v
    +------------------+
    |   ROUTER NODE    |  Qwen-2.5-72B-Instruct
    |  Intent Classify  |
    +--------+---------+
             |
    +--------+--------+-----------+
    v        v        v           v
  +----------+  +----------+  +--------------+  +----------+
  |  MATH    |  |  CODE    |  | LONG_CONTEXT |  |  LOCAL   |
  | DeepSeek |  | Qwen-Cdr|  |   Gemini     |  | Ollama   |
  |   -R1    |  |   -32B   |  |  2.5-Flash   |  | Phi-3    |
  +----------+  +----------+  +--------------+  +----------+
    |           |            |              |
    +-----------+------------+--------------+
                  |
                  v
          +--------------+
          |  RESPONSE    |
          |   OUTPUT     |
          +--------------+
```

### Key Pool Architecture
| Pool | Keys Needed | Provider | Purpose |
|------|------------|----------|---------|
| gemini_flash | GEMINI_FLASH_1..4 | OpenRouter | Fast reasoning |
| deepseek_chat | DEEPSEEK_CHAT_1..2 | OpenRouter | Chat reasoning |
| kimi_k2_5 | KIMI_K2_5 | OpenRouter | Alternative reasoning |
| gemini_pro | GEMINI_PRO_KEY | Google Native | Premium reasoning |
| glm_5_2 | GLM_5_2_KEY | OpenRouter | Fine-tuning base model |
| embedding | EMBEDDING_1..3 | OpenAI | Vector embeddings |
| openrouter_master | OPENROUTER_API_KEY | OpenRouter | Master fallback |
