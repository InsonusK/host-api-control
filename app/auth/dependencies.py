"""Authentication dependency stubs for FastAPI.

These placeholders ensure the API layer already depends on auth concepts,
so JWT/OAuth2/OIDC can be plugged in later without route changes.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, HTTPException, status

from app.auth.models import Permission, User


# ---------------------------------------------------------------------------
# Placeholder user resolver
# ---------------------------------------------------------------------------
async def _resolve_current_user() -> User:
    """Stub: always returns an anonymous admin user.

    FUTURE: This will validate JWT/OAuth2 tokens, query user database,
    and enforce account status checks.
    """
    from app.auth.models import ROLE_ADMIN

    return User(
        id="anonymous",
        username="anonymous",
        full_name="Anonymous User",
        roles=[ROLE_ADMIN],
    )


CurrentUserDep = Annotated[User, Depends(_resolve_current_user)]


# ---------------------------------------------------------------------------
# Permission dependency factory
# ---------------------------------------------------------------------------
def require_permission(permission: str) -> Any:
    """Return a FastAPI dependency that enforces a permission check.

    Usage:
        @router.post("/vm/start", dependencies=[Depends(require_permission("vm:start"))])
        async def start_vm(...):
            ...
    """
    perm = Permission(permission)

    async def _check_permission(user: CurrentUserDep) -> None:
        if not user.has_permission(perm):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permission: {perm.value}",
            )

    return Depends(_check_permission)
