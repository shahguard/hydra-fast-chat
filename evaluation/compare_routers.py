#!/usr/bin/env python3
"""
HYDRA Router A/B Benchmark & Comparative Evaluator (Phase 5.5)
=============================================================
Compares Router V1 (Heuristic Baseline) vs Router V2 (Semantic Hybrid Router)
across the Frozen Primary Holdout, Secondary Untouched Holdout, and Ambiguous Task Set.
"""

import sys
import json
import re
import pathlib
from typing import Dict, Any, List, Tuple

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.router_node import classify_intent_detailed_heuristic
from core.task_features import task_feature_extractor

VALID_DOMAINS = ["math", "code", "long_context", "local", "general", "vision", "tool_use"]


def router_v1_heuristic(query: str) -> str:
    """Legacy Router V1 pure keyword heuristic."""
    q = query.lower().strip()
    if re.match(r"^[\d\.\s\+\-\*\/\(\)\^\×\÷\%]+$", q) and any(op in q for op in "+-*/^×÷%"):
        return "math"
    if any(kw in q for kw in ["image", "photo", "picture", "drawing", "blueprint", "site measurement", "diagram", "screenshot"]):
        return "vision"
    if any(kw in q for kw in ["mcp", "tool", "run command", "terminal", "execute script", "cli tool", "agent tool", "find file", "search project"]):
        return "tool_use"

    code_score = sum(1 for kw in ["python", "function", "code", "programming", "algorithm", "class", "debug", "syntax", "refactor", "def ", "import ", "typescript", "rust"] if kw in q)
    math_score = sum(1 for kw in ["solve", "equation", "formula", "quadratic", "derivative", "integral", "calculate", "math", "algebra", "proof", "prove", "theorem", "gsm8k", "matrix", "how much", "how many", "total distance", "arithmetic", "geometry", "eval "] if kw in q)
    long_score = sum(1 for kw in ["document", "summary", "summarise", "extract from file", "contract", "agreement", "multi-page", "entire codebase", "long context", "pdf"] if kw in q)

    scores = [("code", code_score), ("math", math_score), ("long_context", long_score)]
    scores.sort(key=lambda x: x[1], reverse=True)

    if scores[0][1] > 0:
        return scores[0][0]
    return "general"


def router_v2_semantic(query: str) -> Dict[str, Any]:
    """Router V2 Hybrid Semantic + Structural Classifier."""
    return classify_intent_detailed_heuristic(query)


