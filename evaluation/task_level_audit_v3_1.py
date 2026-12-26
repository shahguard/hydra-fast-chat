#!/usr/bin/env python3
"""
HYDRA V3.1 Task-Level Benchmark Investigation (Non-Destructive)
===============================================================
Preserves original 50-task dataset and original aggregate result files.
Runs per-task comparison across Qwen, DeepSeek, Full Collaboration, and
V3.1 Selective Routing, saving detailed per-task metrics to
evaluation/v31_task_level_results.json.
"""

import asyncio
import json
import pathlib
import sys
import time
from collections import defaultdict
from typing import Any, Dict, List

from dotenv import load_dotenv
load_dotenv()

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from evaluation.collaboration_benchmark import build_50_tasks, check_correctness
from core.architecture_router import multi_arch_router, RoutingConstraints
from core.providers import provider_manager
from core.providers.base import ProviderRequest
from core.collaboration import collaborator
from core.verifier import ResponseVerifier


async def run_task_level_audit():
    tasks = build_50_tasks()
    sem = asyncio.Semaphore(5)

    qwen = provider_manager.get_adapter("qwen")
    deepseek = provider_manager.get_adapter("deepseek")

    async def eval_one_task(t: Dict[str, Any]) -> Dict[str, Any]:
        async with sem:
            d = multi_arch_router.route(t["prompt"], RoutingConstraints())

            async def run_single(adapter):
                resp = await adapter.generate(
                    ProviderRequest(messages=[{"role": "user", "content": t["prompt"]}], max_tokens=300, timeout=30.0),
                    max_retries=1,
                )
                v = ResponseVerifier.verify_by_intent(t["intent"], resp.content) if resp.success else None
                corr = check_correctness(t, resp.content) if resp.success else False
                return {
                    "success": resp.success,
                    "correct": corr,
                    "verified": bool(v and v.is_valid),
                    "verifier_err": v.error_message if (v and not v.is_valid) else resp.error_message,
                    "latency_ms": resp.latency_ms,
                    "tokens": resp.usage.total_tokens,
                }

            async def run_collab():
                t0 = time.time()
                res = await collaborator.collaborate(t["prompt"], intent=t["intent"], providers=["qwen", "deepseek"])
                lat = round((time.time() - t0) * 1000, 2)
                v = ResponseVerifier.verify_by_intent(t["intent"], res.final_answer) if res.success else None
                corr = check_correctness(t, res.final_answer) if res.success else False
                return {
                    "success": res.success,
                    "correct": corr,
                    "verified": bool(v and v.is_valid),
                    "latency_ms": lat,
                    "tokens": sum(c.tokens for c in res.candidates),
                    "winner": res.winning_provider,
                    "disagreement": res.disagreement_detected,
                }

            q_out, d_out, c_out = await asyncio.gather(run_single(qwen), run_single(deepseek), run_collab())

            # Selective routing mirrors evaluation/selective_benchmark_v3_1.py logic
            if d.complexity == "high":
                sel_mode = "selective_collab"
                sel_out = c_out
            else:
                prov = "qwen" if d.selected_provider == "local_python" else d.selected_provider
                sel_mode = prov
                sel_out = q_out if prov == "qwen" else d_out

            return {
                "id": t["id"],
                "category": t["category"],
                "intent": t["intent"],
                "router_intent": d.intent,
                "router_confidence": d.confidence,
                "router_complexity": d.complexity,
                "selective_mode": sel_mode,
                "qwen": q_out,
                "deepseek": d_out,
                "collab": c_out,
                "selective": sel_out,
            }

    rows = await asyncio.gather(*[eval_one_task(t) for t in tasks])

    # Aggregate category and escalation metrics
    by_cat: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"n": 0, "qwen_corr": 0, "ds_corr": 0, "collab_corr": 0, "sel_corr": 0, "qwen_ver": 0, "sel_ver": 0, "escalated": 0})
    escalated_rows = [r for r in rows if r["selective_mode"] == "selective_collab"]
    collab_improved = sum(1 for r in escalated_rows if r["collab"]["correct"] and not r["qwen"]["correct"])
    collab_regressed = sum(1 for r in escalated_rows if not r["collab"]["correct"] and r["qwen"]["correct"])
    unnecessary_esc = sum(1 for r in escalated_rows if r["qwen"]["correct"] and r["collab"]["correct"])

    for r in rows:
        c = by_cat[r["category"]]
        c["n"] += 1
        c["qwen_corr"] += int(r["qwen"]["correct"])
        c["ds_corr"] += int(r["deepseek"]["correct"])
        c["collab_corr"] += int(r["collab"]["correct"])
        c["sel_corr"] += int(r["selective"]["correct"])
        c["qwen_ver"] += int(r["qwen"]["verified"])
        c["sel_ver"] += int(r["selective"]["verified"])
        c["escalated"] += int(r["selective_mode"] == "selective_collab")

    summary = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_tasks": len(rows),
        "escalated_count": len(escalated_rows),
        "collab_improved_over_qwen": collab_improved,
        "collab_regressed_vs_qwen": collab_regressed,
        "unnecessary_escalations_qwen_already_right": unnecessary_esc,
        "by_category": dict(by_cat),
        "tasks": rows,
    }
    out_file = PROJECT_ROOT / "evaluation" / "v31_task_level_results.json"
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "tasks"}, indent=2))


if __name__ == "__main__":
    asyncio.run(run_task_level_audit())
