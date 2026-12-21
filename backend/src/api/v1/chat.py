"""
Chat API — /api/v1/chat, /api/v1/chat/stream, /api/v1/vision/extract, /api/v1/history.
"""

import asyncio
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.src.agents.orchestrator import ADKOrchestrator
from backend.src.api.limiter import limiter
from backend.src.api.middleware.auth import verify_firebase_token
from backend.src.config import SYSTEM_TEMPLATE, settings
from backend.src.graph.math_graph import math_graph
from backend.src.services.gemini_service import GeminiService, GeminiVisionService, GroqVisionService
from backend.src.services.llm_service import MathAIEngine
from backend.src.services.vector_service import build_pipeline

logger = logging.getLogger("math_assistant.api.chat")

router = APIRouter(prefix="/api/v1", tags=["chat"])

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
_ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def _matches_image_magic(data: bytes, mime_type: str) -> bool:
    """Verify file magic bytes match the declared image MIME type."""
    if mime_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if mime_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "image/gif":
        return data.startswith((b"GIF87a", b"GIF89a"))
    if mime_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


# ── Request / Response Models ──────────────────────────────────────────

class ChatRequest(BaseModel):
    """Request body for the chat endpoint."""
    query: str = Field(..., min_length=1, max_length=2000, description="Math question to solve")
    session_id: str = Field(default="default", max_length=128, description="Session ID for chat history")
    class_level: Optional[str] = Field(default=None, description="Student class level (e.g., '10', 'JEE')")


class ChatResponse(BaseModel):
    """Response body from the chat endpoint."""
    answer: str
    sources: list = []
    symbolic_hint: Optional[str] = None
    session_id: str
    context_docs: int = 0


class HistoryResponse(BaseModel):
    """Response body for chat history endpoint."""
    session_id: str
    messages: list


class VisionResponse(BaseModel):
    """Response body for the vision extraction endpoint."""
    extracted_math: str
    solution: Optional[str] = None


# ── Endpoints ──────────────────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
@limiter.limit("20/minute")
async def chat(request: Request, payload: ChatRequest, uid: str = Depends(verify_firebase_token)):
    """Process a math question through LangGraph/ADK/MathAIEngine without blocking the event loop."""
    try:
        if getattr(settings, "use_langgraph", False):
            initial_state = {
                "user_query": payload.query,
                "uid": uid,
                "session_id": payload.session_id,
                "retries": 0,
            }
            final_state = await asyncio.to_thread(math_graph.invoke, initial_state)
            return ChatResponse(
                answer=final_state.get("final_answer", "Error generating response."),
                session_id=payload.session_id,
            )
        elif settings.use_adk:
            def _run_adk():
                orchestrator = ADKOrchestrator(uid=uid, session_id=payload.session_id)
                return orchestrator.query(payload.query)

            result = await asyncio.to_thread(_run_adk)
            return ChatResponse(
                answer=result.get("answer", ""),
                sources=result.get("sources", []),
                symbolic_hint=result.get("symbolic_hint"),
                session_id=payload.session_id,
                context_docs=result.get("context_docs", 0),
            )
        else:
            def _run_legacy():
                store = build_pipeline()
                engine = MathAIEngine(vector_store=store, session_id=payload.session_id)
                engine.memory.uid = uid
                return engine.query(payload.query)

            result = await asyncio.to_thread(_run_legacy)
            return ChatResponse(**result)
    except Exception as e:
        logger.error(f"Chat endpoint error: {e}")
        raise HTTPException(status_code=500, detail="Failed to process chat request.")


