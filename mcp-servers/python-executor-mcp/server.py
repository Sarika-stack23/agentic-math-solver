import os
import shutil
import subprocess
import tempfile
from fastmcp import FastMCP

mcp = FastMCP("Python Executor Server")


@mcp.tool()
def execute_python(code: str) -> str:
    """Execute Python code in a hardened, sandboxed Docker container.

    Note: Requires a local Docker daemon. Unavailable on serverless hosts
    such as Cloud Run, Hugging Face Spaces, and Render.
    """
    if not isinstance(code, str) or not code.strip():
        return "Execution Error: Code cannot be empty."
    if len(code) > 10_000:
        return "Execution Error: Code exceeds maximum length (10,000 characters)."
    if not shutil.which("docker"):
        return (
            "Execution Error: Docker daemon is not available in this environment. "
            "Use SymPy math tools instead."
        )

    wrapper_code = f"""
import sys
blocked = {{
    "os", "posix", "nt", "sys", "subprocess", "_posixsubprocess",
    "socket", "urllib", "http", "requests", "pathlib", "shutil",
    "ctypes", "importlib", "io", "signal", "multiprocessing", "threading",
}}

class SecurityError(Exception):
    pass

for m in list(sys.modules.keys()):
    if m.split('.')[0] in blocked and m != "sys":
        del sys.modules[m]

def audit_hook(event, args):
    if event == "import":
        module = args[0]
        base_module = str(module).split('.')[0]
        if base_module in blocked:
            raise ImportError(f"Import of '{{module}}' is restricted for security reasons.")
    elif (
        event == "open"
        or event.startswith("os.")
        or event.startswith("subprocess.")
        or event.startswith("socket.")
        or event.startswith("ctypes.")
    ):
        raise SecurityError(f"Operation '{{event}}' is not allowed.")

sys.addaudithook(audit_hook)

# --- USER CODE START ---
{code}
"""

    with tempfile.TemporaryDirectory() as temp_dir:
        os.chmod(temp_dir, 0o755)
        script_path = os.path.join(temp_dir, "script.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(wrapper_code)
        os.chmod(script_path, 0o644)

        try:
            result = subprocess.run(
                [
                    "docker", "run", "--rm",
                    "--network", "none",
                    "--read-only",
                    "--cap-drop", "ALL",
                    "--security-opt", "no-new-privileges",
                    "--pids-limit", "64",
                    "--user", "65534:65534",
                    "--memory", "128m",
                    "--cpus", "0.5",
                    "-v", f"{temp_dir}:/app:ro",
                    "-w", "/app",
                    "python:3.11-slim",
                    "python", "-I", "script.py",
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )

            output = result.stdout
            if result.stderr:
                output += "\nErrors:\n" + result.stderr

            return output.strip() if output else "Execution completed with no output."
        except subprocess.TimeoutExpired:
            return "Execution Error: Code execution timed out after 10 seconds."
        except Exception as e:
            return f"Execution Error: {str(e)}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
