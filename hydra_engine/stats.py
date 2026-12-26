import random
from math import comb

def paired_compare(base, cand, boot=5000, seed=0):
    """base/cand: lists of bool on the SAME cases."""
    n = len(base); d = [int(c) - int(b) for b, c in zip(base, cand)]
    rng = random.Random(seed)
    ms = sorted(sum(rng.choice(d) for _ in range(n)) / n for _ in range(boot))
    b01 = sum(1 for b, c in zip(base, cand) if not b and c); b10 = sum(1 for b, c in zip(base, cand) if b and not c)
    m = b01 + b10
    p = 1.0 if m == 0 else min(1.0, 2 * sum(comb(m, i) for i in range(min(b01, b10) + 1)) / 2 ** m)
    return {"n": n, "base_acc": sum(base) / n, "cand_acc": sum(cand) / n, "diff": sum(d) / n,
            "ci95": (ms[int(.025 * boot)], ms[int(.975 * boot)]), "mcnemar_p": p, "improved": b01, "regressed": b10}
