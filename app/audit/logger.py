"""Audit logging foundation for infrastructure actions.

Captures who did what, when, and with what result.
Future extensions can write to database, SIEM, or immutable log store.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)


class AuditEvent:
    """Represents a single auditable infrastructure action."""

    def __init__(
        self,
        *,
        action: str,
        actor: str | None,
        resource: str,
        details: dict[str, Any],
        success: bool,
        request_id: str,
        timestamp: datetime | None = None,
    ) -> None:
        self.action = action
        self.actor = actor
        self.resource = resource
        self.details = details
        self.success = success
        self.request_id = request_id
        self.timestamp = timestamp or datetime.now(timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_type": "audit",
            "action": self.action,
            "actor": self.actor,
            "resource": self.resource,
            "details": self.details,
            "success": self.success,
            "request_id": self.request_id,
            "timestamp": self.timestamp.isoformat(),
        }


def log_audit_event(
    *,
    action: str,
    resource: str,
    details: dict[str, Any] | None = None,
    success: bool = True,
    actor: str | None = None,
    request_id: str = "",
) -> None:
    """Emit an audit log entry.

    Args:
        action: The infrastructure action performed (e.g., "vm.start").
        resource: The resource affected (e.g., "vm1").
        details: Additional structured context.
        success: Whether the action succeeded.
        actor: User or service principal that performed the action.
        request_id: Correlation request ID.
    """
    event = AuditEvent(
        action=action,
        actor=actor,
        resource=resource,
        details=details or {},
        success=success,
        request_id=request_id,
    )
    logger.info("AUDIT", extra=event.to_dict())
