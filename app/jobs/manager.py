"""Lightweight async job tracking with in-memory storage.

This is an abstraction layer; future implementations can swap in
Redis/PostgreSQL/Celery backends without changing API code.
"""

from __future__ import annotations

import uuid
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
        status: JobStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Job]:
        """List jobs with optional filtering."""
        ...


class InMemoryJobManager(JobManager):
    """In-memory job manager suitable for MVP and single-instance deployments."""

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}

    async def create(
        self, command_key: str, arguments: dict[str, str]
    ) -> Job:
        job = Job(
            job_id=str(uuid.uuid4()),
            command_key=command_key,
            arguments=arguments,
        )
        self._jobs[job.job_id] = job
        logger.info("Created job", extra={"job_id": job.job_id, "command_key": command_key})
        return job

    async def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    async def update(self, job: Job) -> None:
        self._jobs[job.job_id] = job
        logger.info(
            "Updated job",
            extra={"job_id": job.job_id, "status": job.status.value},
        )

    async def list_jobs(
        self,
        status: JobStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Job]:
        jobs = list(self._jobs.values())
        if status:
            jobs = [j for j in jobs if j.status == status]
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        return jobs[offset : offset + limit]
