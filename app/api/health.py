"""Health check endpoints for Kubernetes-style liveness and readiness probes."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.common import APIResponse, HealthStatus

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", summary="Liveness probe")
async def liveness(request: Request) -> APIResponse[HealthStatus]:
    """Return liveness status.

    Kubernetes uses this to determine if the process should be restarted.
    """
    return APIResponse.ok(
        data=HealthStatus(status="alive"),
        request_id=getattr(request.state, "request_id", ""),
    )


@router.get("/ready", summary="Readiness probe")
async def readiness(request: Request) -> APIResponse[HealthStatus]:
    """Return readiness status.

    Kubernetes uses this to determine if the pod should receive traffic.
    Future: check database, config loading, external services.
    """
    return APIResponse.ok(
        data=HealthStatus(status="ready"),
        request_id=getattr(request.state, "request_id", ""),
    )
