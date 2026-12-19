"""
Feedback API — /api/v1/feedback endpoint.
Persists thumbs-up / thumbs-down message feedback via `firebase_service.save_user_feedback`.
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from backend.src.api.limiter import limiter
from backend.src.api.middleware.auth import verify_firebase_token
from backend.src.services.firebase_service import get_firestore_client, save_user_feedback

logger = logging.getLogger("math_assistant.api.feedback")

router = APIRouter(prefix="/api/v1/feedback", tags=["feedback"])

_MEMORY_FEEDBACK: List[dict] = []


class FeedbackRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=128)
    message_id: str = Field(..., min_length=1, max_length=128)
    is_positive: bool
    comments: str = Field(default="", max_length=1000)


@router.post("")
@limiter.limit("30/minute")
async def submit_feedback(
    request: Request,
    payload: FeedbackRequest,
    uid: str = Depends(verify_firebase_token),
):
    """Record explicit user feedback for an assistant message."""
    if get_firestore_client():
        save_user_feedback(
            uid=uid,
            session_id=payload.session_id,
            message_id=payload.message_id,
            is_positive=payload.is_positive,
            comments=payload.comments,
        )
    else:
        _MEMORY_FEEDBACK.append({
            "uid": uid,
            "session_id": payload.session_id,
            "message_id": payload.message_id,
            "is_positive": payload.is_positive,
            "comments": payload.comments,
        })
    return {"status": "ok"}
