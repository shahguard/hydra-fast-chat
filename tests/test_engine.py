import os, random, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hydra_engine.engine import HydraEngine
from hydra_engine.tools import run_tools
from hydra_engine.memory import Memory
from hydra_engine.library import Library
from hydra_engine.llm import LocalLLM, OfflineViolation
from hydra_engine.evaluate import make_bench, run, make_bench_hard, run_hard
from hydra_engine.verifiers import frac_eval, parse
import re

class MockLLM:
    """Deterministic stand-in. 'noisy' makes translations disagree."""
    def __init__(self, noisy=False, quote=None): self.noisy, self.quote, self.k = noisy, quote, 0
    def available(self): return True
    def complete_json(self, user, schema, system="", seed=0, **kw):
        if "equation" in schema["required"]:
            m = re.search(r"has (\d+) pencils.*buys (\d+) more.*gives (\d+)", user)
            if not m: return None
            a, b, c = map(int, m.groups()); self.k += 1
            return {"equation": f"x = {a}+{b}-{c + (self.k if self.noisy else 0)}"}
        if "quote" in schema["required"]:
            body = re.search(r"\[1\] (.*?)\n", user + "\n").group(1)
            return {"answer": "Photosynthesis makes food.", "quote": self.quote or body[:40], "source": 1}
        return {"answer": "0"}

class T(unittest.TestCase):
    def test_tools_correct(self):
        cases = {"What is 47 * 83?": "3901", "Calculate 12 + 7 x 3": "33", "Solve for x: 3x + 5 = 20": "5",
                 "Solve 2x + 3 = 11": "4", "What is 15% of 240?": "36", "Differentiate x^3 + 4x": "3*x**2 + 4"}
        for q, v in cases.items():
            r = run_tools(q); self.assertIsNotNone(r, q); self.assertEqual(r.value, v, q)
        self.assertEqual(run_tools("Solve for x: x^2 - 5x + 6 = 0").value, "2;3")
        self.assertIn("simple interest", run_tools("Find simple interest on 5000 at 8% for 3 years").text.lower())
        self.assertIn("49*pi", run_tools("Find the area of a circle with radius 7").text.replace(" ", ""))
        self.assertEqual(run_tools("Integrate 2x").value, "x**2")
        self.assertIsNotNone(run_tools("Factorise x^2 - 1"))
    def test_unsafe_and_unknown(self):
        self.assertIsNone(run_tools("Solve for x: __import__('os') = 1"))
        self.assertIsNone(run_tools("Tell me about the Mughal empire"))
        self.assertEqual(frac_eval("(1+2)^2/3"), 3)
    def test_verified_never_wrong(self):
        rep = run(HydraEngine(llm=MockLLM()), make_bench(5, 12))
        self.assertEqual(rep["verified_wrong"], 0, rep)
        for t in ("arithmetic", "equation", "percent", "calculus"): self.assertEqual(rep["by_type"][t]["acc"], 1.0, rep)
    def test_word_math_consensus_and_abstain(self):
        q = "Ravi has 30 pencils. He buys 10 more and gives 5 to a friend. How many pencils does he have now?"
        a = HydraEngine(llm=MockLLM()).ask(q); self.assertEqual((a.status, a.value), ("CANDIDATE", "35"))
        self.assertTrue(a.text.startswith("I'm not fully sure"))
        self.assertEqual(HydraEngine(llm=MockLLM(noisy=True)).ask(q).status, "ABSTAIN")
        self.assertEqual(HydraEngine(llm=None).ask(q).status, "ABSTAIN")
    def test_library_grounding_hindi_and_english(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "bio.md"), "w", encoding="utf-8").write("# Photosynthesis\nPlants make food using sunlight, water and carbon dioxide.\n")
        open(os.path.join(d, "hi.md"), "w", encoding="utf-8").write("# संज्ञा\nकिसी व्यक्ति, वस्तु या स्थान के नाम को संज्ञा कहते हैं।\n")
        lib = Library(); self.assertEqual(lib.index_dir(d), 2)
        self.assertTrue(lib.search("संज्ञा क्या है")); self.assertTrue(lib.search("how do plants make food"))
        ok = HydraEngine(llm=MockLLM(), library=lib).ask("How do plants make food in photosynthesis?")
        self.assertEqual(ok.status, "GROUNDED"); self.assertTrue(ok.sources)
        bad = HydraEngine(llm=MockLLM(quote="plants eat pizza"), library=lib).ask("How do plants make food in photosynthesis?")
        self.assertEqual(bad.status, "ABSTAIN")
        self.assertEqual(HydraEngine(llm=MockLLM(), library=lib).ask("Who won the 1983 world cup?").status, "ABSTAIN")
        self.assertEqual(HydraEngine(llm=None, library=lib).ask("photosynthesis plants food").status, "LIBRARY_PASSAGE")
    def test_memory_time_penalty_drop_persist(self):
        m = Memory(); rng = random.Random(0)
        for _ in range(18): m.record("k", "fast", True, 5)
        for _ in range(2): m.record("k", "fast", False, 5)
        for _ in range(18): m.record("k", "slow", True, 100)
        for _ in range(2): m.record("k", "slow", False, 100)
        picks = sum(m.choose("k", ["fast", "slow"], rng) == "fast" for _ in range(200)); self.assertGreater(picks, 170)
        for _ in range(5): m.record("k", "bad", False, 1)
        self.assertNotIn("bad", m.active("k", ["fast", "slow", "bad"]))
        p = os.path.join(tempfile.mkdtemp(), "m.db"); m1 = Memory(p)
        for _ in range(6): m1.record("k", "fast", True, 5)
        m1.db.close(); self.assertEqual(Memory(p).best("k", ["fast", "slow"]), "fast")
    def test_offline_guard(self):
        with self.assertRaises(OfflineViolation): LocalLLM("http://example.com")


