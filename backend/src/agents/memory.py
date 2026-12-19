"""
Memory Agent — Retrieves chat history and user weak topics from Firestore.
"""

import logging
from typing import Any, Dict

from backend.src.services.firebase_service import get_firestore_client
from backend.src.services.memory_service import FirestoreChatMemory

logger = logging.getLogger("math_assistant.agents.memory")


class MemoryAgent:
    """Retrieves user memory and weak topics."""

    def __init__(self):
        self.name = "MemoryAgent"
        self.description = "Retrieves past conversation context and user weak topics."
        self.instructions = "Fetch user memory context."

    def retrieve(self, uid: str, session_id: str) -> Dict[str, Any]:
        """Fetch history and weak topics (stored in `profile/stats` by progress API)."""
        memory_svc = FirestoreChatMemory(uid=uid, session_id=session_id)
        history = memory_svc.get_history(limit=5)

        formatted_history = []
        for msg in history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            formatted_history.append(f"{role.capitalize()}: {content}")

        history_text = "\n".join(formatted_history) if formatted_history else "No previous conversation."

        weak_topics = []
        db = get_firestore_client()
        if db:
            try:
                # Matches progress.py which writes weak_topics into users/{uid}/profile/stats
                doc = db.collection("users").document(uid).collection("profile").document("stats").get()
                if doc.exists:
                    weak_topics = (doc.to_dict() or {}).get("weak_topics", [])
            except Exception as e:
                logger.error(f"Failed to fetch weak topics: {e}")

        return {
            "history": history_text,
            "weak_topics": weak_topics,
        }
