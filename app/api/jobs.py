"""Job management endpoints for async execution tracking."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from app.core.dependencies import JobManagerDep
from app.domain.models.job import Job
from app.schemas.common import APIResponse

router = APIRouter(prefix="/jobs", tags=["Jobs"])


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
