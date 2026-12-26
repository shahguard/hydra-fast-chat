#!/usr/bin/env python3
"""
HYDRA Offline CPU & Memory Benchmark
====================================
Measures actual host CPU/RAM/latency of HYDRA's offline components
and checks local llama.cpp / Qwen3-1.7B-Q4_K_M availability without
inventing any unmeasured model inference numbers.
"""

import json
import os
import pathlib
import sys
import time
import tracemalloc

os.environ["OFFLINE_ONLY"] = "true"

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.offline_guard import install_offline_network_guard
from core.providers import provider_manager
from core.skill_registry import skill_registry
from core.semantic_code import semantic_code_engine
from core.math_engine import math_engine
from core.verification_engine import verification_engine


def measure():
    install_offline_network_guard()
    tracemalloc.start()
    t0 = time.perf_counter()

    # 1. Skill discovery + Semantic code index
    t_idx0 = time.perf_counter()
    stats = semantic_code_engine.index_workspace(force=True)
    idx_ms = round((time.perf_counter() - t_idx0) * 1000, 2)

    # 2. SymPy + Z3 offline math
    t_math0 = time.perf_counter()
    sym = math_engine.solve_equation("x^2 - 5*x + 6 = 0")
    z3r = math_engine.check_universal_inequality_z3(lambda z3: (z3.Int("x") * z3.Int("x") > z3.Int("x"), {"x": z3.Int("x")}))
    math_ms = round((time.perf_counter() - t_math0) * 1000, 2)

    # 3. Verification
    t_ver0 = time.perf_counter()
    vrep = verification_engine.verify_response("17 * 23 + 9 = 400. Assuming x > 0, x^2 > 0.")
    ver_ms = round((time.perf_counter() - t_ver0) * 1000, 2)

    curr_mem, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # 4. Check local llama.cpp model readiness
    llama_ok, llama_msg = provider_manager.get_adapter("llamacpp").is_configured()

    report = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "offline_only": True,
        "host_runtime": {
            "python_traced_peak_mb": round(peak_mem / (1024 * 1024), 2),
            "total_startup_and_bench_ms": round((time.perf_counter() - t0) * 1000, 2),
        },
        "components": {
            "semantic_code_index_ms": idx_ms,
            "indexed_files": stats["files"],
            "indexed_symbols": stats["symbols"],
            "skills_loaded": len(skill_registry.skills),
            "sympy_and_z3_ms": math_ms,
            "verification_ms": ver_ms,
        },
        "llamacpp_qwen3_1_7b": {
            "configured": llama_ok,
            "status": llama_msg,
            "model_load_time_ms": "NOT_MEASURED (binary/GGUF not present on host)",
            "tokens_per_sec": "NOT_MEASURED (binary/GGUF not present on host)",
            "first_token_latency_ms": "NOT_MEASURED (binary/GGUF not present on host)",
        },
    }
    (PROJECT_ROOT / "evaluation" / "offline_cpu_benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    measure()
