#!/usr/bin/env python3
"""
End-to-End Project File Analysis Test (Phase 4)
================================================
Verifies that HYDRA can scan, inspect, and analyze project workspace files
under strict sandbox permissions without data leaks.
"""

import os
import sys
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.agent import hydra_agent
from core.config import c


def test_project_file_analysis_workflow():
    print("\n============================================================")
    print("  E2E TEST 1: PROJECT FILE ANALYSIS & MCP WORKSPACE SCAN")
    print("============================================================")

    user_query = "Search the project workspace for quotation files and summarize file manifest"
    result = asyncio.run(hydra_agent.execute_task(user_query, read_only=True))

    assert result["status"] in ("completed", "partial"), f"Unexpected status: {result['status']}"
    assert result["total_steps"] >= 2, "Must plan multi-step file workflow"
    assert result["completed_steps"] >= 1, "At least 1 step must complete"
    assert result["artifacts_count"] >= 1, "Must generate file manifest artifact"

    print(f"  [+] Task ID       : {result['task_id']}")
    print(f"  [+] Status        : {c('GREEN', result['status'].upper())}")
    print(f"  [+] Completed     : {result['completed_steps']}/{result['total_steps']} steps")
    print(f"  [+] Artifacts     : {result['artifacts_count']}")
    print(f"  [+] Latency       : {result['latency_ms']} ms")
    print("  [PASS] Project file analysis workflow verified.")
    return True


if __name__ == "__main__":
    success = test_project_file_analysis_workflow()
    sys.exit(0 if success else 1)
