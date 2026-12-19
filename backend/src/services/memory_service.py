"""
Chat Memory Service — Firestore-backed persistent chat history.

Provides per-user, per-session chat history with Firestore persistence and a
shared process-level in-memory fallback (so multi-turn history persists across
requests even when Firestore is disabled/unavailable).
"""

import logging
import threading
from datetime import datetime, timezone
from typing import Dict, List, Tuple

from backend.src.services.firebase_service import get_firestore_client

try:
    from langchain_core.messages import AIMessage, HumanMessage
except ImportError:
    from langchain.schema import AIMessage, HumanMessage

logger = logging.getLogger("math_assistant.memory")

_LOCK = threading.RLock()
_MEMORY_STORE: Dict[Tuple[str, str], List[Dict]] = {}


def clear_all_in_memory_history() -> None:
    """Clear the process-level in-memory store (useful for isolated tests)."""
    with _LOCK:
        _MEMORY_STORE.clear()


class FirestoreChatMemory:
    """Per-session chat memory with Firestore persistence and shared in-memory fallback."""

    def __init__(self, uid: str = "anonymous", session_id: str = "default"):
        self.uid = uid
        self.session_id = session_id
        self.db = get_firestore_client()

    def _key(self) -> Tuple[str, str]:
        return (self.uid or "anonymous", self.session_id or "default")

    def _get_collection_ref(self):
        """Get a reference to the session's messages subcollection."""
        if not self.db:
            return None
        return (
            self.db.collection("users")
            .document(self.uid)
            .collection("sessions")
            .document(self.session_id)
            .collection("messages")
        )

    def add_message(self, role: str, content: str):
        """Add a message to chat history."""
        msg = {
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc),
        }

        col_ref = self._get_collection_ref()
        if col_ref is not None:
            try:
                col_ref.add(msg)
                return
            except Exception as e:
                logger.error(f"Failed to add message to Firestore: {e}")

        # Shared process-level in-memory fallback
        msg["session_id"] = self.session_id
        with _LOCK:
            _MEMORY_STORE.setdefault(self._key(), []).append(msg)

    def get_history(self, limit: int = 20) -> List[Dict]:
        """Retrieve recent chat history for this session."""
        col_ref = self._get_collection_ref()
        if col_ref is not None:
            try:
                from firebase_admin import firestore
                docs = (
                    col_ref.order_by("timestamp", direction=firestore.Query.DESCENDING)
                    .limit(limit)
                    .stream()
                )
                msgs = [doc.to_dict() for doc in docs]
                msgs.reverse()
                return msgs
            except Exception as e:
                logger.error(f"Failed to get history from Firestore: {e}")

        with _LOCK:
            return list(_MEMORY_STORE.get(self._key(), [])[-limit:])

    def get_langchain_messages(self, limit: int = 10):
        """Convert chat history to LangChain message objects."""
        history = self.get_history(limit)
        result = []
        for msg in history:
            if msg.get("role") in ("human", "user"):
                result.append(HumanMessage(content=msg.get("content", "")))
            elif msg.get("role") in ("assistant", "ai"):
                result.append(AIMessage(content=msg.get("content", "")))
        return result

    def clear_history(self):
        """Clear all messages for this session."""
        col_ref = self._get_collection_ref()
        if col_ref is not None:
            try:
                docs = col_ref.limit(500).stream()
                batch = self.db.batch()
                count = 0
                for doc in docs:
                    batch.delete(doc.reference)
                    count += 1
                if count > 0:
                    batch.commit()
            except Exception as e:
                logger.error(f"Failed to clear history in Firestore: {e}")

        with _LOCK:
            _MEMORY_STORE.pop(self._key(), None)


# Maintain backward compatibility alias for existing imports
MongoDBChatMemory = FirestoreChatMemory
