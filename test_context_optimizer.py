#!/usr/bin/env python3
"""
Integration tests for the HYDRA Context Optimizer (AST Skeleton Map).
Verifies:
  1. Non-code seeds do NOT get skeleton enrichment (anti-keyword filtering)
  2. Code seeds DO get skeleton enrichment
  3. Skeleton format is valid XML-tagged and compact
  4. Error handling degrades gracefully
  5. Dry-run pipeline still works after integration
"""

import sys
import pathlib

sys.path.insert(0, ".")

PASS = 0
FAIL = 0


def check(name: str, condition: bool, detail: str = ""):
    global PASS, FAIL
    if condition:
        print(f"  [PASS] {name}")
        PASS += 1
    else:
        print(f"  [FAIL] {name}  -- {detail}")
        FAIL += 1


def main():
    global PASS, FAIL

    print("=" * 60)
    print("  HYDRA Context Optimizer — Integration Tests")
    print("=" * 60)
    print()

    # ── Imports ──
    print("[Setup] Importing data_distiller...")
    from core.data_distiller import _build_reasoning_prompt, _get_codebase_skeleton
    from core.context_optimizer import get_codebase_context, build_skeleton_map, format_skeleton_map
    print()

    # ── Test 1: Math/proof seeds should NOT get skeleton ──
    print("[Test Group 1] Anti-keyword filtering (math/proof seeds)")
    test_cases_no_skel = [
        ("CLT", "Derive the CLT using characteristic functions"),
        ("Quadratic Reciprocity", "Prove the Quadratic Reciprocity Law using Gauss Lemma"),
        ("Prime Number Theorem", "Derive the prime number theorem using analytic methods"),
        ("Fibonacci", "Derive the closed-form expression for the nth Fibonacci number"),
        ("AES-GCM", "Explain how AES-GCM authenticated encryption works at the byte level"),
        ("Elliptic Curve", "Describe the mathematical foundations of elliptic curve cryptography"),
        ("Expectation-Maximization", "Derive the Expectation-Maximization algorithm for a GMM"),
        ("Diffusion Models", "Explain how diffusion models generate images by reversing a forward noising process"),
        ("TCP Congestion", "Design a TCP congestion control algorithm that combines BBR with CUBIC"),
    ]

    for label, seed in test_cases_no_skel:
        prompt = _build_reasoning_prompt(seed)
        has_skel = "PROJECT CODEBASE SKELETON" in prompt
        check(f"  {label}: skeleton suppressed", not has_skel,
              f"Got skeleton in: {seed[:60]}...")

    print()

    # ── Test 2: Code seeds SHOULD get skeleton ──
    print("[Test Group 2] Code seeds get skeleton enrichment")
    test_cases_has_skel = [
        ("Lock-free HashMap", "Implement a lock-free concurrent hash map in Rust using hazard pointers"),
        ("IPv6 Parser", "Synthesize a minimal IPv6 packet parser in C that handles extension headers"),
        ("Consensus Protocol", "Implement a distributed consensus protocol in Go that tolerates Byzantine faults"),
    ]

    for label, seed in test_cases_has_skel:
        prompt = _build_reasoning_prompt(seed)
        has_skel = "PROJECT CODEBASE SKELETON" in prompt
        check(f"  {label}: skeleton injected", has_skel,
              f"No skeleton in: {seed[:60]}...")

    print()

    # ── Test 3: Skeleton format and size ──
    print("[Test Group 3] Skeleton map format validation")
    skel = _get_codebase_skeleton()

    check("  XML tag present", "<code_skeleton_map>" in skel)
    check("  File entries present", "[FILE]" in skel)
    check(f"  Size efficient ({len(skel)} < 6000 chars)", len(skel) < 6000,
          f"Skeleton too large: {len(skel)} chars")

    # ── Test 4: Error handling ──
    print()
    print("[Test Group 4] Graceful error handling")
    bad_dir = get_codebase_context(target_dir="/nonexistent/dir")
    # Should return a valid XML structure, not throw
    check("  Bad directory returns valid XML", "<code_skeleton_map>" in bad_dir,
          f"Got: {bad_dir[:100]}")

    # Bad character handling in source files
    skeleton_map = build_skeleton_map(".")
    has_meta = "_meta" in skeleton_map
    check("  Build with current dir has metadata", has_meta)
    if has_meta:
        meta = skeleton_map["_meta"]
        check(f"  Files scanned: {meta.get('files_scanned', 0)} > 0",
              meta.get("files_scanned", 0) > 0)

    # Tokens estimation
    token_count = __import__("core.context_optimizer", fromlist=["estimate_tokens"]).estimate_tokens(skel)
    check(f"  Token estimate: {token_count} (reasonable)", token_count > 0 and token_count < 2000,
          f"Token count: {token_count}")

    # Compression ratio
    total_raw = sum(
        p.stat().st_size for p in pathlib.Path("core").rglob("*.py")
        if "__pycache__" not in str(p)
    )
    ratio = __import__("core.context_optimizer", fromlist=["compression_ratio"]).compression_ratio(
        total_raw, len(skel)
    )
    check(f"  Compression ratio: {ratio}x", ratio > 5.0,
          f"Compression ratio too low: {ratio}x")

    # ── Test 5: Full pipeline dry-run ──
    print()
    print("[Test Group 5] Full pipeline dry-run")
    import subprocess
    result = subprocess.run(
        [sys.executable, "run_data_generation.py", "--dry-run"],
        capture_output=True, text=True, timeout=30,
    )
    dry_ok = result.returncode == 0
    check(f"  Dry-run exit code {result.returncode}", dry_ok,
          f"stderr: {result.stderr[:200]}")
    check("  Dry-run prints 'All module imports OK'",
          "All module imports OK" in result.stdout)
    check("  Dry-run prints 'pipeline structure valid'",
          "pipeline structure valid" in result.stdout)

    # ── Summary ──
    print()
    print("=" * 60)
    total = PASS + FAIL
    if FAIL == 0:
        print(f"  ALL {total}/{total} TESTS PASSED")
    else:
        print(f"  {PASS}/{total} PASSED, {FAIL}/{total} FAILED")
    print("=" * 60)

    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())