from app.domain.models.command import CommandDefinition, ExecutionResult
from app.infrastructure.process_runner import ProcessRunner


from abc import ABC, abstractmethod


class BaseCommand(ABC):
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