"""
Safe Mathematical Expression Parser — AST Allowlist to SymPy.

Replaces unsanitized SymPy `sympify()` / `parse_expr()` and Python `eval()`
calls across the backend and MCP servers.

Security guarantees:
- NEVER calls `eval()`, `exec()`, `sp.sympify()`, or `parse_expr()` on raw strings.
- Parses using Python's `ast.parse(..., mode='eval')` and walks the AST with an
  explicit allowlist of mathematical operators, constants, variables, and SymPy
  functions.
- Rejects attribute access, lambdas, comprehensions, subscripts, string/bytes/bool
  literals, dunder names, keyword arguments, and `*args`/`**kwargs`.
- Enforces input length, AST depth, node count, and literal exponent limits to
  prevent CPU/memory DoS.
"""

from __future__ import annotations

import ast
import keyword
import operator
import re
from typing import Dict, Iterable, Optional, Set, Tuple

import sympy as sp

MAX_EXPRESSION_LENGTH = 500
MAX_AST_DEPTH = 40
MAX_AST_NODES = 200
MAX_POWER_EXPONENT = 1000
MAX_FACTORIAL_ARG = 100
MAX_INT_DIGITS = 100

_ALLOWED_CONSTANTS: Dict[str, sp.Expr] = {
    "pi": sp.pi,
    "e": sp.E,
    "E": sp.E,
    "oo": sp.oo,
    "inf": sp.oo,
    "I": sp.I,
}

_ALLOWED_FUNCTIONS: Dict[str, Tuple[int, int, object]] = {
    # name: (min_args, max_args, sympy_callable)
    "sin": (1, 1, sp.sin),
    "cos": (1, 1, sp.cos),
    "tan": (1, 1, sp.tan),
    "cot": (1, 1, sp.cot),
    "sec": (1, 1, sp.sec),
    "csc": (1, 1, sp.csc),
    "asin": (1, 1, sp.asin),
    "acos": (1, 1, sp.acos),
    "atan": (1, 1, sp.atan),
    "arcsin": (1, 1, sp.asin),
    "arccos": (1, 1, sp.acos),
    "arctan": (1, 1, sp.atan),
    "sinh": (1, 1, sp.sinh),
    "cosh": (1, 1, sp.cosh),
    "tanh": (1, 1, sp.tanh),
    "asinh": (1, 1, sp.asinh),
    "acosh": (1, 1, sp.acosh),
    "atanh": (1, 1, sp.atanh),
    "exp": (1, 1, sp.exp),
    "log": (1, 2, sp.log),
    "ln": (1, 1, sp.log),
    "sqrt": (1, 1, sp.sqrt),
    "abs": (1, 1, sp.Abs),
    "Abs": (1, 1, sp.Abs),
    "floor": (1, 1, sp.floor),
    "ceiling": (1, 1, sp.ceiling),
    "ceil": (1, 1, sp.ceiling),
    "factorial": (1, 1, sp.factorial),
    "sign": (1, 1, sp.sign),
}

_DEFAULT_VARIABLES: Set[str] = {
    "x", "y", "z", "t", "u", "v", "w", "r", "k", "m", "n", "a", "b", "c", "s", "p", "q",
}

_SAFE_NP_PREFIX_RE = re.compile(
    r"\bnp\.("
    + "|".join(sorted(set(_ALLOWED_FUNCTIONS.keys()) | set(_ALLOWED_CONSTANTS.keys()), key=len, reverse=True))
    + r")\b"
)

_VAR_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,15}$")

_TRIG_POW_RE = re.compile(
    r"\b(sin|cos|tan|cot|sec|csc|sinh|cosh|tanh)\s*\*\*\s*(\d+)\s*\(([^()]+)\)"
)

_IMPLICIT_NUM_IDENT_RE = re.compile(r"(\d)\s*([a-zA-Z(])")
_IMPLICIT_CLOSE_OPEN_RE = re.compile(r"(\))\s*([a-zA-Z0-9(])")


