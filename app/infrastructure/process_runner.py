"""Safe asyncio subprocess wrapper with structured result capture.

SECURITY: This module NEVER uses shell=True.
All commands are executed via asyncio.create_subprocess_exec with argument arrays.
"""

from __future__ import annotations

import asyncio
import os
import time
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger
from app.domain.models.command import ExecutionResult, RunnerTypeEnum

logger = get_logger(__name__)


class ProcessRunner:
    """Execute commands safely using asyncio subprocess.

    Args:
        timeout_seconds: Maximum time to wait for process completion.
        max_output_bytes: Maximum bytes of stdout/stderr to capture.
    """

    def __init__(
        self,
        timeout_seconds: int | None = None,
        max_output_bytes: int | None = None,
    ) -> None:
        settings = get_settings()
        self.timeout = timeout_seconds or settings.command_timeout
        self.max_output = max_output_bytes or settings.max_command_output

    async def execute(
        self,
        command: list[str],
        *,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
        runner_type: RunnerTypeEnum = RunnerTypeEnum.MAKE,
    ) -> ExecutionResult:
        """Execute a command array and return structured result.

        Args:
            command: Argument array (e.g., ["make", "start-vm", "vm_name=vm1"]).
            cwd: Optional working directory.
            env: Optional additional environment variables.
            runner_type: Runner type for result metadata.

        Returns:
            ExecutionResult with stdout, stderr, exit code, and duration.

        Raises:
            asyncio.TimeoutError: If command exceeds timeout.
            OSError: If process cannot be started.
        """
        start = time.perf_counter()
        logger.info(
            "Executing command",
            extra={
                "command": command,
                "cwd": cwd,
                "timeout": self.timeout,
            },
        )

        merged_env: dict[str, str] | None = None
        if env:
            merged_env = {**os.environ, **env}

        try:
            proc = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=merged_env,
            )
        except OSError as exc:
            logger.error("Failed to start process", extra={"error": str(exc), "command": command})
            raise

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(), timeout=self.timeout
            )
        except asyncio.TimeoutError:
            logger.warning("Command timed out; killing process", extra={"command": command})
            proc.kill()
            await proc.wait()
            raise

        duration_ms = (time.perf_counter() - start) * 1000
        stdout = stdout_bytes.decode("utf-8", errors="replace")[: self.max_output]
        stderr = stderr_bytes.decode("utf-8", errors="replace")[: self.max_output]

        success = proc.returncode == 0
        log_level = "info" if success else "error"
        getattr(logger, log_level)(
            "Command finished",
            extra={
                "command": command,
                "exit_code": proc.returncode,
                "duration_ms": round(duration_ms, 2),
                "success": success,
            },
        )

        return ExecutionResult(
            success=success,
            exit_code=proc.returncode,
            stdout=stdout,
            stderr=stderr,
            duration_ms=round(duration_ms, 2),
            command=command,
            runner=runner_type,
        )

    async def execute_cancellable(
        self,
        command: list[str],
        *,
        cancel_event: asyncio.Event,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
        runner_type: RunnerTypeEnum = RunnerTypeEnum.MAKE,
    ) -> ExecutionResult:
        """Execute a command with optional cancellation via an asyncio.Event.

        Periodically checks the cancel_event and terminates the process if set.
        """
        start = time.perf_counter()
        merged_env: dict[str, str] | None = None
        if env:
            merged_env = {**os.environ, **env}

        proc = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
            env=merged_env,
        )

        # Concurrently read stdout/stderr while polling for cancellation
        stdout_chunks: list[bytes] = []
        stderr_chunks: list[bytes] = []

        async def _read_stream(stream: asyncio.StreamReader | None, chunks: list[bytes]) -> None:
            if stream is None:
                return
            while True:
                line = await stream.read(4096)
                if not line:
                    break
                chunks.append(line)

        stdout_task = asyncio.create_task(_read_stream(proc.stdout, stdout_chunks))
        stderr_task = asyncio.create_task(_read_stream(proc.stderr, stderr_chunks))

        try:
            while proc.returncode is None:
                try:
                    await asyncio.wait_for(proc.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    if cancel_event.is_set():
                        logger.warning("Cancellation requested; terminating process")
                        proc.terminate()
                        try:
                            await asyncio.wait_for(proc.wait(), timeout=5.0)
                        except asyncio.TimeoutError:
                            proc.kill()
                            await proc.wait()
                        stdout_task.cancel()
                        stderr_task.cancel()
                        duration_ms = (time.perf_counter() - start) * 1000
                        return ExecutionResult(
                            success=False,
                            exit_code=-1,
                            stdout=b"".join(stdout_chunks).decode("utf-8", errors="replace")[: self.max_output],
                            stderr=b"".join(stderr_chunks).decode("utf-8", errors="replace")[: self.max_output],
                            duration_ms=round(duration_ms, 2),
                            command=command,
                            runner=runner_type,
                            extra={"cancelled": True},
                        )
        except asyncio.CancelledError:
            proc.kill()
            await proc.wait()
            raise
        finally:
            if not stdout_task.done():
                stdout_task.cancel()
            if not stderr_task.done():
                stderr_task.cancel()

        duration_ms = (time.perf_counter() - start) * 1000
        stdout = b"".join(stdout_chunks).decode("utf-8", errors="replace")[: self.max_output]
        stderr = b"".join(stderr_chunks).decode("utf-8", errors="replace")[: self.max_output]

        return ExecutionResult(
            success=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=stdout,
            stderr=stderr,
            duration_ms=round(duration_ms, 2),
            command=command,
            runner=runner_type,
        )
