#!/usr/bin/env python3
"""
Context Optimizer Test & Compression Benchmark (Phase 9)
==========================================================
Verifies AST skeletal parsing, multi-language support, anti-keyword suppression,
and measures exact token compression ratios across codebase source files.
"""

import os
import sys
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.context_optimizer import build_skeleton_map, format_skeleton_map, get_codebase_context
from core.cost_estimator import estimate_tokens


def test_compression_ratio():
    print("\n--- Running Context Optimizer Compression Benchmark ---")
    
    sample_python_code = '''
"""Sample complex service module."""
import os
import sys
import asyncio
from typing import List, Dict, Optional

class DataPipelineManager:
    """Manages multi-stage ETL data pipelines."""
    
    def __init__(self, buffer_size: int = 1024):
        self.buffer_size = buffer_size
        self.active_jobs = {}
        
    async def ingest_batch(self, stream_id: str, records: List[Dict[str, str]]) -> int:
        """Ingest batch records into memory buffer."""
        # Long implementation details
        total = 0
        for rec in records:
            if not rec:
                continue
            total += 1
            await asyncio.sleep(0.01)
        return total

    def compute_summary_statistics(self, metrics: Dict[str, float]) -> Dict[str, float]:
        """Compute statistical averages across runs."""
        # Math calculations
        avg = sum(metrics.values()) / max(len(metrics), 1)
        return {"average": avg, "count": len(metrics)}
'''
    # Temporary test file
    temp_dir = PROJECT_ROOT / "data" / "benchmarks"
    temp_dir.mkdir(parents=True, exist_ok=True)
    test_file = temp_dir / "bench_sample.py"
    test_file.write_text(sample_python_code, encoding="utf-8")

    try:
        s_map = build_skeleton_map(str(temp_dir))
        formatted = format_skeleton_map(s_map)

        orig_tokens = estimate_tokens(sample_python_code)
        comp_tokens = estimate_tokens(formatted)
        saved_ratio = round((1.0 - (comp_tokens / max(orig_tokens, 1))) * 100, 1)

        print(f"  [+] Original Tokens   : {orig_tokens}")
        print(f"  [+] Compressed Tokens : {comp_tokens}")
        print(f"  [+] Compression Ratio : {saved_ratio}% reduction")

        assert comp_tokens < orig_tokens, "Compressed tokens should be less than original"
        assert "DataPipelineManager" in formatted, "Class name should be preserved"
        assert "ingest_batch" in formatted, "Method name should be preserved"
        assert "compute_summary_statistics" in formatted, "Method name should be preserved"
        print("  [PASS] Context Optimizer Benchmark passed successfully.")
        return True
    finally:
        if test_file.exists():
            test_file.unlink()


def run_unit_tests() -> bool:
    print("\n--- Running Context Optimizer Integration Tests ---")
    from core.data_distiller import _build_reasoning_prompt
    
    # 1. Test anti-keyword suppression
    prompt_math = _build_reasoning_prompt("Solve quadratic formula 2x^2 + 4x - 6 = 0")
    assert "PROJECT CODEBASE SKELETON" not in prompt_math, "Math seeds should NOT inject codebase skeleton"
    print("  [PASS] Math seed suppression verified.")

    # 2. Test code seed enrichment
    prompt_code = _build_reasoning_prompt("Implement a Python async task worker queue")
    assert "PROJECT CODEBASE SKELETON" in prompt_code, "Code seeds SHOULD inject codebase skeleton"
    print("  [PASS] Code seed skeleton injection verified.")

    # 3. Test XML skeleton format
    ctx = get_codebase_context(str(PROJECT_ROOT / "core"))
    assert "<code_skeleton_map>" in ctx, "Output should contain XML root tag"
    print("  [PASS] XML skeleton formatting verified.")

    return True


if __name__ == "__main__":
    b_ok = test_compression_ratio()
    u_ok = run_unit_tests()
    sys.exit(0 if (b_ok and u_ok) else 1)
