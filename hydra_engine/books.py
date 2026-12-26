"""Book learning: manual, vetted ingestion -> grounded text + key-verified worked examples + held-out measurement.

Nothing here trusts the model. A worked example is stored only if the model's equation reproduces the BOOK'S answer key;
the book is accepted only if held-out exercises do not get worse; key disagreements go to a human, never auto-resolved.
"""
import hashlib, json, re, sqlite3, time
from fractions import Fraction
from .engine import HydraEngine, T_SCHEMA, T_SYS, NUM, allowed_numbers, uses_question_numbers
from .evaluate import score
from .library import Library, create_fts, fts_query
from .stats import paired_compare
from .tools import run_tools, solve_equation_text

REQUIRED = ("title", "author_or_publisher", "edition_year", "subject", "grade", "board", "license")
LICENSES = ("own_copy", "permission_granted", "public_domain", "open_license")

SCHEMA = """
CREATE TABLE IF NOT EXISTS books(id INTEGER PRIMARY KEY, sha256 TEXT UNIQUE, meta TEXT, status TEXT, added REAL);
CREATE TABLE IF NOT EXISTS exercises(book_id INT, num TEXT, question TEXT, key TEXT, split TEXT, PRIMARY KEY(book_id, num));
CREATE TABLE IF NOT EXISTS examples(id INTEGER PRIMARY KEY, book_id INT, question TEXT, equation TEXT, key TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS reports(book_id INT, report TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS conflicts(id INTEGER PRIMARY KEY, question TEXT, book_a INT, key_a TEXT, book_b INT, key_b TEXT);
"""

def extract_exercises(text):
    """Supported authoring format:   Q1. question text (may wrap)   /   Ans: key"""
    out, q, n = [], None, None
    for line in text.splitlines():
        m = re.match(r"\s*Q\s*(\d+)\s*[.):]\s*(.*)", line)
        if m: q, n = [m[2]], m[1]; continue
        m = re.match(r"\s*Ans(?:wer)?\s*[.:]\s*(.+)", line, re.I)
        if m and q is not None:
            out.append({"num": n, "q": " ".join(q).strip(), "key": m[1].strip()}); q = None; continue
        if q is not None and line.strip(): q.append(line.strip())
    return out

def key_item(key):
    single = re.fullmatch(r"\s*(?:[a-zA-Z]\s*=\s*)?(-?\d+(?:/\d+|\.\d+)?)\s*[A-Za-z .]*", key)
    if single: return {"key": single[1]}
    nums = re.findall(r"-?\d+(?:\.\d+)?", key)
    return {"key": [float(v) for v in nums]} if nums else {"key": key}

class ExampleStore:
    """Solved, key-confirmed examples retrievable by similarity (FTS5)."""
    def __init__(self, db):
        self.db = db; create_fts(db, "examples_fts", "question, equation, ex_id UNINDEXED")
    def add(self, book_id, question, equation, key):
        cur = self.db.execute("INSERT INTO examples(book_id,question,equation,key,ts) VALUES(?,?,?,?,?)", (book_id, question, equation, key, time.time()))
        self.db.execute("INSERT INTO examples_fts VALUES(?,?,?)", (question, equation, cur.lastrowid)); self.db.commit()
    def drop_book(self, book_id):
        for (i,) in self.db.execute("SELECT id FROM examples WHERE book_id=?", (book_id,)).fetchall():
            self.db.execute("DELETE FROM examples_fts WHERE ex_id=?", (i,))
        self.db.execute("DELETE FROM examples WHERE book_id=?", (book_id,)); self.db.commit()
    def similar(self, q, k=2):
        fq = fts_query(q)
        if not fq: return []
        rows = self.db.execute("SELECT question, equation FROM examples_fts WHERE examples_fts MATCH ? ORDER BY bm25(examples_fts) LIMIT ?", (fq, k)).fetchall()
        return [{"question": a, "equation": b} for a, b in rows]

