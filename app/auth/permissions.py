"""Permission mapping and helpers.

Maps infrastructure command keys to required permissions for future RBAC enforcement.
"""

from __future__ import annotations

from app.auth.models import Permission


# Map section names to base permission prefixes
SECTION_PERMISSION_MAP: dict[str, str] = {
    "VM_Control": "vm",
    "VPN_Control": "vpn",
    "Docker_Control": "docker",
    "Kubernetes_Control": "k8s",
}


def permission_for_command(section: str, group: str, method: str) -> Permission:
    """Derive a Permission enum value from command hierarchy.

    This is a heuristic for auto-permission assignment.
    Fine-grained control can be specified per-command in YAML later.
    """
    base = SECTION_PERMISSION_MAP.get(section, section.lower().replace("_", ":"))
    # Simplify method name to permission action
    action = method.lower().replace("_", ":")
    perm_str = f"{base}:{action}"
    # Try exact match; fall back to read permission
    try:
        return Permission(perm_str)
    except ValueError:
        # If no exact match, return a generic read permission for the section
        try:
            return Permission(f"{base}:read")
        except ValueError:
            return Permission.ADMIN
