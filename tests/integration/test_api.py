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