def validate_variable(variable: str) -> str:
    """Validate that a variable name is a safe mathematical identifier."""
    if not isinstance(variable, str):
        raise ValueError("Variable name must be a string.")
    name = variable.strip()
    if (
        not _VAR_NAME_RE.match(name)
        or name.startswith("_")
        or "__" in name
        or keyword.iskeyword(name)
    ):
        raise ValueError(f"Invalid variable name: {variable!r}")
    if name in _ALLOWED_FUNCTIONS or name in {"pi", "oo", "inf"}:
        raise ValueError(f"Variable name collides with reserved symbol: {name!r}")
    return name


def _normalize_expression(expr_str: str, allow_np_prefix: bool = False) -> str:
    """Normalize common mathematical notation into safe Python-AST syntax."""
    if not isinstance(expr_str, str):
        raise ValueError("Expression must be a string.")
    text = expr_str.strip()
    if not text:
        raise ValueError("Expression cannot be empty.")
    if len(text) > MAX_EXPRESSION_LENGTH:
        raise ValueError(f"Expression exceeds maximum length of {MAX_EXPRESSION_LENGTH} characters.")
    if allow_np_prefix:
        text = _SAFE_NP_PREFIX_RE.sub(r"\1", text)
    # Replace caret power operator
    text = text.replace("^", "**")
    # Convert trig powers like sin**2(x) -> (sin(x))**2
    text = _TRIG_POW_RE.sub(r"(\1(\3))**\2", text)
    # Implicit multiplication: 2x -> 2*x, 2(x+1) -> 2*(x+1), (x+1)(x-1) -> (x+1)*(x-1)
    # Do NOT touch scientific notation like 1e-5 or 2e3
    text = re.sub(r"(?<=\d)\s*([a-df-zA-DF-Z(])", r"*\1", text)
    text = re.sub(r"(?<=\d)([eE])(?![+-]?\d)", r"*\1", text)
    text = _IMPLICIT_CLOSE_OPEN_RE.sub(r"\1*\2", text)
    return text


def _count_and_check_depth(tree: ast.AST) -> None:
    """Reject overly deep or large ASTs to prevent recursion/complexity DoS."""
    nodes = 0
    stack: list[Tuple[ast.AST, int]] = [(tree, 0)]
    while stack:
        node, depth = stack.pop()
        nodes += 1
        if nodes > MAX_AST_NODES:
            raise ValueError("Expression is too complex.")
        if depth > MAX_AST_DEPTH:
            raise ValueError("Expression nesting is too deep.")
        for child in ast.iter_child_nodes(node):
            stack.append((child, depth + 1))


