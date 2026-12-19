"""Tests for FastAPI endpoints."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.main import app

client = TestClient(app)


class TestHealthEndpoint(unittest.TestCase):
    """Verify /health and / endpoints return correct status and structure."""

    def test_health_returns_200(self):
        response = client.get("/health")
        self.assertEqual(response.status_code, 200)

    def test_health_json_structure(self):
        response = client.get("/health")
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("environment", data)
        self.assertIn("version", data)
        self.assertIn("kb_docs", data)
        self.assertIn("llm_model", data)
        self.assertEqual(data["vector_db"], "qdrant")

    def test_root_returns_200(self):
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("docs", data)
        self.assertIn("health", data)


class TestChatEndpoint(unittest.TestCase):
    """Verify /api/v1/chat validation and mocked execution."""

    def test_chat_rejects_empty_query(self):
        response = client.post("/api/v1/chat", json={"query": ""})
        self.assertEqual(response.status_code, 422)

    def test_chat_rejects_missing_query(self):
        response = client.post("/api/v1/chat", json={})
        self.assertEqual(response.status_code, 422)

    @patch("backend.src.api.v1.chat.math_graph.invoke")
    @patch("backend.src.config.settings.use_langgraph", True)
    def test_chat_accepts_valid_request(self, mock_invoke):
        mock_invoke.return_value = {"final_answer": "x = 2 or x = -2"}
        response = client.post("/api/v1/chat", json={"query": "solve x^2-4=0"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"], "x = 2 or x = -2")


class TestSymbolicAndQuizEndpoints(unittest.TestCase):
    """Verify /api/v1/symbolic and /api/v1/quiz/structure."""

    def test_symbolic_valid_operations(self):
        r_diff = client.post("/api/v1/symbolic", json={"expression": "2x^2", "operation": "differentiate"})
        self.assertEqual(r_diff.status_code, 200)
        self.assertIn("4*x", r_diff.json()["result"])

        r_simp = client.post("/api/v1/symbolic", json={"expression": "(x^2-1)/(x-1)", "operation": "simplify"})
        self.assertEqual(r_simp.status_code, 200)
        self.assertEqual(r_simp.json()["result"], "x + 1")

    def test_symbolic_blocks_malicious_and_invalid_inputs(self):
        self.assertEqual(
            client.post("/api/v1/symbolic", json={"expression": "__import__('builtins').eval('1')", "operation": "differentiate"}).status_code,
            400,
        )
        self.assertEqual(
            client.post("/api/v1/symbolic", json={"expression": "1/0", "operation": "differentiate"}).status_code,
            400,
        )
        self.assertEqual(
            client.post("/api/v1/symbolic", json={"expression": "x^2", "operation": "unknown"}).status_code,
            400,
        )

    def test_quiz_structure_returns_questions(self):
        response = client.get("/api/v1/quiz/structure")
        self.assertEqual(response.status_code, 200)
        tree = response.json()
        self.assertIn("class_10", tree)
        self.assertIn("class_9", tree)


if __name__ == "__main__":
    unittest.main()
