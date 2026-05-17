"""Extensible RunnerFactory for creating command execution runners dynamically.

Architecture supports future runners (ssh, ansible, docker, kubernetes, terraform, http)
without modifying API generation code.
"""

from __future__ import annotations

from typing import Any

from app.core.logging import get_logger
from app.domain.models.command import CommandDefinition, RunnerTypeEnum
from app.infrastructure.commands.BaseCommand import BaseCommand
from app.infrastructure.commands.MakeCommand import MakeCommand
from app.infrastructure.process_runner import ProcessRunner

logger = get_logger(__name__)


class RunnerFactory:
    """Factory for creating runner instances by type."""

    _runners: dict[RunnerTypeEnum, type[BaseCommand]] = {
        RunnerTypeEnum.MAKE: MakeCommand,
    }

    @classmethod
    def register(cls, runner_type: RunnerTypeEnum, runner_class: type[BaseCommand]) -> None:
        """Register a new runner type dynamically.

        This is the primary extension point for future runners.
        """
        cls._runners[runner_type] = runner_class
        logger.info("Registered runner", extra={"runner_type": runner_type.value})

    @classmethod
    def create(cls, command_definition: CommandDefinition) -> BaseCommand:
        """Create a runner instance for the given command definition."""
        runner_class = cls._runners.get(command_definition.runner)
        if runner_class is None:
            raise ValueError(
                f"Unsupported runner type: {command_definition.runner.value}. "
                f"Supported: {list(cls._runners.keys())}"
            )
        return runner_class(ProcessRunner(timeout_seconds=command_definition.timeout))
