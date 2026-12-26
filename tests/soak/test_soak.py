#!/usr/bin/env python3
"""
HYDRA Long-Run Soak & Memory Leak Test (Phase 5)
================================================
Executes 100 consecutive autonomous tasks, tracking memory growth,
latency drift, artifact accumulation, and state corruption over sustained runs.

Usage:
    python tests/soak/test_soak.py [--runs 100]
"""

import sys
import time
import asyncio
import argparse
import tracemalloc
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.agent import hydra_agent
from core.artifacts import task_manager


def run_soak_test(num_runs: int = 100):
    print("\n============================================================")
    print(f"  HYDRA SUSTAINED SOAK TEST ({num_runs} CONSECUTIVE EXECUTIONS)")
    print("============================================================")

    tracemalloc.start()
    mem_start, _ = tracemalloc.get_traced_memory()

    latencies = []
    failed_runs = 0
    corrupted_states = 0

    t_start = time.time()

    for i in range(1, num_runs + 1):
        t0 = time.time()
        query = f"Calculate 4381 * 2946 for soak cycle {i}"
        res = asyncio.run(hydra_agent.execute_task(query, read_only=True))
        dur_ms = (time.time() - t0) * 1000.0
        latencies.append(dur_ms)

        if res.get("status") != "completed":
            failed_runs += 1

        t_id = res.get("task_id")
        if t_id:
            st = task_manager.load_state(t_id)
            if not st or st.task_id != t_id:
                corrupted_states += 1

        if i % 25 == 0 or i == num_runs:
            curr_mem, peak_mem = tracemalloc.get_traced_memory()
            mem_mb = curr_mem / (1024 * 1024)
            peak_mb = peak_mem / (1024 * 1024)
            avg_lat = sum(latencies[-25:]) / len(latencies[-25:])
            print(f"  [Cycle {i:>3}/{num_runs}] Current Mem: {mem_mb:>5.2f}MB | Peak: {peak_mb:>5.2f}MB | Recent Latency: {avg_lat:>5.1f}ms")

    mem_end, peak_total = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    total_time = round(time.time() - t_start, 2)
    mem_drift_kb = (mem_end - mem_start) / 1024.0

    # Latency percentiles
    sorted_lat = sorted(latencies)
    min_lat = round(sorted_lat[0], 2)
    median_lat = round(sorted_lat[len(sorted_lat) // 2], 2)
    p95_lat = round(sorted_lat[int(len(sorted_lat) * 0.95)], 2)
    max_lat = round(sorted_lat[-1], 2)

    print("\n------------------------------------------------------------")
    print("  SOAK TEST METRICS & SUSTAINED STABILITY SUMMARY")
    print("------------------------------------------------------------")
    print(f"  Total Executions Completed  : {num_runs}")
    print(f"  Failed Executions           : {failed_runs}")
    print(f"  Corrupted State Files       : {corrupted_states}")
    print(f"  Memory Drift (Net Growth)   : {mem_drift_kb:>6.2f} KB ({mem_drift_kb/num_runs:.2f} KB/run)")
    print(f"  Peak Memory Usage           : {peak_total / (1024*1024):>6.2f} MB")
    print(f"  Latency Distribution (ms)   : Min: {min_lat} | Median: {median_lat} | P95: {p95_lat} | Max: {max_lat}")
    print(f"  Total Soak Duration         : {total_time}s")
    print("============================================================\n")

    assert failed_runs == 0, f"Soak failures detected: {failed_runs}"
    assert corrupted_states == 0, f"Soak state corruptions detected: {corrupted_states}"
    # Memory drift should be negligible (<50KB per run)
    assert (mem_drift_kb / num_runs) < 50.0, f"Excessive memory drift: {mem_drift_kb/num_runs:.2f} KB/run"

    print(f"  [PASS] {num_runs}-run soak test passed with stable memory and zero corrupted states.")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=100, help="Number of soak execution cycles")
    args = parser.parse_args()
    success = run_soak_test(num_runs=args.runs)
    sys.exit(0 if success else 1)
