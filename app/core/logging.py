"""Structured JSON logging configuration.

Provides request-correlated structured logging for production observability.
"""

from __future__ import annotations

import json
import logging
import sys
import uuid
from contextvars import ContextVar
from typing import Any

from app.core.config import Settings, get_settings

# Context-local request ID for correlation across async boundaries
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


class _JsonFormatter(logging.Formatter):
    """Custom JSON formatter for structured log output."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: dict[str, Any] = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None) or request_id_ctx.get(),
        }
        if hasattr(record, "extra") and isinstance(record.extra, dict):
            log_obj.update(record.extra)
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj, default=str)


def configure_logging(settings: Settings | None = None) -> None:
    """Configure root logger for structured JSON output."""
    if settings is None:
        settings = get_settings()

    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level)

    # Reduce noise from third-party libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.LoggerAdapter[Any]:
    """Return a logger adapter that injects request_id automatically."""
    logger = logging.getLogger(name)
    return logging.LoggerAdapter(logger, {"request_id": request_id_ctx.get()})


def set_request_id(request_id: str | None = None) -> str:
    """Set or generate a request ID in the current async context."""
    rid = request_id or str(uuid.uuid4())
    request_id_ctx.set(rid)
    return rid
