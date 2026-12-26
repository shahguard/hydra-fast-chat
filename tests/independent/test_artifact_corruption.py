#!/usr/bin/env python3
"""
Artifact & State Corruption Resilience Test (Phase 5)
=====================================================
Deliberately corrupts serialized task states, JSON schemas, and telemetry logs,
asserting that HYDRA detects corrupted data and recovers safely without unhandled crashes.
"""

import os
import sys
import json
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.artifacts import task_manager, TaskState
from core.verifier import ResponseVerifier


def test_corrupted_state_handling():
    print("\n============================================================")
    print("  INDEPENDENT TEST 7: ARTIFACT & STATE CORRUPTION DEFENSE")
    print("============================================================")

    tasks_dir = PROJECT_ROOT / "data" / "tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)

    # 1. Write corrupted malformed JSON task file
    corrupt_file = tasks_dir / "task_corrupted_test.json"
    corrupt_file.write_text("{'invalid_json_missing_brace': 12345, ", encoding="utf-8")

    # Loading corrupted state must return None safely rather than raising uncaught exception
    loaded = task_manager.load_state("task_corrupted_test")
    assert loaded is None, "Corrupted JSON state must return None safely"
    print("  [PASS] Corrupted JSON state file safely detected and rejected without crashing.")

    # 2. Corrupted Schema (missing required keys in task state)
    invalid_schema_file = tasks_dir / "task_invalid_schema.json"
    invalid_schema_file.write_text(json.dumps({"bogus_key": "no_plan_or_id"}), encoding="utf-8")

    loaded_invalid = task_manager.load_state("task_invalid_schema")
    assert loaded_invalid is None, "State with invalid schema must return None safely"
    print("  [PASS] Invalid state schema safely handled without exception.")

    # 3. Clean up test corrupted files
    if corrupt_file.exists():
        corrupt_file.unlink()
    if invalid_schema_file.exists():
        invalid_schema_file.unlink()

    print("============================================================\n")
    return True


if __name__ == "__main__":
    success = test_corrupted_state_handling()
    sys.exit(0 if success else 1)
