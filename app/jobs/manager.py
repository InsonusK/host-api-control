"""Lightweight async job tracking with in-memory storage.

This is an abstraction layer; future implementations can swap in
Redis/PostgreSQL/Celery backends without changing API code.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.core.logging import get_logger
from app.domain.models.job import Job, JobStatus

logger = get_logger(__name__)


class JobManager(ABC):
    """Abstract interface for job persistence and retrieval."""

    @abstractmethod
    async def create(
        self, command_key: str, arguments: dict[str, str]
    ) -> Job:
        """Create a new pending job."""
        ...

    @abstractmethod
    async def get(self, job_id: str) -> Job | None:
        """Retrieve a job by ID."""
        ...

    @abstractmethod
    async def update(self, job: Job) -> None:
        """Persist updated job state."""
        ...

    @abstractmethod
    async def list_jobs(
        self,
        statuses: set[JobStatus] | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Job]:
        """List jobs with optional filtering by one or more statuses."""
        ...


