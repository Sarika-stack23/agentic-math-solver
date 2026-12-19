"""
MCP Tool Registry — discovers and wraps math computation tools for LangChain agents.

Honors `settings.use_mcp` (mapped from `USE_MCP` env var).
When FastMCP is installed and `mcp-servers/` is present, exposes tools from all
6 servers (including calculator-mcp, which was previously loaded and discarded).
Falls back cleanly to safe local SymPy tools when FastMCP is unavailable.
"""

import importlib.util
import logging
import os
import sys
from typing import Callable, List

from langchain.tools import Tool

from backend.src.config import settings
from backend.src.math.symbolic_engine import SymbolicMathEngine

logger = logging.getLogger("math_assistant.agents.mcp_registry")


def _unwrap_tool(obj) -> Callable:
    """Return the underlying Python callable for both plain and FastMCP-wrapped tools."""
    return getattr(obj, "fn", obj)


def _fallback_sympy_tools() -> List[Tool]:
    """Safe, dependency-free SymPy fallback tools backed by SymbolicMathEngine."""
    sym = SymbolicMathEngine()
    return [
        Tool(
            name="differentiate",
            description="Calculate the derivative of a mathematical expression in terms of x.",
            func=lambda expr: sym.differentiate(expr) or "Could not differentiate expression.",
        ),
        Tool(
            name="integrate",
            description="Calculate the indefinite integral of a mathematical expression in terms of x.",
            func=lambda expr: sym.integrate(expr) or "Could not integrate expression.",
        ),
        Tool(
            name="simplify",
            description="Simplify a mathematical expression.",
            func=lambda expr: sym.try_solve(expr) or "Could not simplify expression.",
        ),
        Tool(
            name="solve",
            description="Solve an algebraic equation (e.g. 'x^2 - 4 = 0' or '2x + 5 = 15').",
            func=lambda eq: sym.solve_equation(eq) or "Could not solve equation.",
        ),
    ]


def get_mcp_tools() -> List[Tool]:
    """Discover and return available MCP tools as LangChain Tool instances."""
    if not settings.use_mcp:
        logger.info("USE_MCP=false; returning safe local SymPy fallback tools.")
        return _fallback_sympy_tools()

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../mcp-servers"))
    if not os.path.isdir(base_dir):
        logger.warning(f"MCP servers directory not found at {base_dir}; using safe SymPy fallback.")
        return _fallback_sympy_tools()

    def load_module_from_path(module_name: str, file_path: str):
        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load spec for {file_path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module

    try:
        sympy_mcp = load_module_from_path("sympy_mcp", os.path.join(base_dir, "sympy-mcp", "server.py"))
        calc_mcp = load_module_from_path("calculator_mcp", os.path.join(base_dir, "calculator-mcp", "server.py"))
        graph_mcp = load_module_from_path("graph_plotter_mcp", os.path.join(base_dir, "graph-plotter-mcp", "server.py"))
        pdf_mcp = load_module_from_path("pdf_reader_mcp", os.path.join(base_dir, "pdf-reader-mcp", "server.py"))
        exec_mcp = load_module_from_path("python_executor_mcp", os.path.join(base_dir, "python-executor-mcp", "server.py"))
        img_mcp = load_module_from_path("image_solver_mcp", os.path.join(base_dir, "image-solver-mcp", "server.py"))

        add_fn = _unwrap_tool(calc_mcp.add)
        sub_fn = _unwrap_tool(calc_mcp.subtract)
        mul_fn = _unwrap_tool(calc_mcp.multiply)
        div_fn = _unwrap_tool(calc_mcp.divide)

        def _parse_pair(raw: str):
            parts = [p.strip() for p in raw.split(",")]
            if len(parts) != 2:
                raise ValueError("Provide two comma-separated numbers, e.g. '3, 4'.")
            return float(parts[0]), float(parts[1])

        return [
            # SymPy MCP tools
            Tool(name="differentiate", description="Calculate derivative of expr in terms of x", func=lambda x: str(_unwrap_tool(sympy_mcp.differentiate)(x))),
            Tool(name="integrate", description="Calculate integral of expr in terms of x", func=lambda x: str(_unwrap_tool(sympy_mcp.integrate)(x))),
            Tool(name="simplify", description="Simplify mathematical expression", func=lambda x: str(_unwrap_tool(sympy_mcp.simplify)(x))),
            Tool(name="solve", description="Solve algebraic equation", func=lambda x: str(_unwrap_tool(sympy_mcp.solve)(x))),
            # Calculator MCP tools (previously imported and never registered!)
            Tool(name="add", description="Add two numbers given as 'a, b'", func=lambda s: str(add_fn(*_parse_pair(s)))),
            Tool(name="subtract", description="Subtract b from a given as 'a, b'", func=lambda s: str(sub_fn(*_parse_pair(s)))),
            Tool(name="multiply", description="Multiply two numbers given as 'a, b'", func=lambda s: str(mul_fn(*_parse_pair(s)))),
            Tool(name="divide", description="Divide a by b given as 'a, b'", func=lambda s: str(div_fn(*_parse_pair(s)))),
            # Remaining 4 MCP server tools
            Tool(name="plot_function", description="Plot a math function string into SVG", func=_unwrap_tool(graph_mcp.plot_function)),
            Tool(name="read_pdf", description="Read base64 PDF text", func=_unwrap_tool(pdf_mcp.read_pdf)),
            Tool(name="execute_python", description="Execute sandboxed python code. Returns stdout.", func=_unwrap_tool(exec_mcp.execute_python)),
            Tool(name="extract_and_solve_image", description="Extract and solve math from base64 image", func=lambda x: str(_unwrap_tool(img_mcp.extract_and_solve_image)(x))),
        ]
    except Exception as e:
        logger.warning(f"Failed to load MCP servers ({e}); falling back to safe local SymPy tools.")
        return _fallback_sympy_tools()
