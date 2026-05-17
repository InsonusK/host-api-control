"""Unit tests for the safe ProcessRunner."""

from __future__ import annotations

import pytest

from app.infrastructure.process_runner import ProcessRunner


@pytest.fixture
def runner() -> ProcessRunner:
    return ProcessRunner(timeout_seconds=5)


async def test_execute_echo(runner: ProcessRunner) -> None:
    """ProcessRunner should capture stdout from a simple echo command."""
    result = await runner.execute(["echo", "hello", "world"])
    assert result.success is True
    assert result.exit_code == 0
    assert "hello world" in result.stdout
    assert result.stderr == ""
    assert result.duration_ms >= 0


async def test_execute_failure(runner: ProcessRunner) -> None:
    """ProcessRunner should report failure for non-zero exit codes."""
    result = await runner.execute(["false"])
    assert result.success is False
    assert result.exit_code == 1


async def test_execute_timeout() -> None:
    """ProcessRunner should raise TimeoutError for long-running commands."""
    short_runner = ProcessRunner(timeout_seconds=1)
    with pytest.raises(TimeoutError):
        await short_runner.execute(["sleep", "10"])


async def test_execute_command_array(runner: ProcessRunner) -> None:
    """ProcessRunner should preserve exact command array in result."""
    cmd = ["echo", "test"]
    result = await runner.execute(cmd)
    assert result.command == cmd
