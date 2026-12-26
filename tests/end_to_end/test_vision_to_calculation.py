#!/usr/bin/env python3
"""
End-to-End Vision to Engineering Calculation Test (Phase 4)
===========================================================
Tests pipeline: Multimodal Visual Extraction -> Unit Normalization -> Deterministic Calculation -> Verification.
Ensures AI-detected values are explicitly marked as detected vs authoritative calculation.
"""

import os
import sys
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from extract import parse_normalized_vision_data
from core.calculator import calculator
from core.config import c


def test_vision_to_calculation_workflow():
    print("\n============================================================")
    print("  E2E TEST 4: VISION EXTRACTION TO ENGINEERING CALCULATION")
    print("============================================================")

    # 1. Sample raw vision model output from site blueprint
    sample_raw_vision_output = (
        "Ground Floor Curtain Wall, 4381mm, 2946mm, Double Glazed Low-E, 1, Verified Dimension\n"
        "First Floor Window W-01, 2400mm, 1200mm, Single Toughened, 4, Pending Site Check"
    )

    # 2. Normalized Parsing
    norm_data = parse_normalized_vision_data(sample_raw_vision_output, project_name="Tower Alpha")
    assert len(norm_data["items"]) == 2, "Must extract 2 distinct dimensional schedule rows"
    assert norm_data["items"][0]["ai_detected"] is True, "Must explicitly mark as AI detected"
    assert norm_data["items"][0]["verified"] is False, "Must NOT silently mark AI output as verified engineering measurement"

    print(f"  [+] Extracted {len(norm_data['items'])} items from vision output:")
    for it in norm_data["items"]:
        print(f"      - {it['site']}: {it['width_mm']} x {it['height_mm']} mm ({it['glass']}) x {it['quantity']}")

    # 3. Authoritative Deterministic Calculation
    schedule_calc = calculator.calculate_schedule_totals(norm_data["items"])
    assert schedule_calc["authoritative"] is True, "Calculation must be authoritative"
    assert schedule_calc["total_quantity"] == 5, "Total quantity must be 1 + 4 = 5"
    assert schedule_calc["total_area_sqm"] > 20.0, "Total area must be > 20 sqm"

    print(f"\n  [+] Authoritative Engineering Schedule Calculated:")
    print(f"      Total Area   : {schedule_calc['total_area_sqm']} sq.m")
    print(f"      Total Weight : {schedule_calc['total_weight_kg']} kg")
    print(f"      Status       : {schedule_calc['authoritative']}")

    print("  [PASS] Vision extraction to deterministic calculation pipeline verified.")
    return True


if __name__ == "__main__":
    success = test_vision_to_calculation_workflow()
    sys.exit(0 if success else 1)
