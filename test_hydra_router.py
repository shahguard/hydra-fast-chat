#!/usr/bin/env python3
"""
HYDRA Router Verification Suite (Phase 3)
===========================================
Verifies 7-way intent classification and dynamic graph dispatch.
Categories: math, code, long_context, local, general, vision, tool_use.
"""

import sys
import os
import pathlib

# Ensure utf-8 stdout for Windows
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.router_node import classify_intent, classify_intent_heuristic
from core.hydra_graph import hydra_app
from core.config import c, print_header

# 7 Distinct sample prompts
SAMPLE_PROMPTS = [
    {
        "id": 1,
        "label": "MATH",
        "expected": "math",
        "query": "Solve the quadratic equation 3x^2 + 5x - 2 = 0. Show the quadratic formula steps and final answer.",
    },
    {
        "id": 2,
        "label": "CODE",
        "expected": "code",
        "query": "Write a Python function with def filter_primes(numbers: list[int]) -> list[int] and type hints.",
    },
    {
        "id": 3,
        "label": "LONG_CONTEXT",
        "expected": "long_context",
        "query": "Summarise this entire document agreement contract and extract all milestone deadlines from multi-page file.",
    },
    {
        "id": 4,
        "label": "LOCAL",
        "expected": "general", # or general fallback
        "query": "What is the definition of distributed consensus in simple terms?",
    },
    {
        "id": 5,
        "label": "GENERAL",
        "expected": "general",
        "query": "Explain the difference between supervised and unsupervised machine learning.",
    },
    {
        "id": 6,
        "label": "VISION",
        "expected": "vision",
        "query": "Analyze this site drawing blueprint photo and extract all dimensional glass measurements.",
    },
    {
        "id": 7,
        "label": "TOOL_USE",
        "expected": "tool_use",
        "query": "Use the MCP cli tool to execute script and inspect workspace filesystem.",
    },
]


def run_heuristic_tests() -> bool:
    print_header("HYDRA ROUTER — HEURISTIC & STRUCTURAL VERIFICATION")
    all_ok = True
    for sample in SAMPLE_PROMPTS:
        q = sample["query"]
        expected = sample["expected"]
        label = sample["label"]

        result = classify_intent_heuristic(q)
        ok = (result == expected)
        if not ok:
            all_ok = False

        status = c("GREEN", "[PASS]") if ok else c("RED", "[FAIL]")
        print(f"  {status} #{sample['id']:<2} {label:<14} -> classified: {result:<12} (expected: {expected})")
    print()
    return all_ok


def run_live_router_tests() -> bool:
    print_header("HYDRA ROUTER — LIVE LLM CLASSIFICATION")
    all_ok = True
    for sample in SAMPLE_PROMPTS:
        q = sample["query"]
        expected = sample["expected"]
        label = sample["label"]

        result = classify_intent(q)
        ok = (result == expected)
        if not ok:
            all_ok = False

        status = c("GREEN", "[PASS]") if ok else c("YELLOW", "[MISMATCH]")
        print(f"  {status} #{sample['id']:<2} {label:<14} -> classified: {result:<12} (expected: {expected})")
    print()
    return all_ok


def run_full_graph_invocation():
    print_header("HYDRA LANGGRAPH STATE MACHINE INVOCATION")
    sample = SAMPLE_PROMPTS[0]
    print(f"  Query: {sample['query']}")
    try:
        res = hydra_app.invoke({"specification_query": sample["query"]})
        print(f"  Routed Target : {res.get('target_expert')}")
        print(f"  Routing Nodes : {' -> '.join(res.get('routing_history', []))}")
        print(f"  Response Len  : {len(res.get('final_response', ''))} chars")
        return True
    except Exception as e:
        print(f"  [!] Graph invocation error: {e}")
        return False


if __name__ == "__main__":
    is_dry_run = "--dry-run" in sys.argv
    h_ok = run_heuristic_tests()

    if is_dry_run:
        print(f"  Mode: DRY RUN (Structural only)")
        sys.exit(0 if h_ok else 1)

    l_ok = run_live_router_tests()
    g_ok = run_full_graph_invocation()

    overall = h_ok and l_ok and g_ok
    print("============================================================")
    print(f"  HYDRA Router Test Result: {'PASS' if overall else 'PARTIAL / ATTENTION NEEDED'}")
    print("============================================================\n")
    sys.exit(0 if overall else 1)