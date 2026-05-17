from app.infrastructure.commands.BaseCommand import BaseCommand
from app.domain.models.command import CommandDefinition, ExecutionResult, RunnerTypeEnum
from app.core.logging import get_logger

logger = get_logger(__name__)

class MakeCommand(BaseCommand):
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
            "MakeCommand executing",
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