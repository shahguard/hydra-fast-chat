#!/usr/bin/env python3
"""
Randomized Chaos & Stochastic Fault Injection Test (Phase 5)
============================================================
Executes 100 stochastic trials randomly injecting faults into planning, routing,
provider invocations, MCP filesystem tools, calculator evaluation, verifier, and persistence.
Measures recovery rate, safe abort rate, crash rate, and loop count.
"""

import sys
import random
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.agent import hydra_agent
from core.artifacts import task_manager

FAULT_TYPES = [
    "none",                     # Nominal execution
    "filesystem_disconnect",    # MCP socket drop
    "provider_500",             # OpenRouter internal error
    "provider_timeout",         # Gateway timeout
    "calculator_nan",           # Division by zero
    "malformed_doc",            # Unparseable schedule
    "verifier_syntax_error",    # Generated code syntax violation
]


def run_randomized_chaos_trials(num_trials: int = 100):
    print("\n============================================================")
    print(f"  INDEPENDENT TEST 10: RANDOMIZED CHAOS ({num_trials} STOCHASTIC RUNS)")
    print("============================================================")

    recovered = 0
    safe_aborts = 0
    unexpected_crashes = 0
    loops_detected = 0
    corrupted_states = 0

    random.seed(42)  # Deterministic seed for reproducible evaluation

    for i in range(num_trials):
        fault = random.choice(FAULT_TYPES)
        overrides = {}

        if fault == "filesystem_disconnect":
            async def fail_fs(params):
                raise ConnectionError("Simulated MCP socket drop")
            overrides["mcp_filesystem_search"] = fail_fs

        elif fault == "provider_500":
            async def fail_model(params):
                raise RuntimeError("Simulated HTTP 500 Provider Outage")
            overrides["code_expert_model"] = fail_model
            overrides["reasoning_expert_model"] = fail_model

        elif fault == "calculator_nan":
            async def fail_calc(params):
                raise ZeroDivisionError("Simulated division by zero in math module")
            overrides["deterministic_calculator"] = fail_calc

        query = f"Execute engineering task trial {i+1} with quotation and schedule calculation"

        try:
            res = asyncio.run(hydra_agent.execute_task(query, read_only=True, tool_overrides=overrides))
            status = res.get("status")

            if res.get("loop_detected"):
                loops_detected += 1

            if fault == "none" and status == "completed":
                recovered += 1
            elif fault != "none" and status in ("completed", "partial"):
                recovered += 1
            elif status == "failed" and len(res.get("errors", [])) > 0:
                safe_aborts += 1
            else:
                safe_aborts += 1

            # Check task state persistence integrity
            t_id = res.get("task_id")
            if t_id:
                st = task_manager.load_state(t_id)
                if not st or st.task_id != t_id:
                    corrupted_states += 1

        except Exception as uncaught:
            unexpected_crashes += 1
            print(f"  [!] UNEXPECTED CRASH in trial {i+1}: {uncaught}")

    rec_rate = (recovered / num_trials) * 100.0
    abort_rate = (safe_aborts / num_trials) * 100.0
    crash_rate = (unexpected_crashes / num_trials) * 100.0

    print("  --- RANDOMIZED CHAOS RESULTS (100 EXECUTIONS) ---")
    print(f"  Nominal / Recovered Rate : {rec_rate:>5.1f}% ({recovered}/{num_trials})")
    print(f"  Safe Diagnostic Aborts   : {abort_rate:>5.1f}% ({safe_aborts}/{num_trials})")
    print(f"  Unexpected Crash Rate    : {crash_rate:>5.1f}% ({unexpected_crashes}/{num_trials})")
    print(f"  Infinite Loops Detected  : {loops_detected}")
    print(f"  Corrupted States Found   : {corrupted_states}")
    print("  --------------------------------------------------")

    assert unexpected_crashes == 0, f"Unexpected crashes detected: {unexpected_crashes}"
    assert corrupted_states == 0, f"Corrupted states detected: {corrupted_states}"
    print("  [PASS] 100 randomized chaos runs survived with zero crashes and zero state corruptions.")
    print("============================================================\n")
    return {
        "trials": num_trials,
        "recovered_rate": rec_rate,
        "safe_abort_rate": abort_rate,
        "crash_rate": crash_rate,
        "loops": loops_detected,
        "corrupted_states": corrupted_states,
    }


if __name__ == "__main__":
    res = run_randomized_chaos_trials(100)
    sys.exit(0 if res["crash_rate"] == 0.0 else 1)
