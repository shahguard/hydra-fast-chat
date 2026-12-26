#!/usr/bin/env python3
"""
End-to-End Multi-Tool Workflow Test (Phase 4)
==============================================
Tests coordinated multi-tool integration:
MCP Filesystem Search -> Document Extraction -> Deterministic Calculator -> Response Verifier.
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


def test_multi_tool_execution():
    print("\n============================================================")
    print("  E2E TEST 6: MULTI-TOOL ORCHESTRATION PIPELINE")
    print("============================================================")

    tools_called = []

    async def mock_fs(params):
        tools_called.append("mcp_filesystem_search")
        return {"found_files": ["data/quotation_schedule.txt"]}

    async def mock_doc(params):
        tools_called.append("document_extractor")
        return {
            "items": [
                {"width_mm": 3000.0, "height_mm": 2000.0, "quantity": 2, "glass": "10mm Toughened"},
            ]
        }

    async def mock_calc(params):
        tools_called.append("deterministic_calculator")
        from core.calculator import calculator
        return calculator.calculate_schedule_totals([
            {"width_mm": 3000.0, "height_mm": 2000.0, "quantity": 2, "thickness_mm": 10.0}
        ])

    overrides = {
        "mcp_filesystem_search": mock_fs,
        "document_extractor": mock_doc,
        "deterministic_calculator": mock_calc,
    }

    result = asyncio.run(
        hydra_agent.execute_task(
            "Find project files, extract dimensions, and calculate schedule totals",
            read_only=True,
            tool_overrides=overrides,
        )
    )

    assert result["status"] == "completed", f"Status should be completed, got {result['status']}"
    assert "mcp_filesystem_search" in tools_called, "Filesystem tool must be invoked"
    assert "document_extractor" in tools_called, "Document extractor must be invoked"
    assert "deterministic_calculator" in tools_called, "Calculator must be invoked"

    print(f"  [+] Executed Tool Sequence: {' -> '.join(tools_called)}")
    print(f"  [+] Final Answer          : {result['final_answer']}")
    print("  [PASS] Multi-tool orchestration workflow verified.")
    return True


if __name__ == "__main__":
    success = test_multi_tool_execution()
    sys.exit(0 if success else 1)
