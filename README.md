<div align="center">

  <img src="https://img.icons8.com/3d-fluency/94/calculator.png" width="80" alt="Agentic Math Solver Logo" />

  # 🧮 Agentic Math Solver

  **A full-stack AI mathematics tutor with FastAPI, LangGraph orchestration, AST-hardened SymPy verification, per-user Qdrant RAG, MCP tool servers, and a React 19 UI — powered by Gemini & Groq.**

  [![Live Demo](https://img.shields.io/badge/🌐_Live_Demo-Vercel-000?style=for-the-badge&logo=vercel)](https://agentic-math-solver-frontend.vercel.app)
  [![API Docs](https://img.shields.io/badge/📡_API_Docs-Swagger-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://agentic-math-solver-api.vercel.app/docs)
  [![License: MIT](https://img.shields.io/badge/License-MIT-A855F7?style=for-the-badge)](LICENSE)
  [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
  [![React 19](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=white)](https://react.dev)
  [![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
  [![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](Dockerfile)
  [![Tests](https://img.shields.io/badge/Tests-17_Suites-22C55E?style=for-the-badge&logo=pytest&logoColor=white)](tests/)

</div>

<br />

<div align="center">
  <strong>
    <a href="#-live-deployments">Live Deployments</a> ·
    <a href="#-features">Features</a> ·
    <a href="#-architecture">Architecture</a> ·
    <a href="#-tech-stack">Tech Stack</a> ·
    <a href="#-getting-started">Getting Started</a> ·
    <a href="#-deploying-on-vercel-free--no-card">Deploy on Vercel</a> ·
    <a href="#-environment-variables">Environment Variables</a>
  </strong>
</div>

---

## 🌐 Live Deployments

| Service | URL | Hosting |
| :--- | :--- | :--- |
| **Web App (Frontend)** | [https://agentic-math-solver-frontend.vercel.app](https://agentic-math-solver-frontend.vercel.app) | Vercel (Vite + React 19) |
| **Backend API** | [https://agentic-math-solver-api.vercel.app](https://agentic-math-solver-api.vercel.app) | Vercel Python Serverless (`api/index.py`) |
| **Interactive API Docs (Swagger)** | [https://agentic-math-solver-api.vercel.app/docs](https://agentic-math-solver-api.vercel.app/docs) | FastAPI OpenAPI |
| **Health Check** | [https://agentic-math-solver-api.vercel.app/health](https://agentic-math-solver-api.vercel.app/health) | JSON status |

---

## ✨ Features

| | Feature | Description |
| :---: | :--- | :--- |
| 🧠 | **Streaming Math Chat** | `POST /api/v1/chat/stream` delivers real-time SSE responses rendered with **LaTeX (KaTeX)**, deterministic SymPy hints, per-user Qdrant RAG context, thumbs up/down feedback persistence, and automatic **Gemini → Groq** multi-model fallback. Includes an optional **API Key (BYOK)** modal in the sidebar. |
| 🔄 | **LangGraph Multi-Agent Sync API** | `POST /api/v1/chat` runs a stateful LangGraph `StateGraph` (`classify` → parallel `retrieve_rag` + `retrieve_memory` → `solve` → `verify` up to 2 retries → `format`) with Gemini/Groq tool-calling and MCP/SymPy tools. |
| 📸 | **Multimodal Input** | Upload math images or scan via camera (`POST /api/v1/vision/extract`, Gemini Vision, 10 MB + magic-byte validation), or upload PDFs (`POST /api/v1/documents/upload`, 10 MB + `%PDF-` validation) indexed into Qdrant with strict per-user isolation. |
| 📚 | **NCERT Practice Panel** | Browse Class 9–10 chapters & exercises parsed from `backend/knowledge-base/` (**505 questions**) with AI hints, step-by-step breakdowns, and contextual follow-up sessions. |
| 📐 | **Interactive Graphing & Symbolic Math** | 2D function plotter (`mathjs` + Recharts) paired with an **AST-allowlisted SymPy API** (`POST /api/v1/symbolic`) for differentiation, integration, equation solving, and simplification. |
| 📈 | **Progress Dashboard** | Tracks daily streaks, total solved, accuracy, weak topics, and 14-day activity using **Firebase Auth** (Google Sign-In) + **Firestore** (with process-level in-memory fallback for local dev). |
| 🔗 | **MCP Tool Servers** | 6 tool server modules under `mcp-servers/` (SymPy, Calculator, Graph Plotter, PDF Reader, Image Solver, Python Executor) wrapped via `mcp_registry.py` with safe local SymPy fallback when `USE_MCP=false` or `fastmcp` is omitted. |

---

## 🏗 Architecture

```mermaid
flowchart TD
    Client["🖥️ React 19 SPA<br/>(Vite + TypeScript + KaTeX + Recharts)<br/>agentic-math-solver-frontend.vercel.app"]
    FBAuth["🔐 Firebase Auth<br/>(Google Sign-In JWT)"]

    subgraph API["⚡ FastAPI Backend (Vercel Serverless / Docker / Local)"]
        Gateway["FastAPI Gateway<br/>(CORS + SlowAPI Rate Limiter)"]
        AuthMW["Auth Middleware<br/>(verify_firebase_token — fail-closed 503)"]
        StreamEP["POST /api/v1/chat/stream<br/>(SSE + SymPy Hint + RAG)"]
        SyncEP["POST /api/v1/chat<br/>(LangGraph Sync Pipeline)"]
        SymEP["POST /api/v1/symbolic<br/>(safe_parser AST Allowlist)"]
        QuizEP["GET /api/v1/quiz/structure<br/>(505 NCERT Questions)"]
        DocsEP["POST /api/v1/documents/upload<br/>(PDF -> Qdrant, UID-isolated)"]
        VisionEP["POST /api/v1/vision/extract<br/>(Gemini Vision OCR + Solve)"]
        ProgEP["/api/v1/progress/* & /feedback"]
    end

    subgraph AI["🤖 LLM Providers & Multi-Agent Orchestration"]
        Gemini["Google Gemini<br/>gemini-3.5-flash-lite → gemini-3.1-flash-lite"]
        Groq["Groq Fallback<br/>openai/gpt-oss-120b → qwen/qwen3.8-27b → gpt-oss-20b"]
        LangGraph["LangGraph StateGraph<br/>Planner → RAG ∥ Memory → Solver → Verifier (≤2 retries) → Formatter"]
        MCP["MCP Tool Registry<br/>(6 Servers / 12 Tools + Safe SymPy Fallback)"]
    end

    subgraph Storage["💾 Data & Vector Storage"]
        Firestore[("Cloud Firestore<br/>Strict per-user UID rules")]
        Qdrant[("Qdrant Singleton<br/>Dense / Hybrid RAG + UID Filter")]
    end

    Client -- "Google Sign-In" --> FBAuth
    Client -- "HTTPS + Bearer JWT (+ optional X-Gemini-API-Key)" --> Gateway
    Gateway --> AuthMW
    AuthMW --> StreamEP
    AuthMW --> SyncEP
    AuthMW --> DocsEP
    AuthMW --> VisionEP
    AuthMW --> ProgEP
    Gateway --> SymEP
    Gateway --> QuizEP

    StreamEP --> Gemini
    Gemini -- "on error / quota" --> Groq
    StreamEP --> Qdrant
    StreamEP --> Firestore

    SyncEP --> LangGraph
    LangGraph --> MCP
    LangGraph --> Qdrant
    LangGraph --> Firestore

    DocsEP --> Qdrant
    VisionEP --> Gemini
    ProgEP --> Firestore
```

### Security Highlights
- **Zero `eval()` / `sympify()` RCE:** All symbolic math (`symbolic_engine.py`, `graph_utils.py`, `sympy-mcp`, `graph-plotter-mcp`) is parsed through [safe_parser.py](file:///Users/sarikajivrajika/project/agentic-math-solver/backend/src/math/safe_parser.py) — a strict Python `ast.parse` allowlist with length, depth, node-count, exponent, and `factorial` bounds.
- **Strict Firestore Rules:** [firestore.rules](file:///Users/sarikajivrajika/project/agentic-math-solver/firebase/firestore.rules) enforces default-deny and `request.auth != null && request.auth.uid == userId` across all user subcollections.
- **Production Auth Enforcement:** Dev `test-token` bypass is strictly restricted to `ENVIRONMENT` in `{"development", "testing"}` on the backend and compiled out of production Vite builds (`import.meta.env.DEV === true && VITE_DEV_AUTH_BYPASS === 'true'`).
- **Per-User RAG Isolation & Upload Validation:** Uploaded PDFs are tagged with `uploaded_by = uid` and filtered per user in Qdrant; PDF and image uploads enforce 10 MB size caps and magic-byte verification.

---

## 💻 Tech Stack

- **Frontend:** React 19, TypeScript, Vite, KaTeX (`remark-math` + `rehype-katex`), Recharts, `mathjs`, Lucide React, Firebase Web SDK
- **Backend:** Python 3.11, FastAPI, Pydantic v2, LangGraph, LangChain, SymPy, Qdrant (`qdrant-client`), Firebase Admin SDK, SlowAPI, `pypdf`
- **AI Providers:** Google Gemini (`google-genai`), Groq (`groq`)
- **Hosting & CI:** Vercel (Frontend + Python Serverless Backend), Firebase (Auth + Firestore), Docker / Docker Compose, GitHub Actions CI

---

## 🚀 Getting Started (Local Development)

### Prerequisites
- **Python 3.11** and `pip`
- **Node.js 22+** (or 18+) and `npm`
- **Docker** *(optional)*

### Option 1 — Local Development (Recommended)

#### 1. Backend (run from repository root)

```bash
git clone https://github.com/Sarika-stack23/agentic-math-solver.git
cd agentic-math-solver

python3.11 -m venv backend/venv
source backend/venv/bin/activate        # macOS/Linux
# backend\venv\Scripts\activate         # Windows

pip install -r backend/requirements.txt

cp .env.example .env
# Edit .env: add GEMINI_API_KEY, GROQ_API_KEY, and either:
# - FIREBASE_CREDENTIALS_PATH / FIREBASE_KEY_JSON (with USE_FIREBASE=true), OR
# - USE_FIREBASE=false for local testing without Firebase

uvicorn backend.src.main:app --reload --port 8080
```

#### 2. Frontend

```bash
cd frontend
npm install --legacy-peer-deps

cat <<'EOF' > .env
VITE_API_URL=http://localhost:8080
# Add your Firebase Web App config for real Google Sign-In:
# VITE_FIREBASE_API_KEY=...
# VITE_FIREBASE_AUTH_DOMAIN=...
# VITE_FIREBASE_PROJECT_ID=...
# VITE_FIREBASE_STORAGE_BUCKET=...
# VITE_FIREBASE_MESSAGING_SENDER_ID=...
# VITE_FIREBASE_APP_ID=...
#
# Optional local-only bypass (only works in `npm run dev` + backend ENVIRONMENT=development):
# VITE_DEV_AUTH_BYPASS=true
EOF

npm run dev
```

### Option 2 — Docker Compose

```bash
cp .env.example .env
# Edit .env with your API keys (and optional VITE_FIREBASE_* values)
docker compose up --build
```

| Service | Local URL |
| :--- | :--- |
| Backend API & Swagger | `http://localhost:8080` / `http://localhost:8080/docs` |
| Frontend | `http://localhost:5173` |

---

## ☁️ Deploying on Vercel (Free / No Card)

This repository is pre-configured to deploy **both** services on Vercel Hobby with zero credit card:

1. **Backend Project** (e.g. `agentic-math-solver-api`):
   - **Root Directory:** `./` | **Application Preset:** `FastAPI`
   - Uses [api/index.py](file:///Users/sarikajivrajika/project/agentic-math-solver/api/index.py), [vercel.json](file:///Users/sarikajivrajika/project/agentic-math-solver/vercel.json), and lightweight root [requirements.txt](file:///Users/sarikajivrajika/project/agentic-math-solver/requirements.txt) (skips `torch`/`transformers`/`fastembed` to stay under Vercel's 250 MB serverless limit).
   - Set env vars: `ENVIRONMENT=production`, `USE_GEMINI=true`, `USE_MCP=false`, `USE_FIREBASE=true`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `FIREBASE_KEY_JSON`, `CORS_ORIGINS`.
2. **Frontend Project** (e.g. `agentic-math-solver-frontend`):
   - **Root Directory:** `frontend` | **Application Preset:** `Vite`
   - Set `VITE_API_URL` and all 6 `VITE_FIREBASE_*` variables with **Type = `Config`**.
3. **Firebase Console:**
   - Add your Vercel frontend domain under **Authentication → Settings → Authorized domains**.
   - Publish [firestore.rules](file:///Users/sarikajivrajika/project/agentic-math-solver/firebase/firestore.rules) under **Firestore Database → Rules**.

---

## ⚙️ Environment Variables

### Backend (`.env` at repo root)

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `GEMINI_API_KEY` | ✅ | `""` | [Google AI Studio](https://aistudio.google.com/apikey) key (primary LLM + vision). |
| `GROQ_API_KEY` | ✅ | `""` | [Groq Console](https://console.groq.com/keys) key (automatic fallback). |
| `USE_GEMINI` | — | `true` | Prefer Gemini over Groq when both keys are set. |
| `USE_LANGGRAPH` | — | `true` | Use LangGraph pipeline on `POST /api/v1/chat`. |
| `USE_MCP` | — | `true` | Enable MCP tool discovery (`false` uses built-in safe SymPy tools). |
| `USE_FIREBASE` | — | `true` | Enable Firebase Auth + Firestore (`false` for anonymous local testing). |
| `FIREBASE_KEY_JSON` | Prod* | `""` | Inline Firebase Admin service account JSON string. |
| `FIREBASE_SERVICE_ACCOUNT` | Prod* | `""` | Alternative env var for inline service account JSON (Cloud Run). |
| `FIREBASE_CREDENTIALS_PATH` | Local* | `""` | Local path to Firebase Admin JSON (*one of these 3 required when `USE_FIREBASE=true`). |
| `QDRANT_URL` / `QDRANT_API_KEY` | — | `:memory:` / `""` | Optional Qdrant Cloud cluster for persistent vectors across restarts. |
| `CORS_ORIGINS` | — | `""` | Comma-separated extra allowed frontend origins (no `*`). |
| `ENVIRONMENT` | — | `development` | `development` / `testing` / `staging` / `production`. |

### Frontend (`frontend/.env`)

| Variable | Required | Description |
| :--- | :---: | :--- |
| `VITE_API_URL` | ✅ | Backend base URL (e.g. `https://agentic-math-solver-api.vercel.app`, no trailing `/`). |
| `VITE_FIREBASE_API_KEY` | Prod | Firebase Web App API key. |
| `VITE_FIREBASE_AUTH_DOMAIN` | Prod | Firebase Auth domain (`<project>.firebaseapp.com`). |
| `VITE_FIREBASE_PROJECT_ID` | Prod | Firebase project ID. |
| `VITE_FIREBASE_STORAGE_BUCKET` | Prod | Firebase storage bucket. |
| `VITE_FIREBASE_MESSAGING_SENDER_ID` | Prod | Firebase messaging sender ID. |
| `VITE_FIREBASE_APP_ID` | Prod | Firebase web app ID. |
| `VITE_DEV_AUTH_BYPASS` | — | Set `true` **only** for local `npm run dev` (stripped from production builds). |

---

## 🧪 Testing

```bash
# Backend (17 test suites)
ENVIRONMENT=testing USE_FIREBASE=false GEMINI_API_KEY=test-placeholder GROQ_API_KEY=test-placeholder \
  pytest tests/ -v --tb=short

# Frontend (TypeScript, lint, production build)
cd frontend
npx tsc -b --noEmit
npm run lint
npm run build
```

---

## 📁 Directory Structure

```text
agentic-math-solver/
├── api/
│   └── index.py              # Vercel Python serverless entrypoint
├── backend/
│   ├── src/
│   │   ├── agents/           # Planner, Memory, Solver, Verifier, Formatter, MCP registry
│   │   ├── api/              # FastAPI routes (chat, vision, documents, progress, quiz, symbolic, feedback) + auth
│   │   ├── graph/            # LangGraph state machine
│   │   ├── math/             # safe_parser.py (AST allowlist), symbolic_engine.py, graph_utils.py
│   │   ├── services/         # Qdrant singleton, Firebase, Gemini, Groq, Memory, Prompt, Evaluation
│   │   ├── config.py         # Pydantic Settings (loads repo-root .env)
│   │   └── main.py           # FastAPI application entrypoint
│   ├── knowledge-base/       # NCERT Class 9–10 markdown corpus (201 files, 505 quiz questions)
│   ├── Dockerfile            # Backend container image (repo-root context, PORT=7860)
│   ├── requirements.txt      # Full backend dependencies (Docker / local ML)
│   └── requirements-lite.txt # Lightweight dependencies (~200 MB RAM)
├── frontend/
│   ├── src/
│   │   ├── components/       # Chat, Quiz, Graphing, Dashboard, Settings (ApiKeyModal), Common (ErrorBoundary)
│   │   ├── context/          # Firebase AuthContext (Google Sign-In + dev-only bypass)
│   │   ├── lib/              # Shared API URL helper & buffered SSE parser
│   │   └── App.tsx           # Shell, routes, sidebar
│   ├── Dockerfile            # Multi-stage Vite + nginx (port 5173)
│   └── package.json
├── mcp-servers/              # 6 MCP tool servers (SymPy, Calculator, Graph Plotter, PDF, Image, Python)
├── firebase/firestore.rules  # Strict per-user Firestore rules (default deny)
├── tests/                    # 17 Python test suites (pytest)
├── docs/ARCHITECTURE.md      # Detailed architecture documentation
├── vercel.json               # Vercel Python function config
├── requirements.txt          # Vercel root lightweight requirements
├── docker-compose.yml
├── render.yaml
└── LICENSE
```

---

## 🤝 Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE).
