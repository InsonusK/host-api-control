"""Job management endpoints for async execution tracking."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from starlette import status as http_status

from app.core.dependencies import JobManagerDep
from app.domain.models.job import Job, JobStatus
from app.schemas.common import APIResponse

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def _parse_status_filter(status_query: str | None = None) -> set[JobStatus] | None:
    """Parse a pipe-separated status query parameter into a set of JobStatus values.

    Examples:
        ?status=completed|failed -> {JobStatus.COMPLETED, JobStatus.FAILED}
        ?status=pending -> {JobStatus.PENDING}
        ?status= -> None (no filter)
    """
    if not status_query:
        return None
    parts = [part.strip() for part in status_query.split("|") if part.strip()]
    if not parts:
        return None
    statuses: set[JobStatus] = set()
    for part in parts:
        try:
            statuses.add(JobStatus(part.lower()))
        except ValueError as exc:
            allowed = ", ".join(s.value for s in JobStatus)
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid status value '{part}'. Allowed: {allowed}",
            ) from exc
    return statuses


@router.get("", summary="List all jobs")
async def list_jobs(
    request: Request,
    job_manager: JobManagerDep,
    status: str | None = Query(
        default=None,
        description="Filter by job status. Supports multiple values separated by '|' (e.g., completed|failed).",
        examples=["completed", "completed|failed", "pending|running"],
    ),
    limit: int = Query(default=100, ge=1, le=1000, description="Maximum number of jobs to return"),
    offset: int = Query(default=0, ge=0, description="Number of jobs to skip"),
) -> APIResponse[list[Job]]:
    """Retrieve a paginated list of jobs with optional status filtering.

    Use the `status` query parameter to filter by one or more job statuses.
    Multiple statuses can be provided separated by a pipe character `|`.
    """
    statuses = _parse_status_filter(status)
    jobs = await job_manager.list_jobs(statuses=statuses, limit=limit, offset=offset)
    return APIResponse.ok(
        data=jobs,
        request_id=getattr(request.state, "request_id", ""),
    )


@router.get("/{job_id}", summary="Get job status and result")
async def get_job(
    job_id: str,
    request: Request,
    job_manager: JobManagerDep,
) -> APIResponse[Job]:
    """Retrieve the current state and result of an asynchronous job."""
    job = await job_manager.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} not found",
        )
    return APIResponse.ok(
        data=job,
        request_id=getattr(request.state, "request_id", ""),
    )
