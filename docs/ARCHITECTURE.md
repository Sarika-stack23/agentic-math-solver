# Architecture Overview

## Agentic Math Solver — Verified Implementation Architecture

This document reflects the **actual, verified runtime architecture** of `backend/src/` and `frontend/src/`.

### Core Stack
- **Frontend**: React 19 + Vite + TypeScript SPA (KaTeX, Recharts, Lucide, React Markdown)
- **Backend**: FastAPI + Python 3.11 (`backend/src/main.py`)
- **Primary LLM**: Google Gemini (`gemini-2.0-flash`, fallback `gemini-flash-latest` → `gemini-flash-lite-latest`), configured via `GEMINI_API_KEY` or BYOK `X-Gemini-API-Key` header
- **Fallback LLM**: Groq (`llama-3.3-70b-versatile` → `llama3-8b-8192` → `mixtral-8x7b-32768`)
- **Symbolic Math Security**: `backend/src/math/safe_parser.py` (strict Python AST allowlist → SymPy; zero `eval()` / unsanitized `sympify()`)
- **Vector DB / RAG**: Qdrant hybrid dense+sparse singleton (`:memory:` by default; set `QDRANT_URL` + `QDRANT_API_KEY` for persistence) with strict per-user PDF isolation (`metadata.uploaded_by`)
- **Auth & Persistence**: Firebase Auth (Google Sign-In; strict `ENVIRONMENT`-gated dev bypass only in `development`/`testing`) + Firestore (default-deny, per-user UID rules) with process-level in-memory fallback
- **Deployment**: Docker (`backend/Dockerfile` default port `7860` for Hugging Face Spaces, `8080` for Cloud Run / Compose), `frontend/Dockerfile` (nginx port `5173`), Vercel, Render, GitHub Actions

---

## Request Flows

```mermaid
flowchart TD
    Client["React 19 SPA<br/>(frontend/src/lib/api.ts)"]
    Auth["verify_firebase_token<br/>(503 fail-closed if uninit)"]
    Stream["POST /api/v1/chat/stream<br/>(SSE, non-blocking)"]
    Sync["POST /api/v1/chat<br/>(LangGraph sync API)"]
    Sym["POST /api/v1/symbolic<br/>(safe_parser + SymPy)"]
    Docs["POST /api/v1/documents/upload<br/>(10 MB + %PDF- magic bytes)"]
    Vision["POST /api/v1/vision/extract<br/>(10 MB + image magic bytes)"]
    Quiz["GET /api/v1/quiz/structure<br/>(direct markdown parse)"]
    Progress["/api/v1/progress/* & /api/v1/feedback"]

    Gemini["GeminiService.stream()<br/>(raises on failure)"]
    Groq["GroqLLMWrapper<br/>(ai -> assistant role)"]
    Graph["LangGraph math_graph<br/>(max 2 retries)"]
    Agents["Planner / Memory / Solver /<br/>Verifier / Formatter"]
    MCP["mcp_registry.py<br/>(12 tools; SymPy fallback)"]
    Qdrant[("Qdrant Singleton<br/>(UID-isolated hybrid RAG)")]
    Firestore[("Firestore<br/>(strict UID rules)")]

    Client --> Auth
    Auth --> Stream --> Gemini
    Gemini -- "on error" --> Groq
    Stream --> Qdrant
    Auth --> Sync --> Graph --> Agents
    Agents --> MCP
    Agents --> Qdrant
    Agents --> Firestore
    Client --> Sym
    Auth --> Docs --> Qdrant
    Auth --> Vision --> Gemini
    Client --> Quiz
    Auth --> Progress --> Firestore
```

## Two Chat Paths

1. **Streaming Chat (`POST /api/v1/chat/stream`)** — used by the React Chat and NCERT Quiz panels. Runs context retrieval and SymPy hint generation in a worker thread (`asyncio.to_thread`), streams via Gemini's async SDK, falls back to Groq if all Gemini models fail, emits explicit SSE `{"type": "error"}` if both providers fail, and persists turns in Firestore (or shared process-level memory fallback keyed by `(uid, session_id)`).
2. **LangGraph Multi-Agent Chat (`POST /api/v1/chat`)** — runs `classify` → parallel `retrieve_rag` + `retrieve_memory` → `solve` (with `weak_topics` and optional MCP/SymPy tool calling via `bind_tools()`) → `verify` (with SymPy reference hint; up to 2 retries) → `format` inside `asyncio.to_thread()`.

## MCP Tool Servers (`mcp-servers/`)

`backend/src/agents/mcp_registry.py` honors `USE_MCP` and loads tools from all 6 servers in-process (when `fastmcp` is installed and `mcp-servers/` is present), falling back to 4 safe local SymPy tools otherwise:
1. `sympy-mcp` — hardened via `safe_parser.py`
2. `calculator-mcp` — `add`, `subtract`, `multiply`, `divide`
3. `graph-plotter-mcp` — hardened via `safe_parser.py` + thread-safe OO Matplotlib
4. `pdf-reader-mcp` — migrated to `pypdf`, 10 MB / 100-page / `%PDF-` checks
5. `image-solver-mcp` — 10 MB / MIME validation
6. `python-executor-mcp` — hardened Docker flags (`--read-only`, `--cap-drop ALL`, `--user 65534:65534`, `--pids-limit 64`); unavailable inside serverless hosts lacking a Docker daemon.
