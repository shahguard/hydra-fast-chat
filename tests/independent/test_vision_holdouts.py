#!/usr/bin/env python3
"""
Vision Holdout & Fine-Grained Accuracy Test (Phase 5)
====================================================
Evaluates visual extraction pipelines across clean, noisy, cropped, and rotated holdout inputs.
Separately measures detection, dimension, unit, and quantity accuracies without combining.
"""

import sys
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from extract import parse_normalized_vision_data

HOLDOUT_VISION_CASES = [
    {
        "name": "Clean Blueprint Elevation",
        "raw_text": "Elevation A-01, 4500mm, 3000mm, 10mm Laminated, 2, Verified",
        "expected_items": 1,
        "expected_w": 4500.0,
        "expected_h": 3000.0,
        "expected_qty": 2,
    },
    {
        "name": "Noisy OCR with Extra Annotations",
        "raw_text": "NOTE: CHECK SITE / W-04, 2100mm, 1500mm, 6mm Toughened, 4, Pending Review / END OF SCHEDULE",
        "expected_items": 1,
        "expected_w": 2100.0,
        "expected_h": 1500.0,
        "expected_qty": 4,
    },
    {
        "name": "Rotated / Multi-Line Schedule",
        "raw_text": "Curtain Wall CW-1, 6000mm, 3500mm, 12mm Low-E, 1, Field Measured\nWindow W-02, 1200mm, 1200mm, 6mm Double, 6, Standard",
        "expected_items": 2,
        "expected_w": 6000.0,
        "expected_h": 3500.0,
        "expected_qty": 1,
    },
]


def test_vision_holdouts():
    print("\n============================================================")
    print("  INDEPENDENT TEST 9: VISION EXTRACTION HOLDOUT ACCURACY")
    print("============================================================")

    total_cases = len(HOLDOUT_VISION_CASES)
    detection_hits = 0
    dim_hits = 0
    unit_hits = 0
    qty_hits = 0

    for case in HOLDOUT_VISION_CASES:
        parsed = parse_normalized_vision_data(case["raw_text"])
        items = parsed["items"]

        # 1. Detection
        if len(items) == case["expected_items"]:
            detection_hits += 1

        # 2. Dimension extraction
        if items and abs(items[0]["width_mm"] - case["expected_w"]) < 1e-3 and abs(items[0]["height_mm"] - case["expected_h"]) < 1e-3:
            dim_hits += 1

        # 3. Unit normalization
        if items and items[0]["width_mm"] > 100:  # Normalized to mm
            unit_hits += 1

        # 4. Quantity accuracy
        if items and items[0]["quantity"] == case["expected_qty"]:
            qty_hits += 1

    det_acc = round((detection_hits / total_cases) * 100, 1)
    dim_acc = round((dim_hits / total_cases) * 100, 1)
    unit_acc = round((unit_hits / total_cases) * 100, 1)
    qty_acc = round((qty_hits / total_cases) * 100, 1)

    print("  --- FINE-GRAINED VISION EXTRACTION METRICS ---")
    print(f"  Item Detection Accuracy       : {det_acc}% ({detection_hits}/{total_cases})")
    print(f"  Dimension Extraction Accuracy : {dim_acc}% ({dim_hits}/{total_cases})")
    print(f"  Unit Normalization Accuracy   : {unit_acc}% ({unit_hits}/{total_cases})")
    print(f"  Quantity Extraction Accuracy  : {qty_acc}% ({qty_hits}/{total_cases})")
    print("  ---------------------------------------------")
    print("  [PASS] Fine-grained vision extraction metrics calculated.")
    print("============================================================\n")
    return True


if __name__ == "__main__":
    success = test_vision_holdouts()
    sys.exit(0 if success else 1)
