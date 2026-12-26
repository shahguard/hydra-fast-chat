"""Offline knowledge library: Markdown/text on disk, SQLite FTS5 search, returns passages with sources."""
import re, sqlite3
from pathlib import Path

STOP = set("the a an is are was were of in on at to for and or what who how why when which does do did it this that with by from as be can about "
           "है हैं का की के को में से और क्या किसे कहते कौन कैसे क्यों पर यह वह था थे".split())

def fts_query(text):
    toks = [t.replace('"', "") for t in re.findall(r"[^\s.,;:!?()\[\]{}\"'।]+", text) if len(t) > 1 and t.lower() not in STOP]
    return " OR ".join(f'"{t}"' for t in toks) if toks else None

def create_fts(db, name, cols):
    """First tokenizer keeps Devanagari vowel signs inside words; falls back if SQLite is too old."""
    for tok in ("unicode61 categories 'L* N* Mn Mc'", "unicode61"):
        try:
            db.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS {name} USING fts5({cols}, tokenize=\"{tok}\")")
            return tok
        except sqlite3.OperationalError:
            continue
    raise RuntimeError("FTS5 unavailable")

class Library:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.tokenizer = create_fts(self.db, "chunks", "path UNINDEXED, heading, body")

    def index_text(self, source, text, default_heading="", max_chars=1000):
        n, heading, buf = 0, default_heading or source, []
        def flush():
            nonlocal n
            body = "\n".join(buf).strip()
            for i in range(0, len(body), max_chars):
                piece = body[i:i + max_chars].strip()
                if piece: self.db.execute("INSERT INTO chunks VALUES(?,?,?)", (source, heading, piece)); n += 1
        for line in text.splitlines():
            if line.startswith("#"):
                flush(); buf = []; heading = line.lstrip("# ").strip()
            else:
                buf.append(line)
        flush(); self.db.commit(); return n

    def index_dir(self, root, max_chars=1000):
        return sum(self.index_text(str(md), md.read_text(encoding="utf-8"), md.stem, max_chars) for md in sorted(Path(root).rglob("*.md")))

    def search(self, query, k=3):
        q = fts_query(query)
        if not q: return []
        rows = self.db.execute("SELECT path, heading, body FROM chunks WHERE chunks MATCH ? ORDER BY bm25(chunks) LIMIT ?", (q, k)).fetchall()
        return [{"path": p, "heading": h, "body": b} for p, h, b in rows]

    def search_teacher_corrections(self, query, k=3):
        q = fts_query(query)
        if not q: return []
        rows = self.db.execute(
            "SELECT path, heading, body FROM chunks WHERE chunks MATCH ? AND path = 'teacher_correction' ORDER BY bm25(chunks) LIMIT ?",
            (q, k),
        ).fetchall()
        return [{"path": p, "heading": h, "body": b} for p, h, b in rows]
