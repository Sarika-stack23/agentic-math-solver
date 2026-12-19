"""
Planner Agent — Classifies incoming math queries into problem type and class level.
"""

import json
import logging
import re
from typing import Any, Dict

from backend.src.services.llm_service import _get_llm, get_agent_llm

logger = logging.getLogger("math_assistant.agents.planner")


class PlannerAgent:
    """Classifies math problems into type and class level."""

    def __init__(self, custom_gemini_key: str = None):
        self.name = "PlannerAgent"
        self.description = "Analyzes mathematical queries to classify them by type and class level."
        self.instructions = (
            "You are an expert curriculum analyzer. Your job is to classify the given "
            "mathematical query.\n"
            "Return ONLY a valid JSON object with two keys:\n"
            "- 'type': A string representing the question type (e.g., 'ncert_exercise', 'concept_explanation', 'jee_advanced').\n"
            "- 'class': An integer representing the target class level (e.g., 6, 8, 10, 11, 12). If unknown, use 10.\n"
            'Example output: {"type": "ncert_exercise", "class": 10}'
        )
        try:
            self.llm = get_agent_llm(custom_gemini_key=custom_gemini_key)
        except Exception:
            self.llm = _get_llm()

    def plan(self, query: str) -> Dict[str, Any]:
        """Classify the query."""
        try:
            if hasattr(self.llm, "invoke"):
                response = self.llm.invoke(f"{self.instructions}\n\nQuery: {query}")
                content = response.content
            else:
                content = self.llm(f"{self.instructions}\n\nQuery: {query}")

            match = re.search(r"\{.*\}", str(content), re.DOTALL)
            if match:
                return json.loads(match.group(0))

            return {"type": "unknown", "class": 10}
        except Exception as e:
            logger.error(f"Planner failed: {e}")
            return {"type": "unknown", "class": 10}
