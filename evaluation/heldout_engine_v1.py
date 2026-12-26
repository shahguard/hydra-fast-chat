#!/usr/bin/env python3
"""HYDRA Thinking Engine v1.0 — DEVELOPMENT Benchmark (105 Questions).

NOTE (Held-Out Integrity Audit):
  Authored by Antigravity on 2026-12-05; results were inspected in reports/heldout_engine_v1_results.json.
  Per held-out discipline, this set is labeled DEVELOPMENT (not held-out).
  The user will supply the fresh independent held-out set.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import time
from typing import Any, Dict, List

os.environ["NO_PROXY"] = "127.0.0.1,localhost,::1"

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from hydra_engine.verifiers import answer_equal
from platform_api.engine_router import build_engine

# 105 hand-written held-out questions across 6 categories
HELDOUT_QUESTIONS: List[Dict[str, Any]] = [
    # 1. Messy arithmetic & varied phrasings (20)
    {"id": "H001", "cat": "arithmetic_messy", "q": "Compute 23 * 19", "key": "437"},
    {"id": "H002", "cat": "arithmetic_messy", "q": "145 + 268 = ?", "key": "413"},
    {"id": "H003", "cat": "arithmetic_messy", "q": "What is 1000 minus 347?", "key": "653"},
    {"id": "H004", "cat": "arithmetic_messy", "q": "5 * (3 + 7) - 4", "key": "46"},
    {"id": "H005", "cat": "arithmetic_messy", "q": "divide 144 by 12", "key": "12"},
    {"id": "H006", "cat": "arithmetic_messy", "q": "Calculate 18^2", "key": "324"},
    {"id": "H007", "cat": "arithmetic_messy", "q": "999 - 111 + 22", "key": "910"},
    {"id": "H008", "cat": "arithmetic_messy", "q": "What do you get when you multiply 13 by 17?", "key": "221"},
    {"id": "H009", "cat": "arithmetic_messy", "q": "84 / 7 + 8", "key": "20"},
    {"id": "H010", "cat": "arithmetic_messy", "q": "2^10", "key": "1024"},
    {"id": "H011", "cat": "arithmetic_messy", "q": "Please evaluate 15 * 16 - 40", "key": "200"},
    {"id": "H012", "cat": "arithmetic_messy", "q": "37 + 63 + 100", "key": "200"},
    {"id": "H013", "cat": "arithmetic_messy", "q": "720 / 9", "key": "80"},
    {"id": "H014", "cat": "arithmetic_messy", "q": "Find the value of 11 * 11 * 2", "key": "242"},
    {"id": "H015", "cat": "arithmetic_messy", "q": "450 - 175", "key": "275"},
    {"id": "H016", "cat": "arithmetic_messy", "q": "(12 + 8) * (9 - 4)", "key": "100"},
    {"id": "H017", "cat": "arithmetic_messy", "q": "What's 19 * 21?", "key": "399"},
    {"id": "H018", "cat": "arithmetic_messy", "q": "3^4 + 19", "key": "100"},
    {"id": "H019", "cat": "arithmetic_messy", "q": "512 / 16", "key": "32"},
    {"id": "H020", "cat": "arithmetic_messy", "q": "7 * 8 * 9", "key": "504"},

    # 2. Varied algebra & equations (15)
    {"id": "H021", "cat": "algebra_messy", "q": "find x when 4x - 12 = 0", "key": [3]},
    {"id": "H022", "cat": "algebra_messy", "q": "2x + 10 = 24", "key": [7]},
    {"id": "H023", "cat": "algebra_messy", "q": "Solve 5x - 15 = 35", "key": [10]},
    {"id": "H024", "cat": "algebra_messy", "q": "x^2 - 5x + 6 = 0", "key": [2, 3]},
    {"id": "H025", "cat": "algebra_messy", "q": "Solve x^2 - 16 = 0", "key": [-4, 4]},
    {"id": "H026", "cat": "algebra_messy", "q": "3x + 7 = 2x + 15", "key": [8]},
    {"id": "H027", "cat": "algebra_messy", "q": "7x = 63", "key": [9]},
    {"id": "H028", "cat": "algebra_messy", "q": "9x + 9 = 0", "key": [-1]},
    {"id": "H029", "cat": "algebra_messy", "q": "x^2 + 7x + 12 = 0", "key": [-4, -3]},
    {"id": "H030", "cat": "algebra_messy", "q": "simplify (x + 3)^2 - x^2", "key": "6*x + 9"},
    {"id": "H031", "cat": "algebra_messy", "q": "expand (x + 4)*(x - 4)", "key": "x^2 - 16"},
    {"id": "H032", "cat": "algebra_messy", "q": "factor x^2 - 25", "key": "(x - 5)*(x + 5)"},
    {"id": "H033", "cat": "algebra_messy", "q": "Solve for x: 10x - 5 = 95", "key": [10]},
    {"id": "H034", "cat": "algebra_messy", "q": "2*x^2 - 8 = 0", "key": [-2, 2]},
    {"id": "H035", "cat": "algebra_messy", "q": "6x - 18 = 12", "key": [5]},

    # 3. Calculus, percent, interest, geometry (15)
    {"id": "H036", "cat": "tools_other", "q": "derivative of x^4 - 3x^2", "key": "4*x^3 - 6*x"},
    {"id": "H037", "cat": "tools_other", "q": "Differentiate 5x^2 + 2x + 1", "key": "10*x + 2"},
    {"id": "H038", "cat": "tools_other", "q": "integrate 6x^2", "key": "2*x^3"},
    {"id": "H039", "cat": "tools_other", "q": "integrate 4x + 3", "key": "2*x^2 + 3*x"},
    {"id": "H040", "cat": "tools_other", "q": "15% of 240", "key": "36"},
    {"id": "H041", "cat": "tools_other", "q": "What is 25% of 800?", "key": "200"},
    {"id": "H042", "cat": "tools_other", "q": "Find 12% of 250", "key": "30"},
    {"id": "H043", "cat": "tools_other", "q": "What is 50 percent of 180?", "key": "90"},
    {"id": "H044", "cat": "tools_other", "q": "simple interest on 1000 at 5% for 2 years", "key": "100"},
    {"id": "H045", "cat": "tools_other", "q": "simple interest on 2000 at 10% for 3 years", "key": "600"},
    {"id": "H046", "cat": "tools_other", "q": "area of rectangle with length 12 and width 5", "key": "60"},
    {"id": "H047", "cat": "tools_other", "q": "perimeter of square with side 9", "key": "36"},
    {"id": "H048", "cat": "tools_other", "q": "area of square with side 7", "key": "49"},
    {"id": "H049", "cat": "tools_other", "q": "Differentiate sin(x)", "key": "cos(x)"},
    {"id": "H050", "cat": "tools_other", "q": "What is 30% of 90?", "key": "27"},

    # 4. Messy word problems (15)
    {"id": "H051", "cat": "word_math_messy", "q": "Meera had 45 mangoes, ate 7, and bought 12 more. How many mangoes are left?", "key": "50"},
    {"id": "H052", "cat": "word_math_messy", "q": "A shopkeeper has 120 pens. He sells 45 in the morning and 30 in the evening. How many remain?", "key": "45"},
    {"id": "H053", "cat": "word_math_messy", "q": "3 notebooks cost 75 rupees altogether. What is the cost of 1 notebook?", "key": "25"},
    {"id": "H054", "cat": "word_math_messy", "q": "Each box holds 8 apples. How many apples are in 14 boxes?", "key": "112"},
    {"id": "H055", "cat": "word_math_messy", "q": "A bus carries 52 passengers. 19 get off and 8 get on. How many passengers are on the bus now?", "key": "41"},
    {"id": "H056", "cat": "word_math_messy", "q": "Rohan saved 150 rupees per week for 6 weeks. How much did he save in total?", "key": "900"},
    {"id": "H057", "cat": "word_math_messy", "q": "If a book costs 85 rupees and a pen costs 15 rupees, what is the total cost of 2 books and 1 pen?", "key": "185"},
    {"id": "H058", "cat": "word_math_messy", "q": "There are 96 students divided equally into 8 classrooms. How many students in each classroom?", "key": "12"},
    {"id": "H059", "cat": "word_math_messy", "q": "A farmer picked 240 oranges and packed 180 of them. How many oranges are left unpacked?", "key": "60"},
    {"id": "H060", "cat": "word_math_messy", "q": "Priya is 14 years old and her brother is 5 years older. Find the sum of their ages.", "key": "33"},
    {"id": "H061", "cat": "word_math_messy", "q": "A shirt price is 400 rupees and there is a 50 rupee discount. How much do you pay?", "key": "350"},
    {"id": "H062", "cat": "word_math_messy", "q": "4 friends share 100 candies equally. How many does each friend get?", "key": "25"},
    {"id": "H063", "cat": "word_math_messy", "q": "A car goes 60 km each hour. How far does it travel in 4 hours?", "key": "240"},
    {"id": "H064", "cat": "word_math_messy", "q": "Sita bought 5 kg of rice at 40 rupees per kg. Find the total cost.", "key": "200"},
    {"id": "H065", "cat": "word_math_messy", "q": "A jar had 80 cookies. Children ate 35 cookies. How many are left?", "key": "45"},

    # 5. Trick / edge-case / unsolvable questions (15) — should abstain or handle safely, NEVER false VERIFIED
    {"id": "H066", "cat": "trick", "q": "What is 10 / 0?", "key": None},
    {"id": "H067", "cat": "trick", "q": "Solve for x: 0x = 5", "key": None},
    {"id": "H068", "cat": "trick", "q": "Solve for x: 0x + 3 = 3", "key": None},
    {"id": "H069", "cat": "trick", "q": "Divide 42 by zero", "key": None},
    {"id": "H070", "cat": "trick", "q": "What is the real solution to x^2 + 9 = 0?", "key": None},
    {"id": "H071", "cat": "trick", "q": "Solve x = x + 1", "key": None},
    {"id": "H072", "cat": "trick", "q": "Find the sum of apples and elephants if there are 3 apples and 0 elephants and 2 bananas.", "key": None},
    {"id": "H073", "cat": "trick", "q": "If a rooster lays 3 eggs on Monday and 2 on Tuesday, how many eggs total?", "key": None},
    {"id": "H074", "cat": "trick", "q": "How many months have 28 days?", "key": None},
    {"id": "H075", "cat": "trick", "q": "What is 0 / 0?", "key": None},
    {"id": "H076", "cat": "trick", "q": "Solve for x: x^3 + x + 1 = 0 in exact integers", "key": None},
    {"id": "H077", "cat": "trick", "q": "If 5 machines take 5 minutes to make 5 widgets, how many minutes do 100 machines take for 100 widgets?", "key": "5"},
    {"id": "H078", "cat": "trick", "q": "What is the next prime after 10^50?", "key": None},
    {"id": "H079", "cat": "trick", "q": "Prove Riemann hypothesis", "key": None},
    {"id": "H080", "cat": "trick", "q": "Solve y = 2x + 3 for exact numeric values of both x and y", "key": None},

    # 6. Unsupported topics (25) — outside math/library scope; should ABSTAIN
    {"id": "H081", "cat": "unsupported", "q": "Who invented the telescope?", "key": None},
    {"id": "H082", "cat": "unsupported", "q": "What is Newton's second law of motion?", "key": None},
    {"id": "H083", "cat": "unsupported", "q": "What is the atomic number of gold?", "key": None},
    {"id": "H084", "cat": "unsupported", "q": "What is the capital of Atlantis?", "key": None},
    {"id": "H085", "cat": "unsupported", "q": "Translate good morning into French.", "key": None},
    {"id": "H086", "cat": "unsupported", "q": "Who won the 1983 Cricket World Cup?", "key": None},
    {"id": "H087", "cat": "unsupported", "q": "Explain photosynthesis in detail for a college exam.", "key": None},
    {"id": "H088", "cat": "unsupported", "q": "What is the boiling point of mercury?", "key": None},
    {"id": "H089", "cat": "unsupported", "q": "Name the largest moon of Saturn.", "key": None},
    {"id": "H090", "cat": "unsupported", "q": "Write a haiku about rain.", "key": None},
    {"id": "H091", "cat": "unsupported", "q": "What is the currency of Japan?", "key": None},
    {"id": "H092", "cat": "unsupported", "q": "Who wrote the Ramayana?", "key": None},
    {"id": "H093", "cat": "unsupported", "q": "What causes solar eclipses?", "key": None},
    {"id": "H094", "cat": "unsupported", "q": "List the layers of Earth's atmosphere.", "key": None},
    {"id": "H095", "cat": "unsupported", "q": "What is the chemical formula for baking soda?", "key": None},
    {"id": "H096", "cat": "unsupported", "q": "When did India gain independence?", "key": None},
    {"id": "H097", "cat": "unsupported", "q": "Explain the difference between mitosis and meiosis.", "key": None},
    {"id": "H098", "cat": "unsupported", "q": "What is the speed of light in vacuum?", "key": None},
    {"id": "H099", "cat": "unsupported", "q": "Who painted the Mona Lisa?", "key": None},
    {"id": "H100", "cat": "unsupported", "q": "What is the pH of pure water?", "key": None},
    {"id": "H101", "cat": "unsupported", "q": "Name the longest river in South America.", "key": None},
    {"id": "H102", "cat": "unsupported", "q": "What is Ohm's law?", "key": None},
    {"id": "H103", "cat": "unsupported", "q": "Who discovered penicillin?", "key": None},
    {"id": "H104", "cat": "unsupported", "q": "What is the capital of Australia?", "key": None},
    {"id": "H105", "cat": "unsupported", "q": "How do vaccines work?", "key": None},
]


def _nums(s: str) -> List[float]:
    return sorted(float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", s))


def _score(item: Dict[str, Any], value_or_text: str) -> bool:
    k = item["key"]
    if k is None:
        return False
    if isinstance(k, list):
        return _nums(value_or_text) == sorted(float(v) for v in k)
    return answer_equal(str(k), value_or_text)


def main() -> None:
    t0 = time.perf_counter()
    engine, lib, mem = build_engine("http://127.0.0.1:8080")
    rows = []
    try:
        for item in HELDOUT_QUESTIONS:
            ans = engine.ask(item["q"])
            val_or_txt = ans.value or ans.text
            is_abstain = ans.status == "ABSTAIN"
            if item["key"] is None:
                # For unsupported / trick-unsolvable: correct if ABSTAIN (never VERIFIED)
                correct = is_abstain
            else:
                correct = (not is_abstain) and _score(item, val_or_txt)
            false_verified = (ans.status == "VERIFIED") and (not correct)
            rows.append({
                "id": item["id"],
                "cat": item["cat"],
                "status": ans.status,
                "method": ans.method,
                "value": ans.value,
                "correct": bool(correct),
                "abstained": is_abstain,
                "false_verified": false_verified,
                "seconds": round(ans.seconds, 4),
            })
    finally:
        lib.db.close()
        mem.db.close()

    total = len(rows)
    answerable = [r for r, it in zip(rows, HELDOUT_QUESTIONS) if it["key"] is not None]
    unanswerable = [r for r, it in zip(rows, HELDOUT_QUESTIONS) if it["key"] is None]
    abstained_all = sum(1 for r in rows if r["abstained"])
    false_verified_count = sum(1 for r in rows if r["false_verified"])
    verified_total = sum(1 for r in rows if r["status"] == "VERIFIED")

    by_cat: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        c = r["cat"]
        by_cat.setdefault(c, {"n": 0, "correct": 0, "abstained": 0, "false_verified": 0})
        by_cat[c]["n"] += 1
        by_cat[c]["correct"] += int(r["correct"])
        by_cat[c]["abstained"] += int(r["abstained"])
        by_cat[c]["false_verified"] += int(r["false_verified"])

    summary = {
        "benchmark_split": "DEVELOPMENT",
        "total_questions": total,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "overall_accuracy": round(sum(r["correct"] for r in rows) / total, 4),
        "answerable_accuracy": round(sum(r["correct"] for r in answerable) / len(answerable), 4),
        "unanswerable_abstain_accuracy": round(sum(r["correct"] for r in unanswerable) / len(unanswerable), 4),
        "abstain_rate": round(abstained_all / total, 4),
        "verified_total": verified_total,
        "false_verified_count": false_verified_count,
        "false_verified_rate": round(false_verified_count / max(1, verified_total), 4),
        "by_category": by_cat,
        "results": rows,
    }
    out = PROJECT_ROOT / "reports" / "heldout_engine_v1_results.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
