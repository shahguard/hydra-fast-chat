#!/usr/bin/env python3
"""
Output Validation & Verifier Fuzzing Suite (Phase 3)
=====================================================
Tests multi-stage semantic and syntactic response verification against invalid Python AST,
malformed JSON schemas, truncated math solutions, and raw error payloads.
"""

import os
import sys
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.verifier import ResponseVerifier, VerificationResult
from core.config import c


def test_code_output_verification():
    print("\n--- Test 1: Code Syntax Verification (ast.parse) ---")

    # 1. Valid Python code
    valid_code = "```python\ndef calculate_fib(n: int) -> int:\n    return n if n <= 1 else calculate_fib(n-1) + calculate_fib(n-2)\n```"
    res1 = ResponseVerifier.verify_python_code(valid_code)
    assert res1.is_valid, "Valid python code block must pass syntax verification"
    print("  [PASS] Valid code syntax accepted.")

    # 2. Invalid Python syntax
    invalid_code = "```python\ndef broken_function(a, b\n    print('missing paren')\n```"
    res2 = ResponseVerifier.verify_python_code(invalid_code)
    assert not res2.is_valid, "Invalid python syntax must be rejected"
    assert "Syntax error" in res2.error_message, "Must identify syntax error"
    print("  [PASS] Malformed code syntax rejected.")


def test_json_output_verification():
    print("\n--- Test 2: JSON Schema & Required Key Verification ---")

    # 1. Valid JSON with required keys
    valid_json = '```json\n{"project": "Site Alpha", "items": [{"width": 2400, "height": 1200}], "status": "ok"}\n```'
    res1 = ResponseVerifier.verify_json(valid_json, required_keys=["project", "items"])
    assert res1.is_valid, "Valid JSON with all required keys must pass"
    print("  [PASS] Valid JSON schema accepted.")

    # 2. Missing required keys
    res2 = ResponseVerifier.verify_json(valid_json, required_keys=["project", "missing_key"])
    assert not res2.is_valid, "JSON missing required keys must fail"
    assert "missing_key" in res2.error_message, "Must indicate missing key"
    print("  [PASS] JSON missing required keys rejected.")


def test_error_and_empty_payload_rejection():
    print("\n--- Test 3: Raw Error & Empty String Rejections ---")

    err_payloads = [
        "",
        "    ",
        "[Error] 500 Internal Server Error",
        "HTTP Error 429: Too Many Requests",
        "abc",  # Too short
    ]

    for p in err_payloads:
        res = ResponseVerifier.verify_general(p)
        assert not res.is_valid, f"Must reject unhandled error or empty payload: '{p}'"
        print(f"  [PASS] Rejected: {p[:30]:<30} -> {res.error_message}")


if __name__ == "__main__":
    print("\n============================================================")
    print("  OUTPUT VALIDATION & VERIFIER TEST SUITE")
    print("============================================================")
    test_code_output_verification()
    test_json_output_verification()
    test_error_and_empty_payload_rejection()
    print("============================================================\n")
