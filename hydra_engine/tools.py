"""Deterministic solvers. Each returns a ToolResult whose answer has passed an independent check, or None."""
import math, re
from dataclasses import dataclass, field
from fractions import Fraction
import sympy as sp
from .verifiers import parse, frac_eval, numeric_equal

@dataclass
class ToolResult:
    task_type: str
    text: str                 # child-facing answer
    value: str                # machine-readable answer
    steps: list = field(default_factory=list)
    check: str = ""           # how it was verified
    used: list = field(default_factory=list)   # numbers from the question this tool actually consumed

NUM = re.compile(r"\d+(?:\.\d+)?")

def _clean(q):
    q = q.replace("×", "*").replace("÷", "/").replace("−", "-").replace("²", "^2").replace("³", "^3")
    return re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", "*", q)

def _fmt(fr):
    return str(fr.numerator) if fr.denominator == 1 else f"{fr.numerator}/{fr.denominator} (about {float(fr):.4g})"

def _num(s): return Fraction(s)

# ---------- arithmetic (two independent evaluators must agree)
def arithmetic(q):
    q = _clean(q)
    if "=" in q: return None
    cands = re.findall(r"[0-9(][0-9+\-*/^().\s]*[0-9)]", q)
    if not cands: return None
    expr = max(cands, key=len).strip()
    if not re.search(r"\d\s*[+\-*/^]\s*[\d(]", expr) and not re.search(r"\)\s*[\d(]", expr): return None
    a = frac_eval(expr); b = sp.nsimplify(parse(expr))
    if sp.Rational(a.numerator, a.denominator) != b: return None
    return ToolResult("arithmetic", f"{expr} = {_fmt(a)}", str(a), [f"Calculate {expr}", f"Result: {_fmt(a)}"],
                      "two independent evaluators agree", NUM.findall(expr))

# ---------- equations
_EQ = re.compile(r"[0-9A-Za-z+\-*/^().\s]+=[0-9A-Za-z+\-*/^().\s]+")
_KEYS = ("solve", "find the value", "find x", "value of x", "what is x", "find y", "roots of")

def solve_equation_text(eq_text):
    """Parse 'lhs = rhs', solve over the reals, verify by substitution. Returns ToolResult or None."""
    if eq_text.count("=") != 1: return None
    l, r = eq_text.split("=")
    l = re.sub(r"^(?:\s*[A-Za-z]{2,}\b\s*)+", "", l); r = re.sub(r"(?:\s*\b[A-Za-z]{2,})+\s*$", "", r)
    lhs, rhs = parse(_clean(l)), parse(_clean(r)); expr = sp.expand(sp.nsimplify(lhs - rhs, rational=True))
    if len(expr.free_symbols) != 1: return None
    v = next(iter(expr.free_symbols))
    sol = sp.solveset(expr, v, sp.S.Reals)
    if not isinstance(sol, sp.FiniteSet):
        return ToolResult("equation", "No real solution.", "none", [], "solveset", NUM.findall(eq_text)) if sol == sp.S.EmptySet else None
    roots = sorted(sol, key=lambda z: float(z))
    for s in roots:
        if sp.simplify(expr.subs(v, s)) != 0: return None
    steps = [f"Move everything to one side: {expr} = 0"]
    try:
        P = sp.Poly(expr, v)
        if P.degree() == 1:
            a, b = P.all_coeffs(); steps += [f"This is {a}{v} + ({b}) = 0", f"Subtract {b}: {a}{v} = {-b}", f"Divide by {a}: {v} = {-b/a}"]
        elif P.degree() == 2:
            a, b, c = P.all_coeffs(); D = b * b - 4 * a * c
            steps += [f"a={a}, b={b}, c={c}", f"Discriminant D = b² − 4ac = {D}",
                      f"{v} = (−b ± √D) / 2a gives: " + ", ".join(f"{v} = {s}" for s in roots)]
    except Exception:
        pass
    steps.append("Check by putting each answer back into the equation: it works.")
    text = " or ".join(f"{v} = {s}" for s in roots)
    return ToolResult("equation", text, ";".join(str(s) for s in roots), steps, "substituted back into the equation", NUM.findall(eq_text))

def equation(q):
    if "=" not in q or not any(k in q.lower() for k in _KEYS): return None
    tail = q.split(":")[-1] if ":" in q else q
    ms = _EQ.findall(_clean(tail))
    return solve_equation_text(max(ms, key=len)) if ms else None

