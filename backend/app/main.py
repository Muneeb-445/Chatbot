"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.errors import register_error_handlers
from app.api.middleware import register_request_middleware
from app.api.routers import auth, chat, conversations, documents, memories, notes, tasks
from app.core.config import PROJECT_ROOT, get_settings
from app.core.logging_config import configure_logging, log_event
from app.db.migrate import init_db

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

    register_request_middleware(application)
    register_error_handlers(application)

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
