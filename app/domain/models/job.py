"""Job tracking models for async execution."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Possible states of an async job."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Job(BaseModel):
    """Represents an asynchronous infrastructure execution job."""

    job_id: str = Field(description="Unique job identifier (UUID)")
    status: JobStatus = Field(default=JobStatus.PENDING, description="Current job status")
    command_key: str = Field(description="Fully qualified command identifier (section.group.method)")
    arguments: dict[str, str] = Field(default_factory=dict, description="Arguments passed to the command")
    started_at: datetime | None = Field(default=None, description="When execution started")
    finished_at: datetime | None = Field(default=None, description="When execution finished")
    result: dict[str, Any] | None = Field(default=None, description="Serialized execution result")
    stdout: str = Field(default="", description="Captured stdout")
    stderr: str = Field(default="", description="Captured stderr")
    exit_code: int | None = Field(default=None, description="Process exit code")
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Execution metadata (duration, runner, etc.)"
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="When the job was created"
    )

    def mark_running(self) -> None:
        """Transition job to RUNNING state."""
        self.status = JobStatus.RUNNING
        self.started_at = datetime.now(timezone.utc)

    def mark_completed(self, result: dict[str, Any]) -> None:
        """Transition job to COMPLETED state."""
        self.status = JobStatus.COMPLETED
        self.finished_at = datetime.now(timezone.utc)
        self.result = result

    def mark_failed(self, error_message: str) -> None:
        """Transition job to FAILED state."""
        self.status = JobStatus.FAILED
        self.finished_at = datetime.now(timezone.utc)
        self.stderr = error_message

    def mark_cancelled(self) -> None:
        """Transition job to CANCELLED state."""
        self.status = JobStatus.CANCELLED
        self.finished_at = datetime.now(timezone.utc)
