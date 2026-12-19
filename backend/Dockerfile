# Build context: repository root (.)
# Matches docker-compose.yml, Cloud Run (deploy.yml), and root Docker builds.

# ── Build stage ──────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ── Run stage ────────────────────────────────────────────────────────
FROM python:3.11-slim

WORKDIR /app

COPY --from=builder /install /usr/local

# Copy single source of truth backend package, knowledge base, and MCP servers
COPY backend/__init__.py /app/backend/__init__.py
COPY backend/src /app/backend/src
COPY backend/knowledge-base /app/backend/knowledge-base
COPY mcp-servers /app/mcp-servers

ENV PYTHONPATH=/app
ENV ENVIRONMENT=production
# Cloud Run injects PORT (8080); Hugging Face Spaces expects 7860 (backend/README.md)
ENV PORT=7860

EXPOSE ${PORT}

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://localhost:{os.environ.get(\"PORT\", \"7860\")}/health')"

CMD ["sh", "-c", "uvicorn backend.src.main:app --host 0.0.0.0 --port ${PORT}"]
