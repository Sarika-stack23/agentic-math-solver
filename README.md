<div align="center">

  <img src="https://img.icons8.com/3d-fluency/94/calculator.png" width="80" alt="Agentic Math Solver Logo" />

  # 🧮 Agentic Math Solver

  **An AI mathematics tutor with FastAPI, LangGraph orchestration, SymPy symbolic verification, Qdrant RAG, MCP tool servers, and a React 19 UI — powered by Gemini & Groq.**

  [![Live Demo](https://img.shields.io/badge/🌐_Live_Demo-Vercel-000?style=for-the-badge&logo=vercel)](https://advanced-math-ai.vercel.app)
  [![API Docs](https://img.shields.io/badge/📡_API-Hugging_Face-yellow?style=for-the-badge&logo=huggingface)](https://false45-math-api.hf.space/docs)
  [![License: MIT](https://img.shields.io/badge/License-MIT-A855F7?style=for-the-badge)](LICENSE)
  [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
  [![React 19](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=white)](https://react.dev)
  [![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
  [![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](Dockerfile)
  [![Tests](https://img.shields.io/badge/Tests-16_Suites-22C55E?style=for-the-badge&logo=pytest&logoColor=white)](tests/)

</div>

---

## ✨ Features

| | Feature | Description |
| :---: | :--- | :--- |
| 🧠 | **Streaming Math Chat** | `POST /api/v1/chat/stream` delivers SSE responses with LaTeX (KaTeX) rendering, SymPy verification hints, per-user Qdrant RAG retrieval, and automatic **Gemini → Groq** fallback. Supports Bring Your Own Key (BYOK) via the sidebar **API Key** modal. |
| 🔄 | **LangGraph Multi-Agent Sync API** | `POST /api/v1/chat` runs a stateful LangGraph workflow (`classify` → parallel `retrieve_rag` + `retrieve_memory` → `solve` → `verify` with up to 2 retries → `format`) using Gemini/Groq tool-calling agents and MCP/SymPy tools. |
| 📸 | **Multimodal Input** | Upload math images or scan via camera (`POST /api/v1/vision/extract`, Gemini Vision, max 10 MB), or upload PDFs (`POST /api/v1/documents/upload`, max 10 MB) indexed into Qdrant with strict per-user isolation. |
| 📚 | **NCERT Practice Panel** | Browse Class 9–10 chapters/exercises parsed directly from `backend/knowledge-base/` (505 questions) with hints, step-by-step explanations, and contextual follow-up sessions. |
| 📐 | **Symbolic Math & Graphing** | Interactive 2D plotter (`mathjs` + Recharts) paired with a hardened AST-allowlisted SymPy API (`POST /api/v1/symbolic`) for differentiation, integration, equation solving, and simplification (no `eval()` / unsanitized `sympify()`). |
| 📈 | **Progress Dashboard** | Tracks streaks, total solved, accuracy, weak topics, and 14-day activity via Firebase Auth + Firestore (with in-memory fallback for local development). |
| 🔗 | **MCP Tool Servers** | 6 tool server definitions under `mcp-servers/` (SymPy, Calculator, Graph Plotter, PDF Reader, Image Solver, Python Executor), loaded in-process via `mcp_registry.py` with safe SymPy fallback when `fastmcp` is unavailable. |

> **Security Note:** All symbolic math endpoints and MCP servers parse expressions via `backend/src/math/safe_parser.py` (strict Python AST allowlist → SymPy, with length/depth/node/exponent/factorial limits). `python-executor-mcp` requires a Docker daemon and is not supported inside serverless hosts (Cloud Run / Hugging Face Spaces / Render).

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.11** and pip (recommended; matches `runtime.txt` and Docker images)
- **Node.js 22+** (or 18+) and npm
- **Docker** (optional, for Option 1)

### Option 1 — Docker Compose

```bash
git clone https://github.com/Sarika-stack23/agentic-math-solver.git
cd agentic-math-solver

# Configure environment variables (see table below)
cp .env.example .env

# Build and start backend (8080) and frontend (5173)
docker compose up --build
```

| Service | URL |
| :--- | :--- |
| Backend API | `http://localhost:8080` |
| API Docs (Swagger) | `http://localhost:8080/docs` |
| Frontend | `http://localhost:5173` |

> **Note:** Docker Compose embeds `VITE_API_URL=http://localhost:8080` (browser-reachable) and disables the dev auth bypass (`VITE_DEV_AUTH_BYPASS=false`). Provide `VITE_FIREBASE_*` values in `.env` or shell environment for Google Sign-In.

### Option 2 — Local Development

#### 1. Backend (run from repository root)

```bash
python3.11 -m venv backend/venv
source backend/venv/bin/activate        # macOS/Linux
# backend\venv\Scripts\activate         # Windows

pip install -r backend/requirements.txt

cp .env.example .env
# Edit .env with your API keys (GEMINI_API_KEY and/or GROQ_API_KEY)

# Start FastAPI from the REPO ROOT so `backend.src.*` imports resolve cleanly
uvicorn backend.src.main:app --reload --port 8080
```

#### 2. Frontend

```bash
cd frontend
npm install --legacy-peer-deps

# Create frontend/.env
cat <<'EOF' > .env
VITE_API_URL=http://localhost:8080
# For real Google Sign-In, add your Firebase web app config:
# VITE_FIREBASE_API_KEY=...
# VITE_FIREBASE_AUTH_DOMAIN=...
# VITE_FIREBASE_PROJECT_ID=...
# VITE_FIREBASE_STORAGE_BUCKET=...
# VITE_FIREBASE_MESSAGING_SENDER_ID=...
# VITE_FIREBASE_APP_ID=...
#
# Optional: local-only auth bypass (ONLY works with `npm run dev` + backend ENVIRONMENT=development)
VITE_DEV_AUTH_BYPASS=true
EOF

npm run dev
```

---

## ⚙️ Environment Variables

### Backend (`.env` at repository root)

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `GEMINI_API_KEY` | Recommended | `""` | [Google AI Studio](https://aistudio.google.com/apikey) key (text, vision, embeddings). |
| `GROQ_API_KEY` | Recommended | `""` | [Groq Console](https://console.groq.com/keys) key (fallback / Llama 3.3 70B). |
| `USE_GEMINI` | No | `true` | Prefer Gemini over Groq when both keys are present. |
| `USE_LANGGRAPH` | No | `true` | Use LangGraph pipeline on `POST /api/v1/chat`. |
| `USE_ADK` | No | `true` | Legacy orchestrator toggle when `USE_LANGGRAPH=false`. |
| `USE_MCP` | No | `true` | Enable MCP tool discovery in `SolverAgent` (falls back to safe local SymPy tools if `fastmcp` is unavailable). |
| `USE_FIREBASE` | No | `true` | Enable Firebase Auth + Firestore. Set `false` for anonymous local testing. |
| `FIREBASE_KEY_JSON` | Prod* | `""` | Inline Firebase Admin service account JSON string. |
| `FIREBASE_SERVICE_ACCOUNT` | Prod* | `""` | Alternative env var name for inline service account JSON (used by Cloud Run deploy). |
| `FIREBASE_CREDENTIALS_PATH` | Local* | `""` | Path to local Firebase Admin SDK JSON file (*provide one of the three when `USE_FIREBASE=true`). |
| `QDRANT_URL` | No | `:memory:` | Qdrant URL (use Qdrant Cloud or self-hosted for persistence across restarts). |
| `QDRANT_API_KEY` | No | `""` | API key for Qdrant Cloud. |
| `GOOGLE_API_KEY` | No | `""` | Optional override for Google embeddings (`GEMINI_API_KEY` is used by default). |
| `CORS_ORIGINS` | No | `""` | Comma-separated extra allowed frontend origins (no `*`). |
| `ENVIRONMENT` | No | `development` | `development` / `testing` / `staging` / `production`. Dev `test-token` bypass is rejected outside `development`/`testing`. |
| `HOST` / `PORT` | No | `0.0.0.0` / `8080` | Server bind host and port (`backend/Dockerfile` defaults to `7860` for Hugging Face Spaces). |
| `LOG_LEVEL` | No | `INFO` | Python logging level. |

### Frontend (`frontend/.env`, embedded at build time)

| Variable | Required | Description |
| :--- | :---: | :--- |
| `VITE_API_URL` | ✅ | Browser-reachable backend base URL (e.g. `http://localhost:8080`, no trailing slash). |
| `VITE_FIREBASE_API_KEY` | Prod | Firebase Web App API key. |
| `VITE_FIREBASE_AUTH_DOMAIN` | Prod | Firebase Auth domain (`<project>.firebaseapp.com`). |
| `VITE_FIREBASE_PROJECT_ID` | Prod | Firebase project ID. |
| `VITE_FIREBASE_STORAGE_BUCKET` | Prod | Firebase storage bucket. |
| `VITE_FIREBASE_MESSAGING_SENDER_ID` | Prod | Firebase messaging sender ID. |
| `VITE_FIREBASE_APP_ID` | Prod | Firebase web app ID. |
| `VITE_FIREBASE_MEASUREMENT_ID` | No | Optional Firebase Analytics measurement ID. |
| `VITE_DEV_AUTH_BYPASS` | No | Set `true` **only** for local `npm run dev`; automatically stripped from production builds. |

---

## 🧪 Testing

```bash
# Backend unit tests (mocked / local suites)
ENVIRONMENT=testing USE_FIREBASE=false GEMINI_API_KEY=test-placeholder GROQ_API_KEY=test-placeholder \
  pytest tests/ -v --tb=short

# Frontend typecheck, lint, and production build
cd frontend
npx tsc -b --noEmit
npm run lint
npm run build
```

> Note: `tests/test_mcp_servers.py` requires `fastmcp` (included in `backend/requirements.txt`). Live deployment verification requires configured Firebase, Gemini/Groq, and Qdrant credentials.

---

## 📁 Directory Structure

```text
agentic-math-solver/
├── backend/
│   ├── src/
│   │   ├── agents/           # Planner, Memory, Solver, Verifier, Formatter, MCP registry
│   │   ├── api/              # FastAPI routes (chat, vision, documents, progress, quiz, symbolic) + auth
│   │   ├── graph/            # LangGraph state machine
│   │   ├── math/             # safe_parser.py (AST allowlist), symbolic_engine.py, graph_utils.py
│   │   ├── services/         # Qdrant singleton, Firebase, Gemini, Groq, Memory, Prompt, Evaluation
│   │   ├── config.py         # Pydantic Settings (loads repo-root .env)
│   │   └── main.py           # FastAPI entrypoint
│   ├── knowledge-base/       # NCERT Class 9–10 markdown corpus (201 files, 505 quiz questions)
│   ├── Dockerfile            # Backend container image (repo-root build context, PORT=7860)
│   └── requirements.txt      # Canonical Python dependencies
├── frontend/
│   ├── src/
│   │   ├── components/       # Chat, Quiz, Graphing, Dashboard, Settings (ApiKeyModal)
│   │   ├── context/          # Firebase AuthContext (Google Sign-In + dev-only bypass)
│   │   ├── lib/              # Shared API URL helper & buffered SSE stream client
│   │   └── App.tsx           # Shell, routes, sidebar
│   ├── Dockerfile            # Multi-stage Vite + nginx (port 5173)
│   └── package.json
├── mcp-servers/              # 6 MCP tool servers (SymPy, Calculator, Graph Plotter, PDF, Image, Python)
├── firebase/firestore.rules  # Strict per-user Firestore rules (default deny)
├── tests/                    # 16 Python test suites (pytest)
├── docker-compose.yml
├── render.yaml
├── .env.example
└── LICENSE
```

---

## 🤝 Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE).
