#!/usr/bin/env python3
"""Compare HydraEngine vs Stepwise Best-of-3 prompting on word_varied + distractor (Condition 8)."""

from __future__ import annotations

import json
import os
import pathlib
import sys
import time
from collections import Counter

os.environ["NO_PROXY"] = "127.0.0.1,localhost,::1"

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from hydra_engine.engine import HydraEngine
from hydra_engine.evaluate import make_bench_hard, score
from hydra_engine.llm import LocalLLM


def stepwise_best_of_3(llm: LocalLLM, q: str) -> str:
    schema = {"type": "object", "required": ["steps", "answer"], "properties": {"steps": {"type": "string"}, "answer": {"type": "string"}}}
    votes = []
    for i in range(3):
        o = llm.complete_json(
            q,
            schema,
            system="Think step by step in 'steps', then give only the final numeric answer in 'answer'.",
            temperature=0.0 if i == 0 else 0.7,
            seed=i,
            max_tokens=160,
            retries=0,
        )
        if o and str(o.get("answer", "")).strip():
            votes.append(str(o["answer"]).strip())
    return Counter(votes).most_common(1)[0][0] if votes else ""


def main() -> None:
    llm = LocalLLM("http://127.0.0.1:8080", ctx=4096)
    eng = HydraEngine(llm=llm)
    items = [it for it in make_bench_hard(101, 10) if it.get("cat") in ("word_varied", "distractor")]

    eng_ok, step3_ok = 0, 0
    t0 = time.perf_counter()
    for it in items:
        a = eng.ask(it["q"])
        if a.status != "ABSTAIN" and score(it, a.value or a.text):
            eng_ok += 1
        s3 = stepwise_best_of_3(llm, it["q"])
        if score(it, s3):
            step3_ok += 1

    # Also label vs_llm_only in reports/engine_v1_1_hard.json
    hard_path = PROJECT_ROOT / "reports" / "engine_v1_1_hard.json"
    if hard_path.exists():
        hard = json.loads(hard_path.read_text(encoding="utf-8-sig"))
        if "vs_llm_only" in hard:
            hard["vs_llm_only"]["comparison_label"] = "vs direct prompting (48-token answer)"
        hard["vs_stepwise_best_of_3_word_varied_distractor"] = {
            "n": len(items),
            "engine_acc": round(eng_ok / len(items), 4),
            "stepwise_best3_acc": round(step3_ok / len(items), 4),
            "margin": round((eng_ok - step3_ok) / len(items), 4),
            "elapsed_sec": round(time.perf_counter() - t0, 2),
        }
        hard_path.write_text(json.dumps(hard, indent=2), encoding="utf-8")
        print(json.dumps(hard["vs_stepwise_best_of_3_word_varied_distractor"], indent=2))


if __name__ == "__main__":
    main()
