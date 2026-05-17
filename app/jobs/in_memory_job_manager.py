from ..domain.models.job import Job, JobStatus
from .manager import JobManager, logger


import uuid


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
        statuses: set[JobStatus] | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Job]:
        jobs = list(self._jobs.values())
        if statuses:
            jobs = [j for j in jobs if j.status in statuses]
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        return jobs[offset : offset + limit]