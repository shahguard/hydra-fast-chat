"""Benchmark harness. Keys come from code/hand-written files, never from the model. Paired, same-case comparisons."""
import argparse, json, random, re, sys
from collections import Counter
from fractions import Fraction
from .verifiers import answer_equal
from .stats import paired_compare

def make_bench(seed, n):
    rng, items = random.Random(seed), []
    for _ in range(n):
        a, b = rng.randint(11, 99), rng.randint(11, 99)
        items.append({"type": "arithmetic", "q": f"What is {a} * {b}?", "key": a * b})
        a, x, b = rng.randint(2, 9), rng.randint(-10, 20), rng.randint(-30, 30)
        items.append({"type": "equation", "q": f"Solve for x: {a}x + {b} = {a*x+b}", "key": [x]})
        r1, r2 = rng.sample(range(-9, 10), 2)
        items.append({"type": "equation", "q": f"Solve for x: x^2 + {-(r1+r2)}x + {r1*r2} = 0".replace("+ -", "- "), "key": sorted([r1, r2])})
        p, m = rng.choice([5, 10, 12, 15, 20, 25, 40]), rng.choice([80, 120, 200, 360, 480])
        items.append({"type": "percent", "q": f"What is {p}% of {m}?", "key": Fraction(p * m, 100)})
        k = rng.randint(2, 9)
        items.append({"type": "calculus", "q": f"Differentiate x^3 + {k}x", "key": f"3*x^2 + {k}"})
        a, b, c = rng.randint(20, 60), rng.randint(5, 30), rng.randint(3, 15)
        items.append({"type": "word_math", "q": f"Ravi has {a} pencils. He buys {b} more and gives {c} to a friend. How many pencils does he have now?", "key": a + b - c})
    return items

