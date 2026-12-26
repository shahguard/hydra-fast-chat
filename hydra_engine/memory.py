"""Strategy memory: Beta posterior on success, minus a time penalty, with early dropping of losers."""
import random, sqlite3, time

SCHEMA = """
CREATE TABLE IF NOT EXISTS skills(task_type TEXT, strategy TEXT, successes INT DEFAULT 0,
  failures INT DEFAULT 0, seconds REAL DEFAULT 0, PRIMARY KEY(task_type, strategy));
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, task_type TEXT, strategy TEXT,
  correct INT, seconds REAL, ts REAL);
"""

class Memory:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path); self.db.executescript(SCHEMA)

    def record(self, task_type, strategy, correct, seconds=0.0):
        self.db.execute("INSERT INTO attempts(task_type,strategy,correct,seconds,ts) VALUES(?,?,?,?,?)",
                        (task_type, strategy, int(correct), seconds, time.time()))
        self.db.execute("INSERT OR IGNORE INTO skills(task_type,strategy) VALUES(?,?)", (task_type, strategy))
        col = "successes" if correct else "failures"
        self.db.execute(f"UPDATE skills SET {col}={col}+1, seconds=seconds+? WHERE task_type=? AND strategy=?",
                        (seconds, task_type, strategy))
        self.db.commit()

    def stats(self, t, s):
        return self.db.execute("SELECT successes,failures,seconds FROM skills WHERE task_type=? AND strategy=?",
                               (t, s)).fetchone() or (0, 0, 0.0)

    def active(self, t, strategies, min_n=4, floor=0.15):
        """Drop strategies that have clearly lost; never drop everything."""
        keep = [s for s in strategies
                if not ((n := sum(self.stats(t, s)[:2])) >= min_n and self.stats(t, s)[0] / n < floor)]
        return keep or list(strategies)

    def choose(self, t, strategies, rng=random, lam=0.25, ref_seconds=60.0):
        def utility(s):
            a, b, sec = self.stats(t, s); n = a + b
            return rng.betavariate(1 + a, 1 + b) - lam * min(1.0, (sec / n if n else 0.0) / ref_seconds)
        return max(self.active(t, strategies), key=utility)

    def best(self, t, strategies, lam=0.25, ref_seconds=60.0):
        def utility(s):
            a, b, sec = self.stats(t, s); n = a + b
            return (1 + a) / (2 + n) - lam * min(1.0, (sec / n if n else 0.0) / ref_seconds)
        return max(self.active(t, strategies), key=utility)
