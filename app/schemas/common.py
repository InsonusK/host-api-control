"""Common API DTOs used across all endpoints."""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorDetail(BaseModel):
    """Structured error detail for API consumers."""

    code: str = Field(description="Machine-readable error code")
    message: str = Field(description="Human-readable error message")
    field: str | None = Field(default=None, description="Field related to the error, if any")
    extra: dict[str, Any] | None = Field(default=None, description="Additional error context")


class APIResponse(BaseModel, Generic[T]):
    """Consistent envelope for all API responses."""

    success: bool = Field(description="Whether the request succeeded")
    data: T | None = Field(default=None, description="Response payload when successful")
    error: ErrorDetail | None = Field(default=None, description="Error details when unsuccessful")
    request_id: str = Field(default="", description="Correlation request ID")

    @classmethod
    def ok(cls, data: T, request_id: str = "") -> APIResponse[T]:
        """Create a successful response envelope."""
        return cls(success=True, data=data, error=None, request_id=request_id)

    @classmethod
    def fail(
        cls,
        *,
        code: str,
        message: str,
        field: str | None = None,
        extra: dict[str, Any] | None = None,
        request_id: str = "",
    ) -> APIResponse[Any]:
        """Create a failed response envelope."""
        detail = ErrorDetail(code=code, message=message, field=field, extra=extra)
        return cls(success=False, data=None, error=detail, request_id=request_id)


class HealthStatus(BaseModel):
    """Health check response payload."""

    status: str = Field(description="Overall health status")
    version: str = Field(default="1.0.0", description="Application version")
    environment: str = Field(default="development", description="Runtime environment")
