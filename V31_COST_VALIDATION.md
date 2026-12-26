# HYDRA V3.1 RC1 — Cost & Billing Validation

**Audit Date:** 2026-12-01  
**Finding:** **CRITICAL BILLING DISCREPANCY** — `v3.1.0-rc1` reports `$0.0` estimated cost for `qwen/qwen3.8-flash` and `deepseek/deepseek-v4.1-flash`, whereas OpenRouter **actually bills per token** for both models.

---

## 1. Cost Source Comparison
| Cost Category | Observed Evidence | Status |
| :--- | :--- | :--- |
| **Provider-Reported Charges (OpenRouter `usage.cost`)** | Live `POST /api/v1/chat/completions` (`deepseek/deepseek-v4.1-flash`, 32 in / 10 out tokens) returned `"cost": 7.302e-06` USD (`upstream_inference_cost: 7.302e-06`). | **CHARGED (NON-ZERO)** |
| **OpenRouter Published Catalog Rates** | `qwen/qwen3.8-flash`: **$0.15 / 1M in**, **$0.47 / 1M out**<br>`qwen/qwen3.8-max-0902`: **$2.00 / 1M in**, **$6.00 / 1M out**<br>`deepseek/deepseek-v4.1-flash`: **$0.051 / 1M in**, **$0.567 / 1M out** | **VERIFIED** |
| **HYDRA Estimated Cost (`config/providers.yaml`)** | Hardcoded `cost_per_1m_in: 0.0`, `cost_per_1m_out: 0.0`; `core/providers/http_transport.py` ignores `usage.cost` in OpenRouter responses. | **INACCURATE (BUG)** |
| **Free Promotional Usage** | Only OpenRouter `:free` slugs (none used in V3.1 defaults) or local `core.calculator` (`$0.00`). | **N/A for V3.1 defaults** |
| **Unknown / Unavailable Pricing** | `core/cost_estimator.py` returns `"unknown"` for unmapped models, but `http_transport.py` defaults to `0.0`. | **NEEDS FIX** |

---

## 2. True Estimated Cost of 50-Task Benchmark
Using OpenRouter's published rates (assuming ~60% prompt / 40% completion token split):
* **Qwen Alone (`9,792` tokens)**: `~$0.0027 USD` (reported `$0.0` due to config bug).
* **DeepSeek Alone (`8,491` tokens)**: `~$0.0022 USD` (reported `$0.0` due to config bug).
* **Full Collaboration (`20,444` tokens)**: `~$0.0056 USD` (reported `$0.0` due to config bug).
* **V3.1 Selective Routing (`15,081` tokens)**: `~$0.0041 USD` (reported `$0.0` due to config bug).

**Required Fix for V3.1.1 / Pilot Billing:** Update `config/providers.yaml` with real OpenRouter rates AND parse `usage_raw.get("cost")` in `core/providers/http_transport.py` when present.