class Regress(unittest.TestCase):
    def test_zero_x_not_hex(self):
        self.assertEqual(run_tools("Solve for x: x^2 + 0x - 25 = 0").value, "-5;5")
        self.assertEqual(run_tools("Solve for x: 2x + 0 = 8").value, "4")


class MockV11(MockLLM):
    """Handles pencils / apples-oranges / discount-trap phrasings, like a competent translator."""
    def complete_json(self, user, schema, system="", seed=0, **kw):
        if "equation" in schema["required"]:
            m = re.search(r"has (\d+) apples and (\d+) oranges. He eats (\d+)", user)
            if m: return {"equation": f"x = {m[1]}-{m[3]}"}
            m = re.search(r"discount of (\d+)% on (\d+) and then adds (\d+)", user)
            if m: return {"equation": f"x = {m[2]}-{m[1]}/100*{m[2]}+{m[3]}"}
            m = re.search(r"What is (\d+)% of (\d+), and then add (\d+)", user)
            if m: return {"equation": f"x = {m[1]}/100*{m[2]}+{m[3]}"}
            if "invent" in user: return {"equation": "x = 7*13"}
        return super().complete_json(user, schema, system, seed, **kw)

class V11(unittest.TestCase):
    def test_trap_not_verified(self):
        e = HydraEngine(llm=None)
        a = e.ask("What is 15% of 240, and then add 18 to it?")      # percent tool matches part of it
        self.assertEqual(a.status, "ABSTAIN"); self.assertIn("did not call it verified", a.notes)
        self.assertNotEqual(e.ask("A shopkeeper gives a discount of 15% on 240 and then adds 18 as tax. What is the final amount?").status, "VERIFIED")
        b = HydraEngine(llm=MockV11()).ask("A shopkeeper gives a discount of 15% on 240 and then adds 18 as tax. What is the final amount?")
        self.assertEqual((b.status, b.value), ("CANDIDATE", "222"))
    def test_controls_stay_verified(self):
        e = HydraEngine(llm=None)
        for q, v in [("Class 8 question: What is 15% of 240?", "36"), ("what's 15 percent of 200?", "30"),
                     ("Please solve 2x+3=11 for me", "4"), ("Find the value of x: 4x - 7 = 21", "7")]:
            a = e.ask(q); self.assertEqual((a.status, a.value), ("VERIFIED", v), q)
    def test_invented_numbers_rejected(self):
        a = HydraEngine(llm=MockV11()).ask("Ravi has 5 pencils. invent how many total pencils are there?")
        self.assertNotEqual(a.status, "CANDIDATE")
    def test_degenerate_translation_rejected(self):
        class Lazy(MockLLM):
            def complete_json(self, user, schema, system="", seed=0, **kw): return {"equation": "x = 1"}
        a = HydraEngine(llm=Lazy()).ask("Ravi has 30 pencils. He buys 10 more and gives 5 to a friend. How many pencils does he have now?")
        self.assertEqual(a.status, "ABSTAIN")
    def test_hard_bench_safety(self):
        rep = run_hard(HydraEngine(llm=MockV11()), make_bench_hard(9, 8))
        s = rep["safety"]
        self.assertEqual(s["verified_wrong"], 0, rep); self.assertEqual(s["trap_verified"], 0, rep)
        self.assertEqual(s["false_answer_out_of_library"], 0, rep)
        self.assertEqual(s["candidate_wrong"], 0, rep)
        self.assertEqual(rep["by_cat"]["messy_tool"]["pass_rate"], 1.0, rep)
        self.assertEqual(rep["by_cat"]["control"]["pass_rate"], 1.0, rep)
        self.assertEqual(rep["by_cat"]["trap"]["pass_rate"], 1.0, rep)
        self.assertEqual(rep["by_cat"]["distractor"]["pass_rate"], 1.0, rep)
    def test_stopwords_in_library(self):
        lib = Library(); d = tempfile.mkdtemp()
        with open(os.path.join(d, "a.md"), "w", encoding="utf-8") as f: f.write("# Noun\nA noun names a person, place or thing.\n")
        lib.index_dir(d); self.assertEqual(lib.search("who was the first of the emperors"), [])
        self.assertTrue(lib.search("what is a noun"))

if __name__ == "__main__": unittest.main(verbosity=2)