def evaluate_dataset(filepath: pathlib.Path, dataset_name: str):
    print("\n============================================================")
    print(f"  A/B BENCHMARK: {dataset_name.upper()} ({filepath.name})")
    print("============================================================")

    if not filepath.exists():
        print(f"  [!] File missing: {filepath}")
        return

    records = [json.loads(line) for line in filepath.read_text(encoding="utf-8").strip().splitlines() if line.strip()]
    total = len(records)

    v1_hits = 0
    v2_hits = 0
    v2_top2_hits = 0

    per_domain_stats = {
        d: {"v1_tp": 0, "v2_tp": 0, "v1_pred": 0, "v2_pred": 0, "total": 0}
        for d in VALID_DOMAINS
    }

    for rec in records:
        prompt = rec["prompt"]
        expected = rec.get("expected_domain") or rec.get("primary_domain")
        if not expected:
            continue

        per_domain_stats[expected]["total"] += 1

        # V1 evaluation
        p1 = router_v1_heuristic(prompt)
        per_domain_stats[p1]["v1_pred"] += 1
        if p1 == expected:
            v1_hits += 1
            per_domain_stats[expected]["v1_tp"] += 1

        # V2 evaluation
        res2 = router_v2_semantic(prompt)
        p2 = res2["selected"]
        per_domain_stats[p2]["v2_pred"] += 1
        if p2 == expected:
            v2_hits += 1
            per_domain_stats[expected]["v2_tp"] += 1

        # Check secondary intent coverage
        candidates = [p2] + res2.get("secondary_domains", [])
        if expected in candidates:
            v2_top2_hits += 1

    v1_acc = round((v1_hits / total) * 100, 1)
    v2_acc = round((v2_hits / total) * 100, 1)
    v2_top2_acc = round((v2_top2_hits / total) * 100, 1)

    print(f"  Overall V1 (Heuristic Baseline) Accuracy : {v1_acc:>5.1f}% ({v1_hits}/{total})")
    print(f"  Overall V2 (Semantic Hybrid) Accuracy    : {v2_acc:>5.1f}% ({v2_hits}/{total})  [+{round(v2_acc - v1_acc, 1)}%]")
    print(f"  Overall V2 Primary + Secondary Recall    : {v2_top2_acc:>5.1f}% ({v2_top2_hits}/{total})")
    print("\n  --- PER-DOMAIN F1 COMPARISON (V1 vs V2) ---")
    print("  Domain           | Total | V1 Rec   | V1 F1   | V2 Rec   | V2 F1   | F1 Delta")
    print("  --------------------------------------------------------------------------")

    for d in VALID_DOMAINS:
        st = per_domain_stats[d]
        tot = st["total"]
        if tot == 0:
            continue

        # V1 metrics
        v1_rec = (st["v1_tp"] / tot) if tot > 0 else 0.0
        v1_prec = (st["v1_tp"] / st["v1_pred"]) if st["v1_pred"] > 0 else 0.0
        v1_f1 = (2 * v1_prec * v1_rec / (v1_prec + v1_rec)) if (v1_prec + v1_rec) > 0 else 0.0

        # V2 metrics
        v2_rec = (st["v2_tp"] / tot) if tot > 0 else 0.0
        v2_prec = (st["v2_tp"] / st["v2_pred"]) if st["v2_pred"] > 0 else 0.0
        v2_f1 = (2 * v2_prec * v2_rec / (v2_prec + v2_rec)) if (v2_prec + v2_rec) > 0 else 0.0

        delta_f1 = round((v2_f1 - v1_f1) * 100, 1)
        sign = "+" if delta_f1 >= 0 else ""

        print(
            f"  {d:<16} | {tot:>5} | {v1_rec*100:>6.1f}% | {v1_f1*100:>5.1f}% | "
            f"{v2_rec*100:>6.1f}% | {v2_f1*100:>5.1f}% | {sign}{delta_f1:>5.1f}%"
        )
    print("============================================================\n")

    return {
        "dataset": dataset_name,
        "v1_accuracy": v1_acc,
        "v2_accuracy": v2_acc,
        "v2_top2_accuracy": v2_top2_acc,
        "delta": round(v2_acc - v1_acc, 1),
    }


def run_comparative_suite():
    p1 = PROJECT_ROOT / "evaluation" / "holdout" / "routing_holdout.jsonl"
    p2 = PROJECT_ROOT / "evaluation" / "holdout" / "routing_holdout_secondary.jsonl"
    p3 = PROJECT_ROOT / "evaluation" / "holdout" / "ambiguous_tasks.jsonl"

    r1 = evaluate_dataset(p1, "Primary Frozen Holdout (210 Samples)")
    r2 = evaluate_dataset(p2, "Secondary Untouched Holdout (210 Samples)")
    r3 = evaluate_dataset(p3, "Ambiguous Composite Tasks (100 Samples)")

    print("============================================================")
    print("  HYDRA ROUTER V1 vs V2 SUMMARY ACROSS ALL BENCHMARKS")
    print("============================================================")
    print(f"  Primary Frozen Holdout    : V1 = {r1['v1_accuracy']}%  ->  V2 = {r1['v2_accuracy']}%  (+{r1['delta']}%)")
    print(f"  Secondary Sealed Holdout  : V1 = {r2['v1_accuracy']}%  ->  V2 = {r2['v2_accuracy']}%  (+{r2['delta']}%)")
    print(f"  Ambiguous Multi-Intent    : V1 = {r3['v1_accuracy']}%  ->  V2 = {r3['v2_accuracy']}%  (+{r3['delta']}%)")
    print("============================================================\n")


if __name__ == "__main__":
    run_comparative_suite()
