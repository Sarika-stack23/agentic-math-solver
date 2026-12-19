"""
Symbolic Mathematics Engine — SymPy-based exact computation.

Extracted from main.py L585-L643. Provides differentiation, integration,
equation solving, simplification, and matrix operations using SymPy.
All methods are stateless (static) and safe for concurrent use.
"""

import ast
import logging
from typing import Dict, Any, Optional

from backend.src.math.safe_parser import (
    safe_parse_math,
    safe_parse_equation,
    validate_variable,
)

logger = logging.getLogger("math_assistant.symbolic")

MAX_MATRIX_DIM = 10


def _contains_undefined(expr) -> bool:
    """Return True if a SymPy expression contains complex infinity or NaN."""
    import sympy as sp
    return expr.has(sp.zoo, sp.nan)


class SymbolicMathEngine:
    """SymPy-powered symbolic math solver for exact computation."""

    @staticmethod
    def differentiate(expression: str, variable: str = "x") -> Optional[str]:
        """Compute the derivative of an expression with respect to a variable."""
        try:
            import sympy as sp
            var_name = validate_variable(variable)
            var = sp.Symbol(var_name)
            expr = safe_parse_math(expression, allowed_variables={var_name, "y", "z", "t", "a", "b", "c", "k", "m", "n"})
            if _contains_undefined(expr):
                return None
            return f"d/d{var_name}[{expression}] = {sp.simplify(sp.diff(expr, var))}"
        except Exception as e:
            logger.debug(f"differentiate rejected/failed for {expression!r}: {e}")
            return None

    @staticmethod
    def integrate(expression: str, variable: str = "x") -> Optional[str]:
        """Compute the indefinite integral of an expression."""
        try:
            import sympy as sp
            var_name = validate_variable(variable)
            var = sp.Symbol(var_name)
            expr = safe_parse_math(expression, allowed_variables={var_name, "y", "z", "t", "a", "b", "c", "k", "m", "n"})
            if _contains_undefined(expr):
                return None
            return f"integral({expression}) d{var_name} = {sp.integrate(expr, var)} + C"
        except Exception as e:
            logger.debug(f"integrate rejected/failed for {expression!r}: {e}")
            return None

    @staticmethod
    def solve_equation(equation: str, variable: str = "x") -> Optional[str]:
        """Solve an equation for a given variable."""
        try:
            import sympy as sp
            var_name = validate_variable(variable)
            var = sp.Symbol(var_name)
            eq = safe_parse_equation(equation, allowed_variables={var_name, "y", "z", "t", "a", "b", "c", "k", "m", "n"})
            if _contains_undefined(eq):
                return None
            return f"Solutions for {var_name}: {sp.solve(eq, var)}"
        except Exception as e:
            logger.debug(f"solve_equation rejected/failed for {equation!r}: {e}")
            return None

    @staticmethod
    def try_solve(expression: str) -> Optional[str]:
        """Attempt to simplify or solve a general expression."""
        try:
            import sympy as sp
            expr = safe_parse_math(expression)
            if _contains_undefined(expr):
                return None
            return str(sp.simplify(expr))
        except Exception as e:
            logger.debug(f"try_solve rejected/failed for {expression!r}: {e}")
            return None

    @staticmethod
    def matrix_operations(matrix_str: str) -> Optional[Dict[str, Any]]:
        """Compute determinant, rank, eigenvalues, and trace of a matrix."""
        try:
            import sympy as sp
            if not isinstance(matrix_str, str) or len(matrix_str) > 2000:
                return None
            raw = ast.literal_eval(matrix_str)
            if (
                not isinstance(raw, list)
                or not raw
                or len(raw) > MAX_MATRIX_DIM
                or not all(isinstance(row, list) and 0 < len(row) <= MAX_MATRIX_DIM for row in raw)
            ):
                return None
            width = len(raw[0])
            for row in raw:
                if len(row) != width:
                    return None
                for val in row:
                    if isinstance(val, bool) or not isinstance(val, (int, float)):
                        return None
            M = sp.Matrix(raw)
            return {
                "determinant": str(M.det()),
                "rank": M.rank(),
                "eigenvalues": str(M.eigenvals()),
                "trace": str(M.trace()),
            }
        except Exception as e:
            logger.debug(f"matrix_operations rejected/failed: {e}")
            return None
