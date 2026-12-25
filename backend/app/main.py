"""FastAPI application entry point."""

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import PROJECT_ROOT, get_settings
from app.database import init_db
from app.logging_config import (
    clear_log_context,
    configure_logging,
    log_event,
    sanitize_request_id,
    set_log_context,
)
from app.routers import auth, chat, conversations, documents, memories, notes, tasks

logger = logging.getLogger("chatbot")

FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables and validate startup configuration."""
    settings = get_settings()
    if settings.LLM_MODE == "groq" and not settings.GROQ_API_KEY.strip():
        raise RuntimeError(
            "LLM_MODE is set to 'groq', but GROQ_API_KEY is empty. "
            "Add your Groq API key to .env (or set LLM_MODE=mock) and restart."
        )
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.CHROMA_PATH).mkdir(parents=True, exist_ok=True)
    init_db()
    configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)
    log_event(
        logger,
        "info",
        "application_started",
        "Application started",
        llm_mode=settings.LLM_MODE,
        log_format=settings.LOG_FORMAT,
    )
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)
    application = FastAPI(
        title="AI Personal Assistant",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def request_logging_and_security(request: Request, call_next):
        request_id = sanitize_request_id(request.headers.get("X-Request-ID"))
        tokens = set_log_context(request_id=request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            log_event(
                logger,
                "error",
                "http_request_failed",
                "Unhandled HTTP request failure",
                method=request.method,
                path=request.url.path,
                duration_ms=duration_ms,
            )
            raise
        else:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            log_event(
                logger,
                "info",
                "http_request_completed",
                "HTTP request completed",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=duration_ms,
            )
        finally:
            clear_log_context(tokens)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Request-ID"] = request_id
        return response

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception(
            "Unhandled error",
            extra={
                "event": "http_unhandled_exception",
                "method": request.method,
                "path": request.url.path,
                "exception_type": type(exc).__name__,
            },
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Something went wrong on the server. Please try again."},
        )

    application.include_router(auth.router)
    application.include_router(chat.router)
    application.include_router(conversations.router)
    application.include_router(memories.router)
    application.include_router(notes.router)
    application.include_router(documents.router)
    application.include_router(tasks.router)

    @application.get("/api/health")
    def health():
        return {"status": "ok", "llm_mode": get_settings().LLM_MODE}

    if FRONTEND_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

        @application.get("/")
        def serve_index():
            return FileResponse(str(FRONTEND_DIR / "index.html"))

    return application


app = create_app()
