# Technical Review & Remediation Summary: Agentic Math Solver

> Updated after completing the full 14-phase audit and **P0–P3 remediation**.

---

## 1. Architecture Summary

- **Single verified backend source of truth:** `backend/src/` (root `src/` is preserved temporarily until explicitly approved for removal).
- **Streaming Chat (`POST /api/v1/chat/stream`):** Uses async Gemini streaming (`gemini-2.0-flash` → `gemini-flash-latest` → `gemini-flash-lite-latest`), injects deterministic SymPy hints and UID-scoped Qdrant RAG context, raises on Gemini exhaustion so Groq fallback executes, emits explicit SSE `{"type": "error"}` on dual failure, and persists turns to Firestore (or process-level memory fallback).
- **LangGraph Sync API (`POST /api/v1/chat`):** Custom `MathAgentState` `StateGraph` (`classify` → parallel `retrieve_rag` + `retrieve_memory` → `solve` → `verify` with up to 2 retries → `format`). Runs in `asyncio.to_thread()` with Gemini/Groq `get_agent_llm()` and MCP/SymPy tools.
- **Security Hardening:**
  - Strict Python AST allowlist parser (`backend/src/math/safe_parser.py`) replaced all unsanitized `sympify()`, `parse_expr()`, `eval()`, and blocklist checks across `symbolic_engine.py`, `graph_utils.py`, `sympy-mcp`, and `graph-plotter-mcp`.
  - `firebase/firestore.rules` enforces default-deny and strict `request.auth != null && request.auth.uid == userId`.
  - Real Firebase Google Sign-In on the frontend; dev `test-token` bypass is strictly restricted to `development`/`testing` on the backend and stripped from production Vite builds (`import.meta.env.DEV === true && VITE_DEV_AUTH_BYPASS === 'true'`).
  - Backend fails closed with HTTP `503` when `USE_FIREBASE=true` and Firebase Admin is uninitialized.
  - 10 MB size limits + magic-byte checks on PDF and image uploads; rate limits on chat, symbolic, upload, vision, feedback, and progress endpoints.

## 2. Verified Test & Build Status

- **Backend pytest (`tests/` excl. `test_mcp_servers.py`):** `87 passed, 1 skipped, 0 failed` (16 suites, includes `test_regressions.py`).
- **MCP server suite (`tests/test_mcp_servers.py`):** Covers all 6 servers; cleanly skips with `pytest.importorskip("fastmcp")` when `fastmcp` is not installed locally.
- **Frontend build & lint:** `tsc -b && vite build` passed; `oxlint` reported `0 warnings and 0 errors`.
- **Docker Compose:** `docker compose config --quiet` passed.

## 3. Remaining Operational Items

- Start Docker Desktop and run `docker compose up --build` to verify live container image builds.
- Install `fastmcp` into `backend/venv` to run `tests/test_mcp_servers.py` natively.
- Deploy updated `firebase/firestore.rules` and configure Authorized Domains in Firebase Console.
- Set production env vars (`VITE_API_URL`, `VITE_FIREBASE_*`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `FIREBASE_KEY_JSON` or `FIREBASE_SERVICE_ACCOUNT`, `CORS_ORIGINS`, and `QDRANT_URL`/`QDRANT_API_KEY` for persistent RAG).
- Remove duplicate root `src/` once reviewed and approved.
