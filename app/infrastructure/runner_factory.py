"""Extensible RunnerFactory for creating command execution runners dynamically.

Architecture supports future runners (ssh, ansible, docker, kubernetes, terraform, http)
without modifying API generation code.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.core.logging import get_logger
from app.domain.models.command import CommandDefinition, ExecutionResult, RunnerTypeEnum
from app.infrastructure.process_runner import ProcessRunner

logger = get_logger(__name__)


class BaseRunner(ABC):
    """Abstract base class for all infrastructure command runners."""

    def __init__(self, process_runner: ProcessRunner) -> None:
        self._process_runner = process_runner

    @abstractmethod
    async def execute(
        self,
        command_definition: CommandDefinition,
        arguments: dict[str, str],
    ) -> ExecutionResult:
        """Execute a command with validated arguments.

        Args:
            command_definition: Parsed command definition from YAML.
            arguments: Validated user-supplied arguments.

        Returns:
            Structured execution result.
        """
        ...


class MakeRunner(BaseRunner):
    """Runner that executes make targets safely.

    Builds argument arrays like:
        ["make", "start-vm", "vm_name=vm1"]

    NEVER uses shell=True.
    """

    async def execute(
        self,
        command_definition: CommandDefinition,
        arguments: dict[str, str],
    ) -> ExecutionResult:
        from app.core.config import get_settings

        settings = get_settings()
        cmd: list[str] = ["make", "-f", settings.makefile_path, command_definition.make]

        for key, value in arguments.items():
            # Validate before inclusion
            from app.core.security import validate_make_arguments

            validate_make_arguments({key: value})
            cmd.append(f"{key}={value}")

        logger.info(
            "MakeRunner executing",
            extra={
                "make_target": command_definition.make,
                "arguments": arguments,
                "command_array": cmd,
            },
        )

        return await self._process_runner.execute(
            cmd,
            cwd=command_definition.working_directory,
            env=command_definition.environment_variables or None,
            runner_type=RunnerTypeEnum.MAKE,
        )


class RunnerFactory:
    """Factory for creating runner instances by type."""

    _runners: dict[RunnerTypeEnum, type[BaseRunner]] = {
        RunnerTypeEnum.MAKE: MakeRunner,
    }

    @classmethod
    def register(cls, runner_type: RunnerTypeEnum, runner_class: type[BaseRunner]) -> None:
        """Register a new runner type dynamically.

        This is the primary extension point for future runners.
        """
        cls._runners[runner_type] = runner_class
        logger.info("Registered runner", extra={"runner_type": runner_type.value})

    @classmethod
    def create(cls, command_definition: CommandDefinition) -> BaseRunner:
        """Create a runner instance for the given command definition."""
        runner_class = cls._runners.get(command_definition.runner)
        if runner_class is None:
            raise ValueError(
                f"Unsupported runner type: {command_definition.runner.value}. "
                f"Supported: {list(cls._runners.keys())}"
            )
        return runner_class(ProcessRunner(timeout_seconds=command_definition.timeout))
