# HYDRA V3 50-Task Live Collaboration Benchmark (`v3.0.0-rc2`)

**Script:** `evaluation/collaboration_benchmark.py` (`50` tasks across Math, Code, Documents, Engineering, Ambiguity, Adversarial Errors)  
**Results File:** `evaluation/collab_results.json`  
**Timestamp (UTC):** `2026-12-01T11:26:22Z`

## Live Comparison Results

| Mode | Model(s) | API Success | Correctness | Verifier Pass | Avg Latency | Total Tokens | Est. Cost | Disagreements |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **A. Qwen Alone** | `qwen/qwen3.8-flash` | `100.0%` | **88.0%** | `52.0%` | `1983.4 ms` | `9,792` | `$0.0` | — |
| **B. DeepSeek Alone** | `deepseek/deepseek-v4.1-flash` | `100.0%` | `70.0%` | `30.0%` | **1492.5 ms** | **8,491** | `$0.0` | — |
| **C. HYDRA Collaboration** | `qwen` + `deepseek` + review | `100.0%` | **88.0%** | **54.0%** | `4724.8 ms` | `20,444` | `$0.0` | `6` |

## Honest Conclusion
* **Collaboration did NOT beat Qwen alone on raw correctness** (`88.0%` vs `88.0%`), though it beat DeepSeek alone by `+18.0%` (`88.0%` vs `70.0%`) and slightly improved `ResponseVerifier` pass rate (`54.0%` vs `52.0%`).
* **Cost/Latency Trade-off**: Collaboration incurred **2.38×** higher average latency (`4724.8 ms` vs `1983.4 ms`) and **2.09×** higher token consumption (`20,444` vs `9,792`).
* **Architectural Validation**: This empirically confirms HYDRA's Phase D design rule — route single-model by default and escalate to collaboration only on low-confidence or high-stakes tasks.
