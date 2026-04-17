"""
api/main.py
===========
FastAPI application entry point.

Run locally:
  cd chatbot_platform
  uvicorn api.main:app --reload --port 8000

The FastAPI server also serves the HTML/CSS/JS frontend as static files,
so a single port (8000) handles both the API and the dashboard UI.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from api.deps import set_embedder, set_memory
from api.routes.chat import router as chat_router
from api.routes.dashboard import router as dashboard_router
from api.routes.ingestion import router as ingestion_router
from api.routes.tenants import router as auth_router
from api.routes.tenants import tenant_router
from api.routes.widget import router as widget_router
from config.settings import get_settings
from core.memory import RedisMemory
from ingestion.embedder import Embedder

logger = logging.getLogger(__name__)
settings = get_settings()

# Resolve the frontend directory (sibling of chatbot_platform/)
_HERE = Path(__file__).resolve().parent          # chatbot_platform/api/
_FRONTEND = _HERE.parent.parent / "frontend"    # project_root/frontend/

# ---------------------------------------------------------------------------
# Rate limiter (shared across the app)
# ---------------------------------------------------------------------------

limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])


# ---------------------------------------------------------------------------
# Lifespan — startup / shutdown
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s [%s]", settings.APP_NAME, settings.APP_ENV)

    memory = RedisMemory()
    await memory.connect()
    set_memory(memory)
    logger.info("Redis connected: %s", settings.REDIS_URL)

    embedder = Embedder()
    set_embedder(embedder)
    logger.info("Embedder ready: model=%s dim=%d", settings.EMBEDDING_MODEL, settings.EMBEDDING_DIM)

    yield

    await memory.close()
    logger.info("Shutdown complete.")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="MUNTQ-CaaS API",
    description="Chatbot-as-a-Service — multi-tenant AI chatbot platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Logging
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)

# Rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Security headers middleware
# ---------------------------------------------------------------------------

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # Only add HSTS in production (not dev, since we use plain HTTP locally)
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


# ---------------------------------------------------------------------------
# API routers  (all under /api/*)
# ---------------------------------------------------------------------------

app.include_router(auth_router)
app.include_router(tenant_router)
app.include_router(chat_router)
app.include_router(ingestion_router)
app.include_router(dashboard_router)
app.include_router(widget_router)


# ---------------------------------------------------------------------------
# Static frontend  (served AFTER API routes so /api/* is never shadowed)
# ---------------------------------------------------------------------------

if _FRONTEND.exists():
    @app.get("/widget.js", include_in_schema=False)
    async def serve_widget():
        return FileResponse(
            _FRONTEND / "widget.js",
            media_type="application/javascript",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    async def serve_login():
        return FileResponse(_FRONTEND / "index.html")

    @app.get("/dashboard.html", include_in_schema=False)
    async def serve_dashboard():
        return FileResponse(_FRONTEND / "dashboard.html")

    app.mount("/css",    StaticFiles(directory=str(_FRONTEND / "css")),    name="css")
    app.mount("/js",     StaticFiles(directory=str(_FRONTEND / "js")),     name="js")

    if (_FRONTEND / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(_FRONTEND / "assets")), name="assets")

    logger.info("Frontend served from: %s", _FRONTEND)
else:
    logger.warning("Frontend directory not found at %s — UI will not be served.", _FRONTEND)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}
