"""Rate limiter tests — cleanly restores FastAPI dependency overrides."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.src.api.middleware.auth import verify_firebase_token
from backend.src.main import app

client = TestClient(app)


@patch("backend.src.api.v1.chat.math_graph.invoke")
@patch("backend.src.config.settings.use_langgraph", True)
def test_rate_limiter_blocks_excessive_requests(mock_invoke):
    """Verify that slowapi limits /api/v1/chat requests to 20/minute."""
    mock_invoke.return_value = {"final_answer": "Mocked answer"}
    app.dependency_overrides[verify_firebase_token] = lambda: "test-uid-123"
    try:
        payload = {"query": "2+2", "session_id": "test_session"}
        for _ in range(25):
            client.post("/api/v1/chat", json=payload)

        response_429 = client.post("/api/v1/chat", json=payload)
        assert response_429.status_code == 429
        assert "Rate limit exceeded" in response_429.text
    finally:
        app.dependency_overrides.pop(verify_firebase_token, None)
