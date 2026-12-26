"""
HYDRA Deterministic Engineering Calculator (Phase 3)
=====================================================
Provides authoritative, deterministic calculations for engineering, site measurements,
and arithmetic tasks. Replaces stochastic LLM arithmetic with verifiable Python math.

Capabilities:
- Safe algebraic expression evaluation (AST-based, zero eval() security risks)
- Unit conversions (mm, cm, m, in, ft, sq mm, sq m, sq ft)
- Dimensional areas, volumes, and glass weight schedules
- Tolerances, percentages, and rounding
"""

import ast
import math
import operator
from typing import Dict, Any, List, Union, Optional


# Supported binary operators for safe AST evaluation
_SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCTIONS = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "exp": math.exp,
    "ceil": math.ceil,
    "floor": math.floor,
    "round": round,
    "abs": abs,
    "pi": math.pi,
    "e": math.e,
}


def _eval_ast_node(node: ast.AST) -> float:
    """Safely evaluate an AST math expression node without arbitrary execution."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return float(node.value)
        raise ValueError(f"Unsupported constant type: {type(node.value)}")

    elif isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type in _SAFE_OPERATORS:
            return _SAFE_OPERATORS[op_type](_eval_ast_node(node.operand))
        raise ValueError(f"Unsupported unary operator: {op_type}")

    elif isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type in _SAFE_OPERATORS:
            left_val = _eval_ast_node(node.left)
            right_val = _eval_ast_node(node.right)
            return _SAFE_OPERATORS[op_type](left_val, right_val)
        raise ValueError(f"Unsupported binary operator: {op_type}")

    elif isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCTIONS:
            func = _SAFE_FUNCTIONS[node.func.id]
            args = [_eval_ast_node(arg) for arg in node.args]
            return float(func(*args))
        raise ValueError(f"Unsupported function call: {getattr(node.func, 'id', str(node.func))}")

    elif isinstance(node, ast.Name):
        if node.id in _SAFE_FUNCTIONS and isinstance(_SAFE_FUNCTIONS[node.id], (int, float)):
            return float(_SAFE_FUNCTIONS[node.id])
        raise ValueError(f"Undefined variable: {node.id}")

    raise ValueError(f"Unsupported AST node expression: {type(node)}")


class EngineeringCalculator:
    """Authoritative deterministic calculator for engineering operations."""

    @staticmethod
    def evaluate_expression(expr: str) -> Dict[str, Any]:
        """
        Safely parse and compute a mathematical expression string.
        Returns {'success': bool, 'result': float, 'expression': str, 'error': str}
        """
        cleaned = expr.replace("×", "*").replace("÷", "/").replace("^", "**").strip()
        try:
            tree = ast.parse(cleaned, mode="eval")
            res = _eval_ast_node(tree.body)
            return {
                "success": True,
                "result": round(res, 6) if abs(res - round(res)) > 1e-9 else int(round(res)),
                "expression": expr,
                "authoritative": True,
            }
        except Exception as e:
            return {
                "success": False,
                "result": None,
                "expression": expr,
                "error": str(e),
                "authoritative": False,
            }

    @staticmethod
    def normalize_unit(unit_str: str) -> str:
        """Normalize unit abbreviations into canonical forms."""
        u = unit_str.lower().strip().replace(" ", "").replace("_", "")
        mapping = {
            "millimeter": "mm", "millimeters": "mm", "mm": "mm",
            "centimeter": "cm", "centimeters": "cm", "cm": "cm",
            "meter": "m", "meters": "m", "metre": "m", "metres": "m", "m": "m",
            "inch": "in", "inches": "in", "in": "in", '"': "in",
            "foot": "ft", "feet": "ft", "ft": "ft", "'": "ft",
            "sqmm": "sqmm", "mm2": "sqmm", "mm^2": "sqmm",
            "sqm": "sqm", "m2": "sqm", "m^2": "sqm", "sqmeters": "sqm",
            "sqft": "sqft", "ft2": "sqft", "ft^2": "sqft", "sqfeet": "sqft",
            "sqin": "sqin", "in2": "sqin", "in^2": "sqin",
        }
        if u in mapping:
            return mapping[u]
        raise ValueError(f"Ambiguous or unsupported engineering unit: '{unit_str}'")

    @staticmethod
    def convert_area(value: float, from_unit: str, to_unit: str) -> float:
        """Convert area between sqmm, sqm, sqft, sqin."""
        f_canon = EngineeringCalculator.normalize_unit(from_unit)
        t_canon = EngineeringCalculator.normalize_unit(to_unit)

        to_sqm = {
            "sqmm": 1e-6,
            "sqcm": 1e-4,
            "sqm": 1.0,
            "sqin": 0.00064516,
            "sqft": 0.092903,
        }
        if f_canon not in to_sqm or t_canon not in to_sqm:
            raise ValueError(f"Unsupported area conversion: {from_unit} -> {to_unit}")

        val_sqm = value * to_sqm[f_canon]
        return round(val_sqm / to_sqm[t_canon], 6)

    @staticmethod
    def convert_length(value: float, from_unit: str, to_unit: str) -> float:
        """Convert linear dimensions between mm, cm, m, in, ft."""
        to_meters = {
            "mm": 0.001,
            "cm": 0.01,
            "m": 1.0,
            "in": 0.0254,
            "ft": 0.3048,
        }
        f = EngineeringCalculator.normalize_unit(from_unit)
        t = EngineeringCalculator.normalize_unit(to_unit)
        if f not in to_meters or t not in to_meters:
            raise ValueError(f"Unknown linear conversion: {from_unit} -> {to_unit}")

        val_meters = value * to_meters[f]
        return round(val_meters / to_meters[t], 6)

    @staticmethod
    def calculate_glass_area_and_weight(
        width_mm: float,
        height_mm: float,
        thickness_mm: float = 6.0,
        quantity: int = 1,
        glass_density_kg_m3: float = 2500.0,
    ) -> Dict[str, Any]:
        """
        Authoritative calculation of glass area (sq.m) and total weight (kg).
        Density of standard architectural float glass = 2500 kg/m3 (2.5 kg/m2 per mm thickness).
        """
        width_m = width_mm / 1000.0
        height_m = height_mm / 1000.0
        unit_area_sqm = width_m * height_m
        total_area_sqm = unit_area_sqm * quantity

        # Weight (kg) = area (m2) * thickness (m) * density (kg/m3)
        unit_weight_kg = unit_area_sqm * (thickness_mm / 1000.0) * glass_density_kg_m3
        total_weight_kg = unit_weight_kg * quantity

        return {
            "dimensions_mm": f"{width_mm} x {height_mm}",
            "thickness_mm": thickness_mm,
            "quantity": quantity,
            "unit_area_sqm": round(unit_area_sqm, 4),
            "total_area_sqm": round(total_area_sqm, 4),
            "unit_weight_kg": round(unit_weight_kg, 2),
            "total_weight_kg": round(total_weight_kg, 2),
            "authoritative": True,
            "status": "calculated_authoritative",
        }

    @staticmethod
    def calculate_schedule_totals(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Compute authoritative totals across a schedule of dimensional measurements.
        """
        total_qty = 0
        total_area_sqm = 0.0
        total_weight_kg = 0.0
        processed_items = []

        for item in items:
            w = float(item.get("width_mm", 0.0))
            h = float(item.get("height_mm", 0.0))
            th = float(item.get("thickness_mm", 6.0))
            q = int(item.get("quantity", 1))

            calc = EngineeringCalculator.calculate_glass_area_and_weight(w, h, th, q)
            processed_items.append({
                **item,
                "calculated_area_sqm": calc["total_area_sqm"],
                "calculated_weight_kg": calc["total_weight_kg"],
            })
            total_qty += q
            total_area_sqm += calc["total_area_sqm"]
            total_weight_kg += calc["total_weight_kg"]

        return {
            "item_count": len(items),
            "total_quantity": total_qty,
            "total_area_sqm": round(total_area_sqm, 4),
            "total_weight_kg": round(total_weight_kg, 2),
            "items": processed_items,
            "authoritative": True,
        }


# Global singleton calculator
calculator = EngineeringCalculator()
