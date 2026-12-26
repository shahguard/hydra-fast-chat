# HYDRA V3.1 — Task-Level 50-Task Benchmark Investigation

**Audit Script:** `evaluation/task_level_audit_v3_1.py` (non-destructive; original `collab_results.json` and `v3_1_selective_results.json` preserved)  
**Detailed Output:** `evaluation/v31_task_level_results.json`  
**Timestamp (UTC):** `2026-12-01T13:36:19Z`

---

## 1. Category Balance & Per-Category Accuracy
The 50-task dataset is slightly weighted toward Math/Code (`10` each) vs. Documents/Engineering (`8` each) and Ambiguity/Adversarial (`7` each):

| Category | Tasks | Qwen Correct | DeepSeek Correct | Full Collab Correct | V3.1 Selective Correct | Qwen Verifier Pass | Selective Verifier Pass | Escalated to Collab |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **math** | 10 | 10 (100%) | 10 (100%) | 9 (90%) | 9 (90%) | 0 (0%) | 0 (0%) | 3 |
| **code** | 10 | 10 (100%) | 7 (70%) | 10 (100%) | 10 (100%) | 10 (100%) | 10 (100%) | 0 |
| **documents** | 8 | 7 (87.5%) | 6 (75%) | 7 (87.5%) | 7 (87.5%) | 4 (50%) | 7 (87.5%) | 6 |
| **engineering** | 8 | 8 (100%) | 8 (100%) | 8 (100%) | 8 (100%) | 0 (0%) | 0 (0%) | 6 |
| **ambiguity** | 7 | 7 (100%) | 1 (14.3%) | 7 (100%) | 7 (100%) | 7 (100%) | 7 (100%) | 4 |
| **adversarial** | 7 | 3 (42.9%) | 3 (42.9%) | 2 (28.6%) | 2 (28.6%) | 3 (42.9%) | 2 (28.6%) | 4 |
| **TOTAL** | **50** | **45 (90%)** | **35 (70%)** | **43 (86%)** | **43 (86%)** | **24 (48%)** | **26 (52%)** | **23 (46%)** |

*(Note: Original `v3.1` run had `88.0%` Qwen, `70.0%` DeepSeek, `88.0%` Collab, `86.0%` Selective with `96.0%` API success due to 2 transient OpenRouter errors.)*

---

## 2. Root-Cause Investigation
1. **Why 23 tasks invoked collaboration**: `estimate_task_complexity()` in `core/architecture_router.py` classifies any prompt with `confidence < 0.62` as `"high"` complexity. Router V2 produced `< 0.62` confidence on `6/8` documents, `6/8` engineering, `4/7` ambiguity, `4/7` adversarial, and `3/10` math tasks (`23/50` total).
2. **Collaboration Benefit vs. Regression Rate**:
   * **Collaboration Benefit Rate**: **1 / 23 (4.3%)** — only 1 escalated task improved over Qwen alone.
   * **Collaboration Regression Rate**: **3 / 23 (13.0%)** — 3 escalated tasks became *worse* than Qwen alone because `core/collaboration.py` awards DeepSeek (`reasoning_moe`) a `+0.3` `evidence_score` bonus over Qwen (`1.5` vs `1.2`), selecting DeepSeek's weaker answer when both passed `ResponseVerifier`.
   * **Unnecessary Escalation Rate**: **17 / 23 (73.9%)** — Qwen alone was already correct on 17 of the 23 escalated tasks.
3. **Why Raw Correctness Fell (88% → 86%)**: Two causes: (a) 2 transient OpenRouter API failures in the original selective run (`96%` API success), and (b) DeepSeek overriding Qwen in `evidence_score` on `math`/`adversarial` tasks.
4. **Why Verifier Pass Increased (52% → 56%) & Measurement Divergence**:
   * `ResponseVerifier` and `check_correctness` **measure different properties**. `ResponseVerifier.verify_math()` requires `"="`, `"step"`, or `"formula"` (`0/10` math and `0/8` engineering passed despite `100%` numeric correctness!), and `verify_general()` rejects answers `< 5` chars (`4/8` documents). When collaboration appended `[Cross-Model Review Note]: ...`, short document answers exceeded `5` chars, pushing `documents` verifier pass from `4/8` to `7/8`.
5. **Overhead**: In the baseline 50-task run, Full Collaboration added **+138% latency** (`4724.8 ms` vs `1983.4 ms`) and **+109% tokens** (`20,444` vs `9,792`); Selective Routing added **+96% latency** (`3879.8 ms`) and **+54% tokens** (`15,081`).
