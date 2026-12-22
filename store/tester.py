"""Tester accounts with full access for their role (demos, viva and QA): homeowner, architect or contractor.

Used by tools/create_tester.py. The password is typed by the person running the tool and stored only as a
PBKDF2 hash, like every other account.
"""
from __future__ import annotations

import time
from typing import Any, Dict

from . import accounts as A
from .db import connect

TESTER_PLAN = "homeowner_pro"
TESTER_PRODUCT = "tester_grant"
ROLE_PLAN = {"homeowner": "homeowner_pro", "architect": "professional", "contractor": "professional"}


def make_tester(email: str, password: str, name: str = "", days: int = 365, role: str = "homeowner") -> Dict[str, Any]:
    """Creates the account (or resets an existing one's password), sets the role, marks the email verified,
    lifts any suspension and gives the role's top plan for `days`. Architects and contractors also get an approved
    professional verification, so marketplace listings, bids, quotations and design reviews all work.
    Returns a summary (no secrets)."""
    role = (role or "homeowner").strip().lower()
    if role not in ROLE_PLAN:
        raise A.AuthError("Role must be homeowner, architect or contractor.")
    name = name or f"{role.title()} Tester"
    email = (email or "").strip().lower()
    if not A.EMAIL_RE.match(email):
        raise A.AuthError("Please enter a valid email address.")
    if len(password or "") < 10 or len(password) > 256:
        raise A.AuthError("Use a password of 10 to 256 characters.")
    now = time.time()
    with connect() as con:
        row = con.execute("SELECT id, role FROM users WHERE email=?", (email,)).fetchone()
        if row and row["role"] == "admin":
            raise A.AuthError("That email belongs to an administrator; use another email for the tester.", 409)
        if row:
            uid = int(row["id"])
            con.execute("UPDATE users SET pw_hash=?, role=?, name=? WHERE id=?",
                        (A._hash_password(password), role, name[:120], uid))
            created = False
        else:
            cur = con.execute("INSERT INTO users (email, name, role, pw_hash, created_at) VALUES (?,?,?,?,?)",
                              (email, name[:120], role, A._hash_password(password), now))
            uid = int(cur.lastrowid)
            created = True
        for sql, args in (("UPDATE users SET email_verified_at=? WHERE id=?", (now, uid)),
                          ("UPDATE users SET terms_accepted_at=?, terms_version=? WHERE id=?",
                           (now, A.TERMS_VERSION, uid))):
            try:
                con.execute(sql, args)
            except Exception:
                pass
        try:
            con.execute("UPDATE user_flags SET suspended=0, suspended_until=NULL, suspended_reason=NULL "
                        "WHERE user_id=?", (uid,))
        except Exception:
            pass
        con.execute("DELETE FROM sessions WHERE user_id=?", (uid,))     # old sign-ins end with the new password
        if role in ("architect", "contractor"):
            # an approved professional verification (valid for the same period), like a real verified pro
            con.execute("DELETE FROM verifications WHERE user_id=? AND kind=? AND status='approved'", (uid, role))
            con.execute("INSERT INTO verifications (id, user_id, kind, status, fields, submitted_at, decided_at, "
                        "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                        (f"vt{uid}{role[0]}{int(now)}", uid, role, "approved",
                         '{"note": "tester account (tools/create_tester.py)"}', now, now, now, now))
    from .plans import _tables
    _tables()
    end = now + int(days) * 86400
    with connect() as con:
        if con.execute("SELECT 1 AS x FROM pay_subscriptions WHERE user_id=?", (uid,)).fetchone():
            con.execute("UPDATE pay_subscriptions SET plan_code=?, product_id=?, status='active', "
                        "current_period_start=?, current_period_end=?, updated_at=? WHERE user_id=?",
                        (ROLE_PLAN[role], TESTER_PRODUCT, now, end, now, uid))
        else:
            con.execute("INSERT INTO pay_subscriptions(user_id, plan_code, product_id, status, current_period_start, "
                        "current_period_end, order_id, updated_at) VALUES(?,?,?,'active',?,?,0,?)",
                        (uid, ROLE_PLAN[role], TESTER_PRODUCT, now, end, now))
    try:
        from .websec import audit_event
        audit_event(None, "admin.tester_account", "", "user", uid,
                    details={"created": created, "role": role, "plan": ROLE_PLAN[role], "days": int(days)})
    except Exception:
        pass
    return {"user_id": uid, "email": email, "created": created, "role": role, "plan": ROLE_PLAN[role],
            "plan_until": time.strftime("%Y-%m-%d", time.localtime(end))}
