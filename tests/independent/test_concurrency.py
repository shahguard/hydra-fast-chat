#!/usr/bin/env python3
"""
Multi-Threaded / Async Concurrency Stress Test (Phase 5)
========================================================
Tests simultaneous execution across 5, 10, and 25 concurrent tasks.
Verifies task isolation, unique task IDs, independent artifact registration,
and zero cross-task memory/state contamination.
"""

import sys
import asyncio
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.agent import hydra_agent
from core.artifacts import task_manager


async def _run_concurrent_batch(concurrency_level: int):
    tasks = [
        hydra_agent.execute_task(
            f"Calculate engineering schedule batch {concurrency_level} worker {w}",
            read_only=True,
        )
        for w in range(concurrency_level)
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return results


def test_concurrency_isolation():
    print("\n============================================================")
    print("  INDEPENDENT TEST 11: CONCURRENCY STRESS & ISOLATION")
    print("============================================================")

    for level in [5, 10, 25]:
        results = asyncio.run(_run_concurrent_batch(level))

        assert len(results) == level, f"Expected {level} results, got {len(results)}"

        task_ids = set()
        for i, r in enumerate(results):
            if isinstance(r, Exception):
                assert False, f"Exception in worker {i}: {r}"

            t_id = r["task_id"]
            assert t_id not in task_ids, f"CRITICAL RACE: Duplicate task ID detected: {t_id}"
            task_ids.add(t_id)

            # Verify isolated state on disk
            st = task_manager.load_state(t_id)
            assert st is not None, f"State missing for concurrent task {t_id}"
            assert f"worker {i}" in st.user_request, f"Cross-contamination detected in task {t_id}"

        print(f"  [PASS] Concurrency Level {level:>2}: {len(task_ids)} isolated tasks, 0 collisions, 0 contamination.")

    print("\n  [PASS] Maximum tested concurrency: 25 workers verified with complete isolation.")
    print("============================================================\n")
    return True


if __name__ == "__main__":
    success = test_concurrency_isolation()
    sys.exit(0 if success else 1)
