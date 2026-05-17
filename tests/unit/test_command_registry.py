"""Unit tests for CommandRegistry YAML loading and validation."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.infrastructure.command_registry import CommandRegistry


def test_load_valid_yaml(tmp_path: Path) -> None:
    """Registry should load a valid YAML configuration."""
    data = {
        "VM_Control": {
            "PowerControl": {
                "start_vm": {
                    "type": "POST",
                    "args": {"vm_name": ["vm1", "vm2"]},
                    "make": "start-vm",
                }
            }
        }
    }
    path = tmp_path / "infra.yaml"
    path.write_text(yaml.safe_dump(data))

    registry = CommandRegistry.from_yaml(path)
    definition = registry.get("VM_Control", "PowerControl", "start_vm")
    assert definition is not None
    assert definition.make == "start-vm"
    assert definition.args["vm_name"] == ["vm1", "vm2"]


def test_missing_file() -> None:
    """Registry should raise FileNotFoundError for missing config."""
    with pytest.raises(FileNotFoundError):
        CommandRegistry.from_yaml("/nonexistent/path.yaml")


def test_validate_arguments_success(tmp_path: Path) -> None:
    """Registry should validate allowed argument values."""
    data = {
        "Docker_Control": {
            "ContainerLifecycle": {
                "compose_up": {
                    "type": "POST",
                    "args": {"project": ["webapp"]},
                    "make": "compose-up",
                }
            }
        }
    }
    path = tmp_path / "infra.yaml"
    path.write_text(yaml.safe_dump(data))

    registry = CommandRegistry.from_yaml(path)
    validated = registry.validate_arguments(
        "Docker_Control", "ContainerLifecycle", "compose_up", {"project": "webapp"}
    )
    assert validated == {"project": "webapp"}


def test_validate_arguments_unknown_arg(tmp_path: Path) -> None:
    """Registry should reject unknown arguments."""
    data = {
        "Docker_Control": {
            "ContainerLifecycle": {
                "compose_up": {
                    "type": "POST",
                    "args": {"project": ["webapp"]},
                    "make": "compose-up",
                }
            }
        }
    }
    path = tmp_path / "infra.yaml"
    path.write_text(yaml.safe_dump(data))

    registry = CommandRegistry.from_yaml(path)
    with pytest.raises(ValueError, match="Unknown argument"):
        registry.validate_arguments(
            "Docker_Control", "ContainerLifecycle", "compose_up", {"unknown": "x"}
        )


def test_validate_arguments_disallowed_value(tmp_path: Path) -> None:
    """Registry should reject disallowed argument values."""
    data = {
        "Docker_Control": {
            "ContainerLifecycle": {
                "compose_up": {
                    "type": "POST",
                    "args": {"project": ["webapp"]},
                    "make": "compose-up",
                }
            }
        }
    }
    path = tmp_path / "infra.yaml"
    path.write_text(yaml.safe_dump(data))

    registry = CommandRegistry.from_yaml(path)
    with pytest.raises(ValueError, match="Invalid value"):
        registry.validate_arguments(
            "Docker_Control", "ContainerLifecycle", "compose_up", {"project": "hacker"}
        )