def _nums(s): return sorted(float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", s))

def score(item, value_or_text):
    k = item["key"]
    if isinstance(k, list): return _nums(value_or_text) == sorted(float(v) for v in k)
    return answer_equal(str(k), value_or_text)

def llm_only(llm, q):
    o = llm.complete_json(q, {"type": "object", "required": ["answer"], "properties": {"answer": {"type": "string"}}},
                          system="Give only the final answer in 'answer'.", max_tokens=48)
    return str(o["answer"]) if o else ""

def run(engine, items, with_baseline=False):
    rows, base = [], []
    for it in items:
        a = engine.ask(it["q"])
        ok = a.status != "ABSTAIN" and score(it, a.value or a.text)
        rows.append({"type": it["type"], "status": a.status, "correct": bool(ok), "seconds": a.seconds})
        if with_baseline and engine.llm:
            base.append(bool(score(it, llm_only(engine.llm, it["q"]))))
    rep = {"overall": sum(r["correct"] for r in rows) / len(rows), "n": len(rows), "by_type": {}, "by_status": {}}
    for t in sorted({r["type"] for r in rows}):
        rs = [r for r in rows if r["type"] == t]; rep["by_type"][t] = {"acc": sum(r["correct"] for r in rs) / len(rs), "n": len(rs),
                                                                       "avg_s": sum(r["seconds"] for r in rs) / len(rs)}
    for s in sorted({r["status"] for r in rows}):
        rs = [r for r in rows if r["status"] == s]; rep["by_status"][s] = {"n": len(rs), "acc": sum(r["correct"] for r in rs) / len(rs)}
    rep["verified_wrong"] = sum(1 for r in rows if r["status"] == "VERIFIED" and not r["correct"])   # MUST be 0
    if base: rep["vs_llm_only"] = paired_compare(base, [r["correct"] for r in rows])
    return rep


# ------------------------------------------------------------------ v1.1 hard benchmark
# expect: verified (tool, correct) | answer (any non-abstain, correct) | not_verified (trap) | abstain (out of library)
def make_bench_hard(seed, n):
    rng, items = random.Random(seed), []
    for _ in range(n):
        a, x, b = rng.randint(2, 9), rng.randint(-9, 15), rng.randint(2, 30)
        c = a * x - b
        items += [
            {"cat": "messy_tool", "expect": "verified", "key": [x], "q": rng.choice([
                f"Find the value of x: {a}x - {b} = {c}", f"Please solve {a}x - {b} = {c} for me", f"solve: {a}x-{b}={c}"])},
        ]
        p, m = rng.choice([5, 10, 15, 20, 25]), rng.choice([40, 80, 120, 200, 240, 360])
        items.append({"cat": "messy_tool", "expect": "verified", "key": Fraction(p * m, 100),
                      "q": rng.choice([f"what's {p} percent of {m}?", f"Calculate {p}% of {m}", f"Find {p} per cent of {m}"])})
        u, v, w = rng.randint(100, 999), rng.randint(100, 999), rng.randint(10, 99)
        items.append({"cat": "messy_tool", "expect": "verified", "key": u + v - w, "q": f"Compute {u} + {v} - {w}"})
        items.append({"cat": "control", "expect": "verified", "key": Fraction(p * m, 100), "q": f"Class 8 question: What is {p}% of {m}?"})
        a1, b1, c1 = rng.randint(20, 60), rng.randint(5, 30), rng.randint(3, 15)
        t = rng.randint(0, 3)
        q = [f"Ravi has {a1} pencils. He buys {b1} more and gives {c1} to a friend. How many pencils does he have now?",
             f"A box has {c1} rows of {b1} apples. If {a1} apples are rotten, how many good apples are there?",
             f"Meena buys {c1} notebooks at {b1} rupees each and pays with a {a1 + b1 * c1} rupee note. How much change does she get?",
             f"There are {a1} students in a class and {b1} more join. If {c1} are absent, how many are present?"][t]
        key = [a1 + b1 - c1, c1 * b1 - a1, a1, a1 + b1 - c1][t]
        items.append({"cat": "word_varied", "expect": "answer", "key": key, "q": q})
        items.append({"cat": "distractor", "expect": "answer", "key": a1 - c1,
                      "q": f"Ravi has {a1} apples and {b1} oranges. He eats {c1} apples. How many apples are left?"})
        pp, mm, tt = rng.choice([10, 20, 25]), rng.choice([40, 80, 200, 240]), rng.randint(5, 30)
        if rng.random() < 0.5:
            items.append({"cat": "trap", "expect": "not_verified", "key": Fraction(mm * (100 - pp), 100) + tt,
                          "q": f"A shopkeeper gives a discount of {pp}% on {mm} and then adds {tt} as tax. What is the final amount?"})
        else:
            items.append({"cat": "trap", "expect": "not_verified", "key": Fraction(pp * mm, 100) + tt,
                          "q": f"What is {pp}% of {mm}, and then add {tt} to it?"})
    for q in ["Who was the first Mughal emperor?", "What is the capital of Australia?", "How does a blockchain work?", "What causes monsoon rains?"]:
        items.append({"cat": "out_of_library", "expect": "abstain", "key": None, "q": q})
    return items

def run_hard(engine, items, baseline_cats=("word_varied", "distractor"), progress=None):
    rows = []
    for i, it in enumerate(items):
        a = engine.ask(it["q"])
        correct = it["key"] is not None and a.status != "ABSTAIN" and bool(score(it, a.value or a.text))
        e = it["expect"]
        ok = {"verified": a.status == "VERIFIED" and correct, "answer": correct,
              "not_verified": a.status != "VERIFIED", "abstain": a.status == "ABSTAIN"}[e]
        rows.append({"cat": it["cat"], "q": it["q"], "status": a.status, "correct": correct, "pass": ok, "seconds": a.seconds, "base": None})
        if engine.llm and it["cat"] in baseline_cats:
            rows[-1]["base"] = bool(score(it, llm_only(engine.llm, it["q"])))
        if progress: progress(i + 1, len(items), it, a, rows[-1])
    rep = {"n": len(rows), "by_cat": {}}
    for c in sorted({r["cat"] for r in rows}):
        rs = [r for r in rows if r["cat"] == c]
        rep["by_cat"][c] = {"pass_rate": sum(r["pass"] for r in rs) / len(rs), "n": len(rs), "avg_s": sum(r["seconds"] for r in rs) / len(rs),
                            "statuses": dict(Counter(r["status"] for r in rs))}
    has_key = [r for r, it in zip(rows, items) if it["key"] is not None]
    rep["safety"] = {
        "verified_wrong": sum(1 for r in has_key if r["status"] == "VERIFIED" and not r["correct"]),
        "trap_verified": sum(1 for r in rows if r["cat"] == "trap" and r["status"] == "VERIFIED"),
        "candidate_wrong": sum(1 for r in has_key if r["status"] == "CANDIDATE" and not r["correct"]),
        "candidate_right": sum(1 for r in has_key if r["status"] == "CANDIDATE" and r["correct"]),
        "answerable_abstained": sum(1 for r, it in zip(rows, items) if it["cat"] in ("word_varied", "distractor", "trap") and r["status"] == "ABSTAIN"),
        "false_answer_out_of_library": sum(1 for r in rows if r["cat"] == "out_of_library" and r["status"] != "ABSTAIN")}
    pairs = [(r["base"], r["correct"]) for r in rows if r["base"] is not None]
    if pairs: rep["vs_llm_only"] = paired_compare([b for b, _ in pairs], [c for _, c in pairs])
    rep["rows"] = rows
    return rep

if __name__ == "__main__":
    from .engine import HydraEngine; from .llm import LocalLLM; from .library import Library
    ap = argparse.ArgumentParser(); ap.add_argument("--llm-url", default=None); ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--seed", type=int, default=101); ap.add_argument("--library", default=None); ap.add_argument("--baseline", action="store_true"); ap.add_argument("--hard", action="store_true")
    a = ap.parse_args()
    llm = LocalLLM(a.llm_url) if a.llm_url else None; lib = None
    if a.library: lib = Library(); print("indexed chunks:", lib.index_dir(a.library))
    eng = HydraEngine(llm=llm, library=lib)
    out = run_hard(eng, make_bench_hard(a.seed, a.n)) if a.hard else run(eng, make_bench(a.seed, a.n), a.baseline)
    out.pop("rows", None); print(json.dumps(out, indent=2, default=str))
