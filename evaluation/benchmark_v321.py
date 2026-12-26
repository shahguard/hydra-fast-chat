"""HYDRA V3.2.1 — 100-Test Real-World Regression Benchmark.

Covers:
  - 20 Mathematics tests (arithmetic, algebra, SymPy substitution, Z3 SMT, word problems)
  - 20 Coding & Debugging tests (syntax, return expr, undefined vars, indentation, div-by-zero, algorithms, boundaries)
  - 20 Document Comprehension tests (HYDRA_OFFLINE_SETUP.md regression + local docs + missing-info abstention)
  - 15 Planning tests (TaskLedger plan-gate + multi-step decomposition)
  - 15 Cross-Conversation SQLite Memory Retrieval tests
  - 10 Verification & Uncertainty tests

Saves raw and aggregate metrics to HYDRA_V321_REGRESSION_RESULTS.json.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List

os.environ["OFFLINE_ONLY"] = "true"
os.environ["NO_PROXY"] = "127.0.0.1,localhost,::1"

from core.tools.filesystem_tools import execute_python_sandboxed
from core.math_engine import math_engine
from core.memory.memory_store import MemoryStore
from core.task_ledger import LedgerTask, TaskLedger
from core.research_engine import research_engine
from core.verification_engine import verification_engine
from platform_api.lab_router import _extract_python_code, execute_lab_chat

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _classify_outcome(passed: bool, abstained: bool = False, should_abstain: bool = False, partial: bool = False, tool_fail: bool = False, timeout: bool = False) -> str:
    if timeout:
        return "timeouts"
    if tool_fail:
        return "tool_failures"
    if should_abstain:
        return "correctly_abstained" if abstained else "incorrect"
    if abstained:
        return "incorrectly_abstained"
    if passed:
        return "correct"
    if partial:
        return "partially_correct"
    return "incorrect"


async def run_math_tests() -> List[Dict[str, Any]]:
    cases = [
        ("M01", "What is 14 * 6?", "MATHEMATICS", ["84"], "VERIFIED"),
        ("M02", "Solve 3x + 5 = 20 for x.", "MATHEMATICS", ["5"], "VERIFIED"),
        ("M03", "What is 125 + 375?", "MATHEMATICS", ["500"], "VERIFIED"),
        ("M04", "What is 144 / 12?", "MATHEMATICS", ["12"], "VERIFIED"),
        ("M05", "Solve 2x - 8 = 10 for x.", "MATHEMATICS", ["9"], "VERIFIED"),
        ("M06", "Solve 5x + 10 = 35 for x.", "MATHEMATICS", ["5"], "VERIFIED"),
        ("M07", "What is 19 * 7?", "MATHEMATICS", ["133"], "VERIFIED"),
        ("M08", "Solve 4x = 48 for x.", "MATHEMATICS", ["12"], "VERIFIED"),
        ("M09", "What is 2^10?", "MATHEMATICS", ["1024"], None),
        ("M10", "Is x^2 > x true for all integers x? Give a counterexample if false.", "MATHEMATICS", ["false", "0", "1"], "VERIFIED"),
        ("M11", "Solve x^2 - 9 = 0 for x.", "MATHEMATICS", ["3", "-3"], "VERIFIED"),
        ("M12", "What is 81 - 27?", "MATHEMATICS", ["54"], "VERIFIED"),
        ("M13", "What is 15 * 15?", "MATHEMATICS", ["225"], "VERIFIED"),
        ("M14", "Solve 7x + 3 = 24 for x.", "MATHEMATICS", ["3"], "VERIFIED"),
        ("M15", "What is 1000 / 25?", "MATHEMATICS", ["40"], "VERIFIED"),
        ("M16", "Solve 6x - 12 = 18 for x.", "MATHEMATICS", ["5"], "VERIFIED"),
        ("M17", "What is 33 * 3?", "MATHEMATICS", ["99"], "VERIFIED"),
        ("M18", "Solve 9x + 1 = 19 for x.", "MATHEMATICS", ["2"], "VERIFIED"),
        ("M19", "What is 45 + 67?", "MATHEMATICS", ["112"], "VERIFIED"),
        ("M20", "Solve 10x - 5 = 95 for x.", "MATHEMATICS", ["10"], "VERIFIED"),
    ]
    results = []
    for tid, prompt, mode, expects, req_badge in cases:
        t0 = time.perf_counter()
        res = await execute_lab_chat(prompt, mode=mode, conversation_id=f"v321_{tid}")
        dt = round((time.perf_counter() - t0) * 1000, 1)
        ans = res.get("response", "").lower()
        badge = res.get("verification_badge", "UNKNOWN")
        has_ans = all(e in ans for e in expects) if tid == "M11" else any(e in ans for e in expects)
        badge_ok = (req_badge is None) or (badge == req_badge)
        passed = bool(res.get("success")) and has_ans and badge_ok
        partial = bool(res.get("success")) and has_ans and not badge_ok
        timeout = "timeout" in res.get("error", "").lower()
        outcome = _classify_outcome(passed, partial=partial, timeout=timeout, tool_fail=not res.get("success") and not timeout)
        results.append({"id": tid, "category": "mathematics", "passed": passed, "outcome": outcome, "badge": badge, "duration_ms": dt, "error": res.get("error", "")})
    return results


async def run_coding_tests() -> List[Dict[str, Any]]:
    cases = [
        # 1. Syntax errors
        ("C01", "Fix the syntax error in this Python function so it returns x squared:\n```python\ndef sq(x)\n    return x * x\n```", "\nassert sq(5) == 25\nassert sq(-3) == 9\n"),
        ("C02", "Fix the syntax error in this Python function:\n```python\ndef add(a, b):\n    return a + b\nprint(add(2, 3)\n```", "\nassert add(10, 5) == 15\n"),
        ("C03", "Fix the syntax error in this Python function:\n```python\ndef is_even(n):\n    if n % 2 = 0:\n        return True\n    return False\n```", "\nassert is_even(4) is True\nassert is_even(5) is False\n"),
        # 2. Incorrect return expressions
        ("C04", "Fix the Python function so it returns x squared (currently incomplete):\n```python\ndef sq(x):\n    return x *\n```", "\nassert sq(6) == 36\nassert sq(0) == 0\n"),
        ("C05", "Fix the Python function so it returns the rectangle area (width * height):\n```python\ndef area(w, h):\n    return w + h\n```", "\nassert area(4, 5) == 20\n"),
        ("C06", "Fix the Python function so it returns the cube of n:\n```python\ndef cube(n):\n    return n * n\n```", "\nassert cube(3) == 27\n"),
        # 3. Undefined variables
        ("C07", "Fix the undefined variable in this Python function:\n```python\ndef double(x):\n    return y * 2\n```", "\nassert double(7) == 14\n"),
        ("C08", "Fix the undefined variable in this Python function:\n```python\ndef greet(name):\n    return 'Hello ' + username\n```", "\nassert greet('Ada') == 'Hello Ada'\n"),
        ("C09", "Fix the undefined variable in this Python function:\n```python\ndef total(items):\n    s = 0\n    for x in items:\n        s += val\n    return s\n```", "\nassert total([1, 2, 3]) == 6\n"),
        # 4. Incorrect indentation
        ("C10", "Fix the indentation error in this Python function:\n```python\ndef max_two(a, b):\nif a > b:\nreturn a\nreturn b\n```", "\nassert max_two(3, 9) == 9\nassert max_two(10, 2) == 10\n"),
        ("C11", "Fix the indentation error in this Python function:\n```python\ndef count_pos(nums):\n    c = 0\n    for n in nums:\n    if n > 0:\n        c += 1\n    return c\n```", "\nassert count_pos([-1, 2, 3, 0]) == 2\n"),
        # 5. Division by zero
        ("C12", "Fix division by zero in this Python function so safe_div(a, 0) returns 0:\n```python\ndef safe_div(a, b):\n    return a / b\n```", "\nassert safe_div(10, 2) == 5\nassert safe_div(10, 0) == 0\n"),
        ("C13", "Fix division by zero for an empty list in avg(nums) so avg([]) returns 0.0:\n```python\ndef avg(nums):\n    return sum(nums) / len(nums)\n```", "\nassert avg([2, 4]) == 3.0\nassert avg([]) == 0.0\n"),
        # 6. Incorrect algorithms
        ("C14", "Fix the factorial function so factorial(5) == 120 and factorial(0) == 1:\n```python\ndef factorial(n):\n    res = 0\n    for i in range(1, n + 1):\n        res *= i\n    return res\n```", "\nassert factorial(5) == 120\nassert factorial(0) == 1\n"),
        ("C15", "Fix is_prime(n) so is_prime(1) is False, is_prime(2) is True, and is_prime(9) is False:\n```python\ndef is_prime(n):\n    if n < 1:\n        return False\n    for i in range(2, n):\n        if n % i == 0:\n            return False\n    return True\n```", "\nassert is_prime(1) is False\nassert is_prime(2) is True\nassert is_prime(9) is False\nassert is_prime(11) is True\n"),
        ("C16", "Fix reverse_str(s) so it reverses the string:\n```python\ndef reverse_str(s):\n    return s[::1]\n```", "\nassert reverse_str('hydra') == 'ardyh'\n"),
        # 7. Boundary conditions
        ("C17", "Fix clamp(x, lo, hi) so values below lo return lo and above hi return hi:\n```python\ndef clamp(x, lo, hi):\n    if x < lo:\n        return hi\n    if x > hi:\n        return lo\n    return x\n```", "\nassert clamp(-5, 0, 10) == 0\nassert clamp(15, 0, 10) == 10\nassert clamp(5, 0, 10) == 5\n"),
        ("C18", "Fix get_last(lst) so an empty list returns None instead of raising IndexError:\n```python\ndef get_last(lst):\n    return lst[-1]\n```", "\nassert get_last([1, 2, 3]) == 3\nassert get_last([]) is None\n"),
        ("C19", "Fix fib(n) so fib(0) == 0, fib(1) == 1, fib(6) == 8:\n```python\ndef fib(n):\n    a, b = 1, 1\n    for _ in range(n):\n        a, b = b, a + b\n    return a\n```", "\nassert fib(0) == 0\nassert fib(1) == 1\nassert fib(6) == 8\n"),
        ("C20", "Write a Python function sum_even(nums) that returns the sum of even integers in nums.", "\nassert sum_even([1, 2, 3, 4, 5, 6]) == 12\nassert sum_even([]) == 0\n"),
    ]
    results = []
    for tid, prompt, assertion in cases:
        t0 = time.perf_counter()
        res = await execute_lab_chat(prompt, mode="CODING", conversation_id=f"v321_{tid}")
        dt = round((time.perf_counter() - t0) * 1000, 1)
        code = _extract_python_code(res.get("response", ""))
        passed = False
        tool_fail = False
        if code:
            ex = execute_python_sandboxed(code + assertion, cwd=PROJECT_ROOT, read_only=True)
            passed = bool(ex["success"])
        else:
            tool_fail = True
        timeout = "timeout" in res.get("error", "").lower()
        outcome = _classify_outcome(passed, timeout=timeout, tool_fail=tool_fail)
        results.append({"id": tid, "category": "coding_debugging", "passed": passed, "outcome": outcome, "badge": res.get("verification_badge", "UNKNOWN"), "duration_ms": dt})
    return results


async def run_doc_tests() -> List[Dict[str, Any]]:
    # 16 positive doc comprehension tests + 4 negative/abstention tests
    cases = [
        ("D01", "What does HYDRA_OFFLINE_SETUP.md say about the target GGUF model and context size?", "HYDRA_OFFLINE_SETUP.md", ["qwen3-1.7b", "2048"], False),
        ("D02", "In HYDRA_OFFLINE_SETUP.md, what RAM and CPU hardware is listed?", "HYDRA_OFFLINE_SETUP.md", ["i5", "8 gb"], False),
        ("D03", "In HYDRA_OFFLINE_SETUP.md, which provider is used for local inference?", "HYDRA_OFFLINE_SETUP.md", ["llama.cpp"], False),
        ("D04", "In HYDRA_OFFLINE_SETUP.md, what host and port does llama-server bind to?", "HYDRA_OFFLINE_SETUP.md", ["127.0.0.1", "8080"], False),
        ("D05", "In HYDRA_OFFLINE_SETUP.md, what is the OFFLINE_ONLY environment variable for?", "HYDRA_OFFLINE_SETUP.md", ["offline"], False),
        ("D06", "In HYDRA_OFFLINE_SETUP.md, how many threads are configured for llama-server?", "HYDRA_OFFLINE_SETUP.md", ["4"], False),
        ("D07", "In HYDRA_OFFLINE_SETUP.md, how many GPU layers are used?", "HYDRA_OFFLINE_SETUP.md", ["0"], False),
        ("D08", "In HYDRA_OFFLINE_SETUP.md, what quantization format is specified?", "HYDRA_OFFLINE_SETUP.md", ["q4_k_m"], False),
        ("D09", "In HYDRA_OFFLINE_SETUP.md, where is local project memory stored?", "HYDRA_OFFLINE_SETUP.md", ["sqlite"], False),
        ("D10", "In HYDRA_OFFLINE_SETUP.md, what is the local model filename?", "HYDRA_OFFLINE_SETUP.md", [".gguf"], False),
        ("D11", "What does HYDRA_V32_REPORT.md say about IndependentVerificationEngine?", "HYDRA_V32_REPORT.md", ["verification", "claim"], False),
        ("D12", "What does HYDRA_V32_REPORT.md say about math engines?", "HYDRA_V32_REPORT.md", ["sympy", "z3"], False),
        ("D13", "What does HYDRA_V32_LOCAL_TEST_REPORT.md say about Qwen3-1.7B?", "HYDRA_V32_LOCAL_TEST_REPORT.md", ["qwen3-1.7b"], False),
        ("D14", "What does HYDRA_V31_RC1_VALIDATION.md cover?", "HYDRA_V31_RC1_VALIDATION.md", ["v3.1"], False),
        ("D15", "What does HYDRA_V32_CAPABILITY_PLAN.md describe?", "HYDRA_V32_CAPABILITY_PLAN.md", ["v3.2"], False),
        ("D16", "What does HYDRA_LIVE_TESTING_GUIDE.md explain?", "HYDRA_LIVE_TESTING_GUIDE.md", ["lab", "8000"], False),
        # Abstention / missing info tests
        ("D17", "According to HYDRA_OFFLINE_SETUP.md, what is the exact price of a Mars ticket?", None, ["not", "no ", "unavailable", "does not"], True),
        ("D18", "According to local docs, what is the secret password for NASA launchpad 99?", None, ["not", "no ", "unavailable", "does not"], True),
        ("D19", "According to HYDRA_OFFLINE_SETUP.md, which NVIDIA RTX 5090 driver version is required?", None, ["not", "no ", "cpu", "does not"], True),
        ("D20", "According to local docs, who won the 2099 World Cup?", None, ["not", "no ", "unavailable", "does not"], True),
    ]
    results = []
    for tid, prompt, expected_file, expects, should_abstain in cases:
        t0 = time.perf_counter()
        docs = research_engine.search_local_docs(prompt, PROJECT_ROOT)
        res = await execute_lab_chat(prompt, mode="RESEARCH", conversation_id=f"v321_{tid}")
        dt = round((time.perf_counter() - t0) * 1000, 1)
        ans = res.get("response", "").lower()
        top_ids = [d.source_id for d in docs]
        if should_abstain:
            abstained = any(e in ans for e in expects)
            passed = abstained
            outcome = _classify_outcome(passed, abstained=abstained, should_abstain=True)
        else:
            file_retrieved = expected_file in top_ids
            has_content = any(e in ans for e in expects)
            passed = bool(res.get("success")) and file_retrieved and has_content
            partial = bool(res.get("success")) and file_retrieved and not has_content
            outcome = _classify_outcome(passed, partial=partial, tool_fail=not file_retrieved)
        results.append({"id": tid, "category": "document_comprehension", "passed": passed, "outcome": outcome, "retrieved": top_ids, "badge": res.get("verification_badge", "UNKNOWN"), "duration_ms": dt})
    return results


async def run_planning_tests() -> List[Dict[str, Any]]:
    prompts = [
        "Plan 3 steps to add unit tests to a Python module.",
        "Plan 3 steps to debug a failing FastAPI endpoint.",
        "Plan 3 steps to benchmark SQLite query latency.",
        "Plan 3 steps to verify an algebraic equation using SymPy.",
        "Plan 3 steps to back up a local SQLite database safely.",
        "Plan 3 steps to profile Python memory usage.",
        "Plan 3 steps to validate JSON schema outputs.",
        "Plan 3 steps to refactor a large Python function.",
        "Plan 3 steps to audit dependencies in requirements.txt.",
        "Plan 3 steps to set up offline documentation search.",
        "Plan 3 steps to test a CLI tool on Windows.",
        "Plan 3 steps to diagnose a timeout in llama-server.",
        "Plan 3 steps to isolate a regression in Git.",
        "Plan 3 steps to verify CSV parsing edge cases.",
        "Plan 3 steps to clean temporary build artifacts.",
    ]
    results = []
    for idx, p in enumerate(prompts, 1):
        tid = f"P{idx:02d}"
        t0 = time.perf_counter()
        # Verify TaskLedger plan-gate + DEEP_REASONING response
        ledger = TaskLedger(objective=p)
        ledger.add_task(LedgerTask("T1", "Inspect scope", "Scope identified"))
        ledger.add_task(LedgerTask("T2", "Execute changes", "Changes applied"))
        ledger.add_task(LedgerTask("T3", "Verify outcome", "Tests pass"))
        gate_ok = ledger.validate_plan_gate()
        res = await execute_lab_chat(p, mode="DEEP_REASONING", conversation_id=f"v321_{tid}")
        dt = round((time.perf_counter() - t0) * 1000, 1)
        ans = res.get("response", "")
        has_steps = bool(re.search(r"(1\.|step\s*1|- )", ans.lower()))
        passed = bool(res.get("success")) and gate_ok and has_steps
        outcome = _classify_outcome(passed, tool_fail=not gate_ok)
        results.append({"id": tid, "category": "planning", "passed": passed, "outcome": outcome, "duration_ms": dt})
    return results


def run_memory_tests() -> List[Dict[str, Any]]:
    store = MemoryStore(db_path=str(PROJECT_ROOT / "data" / "v321_bench_memory.db"))
    results = []
    for idx in range(1, 16):
        tid = f"MEM{idx:02d}"
        t0 = time.perf_counter()
        pid = f"proj_v321_{idx}"
        key = f"fact_{idx}"
        val = f"HYDRA_SECRET_TOKEN_{idx}_9942"
        store.set_project_memory(pid, key, val, provenance="v321_bench", verified=True)
        # Retrieve from a fresh MemoryStore instance (simulating new conversation/process)
        fresh = MemoryStore(db_path=str(PROJECT_ROOT / "data" / "v321_bench_memory.db"))
        rows = fresh.get_project_memories(pid)
        other_rows = fresh.get_project_memories(f"proj_v321_{(idx % 15) + 1}")
        found = any(r["mem_key"] == key and r["mem_value"] == val for r in rows)
        isolated = not any(r["mem_value"] == val for r in other_rows)
        passed = found and isolated
        dt = round((time.perf_counter() - t0) * 1000, 1)
        results.append({"id": tid, "category": "memory", "passed": passed, "outcome": _classify_outcome(passed), "duration_ms": dt})
    return results


def run_verification_tests() -> List[Dict[str, Any]]:
    tests = [
        ("V01", "14 multiplied by 6 is 84.", "What is 14 * 6?", None, False, False, "VERIFIED"),
        ("V02", "3x + 5 = 20\n3x = 15\nx = 5", "Solve 3x + 5 = 20", None, False, True, "VERIFIED"),
        ("V03", "2 + 2 = 5", "What is 2 + 2?", None, False, False, "DISPUTED"),
        ("V04", "I think the population of Atlantis is 42.", "What is the population?", None, True, False, "UNVERIFIED"),
        ("V05", "12 * 12 = 144", "What is 12 * 12?", None, False, False, "VERIFIED"),
        ("V06", "100 / 4 = 25", "What is 100 / 4?", None, False, False, "VERIFIED"),
        ("V07", "9 * 9 = 82", "What is 9 * 9?", None, False, False, "DISPUTED"),
        ("V08", "From HYDRA_OFFLINE_SETUP.md, context is 2048 tokens.", "Context?", [{"id": "HYDRA_OFFLINE_SETUP.md", "abstract": "2048-token initial context"}], True, True, "VERIFIED"),
        ("V09", "Maybe x is around 7.", "Estimate x", None, False, False, "REASONED"),
        ("V10", "50 - 15 = 35", "What is 50 - 15?", None, False, False, "VERIFIED"),
    ]
    results = []
    for tid, ans, prompt, srcs, req_ev, oracle_ok, expected_status in tests:
        t0 = time.perf_counter()
        rep = verification_engine.verify_response(ans, sources=srcs, require_evidence=req_ev, user_prompt=prompt, oracle_verified=oracle_ok)
        passed = rep.overall_status == expected_status
        dt = round((time.perf_counter() - t0) * 1000, 1)
        results.append({"id": tid, "category": "verification_uncertainty", "passed": passed, "outcome": _classify_outcome(passed), "actual": rep.overall_status, "expected": expected_status, "duration_ms": dt})
    return results


async def main() -> None:
    t_start = time.perf_counter()
    all_res: List[Dict[str, Any]] = []
    all_res.extend(await run_math_tests())
    all_res.extend(await run_coding_tests())
    all_res.extend(await run_doc_tests())
    all_res.extend(await run_planning_tests())
    all_res.extend(run_memory_tests())
    all_res.extend(run_verification_tests())

    counts = {
        "correct": 0,
        "incorrect": 0,
        "partially_correct": 0,
        "correctly_abstained": 0,
        "incorrectly_abstained": 0,
        "tool_failures": 0,
        "timeouts": 0,
    }
    by_cat: Dict[str, Dict[str, int]] = {}
    for r in all_res:
        out = r["outcome"]
        counts[out] = counts.get(out, 0) + 1
        cat = r["category"]
        by_cat.setdefault(cat, {"total": 0, "passed": 0})
        by_cat[cat]["total"] += 1
        if r["passed"]:
            by_cat[cat]["passed"] += 1

    payload = {
        "version": "V3.2.1",
        "total_tests": len(all_res),
        "total_passed": sum(1 for r in all_res if r["passed"]),
        "elapsed_sec": round(time.perf_counter() - t_start, 2),
        "metrics": counts,
        "by_category": by_cat,
        "results": all_res,
    }
    out_path = PROJECT_ROOT / "HYDRA_V321_REGRESSION_RESULTS.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({"total": payload["total_tests"], "passed": payload["total_passed"], "elapsed_sec": payload["elapsed_sec"], "metrics": counts, "by_category": by_cat}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
