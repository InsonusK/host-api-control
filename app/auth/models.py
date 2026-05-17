"""Authentication and authorization domain models.

This module defines the data structures required for JWT, RBAC,
multi-user support, and audit trails. It does NOT implement authentication.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Permission(str, Enum):
    """Granular permissions for infrastructure operations.

    Future RBAC will assign these to roles, and roles to users.
    """

    # VM Control
    VM_READ = "vm:read"
    VM_START = "vm:start"
    VM_STOP = "vm:stop"
    VM_RESTART = "vm:restart"
    VM_SNAPSHOT = "vm:snapshot"

    # Docker Control
    DOCKER_READ = "docker:read"
    DOCKER_COMPOSE_UP = "docker:compose_up"
    DOCKER_COMPOSE_DOWN = "docker:compose_down"
    DOCKER_BUILD = "docker:build"

    # VPN Control
    VPN_READ = "vpn:read"
    VPN_RELOAD_CLIENT = "vpn:reload_client"
    VPN_STATUS = "vpn:status"

    # Kubernetes Control
    K8S_READ = "k8s:read"
    K8S_DEPLOY = "k8s:deploy"
    K8S_ROLLBACK = "k8s:rollback"

    # Admin
    ADMIN = "admin"
    AUDIT_READ = "audit:read"
    JOB_READ = "job:read"


class Role(BaseModel):
    """Role definition containing a set of permissions."""

    name: str = Field(description="Unique role name")
    permissions: set[Permission] = Field(default_factory=set, description="Granted permissions")
    description: str | None = Field(default=None, description="Human-readable role description")


class User(BaseModel):
    """User model for future JWT / OAuth2 / OIDC integration.

    Designed to be compatible with standard OAuth2 claims and
    extensible for LDAP/Active Directory sync.
    """

    id: str = Field(description="Unique user identifier")
    username: str = Field(description="Login username")
    email: str | None = Field(default=None, description="Email address")
    full_name: str | None = Field(default=None, description="Display name")
    roles: list[Role] = Field(default_factory=list, description="Assigned roles")
    is_active: bool = Field(default=True, description="Whether account is active")
    created_at: datetime | None = Field(default=None, description="Account creation time")
    last_login: datetime | None = Field(default=None, description="Last successful login")
    extra: dict[str, Any] = Field(
        default_factory=dict, description="Provider-specific extra claims"
    )

    def has_permission(self, permission: Permission) -> bool:
        """Check if user has a specific permission directly or via roles."""
        for role in self.roles:
            if permission in role.permissions or Permission.ADMIN in role.permissions:
                return True
        return False

    def all_permissions(self) -> set[Permission]:
        """Return the union of all permissions across all roles."""
        perms: set[Permission] = set()
        for role in self.roles:
            perms.update(role.permissions)
        return perms


# Predefined roles for common use cases (future seeding)
ROLE_ADMIN = Role(
    name="admin",
    permissions={Permission.ADMIN},
    description="Full system access",
)

ROLE_OPERATOR = Role(
    name="operator",
    permissions={
        Permission.VM_READ,
        Permission.VM_START,
        Permission.VM_STOP,
        Permission.VM_RESTART,
        Permission.DOCKER_READ,
        Permission.DOCKER_COMPOSE_UP,
        Permission.DOCKER_COMPOSE_DOWN,
        Permission.VPN_READ,
        Permission.VPN_RELOAD_CLIENT,
        Permission.VPN_STATUS,
        Permission.JOB_READ,
    },
    description="Can perform routine infrastructure operations",
)

ROLE_VIEWER = Role(
    name="viewer",
    permissions={
        Permission.VM_READ,
        Permission.DOCKER_READ,
        Permission.VPN_READ,
        Permission.K8S_READ,
        Permission.JOB_READ,
    },
    description="Read-only access to infrastructure state",
)
