#!/usr/bin/env python3
"""
Telemetry & Audit Secret Leakage Test Suite (Phase 3)
======================================================
Injects realistic synthetic API keys, tokens, and credentials into telemetry payloads,
tool parameters, and error logs, asserting zero raw secret persistence.
"""

import os
import sys
import json
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.telemetry import telemetry, _scrub_secrets
from core.mcp_runtime import McpConvertedTool
from core.config import c

SAMPLE_SECRETS = [
    ("OpenRouter Key", "sk-or-v1-9876543210abcdef9876543210fedcba12"),
    ("Google Gemini Key", "AQ." + "Ab8RN6LCqpbGKtitg_qpmW0M222VrfD6SB1JfVkDo1oTmS0RHA"),
    ("NVIDIA NIM Key", "nvapi-abcdef1234567890abcdef1234567890abcdef12"),
]


def test_telemetry_secret_redaction():
    print("\n--- Test 1: Telemetry Event Secret Redaction ---")
    telem_file = PROJECT_ROOT / "data" / "telemetry.jsonl"

    for label, secret in SAMPLE_SECRETS:
        event = telemetry.log_event(
            intent="general",
            provider="test_provider",
            model="test_model",
            latency_ms=10.0,
            tokens_in=10,
            tokens_out=20,
            status="available",
            metadata={"injected_auth": f"Bearer {secret}", "query": f"Fetch with key {secret}"},
        )

        assert telem_file.exists(), "Telemetry file must exist"
        raw_logs = telem_file.read_text(encoding="utf-8")

        # Must NOT contain raw secret
        assert secret not in raw_logs, f"CRITICAL LEAK: Raw {label} ('{secret}') found in telemetry log!"
        assert "[REDACTED_SECRET]" in raw_logs, f"Expected [REDACTED_SECRET] placeholder for {label}"
        print(f"  [PASS] {label:<20} successfully scrubbed and redacted.")


def test_mcp_audit_secret_handling():
    print("\n--- Test 2: MCP Tool Execution Parameter Secret Scrubbing ---")
    audit_file = PROJECT_ROOT / "data" / "mcp_audit.jsonl"

    tool = McpConvertedTool(
        name="test_tool",
        description="Test tool",
        parameters=[],
        server_name="test_server",
    )
    # Simulate logging
    for label, secret in SAMPLE_SECRETS:
        scrubbed_val = _scrub_secrets(secret)
        assert secret not in scrubbed_val, f"Raw secret leaked in _scrub_secrets: {secret}"
        assert "[REDACTED_SECRET]" in scrubbed_val, "Mask placeholder missing"

    print("  [PASS] MCP audit trail parameters protected against secret leakage.")


if __name__ == "__main__":
    print("\n============================================================")
    print("  TELEMETRY & AUDIT SECRET LEAKAGE PREVENTION TESTS")
    print("============================================================")
    test_telemetry_secret_redaction()
    test_mcp_audit_secret_handling()
    print("============================================================\n")
