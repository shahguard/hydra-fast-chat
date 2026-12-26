#!/usr/bin/env python3
"""
Context Optimizer Adversarial & Stress Testing Suite (Phase 3)
==============================================================
Evaluates context compression quality, structural symbol recall,
and resilience against malformed files, binary content, and deep trees.
"""

import os
import sys
import shutil
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.context_optimizer import build_skeleton_map, format_skeleton_map
from core.cost_estimator import estimate_tokens
from core.config import c

COMPLEX_TARGET_SOURCE = '''
"""Module docstring explaining architecture."""
import os
from typing import List, Dict, Optional, Union

@decorator_a
@decorator_b(param="val")
class AdvancedEngine(BaseEngine, Configurable):
    """Engine class for distributed workloads."""

    def __init__(self, cluster_size: int = 16, config: Optional[Dict[str, str]] = None) -> None:
        """Initialize engine parameters."""
        self.cluster_size = cluster_size
        self.config = config or {}

    @property
    def is_active(self) -> bool:
        """Check active state."""
        return True

    async def dispatch_task(self, task_id: str, payload: bytes) -> Dict[str, Any]:
        """Dispatch task asynchronously to worker pool."""
        # 100 lines of complex implementation details here
        result = {}
        for i in range(100):
            result[f"item_{i}"] = i * 2
        return result

def standalone_helper(x: float, y: float) -> float:
    """Helper calculation function."""
    return x + y
'''


def test_structural_symbol_recall():
    print("\n--- Test 1: Structural Symbol Recall Metric ---")
    bench_dir = PROJECT_ROOT / "data" / "benchmarks" / "stress_test"
    bench_dir.mkdir(parents=True, exist_ok=True)
    src_file = bench_dir / "complex_engine.py"
    src_file.write_text(COMPLEX_TARGET_SOURCE, encoding="utf-8")

    try:
        s_map = build_skeleton_map(str(bench_dir))
        formatted = format_skeleton_map(s_map)

        expected_symbols = [
            "AdvancedEngine",
            "BaseEngine",
            "Configurable",
            "__init__",
            "is_active",
            "dispatch_task",
            "standalone_helper",
            "cluster_size",
            "task_id",
            "async",
        ]

        preserved_count = 0
        for sym in expected_symbols:
            if sym in formatted:
                preserved_count += 1
            else:
                print(f"  {c('YELLOW', '[MISSED SYMBOL]')}: {sym}")

        recall = preserved_count / len(expected_symbols)
        orig_tokens = estimate_tokens(COMPLEX_TARGET_SOURCE)
        comp_tokens = estimate_tokens(formatted)
        reduction = round((1.0 - (comp_tokens / max(orig_tokens, 1))) * 100, 1)

        print(f"  [+] Original Tokens    : {orig_tokens}")
        print(f"  [+] Compressed Tokens  : {comp_tokens} ({reduction}% reduction)")
        print(f"  [+] Symbol Recall Rate : {recall * 100:.1f}% ({preserved_count}/{len(expected_symbols)})")

        assert recall >= 0.85, f"Symbol recall rate ({recall*100}%) must be >= 85%"
        print("  [PASS] High structural recall preserved alongside significant token compression.")
    finally:
        shutil.rmtree(bench_dir, ignore_errors=True)


def test_stress_and_malformed_files():
    print("\n--- Test 2: Stress Testing on Malformed & Binary Files ---")
    stress_dir = PROJECT_ROOT / "data" / "benchmarks" / "edge_cases"
    stress_dir.mkdir(parents=True, exist_ok=True)

    # 1. File with severe syntax error
    bad_syntax_file = stress_dir / "broken_syntax.py"
    bad_syntax_file.write_text("def broken_func(:\n    return unexpected indentation", encoding="utf-8")

    # 2. Binary file with .py extension (corrupted)
    bin_file = stress_dir / "corrupted_binary.py"
    bin_file.write_bytes(b"\x00\xff\xfe\x00\x01\x02\x03\x04\x89PNG\r\n\x1a\n")

    # 3. Deeply nested file
    deep_path = stress_dir / "a" / "b" / "c" / "d" / "e"
    deep_path.mkdir(parents=True, exist_ok=True)
    deep_file = deep_path / "deep_module.py"
    deep_file.write_text("class DeepClass:\n    pass\n", encoding="utf-8")

    try:
        # Must not crash or raise uncaught exception
        s_map = build_skeleton_map(str(stress_dir))
        formatted = format_skeleton_map(s_map)

        assert "DeepClass" in formatted, "Deeply nested file should be successfully extracted"
        assert "<!--" in formatted or "broken_syntax" in s_map or "_meta" in s_map, "Syntax errors must be recorded cleanly"
        print("  [PASS] Handled syntax errors, corrupted binary data, and 5-level deep trees without crashing.")
    finally:
        shutil.rmtree(stress_dir, ignore_errors=True)


if __name__ == "__main__":
    print("\n============================================================")
    print("  CONTEXT OPTIMIZER ADVERSARIAL & RECALL TESTS")
    print("============================================================")
    test_structural_symbol_recall()
    test_stress_and_malformed_files()
    print("============================================================\n")
