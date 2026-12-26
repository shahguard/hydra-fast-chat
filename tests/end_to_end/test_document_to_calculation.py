#!/usr/bin/env python3
"""
End-to-End Document to Calculation Test (Phase 4)
=================================================
Tests pipeline: Technical Document -> Structured Extraction -> Deterministic Calculation -> Verification.
"""

import os
import sys
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.agent import hydra_agent
from core.calculator import calculator
from core.config import c


def test_document_to_calculation_workflow():
    print("\n============================================================")
    print("  E2E TEST 3: DOCUMENT EXTRACTION TO DETERMINISTIC CALCULATION")
    print("============================================================")

    user_query = "Find the project quotation, extract dimensions, calculate total area and produce summary"
    result = asyncio.run(hydra_agent.execute_task(user_query, read_only=True))

    assert result["status"] == "completed", f"Workflow should complete, got {result['status']}"
    assert result["completed_steps"] >= 3, "Must complete scan, extract, and calculation"

    answer = result["final_answer"]
    assert isinstance(answer, dict), "Final answer must be structured dictionary"
    assert "total_area_sqm" in answer.get("details", {}), "Must include total area in details"

    area = answer["details"]["total_area_sqm"]
    weight = answer["details"]["total_weight_kg"]
    qty = answer["details"]["total_quantity"]

    print(f"  [+] Extracted Schedule Result:")
    print(f"      Total Units  : {qty}")
    print(f"      Total Area   : {area} sq.m")
    print(f"      Total Weight : {weight} kg")
    print(f"      Summary Text : {answer.get('summary')}")
    print("  [PASS] Document-to-calculation workflow verified.")
    return True


if __name__ == "__main__":
    success = test_document_to_calculation_workflow()
    sys.exit(0 if success else 1)
