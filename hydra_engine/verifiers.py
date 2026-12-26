"""Deterministic checkers. These, not the model, decide what is true."""
import ast, random, re
from fractions import Fraction
import sympy as sp
from sympy.parsing.sympy_parser import (parse_expr, standard_transformations,
                                        convert_xor, implicit_multiplication)

_OK = re.compile(r"^[0-9A-Za-z_+\-*/^().,\s]*$")
_FUN = {n: getattr(sp, n) for n in ("sin", "cos", "tan", "exp", "log", "sqrt", "Abs", "pi", "E",
                                    "asin", "acos", "atan", "sinh", "cosh")}
_TR = standard_transformations + (convert_xor, implicit_multiplication)

def parse(text, symbols=("x", "y", "z", "n", "t")):
    """Whitelist parse. Input hygiene for maths text, not a defence against a determined attacker."""
    if "__" in text or not _OK.match(text):
        raise ValueError(f"rejected expression: {text!r}")
    local = dict(_FUN); local.update({s: sp.Symbol(s) for s in symbols})
    text = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)\s*([A-Za-z(])", r"\1*\2", text)   # 3x -> 3*x (also avoids '0x' hex tokenising)
    return parse_expr(text, local_dict=local, transformations=_TR)

def frac_eval(text):
    """Independent exact evaluator (pure Python Fractions, no SymPy) for + - * / ** and parentheses."""
    node = ast.parse(text.replace("^", "**").strip(), mode="eval").body
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return Fraction(str(n.value))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand); return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Add): return a + b
            if isinstance(n.op, ast.Sub): return a - b
            if isinstance(n.op, ast.Mult): return a * b
            if isinstance(n.op, ast.Div): return a / b
            if isinstance(n.op, ast.Pow):
                if b.denominator != 1 or abs(b) > 20: raise ValueError("exponent")
                return a ** int(b)
        raise ValueError("unsupported")
    return ev(node)

def numeric_equal(a, b, trials=64, seed=0, lo=0.5, hi=3.0):
    rng = random.Random(seed)
    syms = sorted(a.free_symbols | b.free_symbols, key=str)
    valid = 0
    for _ in range(trials):
        pt = {s: sp.Float(rng.uniform(lo, hi)) for s in syms}
        try:
            d = complex(sp.N((a - b).subs(pt))); s = complex(sp.N(a.subs(pt)))
        except Exception:
            continue
        if d != d: continue
        valid += 1
        if abs(d) > 1e-8 * (1 + abs(s)):
            return False, {str(k): float(v) for k, v in pt.items()}, valid
    return valid >= trials // 2, None, valid

def verify_identity(lhs, rhs):
    a, b = (parse(lhs), parse(rhs)) if isinstance(lhs, str) else (lhs, rhs)
    ok, cex, valid = numeric_equal(a, b)
    if cex is not None: return "REFUTED", {"counterexample": cex}
    if not ok: return "UNDECIDED", {"valid_points": valid}
    if sp.count_ops(a - b) < 300:
        try:
            if sp.simplify(a - b) == 0: return "PROVEN_SYMBOLIC", {"method": "simplify(a-b)==0"}
        except Exception: pass
    return "SUPPORTED_NUMERIC", {"valid_points": valid}

def _norm(s):
    return str(s).strip().split("=")[-1].strip().replace(",", "").replace("$", "").rstrip(".")

def answer_equal(expected, got):
    try:
        a, b = parse(_norm(expected)), parse(_norm(got))
        return numeric_equal(a, b, trials=8)[0] if (a - b).free_symbols else sp.simplify(a - b) == 0
    except Exception:
        return _norm(expected).lower() == _norm(got).lower()
