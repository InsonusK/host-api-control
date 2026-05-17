"""Security utilities and validation helpers.

This module provides safe execution helpers and input sanitization.
NO authentication logic lives here yet — see app/auth/ for auth foundation.
"""

from __future__ import annotations

import re
from typing import Final

# Allowed characters for shell-safe identifiers and arguments.
# Intentionally restrictive to prevent injection via make variable names.
_SAFE_IDENTIFIER_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9_-]+$")
_SAFE_MAKE_VALUE_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9_./:@\-]+$")


def is_safe_identifier(value: str) -> bool:
    """Return True if *value* is a restricted safe identifier string."""
    return bool(_SAFE_IDENTIFIER_RE.match(value))


def is_safe_make_value(value: str) -> bool:
    """Return True if *value* is safe to pass as a make variable assignment."""
    return bool(_SAFE_MAKE_VALUE_RE.match(value))


def validate_make_arguments(args: dict[str, str]) -> dict[str, str]:
    """Validate and return make-style arguments.

    Raises:
        ValueError: If any argument name or value contains unsafe characters.
    """
    for key, val in args.items():
        if not is_safe_identifier(key):
            raise ValueError(f"Unsafe make argument name: {key!r}")
        if not is_safe_make_value(val):
            raise ValueError(f"Unsafe make argument value: {val!r}")
    return args


def sanitize_log_argument(value: str, max_length: int = 256) -> str:
    """Sanitize a value for safe inclusion in logs (truncate, strip newlines)."""
    cleaned = value.replace("\n", " ").replace("\r", "").strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length] + "..."
    return cleaned
