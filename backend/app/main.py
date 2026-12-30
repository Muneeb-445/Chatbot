"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_error_handlers
from app.api.frontend import register_frontend
from app.api.middleware import register_request_middleware
from app.api.routers import (
    assistant,
    auth,
    chat,
    conversations,
    documents,
    health,
    memories,
    models,
    notes,
    tasks,
)
from app.core.config import get_settings
from app.core.logging_config import configure_logging, log_event
from app.db.migrate import init_db
from app.services import models as model_service

logger = logging.getLogger("chatbot")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables and validate startup configuration."""
    settings = get_settings()
    model_service.check_configuration()
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    init_db()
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
    configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT, settings.LOG_FILE)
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

    application.include_router(assistant.router)
    application.include_router(auth.router)
    application.include_router(chat.router)
    application.include_router(conversations.router)
    application.include_router(memories.router)
    application.include_router(models.router)
    application.include_router(notes.router)
    application.include_router(documents.router)
    application.include_router(tasks.router)
    application.include_router(health.router)

    register_frontend(application)

    return application


app = create_app()
