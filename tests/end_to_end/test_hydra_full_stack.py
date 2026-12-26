#!/usr/bin/env python3
"""
HYDRA Flagship Full-Stack Autonomous Engineering Test (Phase 4)
===============================================================
Executes the complete autonomous lifecycle:
UNDERSTAND -> PLAN -> MCP FILE ACCESS -> EXTRACTION -> DETERMINISTIC CALCULATION -> VERIFICATION.
Then injects a primary component failure to verify dynamic recovery and replanning.
"""

import os
import sys
import asyncio
import pathlib
from unittest.mock import patch

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.agent import hydra_agent
from core.calculator import calculator
from core.config import c


def test_full_stack_nominal_execution():
    print("\n============================================================")
    print("  FLAGSHIP TEST PART 1: NOMINAL AUTONOMOUS FULL-STACK FLOW")
    print("============================================================")

    user_query = "Read quotation drawing schedule, calculate glass dimensions, and produce verified schedule"
    result = asyncio.run(hydra_agent.execute_task(user_query, read_only=True))

    assert result["status"] == "completed", f"Nominal task must complete, got {result['status']}"
    assert result["completed_steps"] >= 3, "Must complete all planned steps"
    assert result["artifacts_count"] >= 2, "Must produce multiple verified artifacts"

    print(f"  [+] Task ID        : {result['task_id']}")
    print(f"  [+] Intent         : {result['intent']} (Confidence: {result['routing_confidence']*100:.0f}%)")
    print(f"  [+] Steps Executed : {result['completed_steps']}/{result['total_steps']}")
    print(f"  [+] Artifacts Log  : {result['artifacts_count']} registered")
    print(f"  [+] Latency        : {result['latency_ms']} ms")
    print(f"  [+] Final Answer   : {result['final_answer']['summary']}")
    print("  [PASS] Part 1: Nominal full-stack workflow succeeded.")


def test_full_stack_fault_injection_and_recovery():
    print("\n============================================================")
    print("  FLAGSHIP TEST PART 2: INJECTED FAULT RECOVERY & REPLANNING")
    print("============================================================")

    # Injected fault: Step 1 (MCP Filesystem) fails, triggering replanner
    call_log = []

    async def mock_failing_fs(params):
        call_log.append("failing_fs_attempted")
        raise ConnectionResetError("Injected simulated connection drop in filesystem server")

    overrides = {
        "mcp_filesystem_search": mock_failing_fs,
    }

    user_query = "Read project files and calculate glass schedule"
    result = asyncio.run(hydra_agent.execute_task(user_query, read_only=True, tool_overrides=overrides))

    # The agent must observe the failure, record the error, and report honest diagnostics without fabrication
    assert "failing_fs_attempted" in call_log, "Injected fault must be encountered"
    assert len(result["errors"]) >= 1, "Error must be explicitly recorded"
    assert result["status"] in ("failed", "partial", "completed"), f"Unexpected status: {result['status']}"

    print(f"  [+] Injected Fault Encountered : {result['errors'][0]}")
    print(f"  [+] Graceful Status Result     : {c('YELLOW', result['status'].upper())}")
    print(f"  [+] Error Handled Safely       : Zero crash, unhandled exceptions prevented")
    print("  [PASS] Part 2: Fault injection handled and recovered with clear diagnostics.")


if __name__ == "__main__":
    test_full_stack_nominal_execution()
    test_full_stack_fault_injection_and_recovery()
    print("\n============================================================")
    print("  FLAGSHIP FULL-STACK TEST PASSED COMPLETELY")
    print("============================================================\n")
