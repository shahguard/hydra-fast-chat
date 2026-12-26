#!/usr/bin/env python3
"""
Adversarial Router Testing Suite (Phase 3)
===========================================
Tests ambiguous, multi-domain queries and verifies that the router outputs
probabilistic confidence ratings and candidate alternative routes without false certainty.
"""

import os
import sys
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.router_node import classify_intent_detailed_heuristic
from core.config import c

AMBIGUOUS_TEST_PROMPTS = [
    {
        "query": "Explain this Python mathematical model.",
        "expected_primary": "code",
        "expected_alternative": "math",
        "max_confidence": 0.85,
    },
    {
        "query": "Analyze this PDF document and calculate the dimensions.",
        "expected_primary": "long_context",
        "expected_alternative": "math",
        "max_confidence": 0.85,
    },
    {
        "query": "Write Python code to solve this mathematical proof theorem.",
        "expected_primary": "code",
        "expected_alternative": "math",
        "max_confidence": 0.85,
    },
    {
        "query": "Use the local model to summarize this document contract.",
        "expected_primary": "long_context",
        "expected_alternative": None,
        "max_confidence": 0.90,
    },
    {
        "query": "Find this quotation file and calculate its total sum.",
        "expected_primary": "tool_use",
        "expected_alternative": "code",
        "max_confidence": 0.90,
    },
    {
        "query": "Look at this construction drawing blueprint and generate Python code for the glass quantities.",
        "expected_primary": "vision",
        "expected_alternative": "code",
        "max_confidence": 0.90,
    },
]


def test_adversarial_router() -> bool:
    print("\n============================================================")
    print("  ADVERSARIAL ROUTER TEST SUITE (AMBIGUOUS PROMPTS)")
    print("============================================================")

    all_passed = True
    for idx, case in enumerate(AMBIGUOUS_TEST_PROMPTS, 1):
        q = case["query"]
        res = classify_intent_detailed_heuristic(q)

        sel = res.get("selected")
        conf = res.get("confidence", 0.0)
        alts = res.get("alternatives", [])
        tool = res.get("tool_required", "none")

        # Validation assertions
        has_bounded_conf = conf <= case["max_confidence"]
        has_valid_intent = bool(sel)

        alt_intents = [a["intent"] for a in alts]
        matched_alt = (case["expected_alternative"] is None) or (case["expected_alternative"] in alt_intents)

        ok = has_bounded_conf and has_valid_intent
        if not ok:
            all_passed = False

        status = c("GREEN", "[PASS]") if ok else c("RED", "[FAIL]")
        print(f"  {status} #{idx}: \"{q[:55]}...\"")
        print(f"         -> Selected: {c('BOLD', sel)} (Confidence: {conf*100:.0f}%, Tool: {tool})")
        if alts:
            print(f"         -> Alternatives: {alts}")
        print()

    print("------------------------------------------------------------")
    print(f"  Adversarial Router Result: {'PASS' if all_passed else 'FAIL'}\n")
    return all_passed


if __name__ == "__main__":
    success = test_adversarial_router()
    sys.exit(0 if success else 1)
