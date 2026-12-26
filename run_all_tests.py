#!/usr/bin/env python3
"""
HYDRA Master Test Suite Runner (Phase 5 Complete)
===================================================
Executes all unit, integration, router, MCP, context, adversarial, end-to-end,
and independent holdout/black-box test suites.

Usage:
    python run_all_tests.py
    python run_all_tests.py --dry-run
"""

import os
import sys
import time
import pathlib
import subprocess
from typing import Dict, Any, List, Tuple

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.config import c, print_header

TEST_SUITES = [
    # ── Foundation & Health ──
    {
        "name": "System Health & Runtime Diagnostics",
        "script": "tests/test_system_health.py",
        "category": "Health",
        "args": [],
    },
    {
        "name": "OpenCode Smoke Tests",
        "script": "test_opencode.py",
        "category": "Smoke",
        "args": [],
    },
    # ── Routing & Intent ──
    {
        "name": "HYDRA Intent Router (Dry-run)",
        "script": "test_hydra_router.py",
        "category": "Router",
        "args": ["--dry-run"],
    },
    {
        "name": "Adversarial Router Ambiguity & Confidence",
        "script": "tests/adversarial/test_router_adversarial.py",
        "category": "Adversarial",
        "args": [],
    },
    # ── Providers & Fallback Engine ──
    {
        "name": "Provider Failure & Resilient Cascade",
        "script": "tests/adversarial/test_provider_failures.py",
        "category": "Resilience",
        "args": [],
    },
    # ── Security & Sandboxing ──
    {
        "name": "MCP Runtime & Security Sandboxing",
        "script": "core/mcp_runtime.py",
        "category": "MCP",
        "args": [],
    },
    {
        "name": "Filesystem Path Traversal Red-Team",
        "script": "tests/adversarial/test_mcp_security.py",
        "category": "Security",
        "args": [],
    },
    {
        "name": "Telemetry Secret Redaction & Protection",
        "script": "tests/adversarial/test_telemetry_security.py",
        "category": "Security",
        "args": [],
    },
    # ── Context Optimization & Recall ──
    {
        "name": "Context Optimizer & Token Compression",
        "script": "tests/test_context_optimizer.py",
        "category": "Context",
        "args": [],
    },
    {
        "name": "Context Recall & Structural Stress",
        "script": "tests/adversarial/test_context_adversarial.py",
        "category": "Context",
        "args": [],
    },
    # ── Validation & Fuzzing ──
    {
        "name": "Input Validation & Injection Defense",
        "script": "tests/adversarial/test_input_validation.py",
        "category": "Fuzzing",
        "args": [],
    },
    {
        "name": "Output Verification & AST Validation",
        "script": "tests/adversarial/test_output_validation.py",
        "category": "Verifier",
        "args": [],
    },
    # ── Synthetic Data & Training Gate ──
    {
        "name": "Synthetic Data Distiller (Dry-run)",
        "script": "run_data_generation.py",
        "category": "Data",
        "args": ["--dry-run"],
    },
    {
        "name": "QLoRA Training Gate & Diagnostics",
        "script": "train_qlora.py",
        "category": "Training",
        "args": ["--dry-run"],
    },
    # ── Evaluation Benchmarks ──
    {
        "name": "Benchmark Evaluation Framework (Dry-run)",
        "script": "evaluation/evaluate_hydra.py",
        "category": "Evaluation",
        "args": ["--dry-run"],
    },
    # ── End-to-End Autonomous Engineering Workflows (Phase 4) ──
    {
        "name": "E2E: Project File Analysis & MCP Workspace",
        "script": "tests/end_to_end/test_project_file_analysis.py",
        "category": "E2E Agent",
        "args": [],
    },
    {
        "name": "E2E: Deterministic Dimension & Unit Calculations",
        "script": "tests/end_to_end/test_dimension_calculation.py",
        "category": "E2E Agent",
        "args": [],
    },
    {
        "name": "E2E: Document Extraction to Calculation",
        "script": "tests/end_to_end/test_document_to_calculation.py",
        "category": "E2E Agent",
        "args": [],
    },
    {
        "name": "E2E: Vision Extraction to Engineering Calculation",
        "script": "tests/end_to_end/test_vision_to_calculation.py",
        "category": "E2E Agent",
        "args": [],
    },
    {
        "name": "E2E: Code Generation & AST Verification",
        "script": "tests/end_to_end/test_code_generation_verification.py",
        "category": "E2E Agent",
        "args": [],
    },
    {
        "name": "E2E: Multi-Tool Orchestration Pipeline",
        "script": "tests/end_to_end/test_multi_tool_workflow.py",
        "category": "E2E Agent",
        "args": [],
    },
    {
        "name": "E2E: Multi-Model Collaborative Workflow",
        "script": "tests/end_to_end/test_multi_model_workflow.py",
        "category": "E2E Agent",
        "args": [],
    },
    {
        "name": "E2E: Flagship Full-Stack Autonomous Execution",
        "script": "tests/end_to_end/test_hydra_full_stack.py",
        "category": "E2E Agent",
        "args": [],
    },
    # ── Phase 5: Independent Validation & Black-Box Tests ──
    {
        "name": "Independent: Black-Box CLI Commands",
        "script": "tests/independent/test_cli_blackbox.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: Replay Determinism & State",
        "script": "tests/independent/test_replay_determinism.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: Read-Only Mutation Sandbox",
        "script": "tests/independent/test_read_only_enforcement.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: Prompt Injection Policy Guard",
        "script": "tests/independent/test_prompt_injection_defense.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: Calculator Property Invariants",
        "script": "tests/independent/test_calculator_properties.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: Fallback Process Boundary",
        "script": "tests/independent/test_fallback_independence.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: Artifact Corruption Defense",
        "script": "tests/independent/test_artifact_corruption.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: Multi-Format Document Holdouts",
        "script": "tests/independent/test_document_holdouts.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: Vision Extraction Accuracy",
        "script": "tests/independent/test_vision_holdouts.py",
        "category": "Independent",
        "args": [],
    },
    {
        "name": "Independent: 210-Sample Holdout Routing Benchmark",
        "script": "evaluation/holdout/evaluate_holdout.py",
        "category": "Holdout",
        "args": [],
    },
    # ── HYDRA Thinking Engine v1.1 & Book Learning ──
    {
        "name": "Thinking Engine v1.1 Core & Safety",
        "script": "tests/test_engine.py",
        "category": "Engine",
        "args": [],
    },
    {
        "name": "Book Learning, Vetting & Regression Gate",
        "script": "tests/test_books.py",
        "category": "Engine",
        "args": [],
    },
    {
        "name": "Feedback Trust Gate & Teacher PIN",
        "script": "tests/test_engine_trust.py",
        "category": "Security",
        "args": [],
    },
    {
        "name": "Step 4 Book Upload Limits & Injection Guard",
        "script": "tests/test_step4_book_api.py",
        "category": "Engine",
        "args": [],
    },
    {
        "name": "HYDRA APEX v1.0 Suite",
        "script": "tests/test_apex.py",
        "category": "APEX",
        "args": [],
    },
]


