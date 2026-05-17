"""Integration tests for the FastAPI application."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_health_live(client: TestClient) -> None:
    """Liveness endpoint should return alive status."""
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["status"] == "alive"
    assert data["request_id"] != ""


def test_health_ready(client: TestClient) -> None:
    """Readiness endpoint should return ready status."""
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["status"] == "ready"


def test_vm_start_success(client: TestClient) -> None:
    """VM start endpoint should execute make target and return result."""
    response = client.post(
        "/api/v1/vm-control/power-control/start-vm",
        json={"vm_name": "vm1"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["success"] is True
    assert data["data"]["exit_code"] == 0
    assert "vm1" in data["data"]["stdout"]


def test_vm_start_invalid_value(client: TestClient) -> None:
    """VM start endpoint should reject disallowed argument values."""
    response = client.post(
        "/api/v1/vm-control/power-control/start-vm",
        json={"vm_name": "hacker-vm"},
    )
    # Pydantic Literal validation returns 422 for invalid enum values
    assert response.status_code == 422
    data = response.json()
    assert data["success"] is False
    assert "VALIDATION_ERROR" == data["error"]["code"]


def test_vm_start_unknown_arg(client: TestClient) -> None:
    """VM start endpoint should reject unknown arguments."""
    response = client.post(
        "/api/v1/vm-control/power-control/start-vm",
        json={"unknown_arg": "value"},
    )
    # Pydantic rejects extra fields (unknown arguments) with 422
    assert response.status_code == 422
    data = response.json()
    assert data["success"] is False


def test_vpn_status_get(client: TestClient) -> None:
    """VPN status GET endpoint should work with allowed query params."""
    response = client.get(
        "/api/v1/vpn-control/clients/status?client=all",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "connected" in data["data"]["stdout"]


def test_docker_compose_up_async(client: TestClient) -> None:
    """Docker compose-up should support async execution returning job ID."""
    response = client.post(
        "/api/v1/docker-control/container-lifecycle/compose-up",
        json={"project": "webapp"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "job_id" in data["data"]

    job_id = data["data"]["job_id"]
    # Query job status
    job_response = client.get(f"/api/v1/jobs/{job_id}")
    assert job_response.status_code == 200
    job_data = job_response.json()
    assert job_data["success"] is True
    assert job_data["data"]["command_key"] == "Docker_Control.ContainerLifecycle.compose_up"


def test_openapi_docs(client: TestClient) -> None:
    """Swagger UI and OpenAPI JSON should be accessible."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    assert spec["info"]["title"] == "Infrastructure Management API"
    # Verify dynamic routes exist in OpenAPI spec
    paths = list(spec["paths"].keys())
    assert "/api/v1/vm-control/power-control/start-vm" in paths
    assert "/api/v1/vm-control/power-control/stop-vm" in paths


# ---------------------------------------------------------------------------
# Job list endpoint tests
# ---------------------------------------------------------------------------

@pytest.fixture
def job_manager():
    """Provide access to the in-memory job manager singleton for test seeding."""
    from app.core.dependencies import get_job_manager
    return get_job_manager()


async def _seed_jobs(job_manager):
    """Create a mix of jobs with different statuses for list filtering tests."""
    # Clear any existing jobs from previous tests (singleton shared across tests)
    job_manager._jobs.clear()

    # Create jobs directly to control their statuses
    from app.domain.models.job import Job, JobStatus
    import uuid

    jobs = [
        Job(job_id=str(uuid.uuid4()), command_key="test.1", status=JobStatus.COMPLETED),
        Job(job_id=str(uuid.uuid4()), command_key="test.2", status=JobStatus.COMPLETED),
        Job(job_id=str(uuid.uuid4()), command_key="test.3", status=JobStatus.FAILED),
        Job(job_id=str(uuid.uuid4()), command_key="test.4", status=JobStatus.PENDING),
        Job(job_id=str(uuid.uuid4()), command_key="test.5", status=JobStatus.RUNNING),
    ]
    for job in jobs:
        await job_manager.update(job)
    return jobs


def test_list_jobs_no_filter(client: TestClient, job_manager) -> None:
    """List jobs without filter should return all jobs."""
    import asyncio
    asyncio.run(_seed_jobs(job_manager))

    response = client.get("/api/v1/jobs")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["data"]) == 5


def test_list_jobs_single_status_filter(client: TestClient, job_manager) -> None:
    """List jobs filtered by a single status."""
    import asyncio
    asyncio.run(_seed_jobs(job_manager))

    response = client.get("/api/v1/jobs?status=completed")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["data"]) == 2
    for job in data["data"]:
        assert job["status"] == "completed"


def test_list_jobs_multiple_status_filter(client: TestClient, job_manager) -> None:
    """List jobs filtered by multiple statuses separated by pipe character."""
    import asyncio
    asyncio.run(_seed_jobs(job_manager))

    response = client.get("/api/v1/jobs?status=completed|failed")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["data"]) == 3
    statuses = {job["status"] for job in data["data"]}
    assert statuses == {"completed", "failed"}


def test_list_jobs_three_status_filter(client: TestClient, job_manager) -> None:
    """List jobs filtered by three statuses using pipe separator."""
    import asyncio
    asyncio.run(_seed_jobs(job_manager))

    response = client.get("/api/v1/jobs?status=pending|running|failed")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["data"]) == 3
    statuses = {job["status"] for job in data["data"]}
    assert statuses == {"pending", "running", "failed"}


def test_list_jobs_invalid_status(client: TestClient) -> None:
    """List jobs with invalid status value should return 422."""
    response = client.get("/api/v1/jobs?status=completed|hacker")
    assert response.status_code == 422
    data = response.json()
    assert data["success"] is False
    assert "Invalid status value" in data["error"]["message"]


def test_list_jobs_pagination(client: TestClient, job_manager) -> None:
    """List jobs with limit and offset should paginate correctly."""
    import asyncio
    asyncio.run(_seed_jobs(job_manager))

    response = client.get("/api/v1/jobs?limit=2&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert len(data["data"]) == 2

    response = client.get("/api/v1/jobs?limit=2&offset=2")
    assert response.status_code == 200
    data = response.json()
    assert len(data["data"]) == 2

    response = client.get("/api/v1/jobs?limit=2&offset=4")
    assert response.status_code == 200
    data = response.json()
    assert len(data["data"]) == 1
