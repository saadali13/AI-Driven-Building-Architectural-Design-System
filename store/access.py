"""Website 1, Phase 3: central server-side role, verification, and admin-scope guard.

One helper ``require(user, roles=..., verified=..., admin_scope=...)`` enforces:
- Authentication (401 when missing and ``allow_guest=False``)
- Role membership (403 when ``user['role']`` is not in ``roles``)
- Professional verification (403 when ``verified=True`` for architect/contractor without an approved verification)
- Admin scope (403 when an admin lacks any of ``admin_scope``; ``super_admin`` / ``super`` satisfies all scopes)
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Optional, Tuple, Union

from .db import connect


class AccessError(Exception):
    def __init__(self, status: int, error: str, **extra: Any):
        super().__init__(error)
        self.status = status
        self.error = error
        self.extra = extra


_SCOPE_ALIASES = {"super": "super_admin"}


def _normalize_scope(scope: str) -> str:
    s = str(scope or "").strip()
    return _SCOPE_ALIASES.get(s, s)


def is_verified_professional(user_id: int, role: Optional[str] = None, con=None) -> bool:
    """True when ``user_id`` has an approved verification matching ``role`` (or any pro kind if None)."""
    def _check(c) -> bool:
        if role in ("architect", "contractor"):
            r = c.execute(
                "SELECT 1 FROM verifications WHERE user_id=? AND kind=? AND status='approved' LIMIT 1",
                (int(user_id), role),
            ).fetchone()
        else:
            r = c.execute(
                "SELECT 1 FROM verifications WHERE user_id=? AND status='approved' LIMIT 1",
                (int(user_id),),
            ).fetchone()
        return r is not None

    if con is not None:
        return _check(con)
    with connect() as c:
        return _check(c)


def require(
    user: Optional[Dict[str, Any]],
    *,
    roles: Optional[Union[str, Iterable[str]]] = None,
    verified: bool = False,
    admin_scope: Optional[Union[str, Iterable[str]]] = None,
    allow_guest: bool = False,
) -> str:
    """Enforce role, professional verification, and admin scope on any route.

    Returns the matched admin scope (when ``admin_scope`` is checked) or ``'ok'``.
    Raises ``AccessError`` with HTTP 401 or 403 on failure.
    """
    if not user:
        if allow_guest:
            return "guest"
        raise AccessError(401, "Please log in to continue.", auth_required=True)

    user_role = str(user.get("role") or "")

    if roles is not None:
        allowed = {roles} if isinstance(roles, str) else set(roles)
        if user_role not in allowed:
            raise AccessError(
                403,
                "Your account role does not have permission for this action.",
                required_roles=sorted(allowed),
            )

    if verified and user_role in ("architect", "contractor"):
        if not is_verified_professional(int(user["id"]), user_role):
            raise AccessError(
                403,
                "Only verified professionals can perform this action. Complete verification first.",
                verification_required=True,
            )

    if admin_scope is not None:
        if user_role != "admin":
            raise AccessError(
                403,
                "This area is for administrators.",
                required_scope=(admin_scope if isinstance(admin_scope, str) else next(iter(admin_scope), "")),
            )
        needed_raw = (admin_scope,) if isinstance(admin_scope, str) else tuple(admin_scope)
        needed = tuple(_normalize_scope(s) for s in needed_raw if s)
        user_scopes = {_normalize_scope(s) for s in (user.get("scopes") or ())}
        if "super_admin" in user_scopes:
            return "super_admin"
        for s in needed:
            if s in user_scopes:
                return s
        raise AccessError(
            403,
            "Your admin account does not have the permission for this.",
            required_scope=needed[0] if needed else "admin",
        )

    return "ok"