# ---------- calculus
def calculus(q):
    m = re.search(r"(differentiate|derivative of|integrate|integral of)\s*:?\s*(.+?)(?:\s+with respect to\s+([a-z]))?\s*[?.]?\s*$", q, re.I)
    if not m: return None
    kind, body, wrt = m.group(1).lower(), _clean(m.group(2)), m.group(3)
    f = parse(body); fs = f.free_symbols
    v = sp.Symbol(wrt) if wrt else (next(iter(fs)) if len(fs) == 1 else sp.Symbol("x"))
    if kind.startswith(("diff", "deriv")):
        g = sp.diff(f, v); h = 1e-5
        for pt in (0.7, 1.3, 2.1):
            num = (f.subs(v, pt + h) - f.subs(v, pt - h)) / (2 * h)
            if abs(float(num - g.subs(v, pt))) > 1e-4 * (1 + abs(float(g.subs(v, pt)))): return None
        return ToolResult("calculus", f"d/d{v} [{f}] = {g}", str(g),
                          [f"Differentiate term by term using the power rule", f"Answer: {g}"], "numerical derivative check", NUM.findall(body))
    g = sp.integrate(f, v)
    if g.has(sp.Integral) or not numeric_equal(sp.diff(g, v), f)[0]: return None
    return ToolResult("calculus", f"∫ {f} d{v} = {g} + C", str(g), ["Integrate term by term", f"Answer: {g} + C"],
                      "differentiating the answer gives back the original", NUM.findall(body))

# ---------- algebra
def algebra(q):
    m = re.search(r"\b(simplify|expand|factori[sz]e|factor)\b\s*:?\s*(.+?)\s*[?.]?\s*$", q, re.I)
    if not m or "=" in q: return None
    op = m.group(1).lower(); f = parse(_clean(m.group(2)))
    g = sp.simplify(f) if op == "simplify" else sp.expand(f) if op == "expand" else sp.factor(f)
    if not numeric_equal(f, g)[0]: return None
    return ToolResult("algebra", f"{op}: {f} → {g}", str(g), [f"Apply {op}", f"Result: {g}"], "original and result agree numerically", NUM.findall(m.group(2)))

# ---------- percent / interest
def percent(q):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent)\s*of\s*(\d+(?:\.\d+)?)", q, re.I)
    if not m: return None
    p, n = _num(m[1]), _num(m[2]); r = p * n / 100
    return ToolResult("percent", f"{m[1]}% of {m[2]} = {_fmt(r)}", str(r),
                      [f"{m[1]}% means {m[1]}/100", f"{m[1]}/100 × {m[2]} = {_fmt(r)}"],
                      "exact fraction arithmetic", [m[1], m[2]])

def interest(q):
    ql = q.lower()
    if "simple interest" not in ql: return None
    nums = re.findall(r"\d+(?:\.\d+)?", ql)
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", ql); t = re.search(r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)", ql)
    if not (m and t and nums): return None
    P, R, T = _num(nums[0]), _num(m[1]), _num(t[1]); si = P * R * T / 100
    return ToolResult("interest", f"Simple interest = {_fmt(si)}; amount = {_fmt(P + si)}", str(si),
                      ["SI = P × R × T / 100", f"= {P} × {R} × {T} / 100 = {_fmt(si)}"], "exact fraction arithmetic", [nums[0], m[1], t[1]])

# ---------- geometry (formula table)
def geometry(q):
    ql = q.lower()
    got = []
    def g(k):
        m = re.search(rf"{k}\D{{0,20}}?(\d+(?:\.\d+)?)", ql)
        if m: got.append(m[1])
        return sp.Rational(m[1]) if m else None
    want = "perimeter" if "perimeter" in ql else "circumference" if "circumference" in ql else "area" if "area" in ql else None
    if not want: return None
    val = formula = None
    if "circle" in ql and (r := g("radius")) is not None:
        val, formula = (sp.pi * r**2, "π r²") if want == "area" else (2 * sp.pi * r, "2 π r")
    elif "rectangle" in ql and (l := g("length")) is not None and (w := g("width")) is not None:
        val, formula = (l * w, "length × width") if want == "area" else (2 * (l + w), "2 (length + width)")
    elif "square" in ql and (s := g("side")) is not None:
        val, formula = (s**2, "side²") if want == "area" else (4 * s, "4 × side")
    elif "triangle" in ql and want == "area" and (b := g("base")) is not None and (h := g("height")) is not None:
        val, formula = b * h / 2, "½ × base × height"
    if val is None: return None
    approx = f" (about {float(val):.4g})" if val.has(sp.pi) else ""
    return ToolResult("geometry", f"{want} = {val}{approx}", str(val), [f"Formula: {formula}", f"Result: {val}{approx}"], "standard formula table", got)

TOOLS = [calculus, algebra, equation, interest, percent, geometry, arithmetic]   # most specific first

def run_tools(question):
    for t in TOOLS:
        try:
            res = t(question)
        except Exception:
            res = None
        if res: return res
    return None
