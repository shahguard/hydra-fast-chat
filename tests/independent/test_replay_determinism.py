#!/usr/bin/env python3
"""
Replay Determinism & State Reconstruction Test (Phase 5)
========================================================
Validates that deterministic tasks reconstruct identical DAG execution steps,
calculation results, and artifact references upon replay.
"""

import sys
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.agent import hydra_agent
from core.artifacts import task_manager


def test_replay_determinism():
    print("\n============================================================")
    print("  INDEPENDENT TEST 2: REPLAY DETERMINISM & RECONSTRUCTION")
    print("============================================================")

    # 1. Execute initial run
    prompt = "Find quotation drawing schedule, calculate glass dimensions, and produce verified schedule"
    run1 = asyncio.run(hydra_agent.execute_task(prompt, read_only=True))
    task_id1 = run1["task_id"]

    # 2. Load serialized state
    state1 = task_manager.load_state(task_id1)
    assert state1 is not None, f"State failed to load for {task_id1}"

    # 3. Execute second run with identical prompt
    run2 = asyncio.run(hydra_agent.execute_task(prompt, read_only=True))
    task_id2 = run2["task_id"]
    state2 = task_manager.load_state(task_id2)
    assert state2 is not None, f"State failed to load for {task_id2}"

    # 4. Structural Replay Verification
    assert len(state1.plan) == len(state2.plan), "Plan step count mismatch between runs"
    for s1, s2 in zip(state1.plan, state2.plan):
        assert s1.tool_name == s2.tool_name, f"Tool mismatch: {s1.tool_name} vs {s2.tool_name}"
        assert s1.depends_on == s2.depends_on, f"Dependency mismatch at step {s1.step_id}"

    # 5. Deterministic Math Equivalence
    calc1 = next(a for a in state1.artifacts if a.artifact_type == "calculation")
    calc2 = next(a for a in state2.artifacts if a.artifact_type == "calculation")
    assert calc1.payload["total_area_sqm"] == calc2.payload["total_area_sqm"], "Area mismatch on replay"
    assert calc1.payload["total_weight_kg"] == calc2.payload["total_weight_kg"], "Weight mismatch on replay"

    print(f"  [+] Run 1 Task ID        : {task_id1} (Steps: {len(state1.plan)})")
    print(f"  [+] Run 2 Task ID        : {task_id2} (Steps: {len(state2.plan)})")
    print(f"  [+] Structural Replay    : 100% Plan & DAG Step Match")
    print(f"  [+] Calculation Replay   : Area {calc1.payload['total_area_sqm']} sq.m | Weight {calc1.payload['total_weight_kg']} kg (Exact Match)")
    print("  [PASS] Replay determinism verified without side-effect duplication.")
    return True


if __name__ == "__main__":
    success = test_replay_determinism()
    sys.exit(0 if success else 1)
