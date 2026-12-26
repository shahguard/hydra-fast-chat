#!/usr/bin/env python3
"""
End-to-End Code Generation & Static AST Verification Test (Phase 4)
===================================================================
Tests pipeline: Code Request -> Model Generation -> AST Syntax Parsing -> Security Verification.
Ensures code is statically validated before acceptance.
"""

import os
import sys
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.agent import hydra_agent
from core.verifier import ResponseVerifier
from core.config import c


def test_code_generation_ast_verification():
    print("\n============================================================")
    print("  E2E TEST 5: CODE GENERATION & AST SYNTAX VERIFICATION")
    print("============================================================")

    # 1. Simulate agent code generation task with mock executor
    async def mock_code_gen(params):
        return (
            "```python\n"
            "def calculate_perimeter(width: float, height: float) -> float:\n"
            '    """Calculate rectangular perimeter."""\n'
            "    return 2.0 * (width + height)\n"
            "```"
        )

    result = asyncio.run(
        hydra_agent.execute_task(
            "Write a Python function to calculate rectangular perimeter",
            read_only=True,
            tool_overrides={"code_expert_model": mock_code_gen},
        )
    )

    assert result["status"] == "completed", f"Status should be completed, got {result['status']}"
    assert result["intent"] == "code", f"Intent should be code, got {result['intent']}"
    assert len(result["trace"]) >= 2, "Must contain code model and AST verifier steps"

    code_output = result["final_answer"]
    assert "def calculate_perimeter" in code_output, "Must contain generated function"

    # 2. Assert direct AST verification passes
    ast_check = ResponseVerifier.verify_python_code(code_output)
    assert ast_check.is_valid, f"AST verification failed: {ast_check.error_message}"

    print(f"  [+] Generated Code Verified with ast.parse:\n")
    print(code_output)
    print(f"\n  [PASS] Code generation and AST verification pipeline passed.")
    return True


if __name__ == "__main__":
    success = test_code_generation_ast_verification()
    sys.exit(0 if success else 1)
