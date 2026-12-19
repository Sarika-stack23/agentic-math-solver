"""Tests for all 6 MCP tool servers (functional + security validation)."""

import base64
import importlib.util
import os
import shutil
import subprocess
import sys

import pytest

# Skip cleanly when optional fastmcp package is not installed in the active venv
pytest.importorskip("fastmcp")


def load_module_from_path(module_name, file_path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _unwrap(tool_obj):
    return getattr(tool_obj, "fn", tool_obj)


base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../mcp-servers"))

sympy_mcp = load_module_from_path("sympy_mcp", os.path.join(base_dir, "sympy-mcp", "server.py"))
calc_mcp = load_module_from_path("calculator_mcp", os.path.join(base_dir, "calculator-mcp", "server.py"))
graph_mcp = load_module_from_path("graph_plotter_mcp", os.path.join(base_dir, "graph-plotter-mcp", "server.py"))
pdf_mcp = load_module_from_path("pdf_reader_mcp", os.path.join(base_dir, "pdf-reader-mcp", "server.py"))
img_mcp = load_module_from_path("image_solver_mcp", os.path.join(base_dir, "image-solver-mcp", "server.py"))
exec_mcp = load_module_from_path("python_executor_mcp", os.path.join(base_dir, "python-executor-mcp", "server.py"))


def test_sympy_mcp_math_and_security():
    differentiate = _unwrap(sympy_mcp.differentiate)
    integrate = _unwrap(sympy_mcp.integrate)
    simplify = _unwrap(sympy_mcp.simplify)
    solve = _unwrap(sympy_mcp.solve)

    res = differentiate("x**3")
    assert "3*x**2" in res.get("result", "")
    assert "3 x^{2}" in res.get("latex", "")
    assert "x**3" in integrate("3*x**2").get("result", "")
    assert simplify("(x**2 - 1)/(x - 1)").get("result") == "x + 1"
    assert "-2" in solve("x^2 = 4").get("result", "")
    assert "error" in differentiate("__import__('builtins').eval('1')")
    assert "error" in differentiate("1/0")


def test_calculator_mcp():
    assert _unwrap(calc_mcp.add)(2, 3) == 5
    assert _unwrap(calc_mcp.subtract)(10, 4) == 6
    assert _unwrap(calc_mcp.multiply)(3, 4) == 12
    assert _unwrap(calc_mcp.divide)(10, 2) == 5
    with pytest.raises(ValueError):
        _unwrap(calc_mcp.divide)(10, 0)


def test_graph_plotter_mcp_and_security():
    plot_function = _unwrap(graph_mcp.plot_function)
    svg = plot_function("np.sin(x)")
    assert "<svg" in svg and "</svg>" in svg
    blocked = plot_function("().__class__.__bases__[0].__subclasses__()")
    assert blocked.startswith("Error plotting function:")


def test_pdf_reader_mcp_validation():
    read_pdf = _unwrap(pdf_mcp.read_pdf)
    assert "Empty PDF" in read_pdf("")
    assert "not a valid PDF" in read_pdf(base64.b64encode(b"not a pdf").decode())


def test_image_solver_mcp_validation():
    solve_img = _unwrap(img_mcp.extract_and_solve_image)
    assert "Unsupported image MIME" in solve_img("abc", "application/pdf")["error"]
    assert "Empty image" in solve_img("", "image/jpeg")["error"]


def test_python_executor_mcp_security():
    execute_python = _unwrap(exec_mcp.execute_python)
    assert "cannot be empty" in execute_python("")
    assert "maximum length" in execute_python("x = 1\n" * 5000)

    if not shutil.which("docker"):
        pytest.skip("Docker is not installed. Skipping container execution check.")

    daemon_check = subprocess.run(["docker", "info"], check=False, capture_output=True)
    if daemon_check.returncode != 0:
        pytest.skip("Docker daemon is not running/accessible. Skipping container execution check.")

    try:
        subprocess.run(["docker", "pull", "python:3.11-slim"], check=False, capture_output=True)
    except Exception:
        pass

    res = execute_python("import os\nos.system('echo hi')")
    assert "SecurityError" in res or "not allowed" in res or "restricted for security reasons" in res
    assert "4" in execute_python("print(2 + 2)")
