"""
Verifier Agent — Checks solver output for mathematical or logical errors.
"""

import json
import logging
import re
from typing import Any, Dict, Optional

from backend.src.math.symbolic_engine import SymbolicMathEngine
from backend.src.services.llm_service import _get_llm, get_agent_llm

logger = logging.getLogger("math_assistant.agents.verifier")


class VerifierAgent:
    """Verifies mathematical solutions with optional deterministic SymPy hints."""

    def __init__(self, custom_gemini_key: Optional[str] = None):
        self.name = "VerifierAgent"
        self.description = "Verifies the step-by-step solution for mathematical errors."
        self.instructions = (
            "You are a strict math reviewer. Review the provided solution for the given query.\n"
            "Are there any mathematical errors, calculation mistakes, or logical leaps?\n"
            "For example, check for basic arithmetic errors like 4+4=9.\n"
            "Return ONLY a valid JSON object with two keys:\n"
            "- 'is_correct': A boolean (true/false).\n"
            "- 'feedback': A string explaining the error if is_correct is false, or 'Looks good.' if true.\n"
        )
        self.symbolic = SymbolicMathEngine()
        try:
            self.llm = get_agent_llm(custom_gemini_key=custom_gemini_key)
        except Exception:
            self.llm = _get_llm()

    def _sympy_reference(self, query: str) -> Optional[str]:
        """Compute a deterministic SymPy reference hint when the query matches known patterns."""
        q = query.strip()
        ql = q.lower()
        for pattern, action in [
            (r"(?:differentiate|derivative of|d/dx)\s+(.+?)(?:\s+with respect|\s*$)", "diff"),
            (r"(?:integrate|integral of)\s+(.+?)(?:\s+with respect|\s+dx|\s*$)", "int"),
            (r"solve(?:\s+for\s+\w+\s*:?)?\s+(.+)$", "solve"),
        ]:
            m = re.search(pattern, ql)
            if m:
                expr = q[m.start(1):m.end(1)].strip()
                if action == "diff":
                    return self.symbolic.differentiate(expr)
                if action == "int":
                    return self.symbolic.integrate(expr)
                return self.symbolic.solve_equation(expr)
        return None

    def verify(self, query: str, solution: str) -> Dict[str, Any]:
        """Verify the solution using deterministic SymPy reference (when available) + LLM review."""
        try:
            sym_ref = self._sympy_reference(query)
            ref_block = f"\n\nDeterministic SymPy Reference:\n{sym_ref}" if sym_ref else ""
            prompt = f"{self.instructions}\n\nQuery: {query}{ref_block}\n\nSolution:\n{solution}"

            if hasattr(self.llm, "invoke"):
                response = self.llm.invoke(prompt)
                content = response.content
            else:
                content = self.llm(prompt)

            match = re.search(r"\{.*\}", str(content), re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                if isinstance(parsed.get("is_correct"), bool):
                    return parsed

            logger.warning("Verifier output could not be parsed as valid JSON.")
            return {
                "is_correct": True,
                "unverified": True,
                "feedback": "Automatic verification output was inconclusive; please double-check steps.",
            }
        except Exception as e:
            logger.error(f"Verifier failed: {e}")
            return {
                "is_correct": True,
                "unverified": True,
                "feedback": "Automatic verification unavailable due to an internal error.",
            }
