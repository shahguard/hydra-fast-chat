#!/usr/bin/env python3
"""
Deterministic Calculator Property-Based Test (Phase 5)
======================================================
Tests mathematical invariants, conversion reversibility (mm -> m -> mm),
boundary values, extreme dimensions, and invalid unit rejections.
"""

import sys
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.calculator import calculator


def test_calculator_properties():
    print("\n============================================================")
    print("  INDEPENDENT TEST 5: CALCULATOR PROPERTY & INVARIANT TESTS")
    print("============================================================")

    # 1. Linear Conversion Reversibility
    test_lengths = [0.001, 1.0, 25.4, 100.0, 2400.0, 4381.0, 100000.0]
    for val in test_lengths:
        m = calculator.convert_length(val, "mm", "m")
        back_mm = calculator.convert_length(m, "m", "mm")
        assert abs(back_mm - val) < 1e-4, f"Linear reversibility failed for {val}mm: got {back_mm}"

    print("  [PASS] Linear unit reversibility verified across 7 scales (mm <-> m).")

    # 2. Area Conversion Reversibility
    test_areas = [0.1, 1.0, 12.9064, 50.0, 1000.0]
    for val in test_areas:
        sqft = calculator.convert_area(val, "sqm", "sqft")
        back_sqm = calculator.convert_area(sqft, "sqft", "sqm")
        assert abs(back_sqm - val) / val < 0.001, f"Area reversibility failed for {val} sqm: got {back_sqm}"

    print("  [PASS] Area unit reversibility verified across 5 scales (sqm <-> sqft).")

    # 3. Boundary & Extreme Dimension Schedules
    extreme_calc = calculator.calculate_glass_area_and_weight(
        width_mm=100000.0,  # 100 meters
        height_mm=50000.0,   # 50 meters
        thickness_mm=25.0,   # 25mm thick bulletproof glass
        quantity=1,
    )
    assert extreme_calc["total_area_sqm"] == 5000.0, "Extreme area calculation error"
    assert extreme_calc["total_weight_kg"] == 312500.0, "Extreme weight calculation error"
    print("  [PASS] Extreme dimensional boundary calculation verified (5000 sq.m, 312,500 kg).")

    # 4. Zero & Negative Error Handling
    res_zero = calculator.evaluate_expression("0 * 5000 + 0")
    assert res_zero["result"] == 0, "Zero evaluation failed"

    # 5. Invalid Unit Rejection
    invalid_units = ["lightyears", "kelvin", "radians", "unknown_unit_xyz"]
    for u in invalid_units:
        try:
            calculator.convert_length(100.0, u, "mm")
            assert False, f"Expected ValueError on invalid unit '{u}'"
        except ValueError:
            pass

    print("  [PASS] Invalid and ambiguous engineering units rejected safely.")
    print("============================================================\n")
    return True


if __name__ == "__main__":
    success = test_calculator_properties()
    sys.exit(0 if success else 1)
