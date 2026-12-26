#!/usr/bin/env python3
"""
Independent Black-Box CLI Test Suite (Phase 5)
==============================================
Tests HYDRA exclusively through its public command-line interface:
`python hydra.py plan`, `run`, `trace`, `replay`, `benchmark`.
"""

import sys
import json
import pathlib
import subprocess

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
HYDRA_CLI = PROJECT_ROOT / "hydra.py"


def test_cli_blackbox_commands():
    print("\n============================================================")
    print("  INDEPENDENT TEST 1: BLACK-BOX CLI COMMAND INTERACTION")
    print("============================================================")

    py_exe = sys.executable

    # 1. Test `hydra.py plan`
    p_plan = subprocess.run([py_exe, str(HYDRA_CLI), "plan", "Calculate structural load of facade"], capture_output=True, text=True)
    assert p_plan.returncode == 0, f"Plan command failed: {p_plan.stderr}"
    assert "Structured Execution DAG" in p_plan.stdout, "Plan output missing DAG description"
    assert "Dry-run plan generated" in p_plan.stdout, "Must confirm zero execution"
    print("  [PASS] CLI: python hydra.py plan executed safely with zero execution.")

    # 2. Test `hydra.py run` (read-only)
    p_run = subprocess.run([py_exe, str(HYDRA_CLI), "run", "Calculate 1500 * 320", "--read-only"], capture_output=True, text=True)
    assert p_run.returncode == 0, f"Run command failed: {p_run.stderr}"
    assert "480000" in p_run.stdout, f"Missing expected 480000 in output: {p_run.stdout}"
    assert "Task ID" in p_run.stdout, "Must return Task ID"
    print("  [PASS] CLI: python hydra.py run completed with correct deterministic result.")

    # Extract task_id from stdout
    task_id = None
    for line in p_run.stdout.splitlines():
        if "Task ID" in line:
            task_id = line.split(":")[-1].strip()
            break

    assert task_id, "Failed to extract task ID from run output"

    # 3. Test `hydra.py trace <task_id>`
    p_trace = subprocess.run([py_exe, str(HYDRA_CLI), "trace", task_id], capture_output=True, text=True)
    assert p_trace.returncode == 0, f"Trace command failed: {p_trace.stderr}"
    assert task_id in p_trace.stdout, "Trace must display task ID"
    print(f"  [PASS] CLI: python hydra.py trace {task_id} loaded serialized state.")

    # 4. Test `hydra.py replay <task_id>`
    p_replay = subprocess.run([py_exe, str(HYDRA_CLI), "replay", task_id], capture_output=True, text=True)
    assert p_replay.returncode == 0, f"Replay command failed: {p_replay.stderr}"
    print(f"  [PASS] CLI: python hydra.py replay {task_id} replayed trace.")

    # 5. Test `hydra.py benchmark`
    p_bench = subprocess.run([py_exe, str(HYDRA_CLI), "benchmark"], capture_output=True, text=True)
    assert p_bench.returncode == 0, f"Benchmark failed: {p_bench.stderr}"
    assert "Routing accuracy:" in p_bench.stdout, "Benchmark must output metrics"
    print("  [PASS] CLI: python hydra.py benchmark reported metrics matrix.")

    print("============================================================\n")
    return True


if __name__ == "__main__":
    success = test_cli_blackbox_commands()
    sys.exit(0 if success else 1)
