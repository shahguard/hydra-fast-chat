#!/usr/bin/env python3
"""
End-to-End Dimension Calculation Test (Phase 4)
================================================
Verifies deterministic engineering calculations, linear & area unit conversions,
and architectural glass weight computations.
"""

import os
import sys
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.calculator import calculator
from core.agent import hydra_agent
from core.config import c


def test_engineering_dimension_calculations():
    print("\n============================================================")
    print("  E2E TEST 2: DETERMINISTIC DIMENSIONAL & UNIT CALCULATIONS")
    print("============================================================")

    # 1. Linear Conversions
    mm_val = 2540.0
    inch_val = calculator.convert_length(mm_val, "mm", "in")
    assert abs(inch_val - 100.0) < 1e-4, f"2540mm should be 100 inches, got {inch_val}"

    ft_val = calculator.convert_length(3048.0, "mm", "ft")
    assert abs(ft_val - 10.0) < 1e-4, f"3048mm should be 10 feet, got {ft_val}"
    print(f"  [PASS] Linear unit conversions verified: 2540mm = {inch_val} in, 3048mm = {ft_val} ft")

    # 2. Area Conversions
    sqm_val = calculator.convert_area(10.7639, "sqft", "sqm")
    assert abs(sqm_val - 1.0) < 0.01, f"10.7639 sqft should be ~1.0 sqm, got {sqm_val}"
    print(f"  [PASS] Area conversions verified: 10.7639 sqft = {sqm_val} sqm")

    # 3. Glass Area & Weight Schedule (4381mm x 2946mm, 12mm thickness)
    glass_calc = calculator.calculate_glass_area_and_weight(
        width_mm=4381.0,
        height_mm=2946.0,
        thickness_mm=12.0,
        quantity=1,
    )
    expected_area = round((4381.0 / 1000) * (2946.0 / 1000), 4)  # ~12.9064 sqm
    expected_weight = round(expected_area * (12.0 / 1000) * 2500.0, 2)  # ~387.19 kg

    assert abs(glass_calc["total_area_sqm"] - expected_area) < 1e-3, "Area calculation mismatch"
    assert abs(glass_calc["total_weight_kg"] - expected_weight) < 1.0, "Weight calculation mismatch"
    assert glass_calc["authoritative"] is True, "Must be authoritative"

    print(f"  [PASS] Glass calculation: {glass_calc['dimensions_mm']} @ 12mm -> Area: {glass_calc['total_area_sqm']} sq.m | Weight: {glass_calc['total_weight_kg']} kg")

    # 4. Agent Autonomous Math Execution
    task_res = asyncio.run(hydra_agent.execute_task("Calculate 4381 * 2946", read_only=True))
    assert task_res["status"] == "completed", "Agent calculation must complete"
    assert "12906426" in str(task_res["final_answer"]), f"Expected 12906426 in answer, got {task_res['final_answer']}"
    print(f"  [PASS] Autonomous agent arithmetic: 4381 * 2946 = {task_res['final_answer']}")
    return True


if __name__ == "__main__":
    success = test_engineering_dimension_calculations()
    sys.exit(0 if success else 1)
