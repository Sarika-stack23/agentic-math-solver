import io
import os
import sys
import numpy as np
import sympy as sp
from fastmcp import FastMCP
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from backend.src.math.safe_parser import safe_parse_math

mcp = FastMCP("Graph Plotter Server")

@mcp.tool()
def plot_function(function_str: str, x_min: float = -10, x_max: float = 10) -> str:
    """Plot a mathematical function and return it as an SVG string.
    
    Args:
        function_str: A math expression in terms of x (e.g. 'sin(x)' or 'np.sin(x)')
        x_min: Minimum x value
        x_max: Maximum x value
    """
    try:
        if not np.isfinite(x_min) or not np.isfinite(x_max) or x_min >= x_max:
            return "Error plotting function: Invalid x range."

        sym_expr = safe_parse_math(function_str, allowed_variables={"x"}, allow_np_prefix=True)
        x_sym = sp.Symbol("x")
        func = sp.lambdify(x_sym, sym_expr, modules=["numpy"])

        x = np.linspace(x_min, x_max, 400)
        y = func(x)
        if not hasattr(y, "__len__"):
            y = np.full_like(x, float(y))

        # Thread-safe object-oriented Matplotlib figure (no global pyplot state)
        fig = Figure(figsize=(6, 4))
        FigureCanvasAgg(fig)
        ax = fig.add_subplot(111)
        ax.plot(x, y, label=function_str)
        ax.axhline(0, color='black', linewidth=0.5)
        ax.axvline(0, color='black', linewidth=0.5)
        ax.grid(color='gray', linestyle='--', linewidth=0.5)
        ax.legend()

        buf = io.StringIO()
        fig.savefig(buf, format='svg', bbox_inches='tight')
        return buf.getvalue()
    except Exception as e:
        return f"Error plotting function: {str(e)}"

if __name__ == "__main__":
    mcp.run(transport='stdio')
