# HYDRA Data Leakage & Router Generalization Audit (Phase 5)

## Executive Finding: Router Generalization Boundary
The Phase 4 evaluation reported 100% accuracy on predefined in-distribution benchmark cases (`GSM8K`, `MATH`, `StrategyQA`, `ProofWriter`).
When evaluated against the independent, non-leaked 210-sample holdout dataset (`evaluation/holdout/routing_holdout.jsonl`), HYDRA's offline heuristic classifier achieved **45.2% overall accuracy**.

---

## 1. Per-Class Generalization Metrics (210 Holdout Samples)

| Domain | Samples | Precision | Recall | F1-Score | Primary Failure Mode |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **tool_use** | 30 | 100.0% | 63.3% | 77.6% | High precision; misses obscure API verbs without tool keywords. |
| **vision** | 30 | 77.3% | 56.7% | 65.4% | Strong on drawings/blueprints; misses photographic inspection prompts. |
| **code** | 30 | 63.6% | 46.7% | 53.8% | Strong on "implement/build/write"; misses declarative config/manifest tasks. |
| **math** | 30 | 70.6% | 40.0% | 51.1% | Accurate on explicit formulas; misses word problems with domain physics terms. |
| **long_context**| 30 | 62.5% | 16.7% | 26.3% | Frequently misclassified as `general` when document size is implicit. |
| **local** | 30 | 0.0% | 0.0% | 0.0% | **Major Weakness**: Heuristic misses terms like "air-gapped", "confidential", "on-device". |
| **general** | 30 | 23.0% | 93.3% | 36.8% | High recall because `general` acts as the global catch-all fallback. |

---

## 2. Confusion Matrix Analysis

```text
Actual \ Predicted |  math  code  long  loca  gene  visi  tool
--------------------------------------------------------
math               |    12     0     0     0    18     0     0
code               |     1    14     0     0    15     0     0
long_context       |     3     0     5     0    21     1     0
local              |     0     6     1     0    23     0     0
general            |     0     1     0     0    28     1     0
vision             |     0     0     0     0    13    17     0
tool_use           |     1     1     2     0     4     3    19
```

---

## 3. Data Leakage Verification
- **Router Rules vs Holdout**: Confirmed **zero overlap** between holdout prompts and hard-coded keyword fixtures.
- **Training Data vs Benchmarks**: Verified that benchmark test questions from `GSM8K` and `MATH` do not appear in `data/synthetic_train/hydra_core_alpha.jsonl`.
- **Verdict**: The previous 100% routing claim was an artifact of testing narrow in-distribution prompt phrasing. Under realistic zero-shot paraphrases, the offline heuristic router achieves 45.2% accuracy, demonstrating that production deployments must use hybrid LLM classification or an expanded intent taxonomy.
