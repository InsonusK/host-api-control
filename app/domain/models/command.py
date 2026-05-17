"""Strongly typed models for command definitions and execution results."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class HttpMethodEnum(str, Enum):
    """Supported HTTP methods for generated endpoints."""

    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"


class RunnerTypeEnum(str, Enum):
    """Supported execution runners."""

    MAKE = "make"
    # Future extensions:
    # SHELL = "shell"
    # SSH = "ssh"
    # ANSIBLE = "ansible"
    # DOCKER = "docker"
    # KUBERNETES = "kubernetes"
    # TERRAFORM = "terraform"
    # HTTP = "http"


class CommandDefinition(BaseModel):
    """Pydantic model representing a single Level-3 method definition from YAML."""

    type: HttpMethodEnum = Field(description="HTTP method for the generated endpoint")
    args: dict[str, list[str]] = Field(
        default_factory=dict, description="Allowed argument names and their permitted values"
    )
    make: str = Field(description="Make target to execute")
    runner: RunnerTypeEnum = Field(
        default=RunnerTypeEnum.MAKE, description="Execution runner type"
    )
    timeout: int | None = Field(
        default=None, ge=1, le=3600, description="Override command timeout in seconds"
    )
    permissions: list[str] = Field(
        default_factory=list, description="Required permissions (future RBAC)"
    )
    description: str | None = Field(default=None, description="Endpoint description")
    async_execution: bool = Field(
        default=False, description="Run asynchronously and return job ID"
    )
    audit_enabled: bool = Field(default=True, description="Enable audit logging for this command")
    working_directory: str | None = Field(
        default=None, description="Working directory for command execution"
    )
    environment_variables: dict[str, str] = Field(
        default_factory=dict, description="Additional env vars for execution"
    )

    @field_validator("args")
    @classmethod
    def _args_not_empty_lists(cls, value: dict[str, list[str]]) -> dict[str, list[str]]:
        """Ensure each argument defines at least one allowed value."""
        for arg_name, allowed in value.items():
            if not allowed:
                raise ValueError(f"Argument '{arg_name}' must define at least one allowed value")
        return value


class ExecutionResult(BaseModel):
    """Structured result of a command execution."""

    success: bool = Field(description="Whether the command exited with code 0")
    exit_code: int | None = Field(description="Process exit code")
    stdout: str = Field(default="", description="Captured standard output")
    stderr: str = Field(default="", description="Captured standard error")
    duration_ms: float = Field(description="Execution duration in milliseconds")
    command: list[str] = Field(description="Exact command array that was executed")
    runner: RunnerTypeEnum = Field(description="Runner that performed the execution")
    extra: dict[str, Any] = Field(
        default_factory=dict, description="Runner-specific extra metadata"
    )

    @property
    def output(self) -> str:
        """Return combined stdout + stderr for convenience."""
        return f"{self.stdout}\n{self.stderr}".strip()


# Type alias for the full parsed YAML structure:
# Section -> Group -> Method -> CommandDefinition
CommandMap = dict[str, dict[str, dict[str, CommandDefinition]]]
