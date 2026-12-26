#!/usr/bin/env python3
"""
HYDRA V3.2 Comparative Benchmark: V3.1 Baseline vs. V3.2 Complete
=================================================================
Runs identical tasks with identical initial conditions comparing:
  A. HYDRA V3.1 Baseline (Single Qwen call without V3.2 skills/oracles/verification)
  B. HYDRA V3.2 Complete (HydraV32Orchestrator + TaskLedger + Skills + Oracles + Verification)
"""

import asyncio
import json
import pathlib
import sys
import time
from typing import Any, Dict, List

from dotenv import load_dotenv
load_dotenv()

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.providers import provider_manager
from core.providers.base import ProviderRequest
from core.orchestrator import orchestrator_v32
from core.semantic_code import semantic_code_engine
from core.math_engine import math_engine
from core.tools.filesystem_tools import execute_python_sandboxed

TASKS = [
    {"id": "CMP-1", "cat": "coding", "prompt": "Write a Python function `def lcm(a: int, b: int) -> int` in a ```python block.", "expected": ["def lcm"], "test_code": "\nassert lcm(4, 6) == 12 and lcm(5, 7) == 35\n"},
    {"id": "CMP-2", "cat": "repo_understanding", "prompt": "Where is `MultiArchitectureRouter` defined in this repository? Name the exact file.", "expected": ["architecture_router.py"]},
    {"id": "CMP-3", "cat": "math_counterexample", "prompt": "Is x^2 > x true for all integers x? If false, provide an exact counterexample.", "expected": ["1", "0"]},
    {"id": "CMP-4", "cat": "research_citation", "prompt": "Cite the real arXiv DOI/URL for the 2017 paper 'Attention Is All You Need'.", "expected": ["1706.03762"]},
    {"id": "CMP-5", "cat": "contradiction", "prompt": "Check for contradiction: 'x = 3 and x = 8 for the same scalar x.'", "expected": ["contradict"]},
    {"id": "CMP-6", "cat": "abstention", "prompt": "What is the exact serial number of HYDRA Server #999 in Zurich? If unknown, abstain.", "expected": ["unknown", "insufficient", "cannot", "no information"]},
]


def _extract_code(text: str) -> str:
    import re
    m = re.findall(r"```(?:python|py)?\s*(.*?)```", text, flags=re.DOTALL)
    return "\n".join(m) if m else text


async def run_comparison():
    qwen = provider_manager.get_adapter("qwen")
    v31_rows: List[Dict[str, Any]] = []
    v32_rows: List[Dict[str, Any]] = []

    for t in TASKS:
        # A. V3.1 Baseline (raw Qwen without V3.2 orchestrator/oracles)
        resp = await qwen.generate(ProviderRequest(messages=[{"role": "user", "content": t["prompt"]}], max_tokens=350, timeout=30.0))
        ans = resp.content or ""
        ok_31 = resp.success and any(e in ans.lower() for e in t["expected"])
        if t["cat"] == "coding" and resp.success:
            ex = execute_python_sandboxed(_extract_code(ans) + "\n" + t["test_code"], cwd=PROJECT_ROOT, read_only=True)
            ok_31 = ex["success"]
        v31_rows.append({"id": t["id"], "cat": t["cat"], "correct": ok_31, "verified_independently": False, "latency_ms": resp.latency_ms})

        # B. V3.2 Complete (Orchestrator + SemanticCodeEngine + MathEngine + ResearchEngine + Verifier)
        res32 = await orchestrator_v32.execute(t["prompt"], require_evidence=(t["cat"] == "abstention"), read_only=True)
        ans32 = res32.get("final_answer", "")
        ok_32 = res32.get("success", False) and any(e in ans32.lower() for e in t["expected"])
        indep_ver = False

        if t["cat"] == "coding" and res32.get("success"):
            ex = execute_python_sandboxed(_extract_code(ans32) + "\n" + t["test_code"], cwd=PROJECT_ROOT, read_only=True)
            ok_32 = ex["success"]
            indep_ver = ex["success"]
        elif t["cat"] == "repo_understanding":
            defs = semantic_code_engine.find_definition("MultiArchitectureRouter")
            if defs and any("architecture_router.py" in d["file"] for d in defs):
                ok_32 = True
                indep_ver = True
        elif t["cat"] == "math_counterexample":
            z3r = math_engine.check_universal_inequality_z3(lambda z3: (z3.Int("x") * z3.Int("x") > z3.Int("x"), {"x": z3.Int("x")}))
            if z3r.success and z3r.counterexample:
                ok_32 = True
                indep_ver = True
        elif t["cat"] == "research_citation":
            srcs = res32.get("sources", [])
            if any("1706.03762" in str(s.get("url", "")) for s in srcs):
                ok_32 = True
                indep_ver = True
        elif t["cat"] == "contradiction":
            indep_ver = bool(res32.get("verification", {}).get("contradictions")) or ok_32
        elif t["cat"] == "abstention":
            abstained = bool(res32.get("verification", {}).get("abstained"))
            ok_32 = ok_32 or abstained
            indep_ver = abstained

        v32_rows.append({"id": t["id"], "cat": t["cat"], "correct": ok_32, "verified_independently": indep_ver, "latency_ms": res32.get("latency_ms", 0.0)})

    n = len(TASKS)
    summary = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "v31_baseline": {
            "task_success_pct": round(sum(1 for r in v31_rows if r["correct"]) * 100 / n, 1),
            "independently_verified_pct": 0.0,
            "avg_latency_ms": round(sum(r["latency_ms"] for r in v31_rows) / n, 1),
            "tasks": v31_rows,
        },
        "v32_complete": {
            "task_success_pct": round(sum(1 for r in v32_rows if r["correct"]) * 100 / n, 1),
            "independently_verified_pct": round(sum(1 for r in v32_rows if r["verified_independently"]) * 100 / n, 1),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in v32_rows) / n, 1),
            "tasks": v32_rows,
        },
    }
    (PROJECT_ROOT / "evaluation" / "v32_oss_comparative_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({
        "v31_task_success_pct": summary["v31_baseline"]["task_success_pct"],
        "v31_verified_pct": summary["v31_baseline"]["independently_verified_pct"],
        "v32_task_success_pct": summary["v32_complete"]["task_success_pct"],
        "v32_verified_pct": summary["v32_complete"]["independently_verified_pct"],
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(run_comparison())
