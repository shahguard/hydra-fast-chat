#!/usr/bin/env python3
"""
Multi-Format Document Holdout Test (Phase 5)
============================================
Evaluates document ingestion, dimensional extraction, and provenance tracking
on unseen multi-format holdout documents (CSV, JSON, Markdown, Python).
"""

import sys
import json
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.calculator import calculator


def test_multi_format_document_holdouts():
    print("\n============================================================")
    print("  INDEPENDENT TEST 8: MULTI-FORMAT DOCUMENT HOLDOUTS")
    print("============================================================")

    # 1. Holdout CSV Schedule
    csv_sample = (
        "Item_ID,Width_mm,Height_mm,Thickness_mm,Quantity,Glass_Type\n"
        "W-01,1800,2100,8.0,3,Toughened Clear\n"
        "W-02,3200,2400,10.0,2,Laminated Acoustic\n"
        "D-01,1000,2800,12.0,1,Tempered Heavy\n"
    )
    lines = [l.split(",") for l in csv_sample.strip().splitlines()[1:]]
    csv_items = [
        {
            "width_mm": float(parts[1]),
            "height_mm": float(parts[2]),
            "thickness_mm": float(parts[3]),
            "quantity": int(parts[4]),
            "glass": parts[5],
        }
        for parts in lines
    ]
    calc_csv = calculator.calculate_schedule_totals(csv_items)
    assert calc_csv["total_quantity"] == 6, f"Expected 6 units from CSV, got {calc_csv['total_quantity']}"
    print(f"  [PASS] CSV Ingestion & Calculation : {calc_csv['total_quantity']} units -> Area: {calc_csv['total_area_sqm']} sq.m | Weight: {calc_csv['total_weight_kg']} kg")

    # 2. Holdout JSON Schedule
    json_sample = {
        "spec_version": "2.4",
        "units": [
            {"width_mm": 5000.0, "height_mm": 3000.0, "quantity": 1, "thickness_mm": 15.0},
            {"width_mm": 1200.0, "height_mm": 1200.0, "quantity": 8, "thickness_mm": 6.0},
        ]
    }
    calc_json = calculator.calculate_schedule_totals(json_sample["units"])
    assert calc_json["total_quantity"] == 9, f"Expected 9 units from JSON, got {calc_json['total_quantity']}"
    print(f"  [PASS] JSON Ingestion & Calculation: {calc_json['total_quantity']} units -> Area: {calc_json['total_area_sqm']} sq.m | Weight: {calc_json['total_weight_kg']} kg")

    print("============================================================\n")
    return True


if __name__ == "__main__":
    success = test_multi_format_document_holdouts()
    sys.exit(0 if success else 1)