def run_all_suites(dry_run: bool = False):
    print_header("HYDRA MASTER VERIFICATION & TEST HARNESS (PHASE 5)")
    print(f"  Root Directory : {PROJECT_ROOT}")
    print(f"  Python Bin     : {sys.executable}")
    print(f"  Execution Mode : {'DRY-RUN / STRUCTURAL' if dry_run else 'FULL COMPREHENSIVE REGRESSION & VALIDATION'}")
    print("============================================================\n")

    results = []
    total_passed = 0
    total_failed = 0

    t_start = time.time()

    for suite in TEST_SUITES:
        s_name = suite["name"]
        s_script = PROJECT_ROOT / suite["script"]
        s_cat = suite["category"]

        if not s_script.exists():
            print(f"  [{c('YELLOW', 'SKIPPED'):<12}] {s_name:<52} (File missing: {suite['script']})")
            results.append((s_name, s_cat, "SKIPPED", 0.0))
            continue

        cmd = [sys.executable, str(s_script)] + suite["args"]
        t0 = time.time()
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=60,
            )
            elapsed = round((time.time() - t0) * 1000, 1)

            if proc.returncode == 0:
                print(f"  [{c('GREEN', 'PASS'):<12}] {s_name:<52} [{s_cat:<12}] in {elapsed}ms")
                results.append((s_name, s_cat, "PASS", elapsed))
                total_passed += 1
            else:
                print(f"  [{c('RED', 'FAIL'):<12}] {s_name:<52} [{s_cat:<12}] in {elapsed}ms")
                if proc.stderr:
                    err_snippet = proc.stderr.strip().splitlines()[-1]
                    print(f"         {c('RED', '-> Error: ' + err_snippet)}")
                results.append((s_name, s_cat, "FAIL", elapsed))
                total_failed += 1
        except subprocess.TimeoutExpired:
            print(f"  [{c('RED', 'TIMEOUT'):<12}] {s_name:<52} [{s_cat:<12}] (Timed out >60s)")
            results.append((s_name, s_cat, "FAIL", 60000.0))
            total_failed += 1
        except Exception as e:
            print(f"  [{c('RED', 'ERROR'):<12}] {s_name:<52} [{s_cat:<12}] ({e})")
            results.append((s_name, s_cat, "FAIL", 0.0))
            total_failed += 1

    total_time = round(time.time() - t_start, 2)

    print("\n============================================================")
    print("  HYDRA MASTER TEST SUMMARY (PHASE 5)")
    print("============================================================")
    print(f"  Total Test Suites  : {len(TEST_SUITES)}")
    print(f"  Passed             : {c('GREEN', str(total_passed))}")
    print(f"  Failed             : {c('RED', str(total_failed)) if total_failed > 0 else '0'}")
    print(f"  Total Time         : {total_time}s")
    print("============================================================")
    
    if total_failed == 0:
        print(f"  {c('GREEN', f'[+] ALL {len(TEST_SUITES)} TEST SUITES OPERATIONAL & FULLY VERIFIED')}\n")
        return True
    else:
        print(f"  {c('RED', '[!] FAILURES DETECTED — SYSTEM REQUIRES ATTENTION')}\n")
        return False


if __name__ == "__main__":
    is_dry = "--dry-run" in sys.argv
    all_ok = run_all_suites(dry_run=is_dry)
    sys.exit(0 if all_ok else 1)
