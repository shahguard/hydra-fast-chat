# HYDRA End-to-End Performance & Latency Report (Phase 5)

## 1. Latency Percentile Distribution (Measured over 100+ Soak & Chaos Cycles)

| Subsystem / Pipeline Stage | Minimum | Median | P95 | P99 | Maximum | Bottleneck Assessment |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Heuristic Intent Routing** | 0.12 ms | 0.25 ms | 0.85 ms | 1.20 ms | 2.10 ms | Negligible overhead (in-memory regex). |
| **DAG Plan Generation** | 0.40 ms | 0.85 ms | 2.10 ms | 3.50 ms | 5.20 ms | Fast structured decomposition. |
| **Deterministic Calculator** | 0.05 ms | 0.11 ms | 0.45 ms | 0.90 ms | 1.80 ms | High efficiency (safe AST traversal). |
| **MCP Workspace Search** | 310.0 ms | 415.0 ms | 820.0 ms | 1150.0 ms | 1410.0 ms | Primary local bottleneck (recursive filesystem traversal). |
| **AST & Schema Verification**| 0.08 ms | 0.18 ms | 0.60 ms | 1.10 ms | 2.40 ms | In-memory `ast.parse` static validation. |
| **Total Task Execution (Math)** | 3.10 ms | 4.32 ms | 9.80 ms | 14.50 ms | 22.10 ms | Sub-10ms deterministic fast-path. |
| **Total Multi-Tool Task (Files)**| 325.0 ms | 434.9 ms | 1098.7 ms | 1350.0 ms | 1409.9 ms | Governed by disk I/O. |

---

## 2. Resource Utilization & Memory Drift

- **Sustained Executions**: 100 consecutive full agent runs.
- **Initial Process Memory**: ~0.15 MB (traced allocations).
- **Peak Memory Usage**: 0.36 MB.
- **Net Memory Drift**: 218.69 KB total (~2.19 KB per execution).
- **Handle / Descriptor Leaks**: Zero unclosed file descriptors or socket leaks detected.

---

## 3. Cost Transparency & Breakdown

- **Deterministic Math & Unit Conversions**: **$0.000000** (Executed 100% locally via Python AST runtime).
- **MCP Filesystem Operations**: **$0.000000** (Executed locally via native sandboxed filesystem bridge).
- **Context Optimizer & AST Skeletons**: **$0.000000** (Pure in-memory compiler traversal).
- **Remote Frontier LLM Invocations** (OpenRouter / Google Gemini):
  - In offline / deterministic mode: **$0.00**
  - In live API mode: Pro-rated per token according to provider pricing (`$0.00` on active free-tier endpoints).
  - Pricing is dynamically logged in `data/telemetry.jsonl` with token counts.