@router.post("/chat/stream")
@limiter.limit("20/minute")
async def chat_stream(
    request: Request,
    payload: ChatRequest,
    uid: str = Depends(verify_firebase_token),
    x_gemini_api_key: Optional[str] = Header(None),
):
    """Stream a response via SSE with non-blocking RAG lookup, SymPy hint, and Gemini -> Groq fallback."""
    custom_key = x_gemini_api_key.strip() if x_gemini_api_key else None

    try:
        def _prepare():
            try:
                store = build_pipeline()
            except Exception as rag_err:
                logger.warning(f"RAG pipeline unavailable ({rag_err}); continuing without KB context.")
                store = None
            engine = MathAIEngine(vector_store=store, session_id=payload.session_id)
            engine.memory.uid = uid
            hint = engine._symbolic_hint(payload.query)
            _, ctx = engine._retrieve_context(payload.query, uid=uid)
            history = engine.memory.get_langchain_messages(limit=4)
            return engine, hint, ctx, history

        engine, sym_hint, context, chat_history = await asyncio.to_thread(_prepare)
        if sym_hint:
            context = f"{sym_hint}\n\n{context}" if context else sym_hint

        gemini = GeminiService(custom_api_key=custom_key)

        async def generate():
            full_response = ""
            # Save human turn once streaming generator starts
            engine.memory.add_message("human", payload.query)

            try:
                if not settings.use_gemini and not custom_key:
                    raise RuntimeError("Gemini disabled via USE_GEMINI=false; switching to Groq fallback.")

                async for chunk in gemini.stream(payload.query, context=context, chat_history=chat_history):
                    full_response += chunk
                    yield f"data: {json.dumps({'content': chunk, 'type': 'token'})}\n\n"

                engine.memory.add_message("assistant", full_response)
                yield "data: [DONE]\n\n"
            except Exception as e:
                logger.warning(f"Gemini streaming failed ({e}). Falling back to Groq...")
                from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
                from backend.src.services.llm_service import _get_llm

                system_text = SYSTEM_TEMPLATE.replace("{context}", context or "")
                langchain_msgs = [SystemMessage(content=system_text)]
                for msg in chat_history:
                    if getattr(msg, "type", "") in ("human", "user"):
                        langchain_msgs.append(HumanMessage(content=msg.content))
                    else:
                        langchain_msgs.append(AIMessage(content=msg.content))
                langchain_msgs.append(HumanMessage(content=payload.query))

                last_groq_err = None
                streamed_groq = False
                for groq_model in settings.groq_model_fallbacks:
                    yielded_groq = False
                    try:
                        # Respect test patches on engine._init_llm() first, otherwise iterate fallback models
                        groq_llm = engine._init_llm() if groq_model == settings.groq_model_fallbacks[0] else _get_llm(groq_model)
                        async for chunk in groq_llm.astream(langchain_msgs):
                            if chunk.content:
                                yielded_groq = True
                                full_response += chunk.content
                                yield f"data: {json.dumps({'content': chunk.content, 'type': 'token'})}\n\n"
                        if yielded_groq:
                            streamed_groq = True
                            break
                    except Exception as e2:
                        last_groq_err = e2
                        logger.warning(f"Groq fallback model {groq_model} failed: {e2}")
                        if yielded_groq:
                            break

                if streamed_groq:
                    engine.memory.add_message("assistant", full_response)
                    yield "data: [DONE]\n\n"
                else:
                    logger.error(f"All Groq streaming fallback models failed: {last_groq_err}")
                    err_payload = {
                        "type": "error",
                        "content": "All AI providers failed. Please check your API keys or quota and try again.",
                    }
                    yield f"data: {json.dumps(err_payload)}\n\n"
                    yield "data: [DONE]\n\n"

        return StreamingResponse(generate(), media_type="text/event-stream")
    except Exception as e:
        logger.error(f"Chat stream endpoint error: {e}")
        raise HTTPException(status_code=500, detail="Failed to start chat stream.")


@router.post("/vision/extract", response_model=VisionResponse)
@limiter.limit("20/minute")
async def extract_math_from_image(
    request: Request,
    file: UploadFile = File(...),
    solve: bool = Form(False),
    uid: str = Depends(verify_firebase_token),
    x_gemini_api_key: Optional[str] = Header(None),
):
    """Extract math from an uploaded image using Gemini Vision."""
    mime_type = (file.content_type or "").lower()
    if mime_type not in _ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type '{mime_type or 'unknown'}'. Allowed: JPEG, PNG, WebP, GIF.",
        )

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image file exceeds the 10 MB limit.")
    if not _matches_image_magic(image_bytes, mime_type):
        raise HTTPException(status_code=400, detail="File content does not match the declared image format.")

    custom_key = x_gemini_api_key.strip() if x_gemini_api_key else None
    try:
        if settings.use_gemini or custom_key:
            vision_service = GeminiVisionService(custom_api_key=custom_key)
        else:
            vision_service = GroqVisionService()

        if solve:
            result = await asyncio.to_thread(vision_service.extract_and_solve, image_bytes, mime_type)
            return VisionResponse(
                extracted_math=result["extracted"],
                solution=result["solution"],
            )
        extracted = await asyncio.to_thread(vision_service.extract_math_from_image, image_bytes, mime_type)
        return VisionResponse(extracted_math=extracted)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Vision endpoint error: {e}")
        raise HTTPException(status_code=500, detail="Failed to process uploaded image.")


@router.get("/history/{session_id}", response_model=HistoryResponse)
async def get_history(session_id: str, uid: str = Depends(verify_firebase_token)):
    """Get chat history for a given session."""
    try:
        engine = MathAIEngine(session_id=session_id)
        engine.memory.uid = uid
        history = await asyncio.to_thread(engine.get_history)
        messages = [
            {
                "role": msg.get("role", "unknown"),
                "content": msg.get("content", ""),
                "timestamp": str(msg.get("timestamp", "")),
            }
            for msg in history
        ]
        return HistoryResponse(session_id=session_id, messages=messages)
    except Exception as e:
        logger.error(f"History endpoint error: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch chat history.")


@router.delete("/history/{session_id}")
async def clear_history(session_id: str, uid: str = Depends(verify_firebase_token)):
    """Clear chat history for a given session."""
    try:
        engine = MathAIEngine(session_id=session_id)
        engine.memory.uid = uid
        await asyncio.to_thread(engine.clear_memory)
        return {"status": "ok", "message": f"History cleared for session {session_id}"}
    except Exception as e:
        logger.error(f"Clear history error: {e}")
        raise HTTPException(status_code=500, detail="Failed to clear chat history.")
