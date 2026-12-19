"""Integration tests for chat and progress flows (with external APIs mocked)."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from backend.src.api.middleware.auth import verify_firebase_token
from backend.src.main import app

client = TestClient(app)


@patch("backend.src.api.v1.chat.math_graph.invoke")
@patch("backend.src.config.settings.use_langgraph", True)
def test_full_chat_flow(mock_invoke):
    mock_invoke.return_value = {"final_answer": "x = 2"}
    app.dependency_overrides[verify_firebase_token] = lambda: "test_user"
    try:
        response = client.post(
            "/api/v1/chat",
            json={"query": "Solve x+2=4", "session_id": "session1"},
            headers={"Authorization": "Bearer fake_token"},
        )
        assert response.status_code == 200
        assert response.json()["answer"] == "x = 2"
        assert response.json()["session_id"] == "session1"
    finally:
        app.dependency_overrides.pop(verify_firebase_token, None)


@patch("backend.src.api.v1.progress.get_firestore_client")
def test_full_progress_flow(mock_get_firestore_client):
    mock_db = MagicMock()
    mock_doc = MagicMock()
    mock_doc.exists = True
    mock_doc.to_dict.return_value = {
        "streak": 5,
        "total_solved": 10,
        "weak_topics": ["ch4"],
        "last_solved_date": "2026-07-17",
        "accuracy": 80,
    }
    mock_db.collection.return_value.document.return_value.collection.return_value.document.return_value.get.return_value = mock_doc
    mock_get_firestore_client.return_value = mock_db

    app.dependency_overrides[verify_firebase_token] = lambda: "test_user"
    try:
        response = client.get(
            "/api/v1/progress",
            headers={"Authorization": "Bearer fake_token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["streak"] == 5
        assert data["total_solved"] == 10
        assert data["accuracy"] == 80
    finally:
        app.dependency_overrides.pop(verify_firebase_token, None)