class BookShelf:
    def __init__(self, path=":memory:", library=None):
        self.db = sqlite3.connect(path); self.db.executescript(SCHEMA)
        self.library = library or Library(); self.examples = ExampleStore(self.db)

    def vet(self, meta, text):
        missing = [f for f in REQUIRED if not str(meta.get(f, "")).strip()]
        if missing: raise ValueError(f"book metadata incomplete: {missing}")
        if meta["license"] not in LICENSES: raise ValueError(f"license must be one of {LICENSES}")
        if len(text.strip()) < 200: raise ValueError("book text too short to be a book")
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if self.db.execute("SELECT 1 FROM books WHERE sha256=?", (sha,)).fetchone(): raise ValueError("duplicate book (same content hash)")
        return sha

    def add_book(self, meta, text):
        sha = self.vet(meta, text)
        cur = self.db.execute("INSERT INTO books(sha256,meta,status,added) VALUES(?,?,?,?)", (sha, json.dumps(meta), "LEARNING", time.time()))
        bid = cur.lastrowid
        pages = re.split(r"<!--\s*page\s*\d+\s*-->|\f", text); chunks = 0
        for i, pg in enumerate(pages, 1):   # book + page recorded in every chunk's source
            chunks += self.library.index_text(f"{meta['title']} [book {bid}] p.{i}", pg)
        self.db.commit(); return bid, chunks

