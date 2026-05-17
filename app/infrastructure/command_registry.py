"""Command registry: loads, validates, and indexes infrastructure YAML definitions.

SECURITY:
- YAML is treated as trusted configuration (admin-controlled).
- Request inputs are UNTRUSTED and validated against YAML allowlists.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from app.core.logging import get_logger
from app.domain.models.command import CommandDefinition, CommandMap, HttpMethodEnum

logger = get_logger(__name__)


class CommandRegistry:
    """Registry of infrastructure commands loaded from YAML configuration.

    Provides fast lookup by fully-qualified key: ``section.group.method``.
    """

    def __init__(self, command_map: CommandMap) -> None:
        self._map = command_map
        self._index: dict[str, tuple[str, str, str]] = {}
        self._build_index()

    @classmethod
    def from_yaml(cls, path: str | Path) -> "CommandRegistry":
        """Load and validate a YAML configuration file.

        Args:
            path: Path to the infrastructure YAML file.

        Returns:
            Initialized CommandRegistry.

        Raises:
            FileNotFoundError: If YAML file does not exist.
            ValueError: If YAML schema is invalid.
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Configuration file not found: {path}")

        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("YAML root must be a mapping (Section -> Group -> Method)")

        parsed: CommandMap = {}
        for section, groups in raw.items():
            if not isinstance(groups, dict):
                raise ValueError(f"Section '{section}' must contain Group mappings")
            parsed[section] = {}
            for group, methods in groups.items():
                if not isinstance(methods, dict):
                    raise ValueError(f"Group '{group}' in section '{section}' must contain Method mappings")
                parsed[section][group] = {}
                for method, definition in methods.items():
                    try:
                        # Handle shorthand where definition might be a string (future flexibility)
                        if isinstance(definition, dict):
                            parsed[section][group][method] = CommandDefinition.model_validate(
                                definition
                            )
                        else:
                            raise ValueError(f"Method '{method}' definition must be a dict")
                    except ValidationError as exc:
                        raise ValueError(
                            f"Invalid definition for {section}.{group}.{method}: {exc}"
                        ) from exc

        logger.info("Loaded command registry", extra={"sections": len(parsed)})
        return cls(parsed)

    def _build_index(self) -> None:
        """Build flat lookup index for O(1) command retrieval."""
        for section, groups in self._map.items():
            for group, methods in groups.items():
                for method in methods:
                    key = f"{section}.{group}.{method}"
                    self._index[key] = (section, group, method)

    def get(self, section: str, group: str, method: str) -> CommandDefinition | None:
        """Retrieve a command definition by section, group, and method."""
        return self._map.get(section, {}).get(group, {}).get(method)

    def get_by_key(self, key: str) -> tuple[str, str, str, CommandDefinition] | None:
        """Retrieve command by fully-qualified dot-notation key.

        Returns:
            Tuple of (section, group, method, definition) or None.
        """
        parts = self._index.get(key)
        if not parts:
            return None
        section, group, method = parts
        definition = self.get(section, group, method)
        if definition is None:
            return None
        return section, group, method, definition

    def list_sections(self) -> list[str]:
        """Return all top-level sections."""
        return list(self._map.keys())

    def list_groups(self, section: str) -> list[str]:
        """Return all groups within a section."""
        return list(self._map.get(section, {}).keys())

    def list_methods(self, section: str, group: str) -> list[str]:
        """Return all methods within a group."""
        return list(self._map.get(section, {}).get(group, {}).keys())

    def all_commands(self) -> dict[str, CommandDefinition]:
        """Return flat dictionary of all commands keyed by ``section.group.method``."""
        result: dict[str, CommandDefinition] = {}
        for key, (section, group, method) in self._index.items():
            definition = self.get(section, group, method)
            if definition:
                result[key] = definition
        return result

    def validate_arguments(
        self, section: str, group: str, method: str, arguments: dict[str, str]
    ) -> dict[str, str]:
        """Validate user-provided arguments against YAML allowlist.

        SECURITY: This is the primary input validation gate.

        Args:
            section: Level-1 section name.
            group: Level-2 group name.
            method: Level-3 method name.
            arguments: User-provided arguments from request body.

        Returns:
            Validated arguments dictionary.

        Raises:
            ValueError: If arguments are invalid or disallowed.
        """
        definition = self.get(section, group, method)
        if definition is None:
            raise ValueError(f"Unknown command: {section}.{group}.{method}")

        allowed_args = definition.args
        validated: dict[str, str] = {}

        for key, value in arguments.items():
            if key not in allowed_args:
                raise ValueError(f"Unknown argument '{key}' for {section}.{group}.{method}")
            allowed_values = allowed_args[key]
            if value not in allowed_values:
                raise ValueError(
                    f"Invalid value '{value}' for argument '{key}'. "
                    f"Allowed: {allowed_values}"
                )
            validated[key] = value

        return validated
