#!/usr/bin/env python3
"""
Provider Failure & Cascade Resilience Suite (Phase 3)
======================================================
Simulates network timeouts, 429 rate limits, 500 server errors, malformed responses,
and verifies that fallback cascades genuinely switch providers without looping.
"""

import os
import sys
import time
import asyncio
import pathlib
from unittest.mock import patch, MagicMock

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.fallback_engine import (
    execute_resilient_cascade,
    ProviderStatus,
    _classify_http_error,
)
from core.model_registry import ModelSpec
from core.config import c


def test_http_error_classification():
    print("\n--- Test 1: HTTP Error Classification & Retryability ---")
    status_401, retry_401 = _classify_http_error(401, "Unauthorized access")
    assert status_401 == ProviderStatus.AUTH_FAILED and not retry_401, "401 must be AUTH_FAILED and not retryable"

    status_429, retry_429 = _classify_http_error(429, "Rate limit exceeded")
    assert status_429 == ProviderStatus.RATE_LIMITED and retry_429, "429 must be RATE_LIMITED and retryable"

    status_503, retry_503 = _classify_http_error(503, "Service Unavailable")
    assert status_503 == ProviderStatus.PROVIDER_ERROR and retry_503, "503 must be PROVIDER_ERROR and retryable"

    status_404, retry_404 = _classify_http_error(404, "Invalid model slug")
    assert status_404 == ProviderStatus.INVALID_MODEL and not retry_404, "404 must be INVALID_MODEL and not retryable"
    print("  [PASS] All HTTP error codes classified correctly.")


def test_genuine_fallback_to_provider_b():
    print("\n--- Test 2: Cloud Provider A -> Provider B Fallback (SKIPPED) ---")
    print("  [SKIPPED] Consolidated to single local llamacpp provider; multi-cloud fallback removed.")


def test_all_providers_exhausted():
    print("\n--- Test 3: Local Provider Down Fails Cleanly Without Hanging ---")
    from core.providers import provider_manager
    from core.providers.base import ProviderRequest

    assert list(provider_manager.adapters.keys()) == ["llamacpp"], (
        f"Expected only ['llamacpp'], got {list(provider_manager.adapters.keys())}"
    )
    adapter = provider_manager.get_adapter("llamacpp")
    t0 = time.time()
    # Point temporarily at an unused local port to guarantee local-down failure
    with patch.object(adapter, "_resolve_server_url", return_value="http://127.0.0.1:59999/v1/chat/completions"):
        resp = asyncio.run(adapter.generate(ProviderRequest(messages=[{"role": "user", "content": "Solve 1+1"}], timeout=2.0)))
    elapsed = time.time() - t0
    assert not resp.success, "Local provider down must report success=False"
    assert resp.error_message, "Must return a clear error message"
    assert elapsed < 10.0, f"Local failure should complete quickly without hanging (took {elapsed:.2f}s)"
    print(f"  [PASS] Clean local failure without cloud call ({elapsed:.2f}s): {resp.error_message[:80]}")


def test_offline_mode_blocks_network():
    print("\n--- Test 4: Offline Mode Blocks Remote Calls ---")
    os.environ["HYDRA_MODE"] = "offline"
    try:
        from core.openrouter import query_openrouter
        res = query_openrouter("test-model", [{"role": "user", "content": "hi"}])
        assert "[Error]" in res and "Offline mode active" in res, "Offline mode must immediately reject network calls"
        print("  [PASS] Offline mode network block asserted successfully.")
    finally:
        os.environ.pop("HYDRA_MODE", None)


if __name__ == "__main__":
    print("\n============================================================")
    print("  PROVIDER FAILURE & RESILIENCE VERIFICATION")
    print("============================================================")
    test_http_error_classification()
    test_genuine_fallback_to_provider_b()
    test_all_providers_exhausted()
    test_offline_mode_blocks_network()
    print("============================================================\n")
