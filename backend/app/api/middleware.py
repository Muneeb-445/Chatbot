"""Request logging and security headers."""

import logging
import time

from fastapi import FastAPI, Request

from app.core.logging_config import (
    clear_log_context,
    log_event,
    sanitize_request_id,
    set_log_context,
)

logger = logging.getLogger("chatbot")


def register_request_middleware(application: FastAPI) -> None:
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
        if request.url.path.startswith("/static/"):
            # Revalidate so browsers never mix old and new JavaScript modules
            response.headers["Cache-Control"] = "no-cache"
        return response
