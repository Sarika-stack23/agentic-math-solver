# Build context: repository root (.)
# Mirrors backend/Dockerfile so root `docker build .` works identically.

FROM python:3.11-slim AS builder

WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.11-slim

WORKDIR /app

COPY --from=builder /install /usr/local

COPY backend/__init__.py /app/backend/__init__.py
COPY backend/src /app/backend/src
COPY backend/knowledge-base /app/backend/knowledge-base
COPY mcp-servers /app/mcp-servers

ENV PYTHONPATH=/app
ENV ENVIRONMENT=production
ENV PORT=8080

EXPOSE ${PORT}

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://localhost:{os.environ.get(\"PORT\", \"8080\")}/health')"

CMD ["sh", "-c", "uvicorn backend.src.main:app --host 0.0.0.0 --port ${PORT}"]
