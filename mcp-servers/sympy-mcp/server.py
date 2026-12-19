import os
import sys
from fastmcp import FastMCP
import sympy as sp

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from backend.src.math.safe_parser import safe_parse_math, safe_parse_equation, validate_variable

# Initialize FastMCP server
mcp = FastMCP("SymPy Math Server")

@mcp.tool()
def differentiate(expression: str, variable: str = 'x') -> dict:
    """Calculate the derivative of a mathematical expression.
    
    Args:
        expression: The mathematical expression (e.g. 'x**2 + 2*x')
        variable: The variable to differentiate with respect to (default 'x')
    """
    try:
        var_name = validate_variable(variable)
        var = sp.Symbol(var_name)
        expr = safe_parse_math(expression, allowed_variables={var_name, "y", "z", "t", "a", "b", "c", "k", "m", "n"})
        if expr.has(sp.zoo, sp.nan):
            return {"error": "Expression is undefined."}
        result = sp.diff(expr, var)
        return {
            "result": str(result),
            "latex": sp.latex(result)
        }
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def integrate(expression: str, variable: str = 'x') -> dict:
    """Calculate the indefinite integral of a mathematical expression.
    
    Args:
        expression: The mathematical expression
        variable: The integration variable (default 'x')
    """
    try:
        var_name = validate_variable(variable)
        var = sp.Symbol(var_name)
        expr = safe_parse_math(expression, allowed_variables={var_name, "y", "z", "t", "a", "b", "c", "k", "m", "n"})
        if expr.has(sp.zoo, sp.nan):
            return {"error": "Expression is undefined."}
        result = sp.integrate(expr, var)
        return {
            "result": str(result),
            "latex": sp.latex(result)
        }
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def simplify(expression: str) -> dict:
    """Simplify a mathematical expression.
    
    Args:
        expression: The mathematical expression
    """
    try:
        expr = safe_parse_math(expression)
        if expr.has(sp.zoo, sp.nan):
            return {"error": "Expression is undefined."}
        result = sp.simplify(expr)
        return {
            "result": str(result),
            "latex": sp.latex(result)
        }
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def solve(equation: str, variable: str = 'x') -> dict:
    """Solve an algebraic equation (supports both 'x**2 - 4' and 'x**2 = 4').
    
    Args:
        equation: The equation expression equal to 0, or an equation with '='
        variable: The variable to solve for (default 'x')
    """
    try:
        var_name = validate_variable(variable)
        var = sp.Symbol(var_name)
        expr = safe_parse_equation(equation, allowed_variables={var_name, "y", "z", "t", "a", "b", "c", "k", "m", "n"})
        if expr.has(sp.zoo, sp.nan):
            return {"error": "Expression is undefined."}
        result = sp.solve(expr, var)
        return {
            "result": str(result),
            "latex": sp.latex(result)
        }
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    mcp.run(transport='stdio')