def _eval_node(node: ast.AST, allowed_vars: Set[str]) -> sp.Expr:
    """Recursively convert an allowlisted AST node into a SymPy expression."""
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, allowed_vars)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            raise ValueError("Boolean literals are not allowed in math expressions.")
        if isinstance(node.value, int):
            if len(str(abs(node.value))) > MAX_INT_DIGITS:
                raise ValueError("Integer literal is too large.")
            return sp.Integer(node.value)
        if isinstance(node.value, float):
            if not sp.Float(node.value).is_finite:
                raise ValueError("Non-finite float literal is not allowed.")
            return sp.Float(node.value)
        raise ValueError(f"Disallowed literal type: {type(node.value).__name__}")

    if isinstance(node, ast.Name):
        name = node.id
        if name.startswith("_") or "__" in name:
            raise ValueError(f"Disallowed identifier: {name!r}")
        if name in _ALLOWED_CONSTANTS:
            return _ALLOWED_CONSTANTS[name]
        if name in allowed_vars:
            return sp.Symbol(name)
        raise ValueError(f"Unknown or disallowed symbol: {name!r}")

    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand, allowed_vars)
        if isinstance(node.op, ast.UAdd):
            return operand
        if isinstance(node.op, ast.USub):
            return -operand
        raise ValueError(f"Disallowed unary operator: {type(node.op).__name__}")

    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, allowed_vars)
        right = _eval_node(node.right, allowed_vars)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.Pow):
            if right.is_number and right.is_real:
                try:
                    if abs(float(right.evalf())) > MAX_POWER_EXPONENT:
                        raise ValueError(f"Exponent exceeds maximum allowed magnitude ({MAX_POWER_EXPONENT}).")
                except (TypeError, ValueError) as exc:
                    if "Exponent exceeds" in str(exc):
                        raise
            return left ** right
        raise ValueError(f"Disallowed binary operator: {type(node.op).__name__}")

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ValueError("Only direct calls to allowlisted math functions are permitted.")
        if node.keywords:
            raise ValueError("Keyword arguments are not permitted in math expressions.")
        func_name = node.func.id
        if func_name not in _ALLOWED_FUNCTIONS:
            raise ValueError(f"Disallowed function: {func_name!r}")
        min_args, max_args, sympy_fn = _ALLOWED_FUNCTIONS[func_name]
        if not (min_args <= len(node.args) <= max_args):
            raise ValueError(
                f"Function {func_name!r} expects between {min_args} and {max_args} arguments, got {len(node.args)}."
            )
        eval_args = []
        for arg in node.args:
            if isinstance(arg, ast.Starred):
                raise ValueError("Starred arguments are not permitted.")
            eval_args.append(_eval_node(arg, allowed_vars))
        if func_name == "factorial" and eval_args[0].is_number and eval_args[0].is_real:
            try:
                val = float(eval_args[0].evalf())
                if val < 0 or val > MAX_FACTORIAL_ARG:
                    raise ValueError(
                        f"Factorial argument must be between 0 and {MAX_FACTORIAL_ARG}."
                    )
            except TypeError:
                pass
        return sympy_fn(*eval_args)

    raise ValueError(f"Disallowed syntax in math expression: {type(node).__name__}")


def safe_parse_math(
    expr_str: str,
    allowed_variables: Optional[Iterable[str]] = None,
    allow_np_prefix: bool = False,
) -> sp.Expr:
    """Safely parse a mathematical expression string into a SymPy Expr.

    Args:
        expr_str: Raw user/LLM mathematical expression string.
        allowed_variables: Optional explicit set of allowed variable names.
            Defaults to common single-letter math variables.
        allow_np_prefix: If True, strips allowlisted `np.` prefixes (e.g. `np.sin(x)`)
            before AST parsing while still forbidding general attribute access.

    Returns:
        A SymPy expression.

    Raises:
        ValueError: If the expression is empty, too long/complex, unparseable,
            or contains any disallowed syntax, symbol, or function.
    """
    normalized = _normalize_expression(expr_str, allow_np_prefix=allow_np_prefix)
    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"Invalid mathematical expression syntax: {exc.msg}") from exc

    _count_and_check_depth(tree)

    if allowed_variables is None:
        allowed_vars = set(_DEFAULT_VARIABLES)
    else:
        allowed_vars = {validate_variable(v) for v in allowed_variables}

    return _eval_node(tree, allowed_vars)


def safe_parse_equation(
    eq_str: str,
    allowed_variables: Optional[Iterable[str]] = None,
) -> sp.Expr | sp.Eq:
    """Safely parse either an expression (implicitly = 0) or an equation with '='."""
    if not isinstance(eq_str, str) or not eq_str.strip():
        raise ValueError("Equation cannot be empty.")
    if len(eq_str) > MAX_EXPRESSION_LENGTH:
        raise ValueError(f"Equation exceeds maximum length of {MAX_EXPRESSION_LENGTH} characters.")
    if eq_str.count("=") > 1:
        raise ValueError("Equation must contain at most one '=' sign.")
    if "=" in eq_str:
        lhs_raw, rhs_raw = eq_str.split("=", 1)
        lhs = safe_parse_math(lhs_raw, allowed_variables=allowed_variables)
        rhs = safe_parse_math(rhs_raw, allowed_variables=allowed_variables)
        return sp.Eq(lhs, rhs)
    return safe_parse_math(eq_str, allowed_variables=allowed_variables)
