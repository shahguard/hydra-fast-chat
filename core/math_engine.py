#!/usr/bin/env python3
"""
HYDRA V3.2 Mathematical Intelligence Pipeline (Phase 2)
=======================================================
Integrates SymPy (symbolic algebra/calculus/equation solving), Z3 (SMT constraint
solving & counterexample search), NumPy & AST Calculator (numerical computation),
and Lean 4 / SageMath capability detection.

Explicitly distinguishes:
  - `symbolic_identity` (exact SymPy proof/identity)
  - `formally_verified_smt` (Z3 UNSAT proof / SAT counterexample)
  - `numerical_evidence` (floating-point or finite-sample evaluation)
  - `unavailable` (when Lean 4 / SageMath is not installed)
"""

import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.calculator import calculator


@dataclass
class MathResult:
    success: bool
    evidence_level: str  # symbolic_identity | formally_verified_smt | numerical_evidence | unavailable
    engine: str
    result: Any
    details: str = ""
    counterexample: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "evidence_level": self.evidence_level,
            "engine": self.engine,
            "result": self.result,
            "details": self.details,
            "counterexample": self.counterexample,
        }


class MathematicalEngine:
    """Unified symbolic, SMT, and numerical mathematical engine."""

    def capabilities(self) -> Dict[str, Any]:
        caps = {"ast_calculator": True}
        for name in ("sympy", "z3", "numpy", "scipy"):
            try:
                __import__(name)
                caps[name] = True
            except ImportError:
                caps[name] = False
        caps["lean4"] = bool(shutil.which("lean"))
        caps["sagemath"] = bool(shutil.which("sage"))
        return caps

    def evaluate_numeric(self, expression: str) -> MathResult:
        res = calculator.evaluate_expression(expression)
        if res.get("success"):
            return MathResult(
                success=True,
                evidence_level="numerical_evidence",
                engine="core.calculator",
                result=res["result"],
                details=f"Evaluated '{expression}' deterministically.",
            )
        return MathResult(
            success=False,
            evidence_level="numerical_evidence",
            engine="core.calculator",
            result=None,
            details=str(res.get("error", "Evaluation error")),
        )

    def solve_equation(self, equation_str: str, var_name: str = "x") -> MathResult:
        """Solve algebraic equation (e.g. 'x**2 - 5*x + 6 = 0' or '2*x + 6 = 20')."""
        try:
            import sympy as sp
            from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application
        except ImportError as err:
            return MathResult(False, "unavailable", "sympy", None, f"SymPy not installed: {err}")

        try:
            trans = standard_transformations + (implicit_multiplication_application,)
            x = sp.Symbol(var_name, real=True)
            clean = equation_str.replace("^", "**").strip()
            if "=" in clean:
                lhs_s, rhs_s = clean.split("=", 1)
                expr = parse_expr(lhs_s, local_dict={var_name: x}, transformations=trans) - parse_expr(rhs_s, local_dict={var_name: x}, transformations=trans)
            else:
                expr = parse_expr(clean, local_dict={var_name: x}, transformations=trans)

            sols = sp.solve(expr, x)
            sub_ok = bool(sols) and all(sp.simplify(expr.subs(x, s)) == 0 for s in sols)
            return MathResult(
                success=True,
                evidence_level="symbolic_identity",
                engine="sympy",
                result=[str(s) for s in sols],
                details=f"Exact symbolic solutions for {var_name}: {[str(s) for s in sols]} (substitution_verified={sub_ok})",
            )
        except Exception as err:
            return MathResult(False, "symbolic_identity", "sympy", None, f"SymPy solve error: {err}")

    def verify_algebraic_identity(self, lhs_str: str, rhs_str: str, vars_list: Optional[List[str]] = None) -> MathResult:
        """Verify whether lhs == rhs holds identically via SymPy simplification."""
        try:
            import sympy as sp
            from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application
        except ImportError as err:
            return MathResult(False, "unavailable", "sympy", None, f"SymPy not installed: {err}")

        try:
            trans = standard_transformations + (implicit_multiplication_application,)
            local_d = {v: sp.Symbol(v) for v in (vars_list or ["x", "y", "z", "a", "b", "c", "n"])}
            lhs = parse_expr(lhs_str.replace("^", "**"), local_dict=local_d, transformations=trans)
            rhs = parse_expr(rhs_str.replace("^", "**"), local_dict=local_d, transformations=trans)
            diff = sp.simplify(lhs - rhs)
            is_equal = (diff == 0)
            return MathResult(
                success=True,
                evidence_level="symbolic_identity",
                engine="sympy",
                result=is_equal,
                details=f"simplify(({lhs}) - ({rhs})) = {diff}",
            )
        except Exception as err:
            return MathResult(False, "symbolic_identity", "sympy", None, f"SymPy identity error: {err}")

    def check_universal_inequality_z3(self, claim_fn) -> MathResult:
        """
        Use Z3 SMT solver to prove a quantified property or find an explicit counterexample.
        `claim_fn` receives `(z3, vars)` and returns a Z3 BoolRef that MUST hold;
        we test satisfiability of `z3.Not(claim)`.
        """
        try:
            import z3
        except ImportError as err:
            return MathResult(False, "unavailable", "z3", None, f"Z3 not installed: {err}")

        try:
            s = z3.Solver()
            prop, vars_dict = claim_fn(z3)
            s.add(z3.Not(prop))
            res = s.check()
            if res == z3.unsat:
                return MathResult(
                    success=True,
                    evidence_level="formally_verified_smt",
                    engine="z3",
                    result=True,
                    details="Z3_RESULT: UNSAT — proved property holds universally.",
                )
            elif res == z3.sat:
                model = s.model()
                cex = {k: str(model.evaluate(v)) for k, v in vars_dict.items()}
                return MathResult(
                    success=True,
                    evidence_level="formally_verified_smt",
                    engine="z3",
                    result=False,
                    counterexample=cex,
                    details=f"Z3_RESULT: SAT — counterexample disproves universal claim: {cex}",
                )
            return MathResult(False, "formally_verified_smt", "z3", None, f"Z3_RESULT: UNKNOWN ({res})")
        except Exception as err:
            return MathResult(False, "formally_verified_smt", "z3", None, f"Z3 error: {err}")

    def check_lean4_proof(self, lean_code: str) -> MathResult:
        """Run Lean 4 proof checker if `lean` binary is installed; otherwise report unavailable."""
        lean_bin = shutil.which("lean")
        if not lean_bin:
            return MathResult(
                success=False,
                evidence_level="unavailable",
                engine="lean4",
                result=None,
                details="Lean 4 (`lean`) binary is not installed on this host; formal Lean proof checking unavailable.",
            )
        proc = subprocess.run([lean_bin, "--stdin"], input=lean_code, capture_output=True, text=True, timeout=30)
        return MathResult(
            success=(proc.returncode == 0),
            evidence_level="formally_verified_smt" if proc.returncode == 0 else "unavailable",
            engine="lean4",
            result=(proc.returncode == 0),
            details=proc.stdout or proc.stderr,
        )


math_engine = MathematicalEngine()