class BookLearner:
    def __init__(self, shelf, llm, study_samples=4, heldout_fraction=0.4, log=None, should_pause=None, should_cancel=None):
        self.shelf, self.llm, self.samples, self.hf = shelf, llm, study_samples, heldout_fraction
        self.log = log or (lambda *a: None)
        self.should_pause = should_pause or (lambda: False)
        self.should_cancel = should_cancel or (lambda: False)

    def _wait_if_paused(self):
        while self.should_pause() and not self.should_cancel():
            time.sleep(0.2)

    def _split(self, bid, num):
        return "heldout" if int(hashlib.sha256(f"{bid}:{num}".encode()).hexdigest(), 16) % 100 < self.hf * 100 else "study"

    def _outcome(self, eng, ex):
        a = eng.ask(ex["q"]); it = key_item(ex["key"])
        ok = a.status != "ABSTAIN" and bool(score(it, a.value or a.text))
        return ok, a

    def learn(self, meta, text):
        shelf = self.shelf; bid, chunks = shelf.add_book(meta, text)
        exs = extract_exercises(text)
        for e in exs:
            e["split"] = self._split(bid, e["num"])
            shelf.db.execute("INSERT OR REPLACE INTO exercises VALUES(?,?,?,?,?)", (bid, e["num"], e["q"], e["key"], e["split"]))
            prev = shelf.db.execute("SELECT book_id,key FROM exercises WHERE question=? AND book_id<>?", (e["q"], bid)).fetchone()
            if prev and prev[1].strip() != e["key"].strip():   # preserve disagreement between books; do not resolve
                shelf.db.execute("INSERT INTO conflicts(question,book_a,key_a,book_b,key_b) VALUES(?,?,?,?,?)", (e["q"], prev[0], prev[1], bid, e["key"]))
        shelf.db.commit()
        held = [e for e in exs if e["split"] == "heldout"]; study = [e for e in exs if e["split"] == "study"]
        before_eng = HydraEngine(llm=self.llm, library=None, examples=None)
        self.log(f'book {bid}: {len(exs)} exercises ({len(study)} study / {len(held)} held-out); measuring held-out BEFORE learning')
        before = []
        for k, e in enumerate(held): before.append(self._outcome(before_eng, e)); self.log(f'  before {k+1}/{len(held)}', 'OK' if before[-1][0] else 'no', before[-1][1].status)
        # --- STaR-style rejection sampling, with the BOOK KEY as the verifier
        stored = 0
        self.log('learning from study exercises (keeping only equations that reproduce the book key)')
        for k, e in enumerate(study):
            self._wait_if_paused()
            if self.should_cancel():
                raise InterruptedError("Book learning cancelled")
            self.log(f'  study {k+1}/{len(study)} stored so far: {stored}')
            r = run_tools(e["q"])
            if r and score(key_item(e["key"]), r.value): continue            # tools already solve it; nothing to learn
            allowed = allowed_numbers(e["q"])
            for i in range(self.samples):
                o = self.llm.complete_json(e["q"], T_SCHEMA, system=T_SYS, temperature=0.0 if i == 0 else 0.7, seed=i, max_tokens=60, retries=0)
                try:
                    eq = o["equation"].strip(); eq = eq if "=" in eq else f"x = {eq}"
                    if not (all(Fraction(m) in allowed for m in NUM.findall(eq)) and uses_question_numbers(eq, e["q"])): continue
                    s = solve_equation_text(eq)
                except Exception:
                    continue
                if s and score(key_item(e["key"]), s.value):
                    shelf.examples.add(bid, e["q"], eq, e["key"]); stored += 1; break
        after_eng = HydraEngine(llm=self.llm, library=shelf.library, examples=shelf.examples)
        self.log('measuring held-out AFTER learning')
        after = []
        for k, e in enumerate(held):
            self._wait_if_paused()
            if self.should_cancel():
                raise InterruptedError("Book learning cancelled")
            after.append(self._outcome(after_eng, e)); self.log(f'  after {k+1}/{len(held)}', 'OK' if after[-1][0] else 'no', after[-1][1].status)
        b_ok, a_ok = [o for o, _ in before], [o for o, _ in after]
        rep = {"book_id": bid, "title": meta["title"], "chunks_indexed": chunks, "exercises": len(exs), "study": len(study), "heldout": len(held),
               "examples_learned": stored, "heldout_before": sum(b_ok) / len(b_ok) if b_ok else None,
               "heldout_after": sum(a_ok) / len(a_ok) if a_ok else None,
               "model_id": getattr(self.llm, "model_id", "Qwen3-1.7B-Q4_K_M"),
               "quantization": "Q4_K_M",
               "ctx": getattr(self.llm, "ctx", 4096),
               "temperature": [0.0, 0.7],
               "seeds": list(range(self.samples))}
        if held: rep["paired"] = paired_compare(b_ok, a_ok)
        # --- regression gate: a book may not make held-out performance worse
        if held and sum(a_ok) < sum(b_ok):
            shelf.examples.drop_book(bid); status = "REJECTED_REGRESSION"
        else:
            status = "ACCEPTED"
        shelf.db.execute("UPDATE books SET status=? WHERE id=?", (status, bid)); rep["status"] = status
        # --- human-review queues
        rep["key_mismatch_verified"] = [{"q": e["q"], "book_key": e["key"], "engine": a.value}
            for e, (ok, a) in zip(held, after) if a.status == "VERIFIED" and not ok]          # book error OR tool misread: human decides
        gaps = {}
        for e, (ok, a) in zip(held, after):
            if not ok and a.status != "VERIFIED":
                sig = " ".join(re.sub(r"\d+(?:\.\d+)?", "#", e["q"]).split()[:6]); gaps[sig] = gaps.get(sig, 0) + 1
        rep["gap_report"] = sorted(gaps.items(), key=lambda kv: -kv[1])
        rep["candidate_wrong_after"] = sum(1 for (ok, a) in after if a.status == "CANDIDATE" and not ok)
        shelf.db.execute("INSERT INTO reports VALUES(?,?,?)", (bid, json.dumps(rep, default=str), time.time())); shelf.db.commit()
        return rep

if __name__ == "__main__":
    import argparse, pathlib; from .llm import LocalLLM
    ap = argparse.ArgumentParser(); ap.add_argument("--meta", required=True); ap.add_argument("--book", required=True)
    ap.add_argument("--db", default="data/engine_books.db"); ap.add_argument("--llm-url", default="http://127.0.0.1:8080")
    a = ap.parse_args()
    shelf = BookShelf(a.db)
    rep = BookLearner(shelf, LocalLLM(a.llm_url)).learn(json.load(open(a.meta, encoding="utf-8")), open(a.book, encoding="utf-8").read())
    rdir = pathlib.Path("reports"); rdir.mkdir(parents=True, exist_ok=True)
    (rdir / f"book_{rep['book_id']}.json").write_text(json.dumps(rep, indent=2, default=str), encoding="utf-8")
    print(json.dumps(rep, indent=2, default=str))
