# HYDRA Planning & Execution Specification (`core/task_ledger.py`)

* **Plan-Gate (`validate_plan_gate()`)**: Blocks execution unless `objective`, >=1 subtask, and non-empty `acceptance_criteria` per subtask are present.
* **7-Status Task Ledger (`LedgerStatus`)**: `pending`, `in_progress`, `blocked`, `completed`, `verified`, `failed`, `deferred`.
* **Evidence-Gated Verification**: `complete_task(..., verified=True)` raises `ValueError` if `evidence` is empty.
* **Failure-Streak Guard**: `max_failure_streak=2` automatically transitions subsequent tasks to `blocked` after 2 consecutive failures.
* **Quality-First Routing (`enforce_quality_first_model`)**: Prevents downgrading `architect`, `mathematician`, `verifier`, `security_auditor`, or `code_reviewer` tasks to save tokens.
