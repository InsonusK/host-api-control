"""Dynamic FastAPI route generation from YAML command definitions.

This module is the core of the YAML-driven API system.
It generates endpoints, request models, and OpenAPI documentation at runtime.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, create_model

from app.api.health import router as health_router
from app.api.jobs import router as jobs_router
from app.audit.logger import log_audit_event
from app.auth.dependencies import _resolve_current_user
from app.core.config import Settings, get_settings
from app.core.dependencies import get_job_manager
from app.core.logging import get_logger
from app.domain.models.command import CommandDefinition, HttpMethodEnum
from app.infrastructure.command_registry import CommandRegistry
from app.infrastructure.runner_factory import RunnerFactory
from app.jobs.manager import JobManager
from app.schemas.common import APIResponse

logger = get_logger(__name__)

# Registry singleton loaded at application startup
_registry: CommandRegistry | None = None


def set_registry(registry: CommandRegistry) -> None:
    """Set the global command registry (called during application startup)."""
    global _registry
    _registry = registry


def get_registry() -> CommandRegistry:
    """Return the global command registry."""
    if _registry is None:
        raise RuntimeError("CommandRegistry not initialized. Call set_registry() during startup.")
    return _registry


def _slugify(value: str) -> str:
    """Convert a CamelCase or snake_case identifier to kebab-case for URLs.

    Examples:
        VM_Control -> vm-control
        PowerControl -> power-control
        start_vm -> start-vm
    """
    # Insert hyphen between lowercase/digit and uppercase (e.g., PowerControl -> Power-Control)
    s1 = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", value)
    # Insert hyphen between consecutive uppercase and uppercase+lowercase (e.g., VMControl -> VM-Control)
    s2 = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1-\2", s1)
    return s2.lower().replace("_", "-")


def _make_literal_type(values: list[str]) -> Any:
    """Build a typing.Literal type from a list of string values."""
    import typing

    if len(values) == 1:
        return typing.Literal[values[0]]  # type: ignore[return-value]
    return typing.Literal[tuple(values)]  # type: ignore[return-value]


def _build_request_model(
    section: str,
    group: str,
    method: str,
    definition: CommandDefinition,
) -> type[BaseModel]:
    """Dynamically create a Pydantic request model for a command.

    Each argument becomes a field with Literal[str, ...] validation,
    producing automatic OpenAPI enum documentation.
    """
    fields: dict[str, tuple[Any, Any]] = {}

    for arg_name, allowed_values in definition.args.items():
        if not allowed_values:
            continue
        literal_type = _make_literal_type(allowed_values)
        fields[arg_name] = (
            literal_type,
            Field(..., description=f"Allowed values: {allowed_values}"),
        )

    model_name = f"{section}_{group}_{method}_Request"
    model_name = re.sub(r"[^A-Za-z0-9_]", "_", model_name)

    return create_model(
        model_name,
        __base__=BaseModel,
        **fields,  # type: ignore[arg-type]
    )


def _build_docstring(
    section: str, group: str, method: str, definition: CommandDefinition
) -> str:
    """Generate endpoint docstring for OpenAPI documentation."""
    lines = [
        f"Execute {method} in {group} / {section}.",
        "",
        f"**Runner:** `{definition.runner.value}`",
        f"**Make target:** `{definition.make}`",
        f"**HTTP method:** `{definition.type.value}`",
        "",
        "**Supported arguments:**",
    ]
    if definition.args:
        for arg_name, allowed in definition.args.items():
            lines.append(f"- `{arg_name}`: {allowed}")
    else:
        lines.append("_None_")
    if definition.description:
        lines.extend(["", f"**Description:** {definition.description}"])
    return "\n".join(lines)


async def _run_async_job(
    *,
    job_id: str,
    definition: CommandDefinition,
    validated_args: dict[str, str],
    command_key: str,
    request_id: str,
    user_id: str,
    job_manager: JobManager,
) -> None:
    """Background task for async job execution."""
    job = await job_manager.get(job_id)
    if job is None:
        return
    job.mark_running()
    await job_manager.update(job)

    runner = RunnerFactory.create(definition)
    try:
        result = await runner.execute(definition, validated_args)
        job.mark_completed(result.model_dump())
        job.stdout = result.stdout
        job.stderr = result.stderr
        job.exit_code = result.exit_code
        job.metadata = {
            "duration_ms": result.duration_ms,
            "command": result.command,
            "runner": result.runner.value,
        }
        log_audit_event(
            action=command_key,
            resource=command_key,
            details={"arguments": validated_args, "job_id": job_id, "async": True},
            success=result.success,
            actor=user_id,
            request_id=request_id,
        )
    except Exception as exc:
        job.mark_failed(str(exc))
        log_audit_event(
            action=command_key,
            resource=command_key,
            details={"arguments": validated_args, "job_id": job_id, "error": str(exc)},
            success=False,
            actor=user_id,
            request_id=request_id,
        )
    await job_manager.update(job)


def _build_endpoint_handler(
    section: str,
    group: str,
    method: str,
    definition: CommandDefinition,
    request_model: type[BaseModel],
    is_get: bool,
) -> Any:
    """Build an endpoint handler function for a command definition.

    The handler validates inputs, executes via the appropriate runner,
    and returns a structured APIResponse.
    """

    async def _handler(
        request: Request,
        payload: Any = (Depends(request_model) if is_get else Body(...)),
    ) -> APIResponse[dict[str, Any]]:
        rid: str = getattr(request.state, "request_id", "")
        arguments = payload.model_dump()

        registry = get_registry()
        try:
            validated = registry.validate_arguments(section, group, method, arguments)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        command_key = f"{section}.{group}.{method}"
        current_user = await _resolve_current_user()
        job_manager = get_job_manager()

        if definition.async_execution:
            job = await job_manager.create(command_key=command_key, arguments=validated)
            asyncio.create_task(
                _run_async_job(
                    job_id=job.job_id,
                    definition=definition,
                    validated_args=validated,
                    command_key=command_key,
                    request_id=rid,
                    user_id=current_user.id,
                    job_manager=job_manager,
                )
            )
            return APIResponse.ok(
                data={"job_id": job.job_id, "status": job.status.value},
                request_id=rid,
            )

        runner = RunnerFactory.create(definition)
        try:
            result = await runner.execute(definition, validated)
        except Exception as exc:
            log_audit_event(
                action=command_key,
                resource=command_key,
                details={"arguments": validated, "error": str(exc)},
                success=False,
                actor=current_user.id,
                request_id=rid,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Execution failed: {exc}",
            ) from exc

        log_audit_event(
            action=command_key,
            resource=command_key,
            details={
                "arguments": validated,
                "exit_code": result.exit_code,
                "duration_ms": result.duration_ms,
            },
            success=result.success,
            actor=current_user.id,
            request_id=rid,
        )

        return APIResponse.ok(
            data={
                "success": result.success,
                "exit_code": result.exit_code,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "duration_ms": result.duration_ms,
                "command": result.command,
            },
            request_id=rid,
        )

    # Fix annotations so FastAPI can introspect the signature
    _handler.__annotations__ = {
        "request": Request,
        "payload": request_model,
        "return": APIResponse[dict[str, Any]],
    }
    _handler.__name__ = f"handle_{section}_{group}_{method}"
    _handler.__qualname__ = _handler.__name__
    _handler.__doc__ = _build_docstring(section, group, method, definition)
    return _handler


def generate_router(
    registry: CommandRegistry,
    settings: Settings | None = None,
) -> APIRouter:
    """Generate an APIRouter with dynamically created endpoints from command registry.

    Args:
        registry: Loaded and validated command registry.
        settings: Optional settings for path prefix configuration.

    Returns:
        Configured APIRouter with all dynamic routes registered.
    """
    if settings is None:
        settings = get_settings()

    router = APIRouter(prefix="/api/v1")
    router.include_router(health_router)
    router.include_router(jobs_router)

    for section, groups in registry._map.items():
        tag = section.replace("_", " ")
        for group, methods in groups.items():
            for method, definition in methods.items():
                path = f"/{_slugify(section)}/{_slugify(group)}/{_slugify(method)}"
                request_model = _build_request_model(section, group, method, definition)
                is_get = definition.type == HttpMethodEnum.GET
                handler = _build_endpoint_handler(
                    section, group, method, definition, request_model, is_get
                )

                summary = f"{method} ({group})"
                description = _build_docstring(section, group, method, definition)

                route_kwargs = {
                    "summary": summary,
                    "description": description,
                    "tags": [tag],
                    "response_model": APIResponse[dict[str, Any]],
                }

                if definition.type == HttpMethodEnum.GET:
                    router.get(path, **route_kwargs)(handler)  # type: ignore[arg-type]
                elif definition.type == HttpMethodEnum.POST:
                    router.post(path, **route_kwargs)(handler)  # type: ignore[arg-type]
                elif definition.type == HttpMethodEnum.PUT:
                    router.put(path, **route_kwargs)(handler)  # type: ignore[arg-type]
                elif definition.type == HttpMethodEnum.DELETE:
                    router.delete(path, **route_kwargs)(handler)  # type: ignore[arg-type]

                logger.info(
                    "Registered dynamic route",
                    extra={
                        "path": path,
                        "method": definition.type.value,
                        "tag": tag,
                    },
                )

    return router
