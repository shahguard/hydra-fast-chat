#!/usr/bin/env python3
"""
HYDRA Holdout Routing Evaluation Harness (Phase 5)
==================================================
Evaluates HYDRA's intent router against 210 independent, non-leaked prompts
across all 7 domains. Computes overall accuracy, per-class Precision/Recall/F1,
and full confusion matrix without fabricating results.
"""

import os
import sys
import json
import pathlib
from collections import defaultdict
from typing import Dict, Any, List, Tuple

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.router_node import classify_intent_detailed_heuristic
from core.config import c, print_header

HOLDOUT_FILE = PROJECT_ROOT / "evaluation" / "holdout" / "routing_holdout.jsonl"
DOMAINS = ["math", "code", "long_context", "local", "general", "vision", "tool_use"]


def evaluate_holdout_dataset() -> Dict[str, Any]:
    print_header("HYDRA INDEPENDENT HOLDOUT ROUTING BENCHMARK (210 SAMPLES)")

    if not HOLDOUT_FILE.exists():
        print(f"  [!] Holdout file missing: {HOLDOUT_FILE}")
        sys.exit(1)

    records = []
    with open(HOLDOUT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))

    print(f"  Total Holdout Samples : {len(records)} across {len(DOMAINS)} domains\n")

    # Confusion matrix: [actual][predicted] -> count
    matrix = {d_act: {d_pred: 0 for d_pred in DOMAINS} for d_act in DOMAINS}
    total_correct = 0

    for rec in records:
        prompt = rec["prompt"]
        expected = rec["expected_domain"]

        res = classify_intent_detailed_heuristic(prompt)
        predicted = res.get("selected", "general")

        if predicted not in DOMAINS:
            predicted = "general"

        matrix[expected][predicted] += 1
        if predicted == expected:
            total_correct += 1

    overall_accuracy = (total_correct / len(records)) * 100.0

    # Calculate per-class metrics
    class_metrics = {}
    for d in DOMAINS:
        tp = matrix[d][d]
        fp = sum(matrix[other][d] for other in DOMAINS if other != d)
        fn = sum(matrix[d][other] for other in DOMAINS if other != d)

        precision = (tp / (tp + fp)) * 100.0 if (tp + fp) > 0 else 0.0
        recall = (tp / (tp + fn)) * 100.0 if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

        class_metrics[d] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": round(precision, 1),
            "recall": round(recall, 1),
            "f1": round(f1, 1),
            "total": sum(matrix[d].values()),
        }

    # Print Per-Class Table
    print(f"  {'Domain':<16} | {'Samples':<8} | {'Precision':<10} | {'Recall':<10} | {'F1-Score':<10}")
    print("  " + "-" * 62)
    for d, m in class_metrics.items():
        print(f"  {d:<16} | {m['total']:<8} | {m['precision']:>8.1f}% | {m['recall']:>8.1f}% | {m['f1']:>8.1f}%")
    print("  " + "-" * 62)
    print(f"  {'OVERALL ACCURACY':<16} | {len(records):<8} | {'':<10} | {'':<10} | {overall_accuracy:>8.1f}%\n")

    # Print Confusion Matrix
    print("  --- CONFUSION MATRIX (Rows: Actual, Cols: Predicted) ---")
    header_cols = " ".join([f"{d[:4]:>5}" for d in DOMAINS])
    print(f"  {'Actual':<14} | {header_cols}")
    print("  " + "-" * 56)
    for act in DOMAINS:
        row_vals = " ".join([f"{matrix[act][pred]:>5}" for pred in DOMAINS])
        print(f"  {act:<14} | {row_vals}")
    print()

    return {
        "overall_accuracy": round(overall_accuracy, 1),
        "class_metrics": class_metrics,
        "confusion_matrix": matrix,
        "total_samples": len(records),
    }


if __name__ == "__main__":
    res = evaluate_holdout_dataset()
    sys.exit(0)
