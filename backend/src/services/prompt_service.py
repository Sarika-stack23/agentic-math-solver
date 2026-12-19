"""
Prompt Service — Versioned system prompt retrieval backed by Firestore.

Reuses the shared `SYSTEM_TEMPLATE` from `config.py` and the initialized
Firebase Admin Firestore client from `firebase_service.py` (never calls raw
`firestore.Client()` which triggers slow/failing ADC lookups).
"""

import logging
import time
from typing import Dict, Optional, Tuple

from backend.src.config import SYSTEM_TEMPLATE, settings
from backend.src.services.firebase_service import get_firestore_client

logger = logging.getLogger("math_assistant.prompt")

# Keep alias for backward compatibility with existing tests/imports
DEFAULT_SYSTEM_PROMPT = SYSTEM_TEMPLATE

_PROMPT_CACHE: Dict[Tuple[str, Optional[str]], Tuple[float, str]] = {}
_CACHE_TTL_SECONDS = 300.0


class PromptService:
    def __init__(self):
        self.db = get_firestore_client() if settings.use_firebase else None

    def get_system_prompt(self, version: str = "latest", ab_test_group: str = None) -> str:
        """Fetch the system prompt from Firestore with short TTL caching."""
        if not self.db:
            return DEFAULT_SYSTEM_PROMPT

        cache_key = (version, ab_test_group)
        cached = _PROMPT_CACHE.get(cache_key)
        now = time.monotonic()
        if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
            return cached[1]

        try:
            doc_id = f"system_prompt_{ab_test_group}" if ab_test_group else "system_prompt"
            doc_ref = self.db.collection("prompts").document(doc_id)
            doc = doc_ref.get()

            if doc.exists:
                data = doc.to_dict() or {}
                target_version = data.get("active_version", "v1") if version == "latest" else version
                template = data.get("versions", {}).get(target_version)
                if template:
                    _PROMPT_CACHE[cache_key] = (now, template)
                    return template
                logger.warning(f"Version {target_version} not found in Firestore. Using fallback.")
            else:
                logger.warning(f"Prompt document {doc_id} not found in Firestore. Using fallback.")
        except Exception as e:
            logger.error(f"Error fetching prompt from Firestore: {e}. Using fallback.")

        return DEFAULT_SYSTEM_PROMPT
