import os, re, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hydra_engine.books import BookShelf, BookLearner, extract_exercises, key_item
from hydra_engine.engine import HydraEngine

META = dict(title="Maths Practice Class 6", author_or_publisher="Test Press", edition_year="2024", subject="Mathematics",
            grade="6", board="CBSE", license="own_copy")

def make_book(n=24):
    parts = ["# Chapter 1 Word problems\n" + "Read the problem, write one equation, solve it, check the answer. " * 4, "<!-- page 2 -->", "## Exercise 1.1"]
    for i in range(1, n + 1):
        a, b = 10 + i, 3 + i % 5
        if i % 2:  # rare phrasing the (mock) model only gets right when shown a solved example
            parts.append(f"Q{i}. A printer has {a} sheets. It loads {b} more sheets. How many sheets are there now?\nAns: {a + b}")
        else:
            parts.append(f"Q{i}. What is {a}% of 200?\nAns: {a * 2}")
    return "\n".join(parts)

class LearnMock:
    """Gets the 'sheets' phrasing wrong unless a solved example is in the prompt; occasionally right when sampled (seed 3)."""
    def available(self): return True
    def complete_json(self, user, schema, system="", seed=0, **kw):
        m = re.search(r"A printer has (\d+) sheets. It loads (\d+) more", user)
        if not m: return None
        a, b = int(m[1]), int(m[2])
        good = ("Solved textbook examples" in system and "sheets" in system) or seed == 3
        return {"equation": f"x = {a}+{b}" if good else f"x = {a}-{b}"}

class T(unittest.TestCase):
    def test_vetting(self):
        sh = BookShelf()
        with self.assertRaises(ValueError): sh.add_book({"title": "x"}, "y" * 300)
        with self.assertRaises(ValueError): sh.add_book(dict(META, license="found_online"), "y" * 300)
        with self.assertRaises(ValueError): sh.add_book(META, "short")
        sh.add_book(META, make_book())
        with self.assertRaises(ValueError): sh.add_book(META, make_book())      # duplicate hash
    def test_extract_and_keys(self):
        ex = extract_exercises(make_book(4)); self.assertEqual(len(ex), 4); self.assertEqual(ex[0]["key"], "15")
        self.assertEqual(key_item("x = 5")["key"], "5"); self.assertEqual(key_item("35 pencils")["key"], "35")
        self.assertEqual(key_item("x = 2 or x = 3")["key"], [2.0, 3.0]); self.assertEqual(key_item("7/2")["key"], "7/2")
    def test_book_improves_heldout_and_is_grounded(self):
        sh = BookShelf(); rep = BookLearner(sh, LearnMock()).learn(META, make_book(40))
        self.assertEqual(rep["status"], "ACCEPTED"); self.assertGreater(rep["examples_learned"], 0)
        self.assertGreater(rep["heldout_after"], rep["heldout_before"], rep)
        self.assertGreaterEqual(rep["paired"]["diff"], 0); self.assertEqual(rep["candidate_wrong_after"], 0)
        hit = sh.library.search("Read the problem write one equation solve check")[0]
        self.assertIn("book 1", hit["path"])
    def test_regression_gate_rejects_harmful_book(self):
        class Bad(LearnMock):       # examples make the model WORSE
            def complete_json(self, user, schema, system="", seed=0, **kw):
                m = re.search(r"A printer has (\d+) sheets. It loads (\d+) more", user)
                if not m: return None
                a, b = int(m[1]), int(m[2]); ex = "Solved textbook examples" in system
                return {"equation": f"x = {a}-{b}" if ex else f"x = {a}+{b}"}
        sh = BookShelf()
        rep = BookLearner(sh, Bad(), study_samples=2).learn(META, make_book(40))
        self.assertEqual(rep["status"], "REJECTED_REGRESSION"); self.assertEqual(sh.examples.similar("printer sheets loads", 2), [])
    def test_wrong_key_flagged_not_trusted(self):
        txt = make_book(2) + "\nQ9. What is 10% of 200?\nAns: 25\n" * 1 + "x" * 200
        sh = BookShelf(); rep = BookLearner(sh, LearnMock(), heldout_fraction=1.0).learn(META, txt)
        self.assertTrue(any(m["book_key"] == "25" and m["engine"] == "20" for m in rep["key_mismatch_verified"]), rep)
    def test_cross_book_conflict_preserved(self):
        sh = BookShelf(); BookLearner(sh, LearnMock()).learn(META, make_book(6))
        other = make_book(6).replace("Ans: 24", "Ans: 99") + "\n<!-- other edition -->"
        BookLearner(sh, LearnMock()).learn(dict(META, title="Another Book"), other)
        self.assertGreaterEqual(sh.db.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0], 1)

if __name__ == "__main__": unittest.main(verbosity=2)
