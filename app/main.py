"""FastAPI application entry point.

Implements:
- YAML-driven dynamic route generation
- Request logging and correlation ID middleware
- Global exception handlers
- Health endpoints
- OpenAPI/Swagger configuration
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.dynamic_routes import generate_router, set_registry
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, get_logger, request_id_ctx, set_request_id
from app.infrastructure.command_registry import CommandRegistry
from app.schemas.common import APIResponse

logger = get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware that logs every request with timing and correlation ID."""

    async def dispatch(self, request: Request, call_next: Any) -> Any:
        rid = request.headers.get("x-request-id", "")
        if not rid:
            rid = set_request_id()
        else:
            request_id_ctx.set(rid)
        request.state.request_id = rid

        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error(
                "Unhandled exception in request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "error": str(exc),
                },
            )
            raise
        duration_ms = (time.perf_counter() - start) * 1000

        logger.info(
            "Request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": getattr(response, "status_code", 0),
                "duration_ms": round(duration_ms, 3),
                "request_id": rid,
            },
        )
        response.headers["x-request-id"] = rid
        return response


def _build_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application."""
    if settings is None:
        settings = get_settings()

    configure_logging(settings)

    # Load registry and generate routes at import/construction time
    registry = CommandRegistry.from_yaml(settings.config_path)
    set_registry(registry)
    dynamic_router = generate_router(registry, settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        logger.info("Starting up", extra={"app_name": settings.app_name})
        logger.info(
            "Routes generated",
            extra={
                "sections": registry.list_sections(),
                "total_commands": len(registry.all_commands()),
            },
        )
        yield
        logger.info("Shutting down")

    app = FastAPI(
        title="Infrastructure Management API",
        description=(
            "Production-oriented infrastructure management backend. "
            "All endpoints are generated dynamically from YAML configuration. "
            "Supports VM, Docker, VPN, Kubernetes, and future infrastructure domains."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # CORS for Angular frontend
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(RequestLoggingMiddleware)

    # Global exception handlers
    from fastapi import HTTPException

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        rid = getattr(request.state, "request_id", "")
        errors = exc.errors()
        message = errors[0]["msg"] if errors else "Validation error"
        field = str(errors[0]["loc"][-1]) if errors and errors[0].get("loc") else None
        return JSONResponse(
            status_code=422,
            content=APIResponse.fail(
                code="VALIDATION_ERROR",
                message=message,
                field=field,
                extra={"errors": errors},
                request_id=rid,
            ).model_dump(mode="json"),
        )

    @app.exception_handler(HTTPException)
    async def _http_exception_handler(
        request: Request, exc: HTTPException
    ) -> JSONResponse:
        rid = getattr(request.state, "request_id", "")
        return JSONResponse(
            status_code=exc.status_code,
            content=APIResponse.fail(
                code="HTTP_ERROR",
                message=exc.detail,
                request_id=rid,
            ).model_dump(mode="json"),
        )

    @app.exception_handler(Exception)
    async def _catchall_handler(request: Request, exc: Exception) -> JSONResponse:
        rid = getattr(request.state, "request_id", "")
        logger.exception("Unhandled exception", extra={"request_id": rid})
        return JSONResponse(
            status_code=500,
            content=APIResponse.fail(
                code="INTERNAL_ERROR",
                message="An unexpected internal error occurred.",
                request_id=rid,
            ).model_dump(mode="json"),
        )

    app.include_router(dynamic_router)

    return app


# Application singleton (used by uvicorn)
app = _build_app()
