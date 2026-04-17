# ─────────────────────────────────────────────────────────────────────────────
# Stage 1: base Python image with dependencies
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# System deps for psycopg2, pgvector, and PDF extraction
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps first (layer cached unless requirements.txt changes)
COPY chatbot_platform/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2: API image
# ─────────────────────────────────────────────────────────────────────────────
FROM base AS api

COPY chatbot_platform/ ./chatbot_platform/
COPY alembic/ ./alembic/
COPY alembic.ini ./alembic.ini
# Frontend static files — served by FastAPI at runtime (no separate container needed)
COPY frontend/ ./frontend/

WORKDIR /app/chatbot_platform

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
