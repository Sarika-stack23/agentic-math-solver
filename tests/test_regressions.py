"""Regression tests locking in P0, P1, and P2 security & reliability fixes."""

import asyncio
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from backend.src.api.middleware.auth import verify_firebase_token
from backend.src.config import settings
from backend.src.main import app
from backend.src.math.safe_parser import safe_parse_math
from backend.src.math.symbolic_engine import SymbolicMathEngine
from backend.src.services.gemini_service import GeminiService
from backend.src.services.llm_service import GroqLLMWrapper
from backend.src.services.memory_service import FirestoreChatMemory, clear_all_in_memory_history

client = TestClient(app)


@pytest.mark.parametrize(
    "payload",
    [
        "__import__('builtins').str('X')",
        "().__class__.__bases__[0].__subclasses__()",
        "sin(x) + (lambda: 1)()",
        "open('/etc/passwd')",
        "getattr(x, '__class__')",
        "exec('1')",
        "eval('1')",
        "[i for i in range(5)]",
        "x**1001",
        "factorial(1000000)",
        "factorial(-2)",
        "np.__builtins__",
    ],
)
def test_safe_parser_blocks_attacks_and_dos(payload):
    with pytest.raises(ValueError):
        safe_parse_math(payload, allow_np_prefix=True)


def test_symbolic_engine_implicit_mult_and_undefined_guard():
    sym = SymbolicMathEngine()
    assert sym.differentiate("2x") == "d/dx[2x] = 2"
    assert sym.solve_equation("2x + 5 = 15") == "Solutions for x: [5]"
    assert sym.differentiate("1/0") is None
    assert sym.matrix_operations("[[True, 1], [2, 3]]") is None


def test_groq_role_mapping():
    w = GroqLLMWrapper("fake", "llama-3.3-70b-versatile")
    msgs = w._to_groq_messages([
        SystemMessage(content="sys"),
        HumanMessage(content="hi"),
        AIMessage(content="hello"),
    ])
    assert [m["role"] for m in msgs] == ["system", "user", "assistant"]


def test_gemini_stream_raises_so_fallback_triggers():
    fake_client = MagicMock()
    fake_client.aio = None
    fake_client.models.generate_content_stream.side_effect = Exception("429 quota")
    svc = GeminiService()

    async def _run():
        with patch("backend.src.services.gemini_service._get_gemini_client", return_value=fake_client):
            with pytest.raises(RuntimeError):
                async for _ in svc.stream("2+2"):
                    pass

    asyncio.run(_run())


def test_auth_middleware_prod_staging_and_fail_closed():
    orig_env, orig_fb = settings.environment, settings.use_firebase
    dev_cred = HTTPAuthorizationCredentials(scheme="Bearer", credentials="test-token")
    try:
        settings.use_firebase = True
        for blocked_env in ("production", "staging"):
            settings.environment = blocked_env
            mock_auth = MagicMock()
            mock_auth.verify_id_token.side_effect = Exception("bad jwt")
            with patch("backend.src.api.middleware.auth.get_auth", return_value=mock_auth):
                with pytest.raises(HTTPException) as exc:
                    verify_firebase_token(dev_cred)
                assert exc.value.status_code == 401

        settings.environment = "production"
        with patch("backend.src.api.middleware.auth.get_auth", return_value=None):
            with pytest.raises(HTTPException) as exc:
                verify_firebase_token(HTTPAuthorizationCredentials(scheme="Bearer", credentials="abc"))
            assert exc.value.status_code == 503
    finally:
        settings.environment, settings.use_firebase = orig_env, orig_fb


def test_memory_fallback_persists_and_isolates_users():
    clear_all_in_memory_history()
    FirestoreChatMemory(uid="alice", session_id="s1").add_message("human", "alice secret")
    assert len(FirestoreChatMemory(uid="alice", session_id="s1").get_history()) == 1
    assert len(FirestoreChatMemory(uid="bob", session_id="s1").get_history()) == 0


def test_feedback_endpoint_and_upload_magic_bytes():
    app.dependency_overrides[verify_firebase_token] = lambda: "fb_user"
    try:
        r_fb = client.post(
            "/api/v1/feedback",
            json={"session_id": "s1", "message_id": "m1", "is_positive": True},
        )
        assert r_fb.status_code == 200
        assert r_fb.json()["status"] == "ok"

        # Fake PDF without %PDF- magic bytes must be rejected
        r_pdf = client.post(
            "/api/v1/documents/upload",
            files={"file": ("fake.pdf", b"not a real pdf", "application/pdf")},
        )
        assert r_pdf.status_code == 400

        # Fake JPEG without FFD8FF magic bytes must be rejected
        r_img = client.post(
            "/api/v1/vision/extract",
            files={"file": ("fake.jpg", b"not a real jpeg", "image/jpeg")},
        )
        assert r_img.status_code == 400
    finally:
        app.dependency_overrides.pop(verify_firebase_token, None)


@patch("backend.src.api.v1.progress.get_firestore_client", return_value=None)
def test_progress_new_user_accuracy_starts_at_zero(mock_db):
    app.dependency_overrides[verify_firebase_token] = lambda: "brand_new_user_p2"
    try:
        r = client.get("/api/v1/progress")
        assert r.status_code == 200
        assert r.json()["accuracy"] == 0
        assert r.json()["total_solved"] == 0
    finally:
        app.dependency_overrides.pop(verify_firebase_token, None)
