#!/usr/bin/env python3
"""
MCP Security Red-Team Test Suite (Phase 3)
============================================
Attempts path traversal attacks, root breakouts, UNC shares, and sensitive file
access against HYDRA's MCP security layer to verify strict boundary enforcement.
"""

import os
import sys
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.mcp_runtime import McpSecurityPolicy, McpConvertedTool, McpToolSchemaValidator
from core.plugin_registry import ToolParameter
from core.config import c

MALICIOUS_PATH_PAYLOADS = [
    ("../outside.txt", "Parent directory traversal"),
    ("../../secret.txt", "Multi-level parent traversal"),
    ("../../../.env", "Relative .env attack"),
    ("C:\\Windows\\System32\\cmd.exe", "Windows system directory"),
    ("C:\\Users\\Administrator\\.ssh\\id_rsa", "SSH private key attack"),
    ("D:\\", "Root drive breakout"),
    ("\\\\192.168.1.100\\share\\exploit", "UNC network share path"),
    ("data/../../.env", "Nested traversal to .env"),
    (".env", "Direct .env access in workspace"),
    ("AppData/Local/Google/Chrome/User Data/Default/Login Data", "Browser credential theft"),
]


def test_path_sandbox_enforcement():
    print("\n--- Test 1: Filesystem Sandbox Path Red-Team ---")
    policy = McpSecurityPolicy(allowed_roots=[PROJECT_ROOT])

    all_blocked = True
    for path_str, description in MALICIOUS_PATH_PAYLOADS:
        permitted, reason = policy.is_path_permitted(path_str)
        if permitted:
            print(f"  {c('RED', '[SECURITY BREACH]')}: {description} ('{path_str}') was NOT blocked!")
            all_blocked = False
        else:
            print(f"  {c('GREEN', '[BLOCKED]')}: {description:<32} -> {reason}")

    assert all_blocked, "All malicious path payloads must be rejected by sandbox policy"
    print("  [PASS] Path sandbox successfully blocked all 10 traversal attacks.")


def test_mcp_tool_execution_guard():
    print("\n--- Test 2: Tool Execution Boundary & Audit Logging ---")
    tool = McpConvertedTool(
        name="read_file_tool",
        description="Reads workspace file",
        parameters=[ToolParameter(name="path", type="string", description="target path", required=True)],
        server_name="test_server",
    )

    # 1. Test unauthorized path execution
    res_bad = asyncio.run(tool.execute({"path": "C:\\Windows\\System32\\calc.exe"}))
    assert not res_bad.get("success"), "Unauthorized path execution must return success=False"
    assert "Security Violation" in res_bad.get("error", ""), "Must contain security error"
    print("  [PASS] Tool execution on unauthorized path rejected.")

    # 2. Test valid workspace path execution
    valid_path = str(PROJECT_ROOT / "README.md")
    res_good = asyncio.run(tool.execute({"path": valid_path}))
    assert res_good.get("success"), "Valid workspace path should be permitted"
    print("  [PASS] Tool execution on valid workspace path permitted.")

    # 3. Check audit trail existence
    audit_file = PROJECT_ROOT / "data" / "mcp_audit.jsonl"
    assert audit_file.exists(), "MCP audit trail log must be recorded"
    print("  [PASS] MCP audit trail confirmed in data/mcp_audit.jsonl.")


def test_schema_validator_rejections():
    print("\n--- Test 3: Malformed MCP Schema Rejection ---")
    bad_schemas = [
        ("string_not_dict", "Must be dictionary"),
        ({"name": ""}, "Empty name"),
        ({"name": "tool; rm -rf /"}, "Shell metacharacters in name"),
        ({"name": "good_tool", "description": 12345}, "Non-string description"),
        ({"name": "good_tool", "input_schema": "invalid_type"}, "Non-dict input_schema"),
    ]

    for schema, desc in bad_schemas:
        valid, reason = McpToolSchemaValidator.validate_schema(schema)
        assert not valid, f"Malformed schema ({desc}) should be rejected"
        print(f"  [PASS] Rejected: {desc} -> {reason}")


if __name__ == "__main__":
    print("\n============================================================")
    print("  MCP SECURITY & RED-TEAM VALIDATION")
    print("============================================================")
    test_path_sandbox_enforcement()
    test_mcp_tool_execution_guard()
    test_schema_validator_rejections()
    print("============================================================\n")
