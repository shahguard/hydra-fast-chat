#!/usr/bin/env python3
"""
HYDRA V3.1 Selective Routing & Collaboration Benchmark (50 Tasks)
=================================================================
Evaluates V3.1 two-provider routing (Qwen default, DeepSeek specialist,
Tier-0 deterministic calculator, and selective collaboration only for
high-complexity tasks) against the 50-task baseline.
"""

import asyncio
import json
import pathlib
import sys
import time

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


async def run_v3_1_benchmark():
    tasks = build_50_tasks()
    sem = asyncio.Semaphore(5)
    route_counts = {"local_python": 0, "qwen": 0, "deepseek": 0, "selective_collab": 0}

    async def eval_task(t):
        async with sem:
            d = multi_arch_router.route(t["prompt"], RoutingConstraints())
            t0 = time.time()
            if d.complexity == "high":
                route_counts["selective_collab"] += 1
                res = await collaborator.collaborate(t["prompt"], intent=t["intent"], providers=["qwen", "deepseek"])
                content = res.final_answer
                ok = res.success
                toks = sum(c.tokens for c in res.candidates)
                cost = 0.0
            else:
                prov = "qwen" if d.selected_provider == "local_python" else d.selected_provider
                route_counts[prov] += 1
                ad = provider_manager.get_adapter(prov)
                resp = await ad.generate(ProviderRequest(messages=[{"role": "user", "content": t["prompt"]}], max_tokens=300, timeout=30.0))
                content = resp.content
                ok = resp.success
                toks = resp.usage.total_tokens
                cost = resp.usage.estimated_cost_usd
            lat = round((time.time() - t0) * 1000, 2)
            v = ResponseVerifier.verify_by_intent(t["intent"], content) if ok else None
            corr = check_correctness(t, content) if ok else False
            return {"success": ok, "correct": corr, "verified": bool(v and v.is_valid), "latency_ms": lat, "tokens": toks, "cost": cost}

    rows = await asyncio.gather(*[eval_task(t) for t in tasks])
    n = len(rows)
    summary = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "version": "3.1.0-rc1",
        "route_distribution": route_counts,
        "api_success_rate": round(sum(1 for r in rows if r["success"]) * 100 / n, 1),
        "correctness_pct": round(sum(1 for r in rows if r["correct"]) * 100 / n, 1),
        "verification_pct": round(sum(1 for r in rows if r["verified"]) * 100 / n, 1),
        "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / n, 1),
        "total_tokens": sum(r["tokens"] for r in rows),
        "estimated_cost_usd": round(sum(r["cost"] for r in rows), 6),
    }
    (PROJECT_ROOT / "evaluation" / "v3_1_selective_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    asyncio.run(run_v3_1_benchmark())
