import unittest
from unittest.mock import MagicMock, patch

from backend.src.services.prompt_service import (
    DEFAULT_SYSTEM_PROMPT,
    PromptService,
    _PROMPT_CACHE,
)


class TestPromptService(unittest.TestCase):

    def setUp(self):
        _PROMPT_CACHE.clear()

    @patch("backend.src.services.prompt_service.get_firestore_client")
    @patch("backend.src.services.prompt_service.settings")
    def test_fallback_when_firestore_disabled(self, mock_settings, mock_get_db):
        mock_settings.use_firebase = False
        service = PromptService()
        prompt = service.get_system_prompt()
        self.assertEqual(prompt, DEFAULT_SYSTEM_PROMPT)
        mock_get_db.assert_not_called()

    @patch("backend.src.services.prompt_service.get_firestore_client")
    @patch("backend.src.services.prompt_service.settings")
    def test_fetches_versioned_prompt(self, mock_settings, mock_get_db):
        mock_settings.use_firebase = True
        mock_db = MagicMock()
        mock_doc = MagicMock()
        mock_doc.exists = True
        mock_doc.to_dict.return_value = {
            "active_version": "v2",
            "versions": {
                "v1": "Old prompt",
                "v2": "New improved prompt",
            },
        }
        mock_db.collection.return_value.document.return_value.get.return_value = mock_doc
        mock_get_db.return_value = mock_db

        service = PromptService()
        prompt = service.get_system_prompt(version="latest")
        self.assertEqual(prompt, "New improved prompt")
        mock_db.collection.assert_called_with("prompts")
        mock_db.collection().document.assert_called_with("system_prompt")

        # Specific version (use ab_test_group to bypass cached 'latest' key)
        prompt_v1 = service.get_system_prompt(version="v1")
        self.assertEqual(prompt_v1, "Old prompt")

    @patch("backend.src.services.prompt_service.get_firestore_client")
    @patch("backend.src.services.prompt_service.settings")
    def test_fallback_when_doc_missing(self, mock_settings, mock_get_db):
        mock_settings.use_firebase = True
        mock_db = MagicMock()
        mock_doc = MagicMock()
        mock_doc.exists = False
        mock_db.collection.return_value.document.return_value.get.return_value = mock_doc
        mock_get_db.return_value = mock_db

        service = PromptService()
        prompt = service.get_system_prompt()
        self.assertEqual(prompt, DEFAULT_SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
