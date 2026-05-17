"""FastAPI dependency providers for common cross-cutting concerns."""

from __future__ import annotations

import typing
from typing import Annotated

from app.jobs.in_memory_job_manager import InMemoryJobManager
from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.logging import get_logger, set_request_id
from app.jobs.manager import JobManager


# ---------------------------------------------------------------------------
# Singletons (suitable for MVP in-memory implementations)
# ---------------------------------------------------------------------------
_job_manager_instance: InMemoryJobManager | None = None


def get_job_manager() -> JobManager:
    """Return the global job manager instance."""
    global _job_manager_instance
    if _job_manager_instance is None:
        _job_manager_instance = InMemoryJobManager()
    return _job_manager_instance


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------
SettingsDep = Annotated[Settings, Depends(get_settings)]
JobManagerDep = Annotated[JobManager, Depends(get_job_manager)]


def get_request_logger(request: Request) -> typing.Any:
    """Return a logger bound with the current request id."""
    from app.core.logging import request_id_ctx

    rid = request.headers.get("x-request-id", "")
    if rid:
        request_id_ctx.set(rid)
    else:
        rid = set_request_id()
    request.state.request_id = rid
    return get_logger("api.request")


LoggerDep = Annotated[typing.Any, Depends(get_request_logger)]
