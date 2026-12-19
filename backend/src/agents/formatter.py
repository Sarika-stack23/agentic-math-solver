"""
Formatter Agent — Formats final verified solutions using SYSTEM_TEMPLATE constraints.
"""

import logging
from typing import Optional

from backend.src.config import SYSTEM_TEMPLATE
from backend.src.services.llm_service import _get_llm, get_agent_llm

logger = logging.getLogger("math_assistant.agents.formatter")


class FormatterAgent:
    """Formats the solution."""

    def __init__(self, custom_gemini_key: Optional[str] = None):
        self.name = "FormatterAgent"
        self.description = "Formats the mathematical solution based on strict system templates."
        clean_template = SYSTEM_TEMPLATE.replace("Context from knowledge base:\n{context}", "").strip()
        self.instructions = (
            f"{clean_template}\n\n"
            "Your task is to take the provided raw mathematical solution and rewrite it "
            "to strictly adhere to the above formatting rules, including LaTeX math mode, "
            "teacher reactions, and class-level appropriate depth."
        )
        try:
            self.llm = get_agent_llm(custom_gemini_key=custom_gemini_key)
        except Exception:
            self.llm = _get_llm()

    def format(self, query: str, raw_solution: str, class_level: int) -> str:
        """Format the solution."""
        try:
            prompt = (
                f"{self.instructions}\n\n"
                f"Target Class Level: {class_level}\n\n"
                f"Original Query: {query}\n\n"
                f"Raw Solution to Format:\n{raw_solution}"
            )
            if hasattr(self.llm, "invoke"):
                response = self.llm.invoke(prompt)
                return response.content
            return self.llm(prompt)
        except Exception as e:
            logger.error(f"Formatter failed: {e}")
            return raw_solution
