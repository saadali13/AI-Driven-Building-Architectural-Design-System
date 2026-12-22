"""Administrator API (Batch 1): dashboard, users, roles & scopes, projects & jobs, audit log, settings, approvals.

Every endpoint lives under /api/admin/ and needs a signed-in admin with the right scope. Every write needs a
reason (5-500 characters) and is written to the audit log, as are privacy-sensitive reads (opening a design).
High-impact actions (granting super_admin, anonymising an account) become a pending change that a second admin
must approve.

`handle()` is transport-free so it can be tested without the HTTP server:
    status, body, content_type = handle(method, path, query, payload, user, ip)
"""
from __future__ import annotations

import csv
import datetime as _dt
import io
import json
import os
import re
import secrets
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import accounts, db, settings
from .accounts import ADMIN_SCOPES
from .db import connect

Response = Tuple[int, Any, str]
JSON = "application/json"

SCOPE_INFO = {
    "super_admin": "Everything, including admin scopes, system settings and AI keys.",
    "user_manager": "Suspend, sign out, reset quotas and change non-admin roles.",
    "verifier": "Review architect and contractor verification applications.",
    "moderator": "Hide or restore projects, moderate the marketplace and reported messages.",
    "support": "Handle disputes and complaints.",
    "finance": "Payments, refunds, payouts and reconciliation.",
    "data_steward": "Templates, datasets, building regulations and cost configuration.",
    "analyst": "Read analytics and generate reports.",
}
PLATFORM_ROLES = ("homeowner", "architect", "contractor", "admin")
CAPABILITIES = [
    ("create_designs", "Create designs from a prompt, form or interview", ("homeowner", "admin")),
    ("own_projects", "View and edit own projects and versions", ("homeowner", "architect", "contractor", "admin")),
    ("cost_estimate", "See PKR cost estimates and BOQ", ("homeowner", "architect", "contractor", "admin")),
    ("review_shared", "Review projects shared with them", ("architect", "admin")),
    ("material_labour", "Material and labour estimates", ("contractor", "admin")),
    ("list_services", "List services in the marketplace", ("architect", "contractor")),
    ("admin_console", "Use the administrator console", ("admin",)),
]
USER_ROLES_SETTABLE = ("homeowner", "architect", "contractor", "admin")
SUSPEND_DURATIONS = {"24h": 86400, "7d": 7 * 86400, "30d": 30 * 86400, "indefinite": None}


class ApiError(Exception):
    def __init__(self, status: int, error: str, **extra):
        super().__init__(error)
        self.status, self.error, self.extra = status, error, extra


# ----------------------------------------------------------------------------------------------- helpers
def _now() -> float:
    return time.time()


def _day(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).strftime("%Y-%m-%d")


def _scopes(user: Dict[str, Any]) -> List[str]:
    return list(user.get("scopes") or []) if user and user.get("role") == "admin" else []


def _has(user: Dict[str, Any], scope: Optional[str]) -> bool:
    sc = _scopes(user)
    return scope is None or "super_admin" in sc or scope in sc


def _need(user: Dict[str, Any], *any_of: str) -> str:
    """The scope used for this action (for the audit log); raises 403 when the admin has none of them."""
    from .access import AccessError, require
    try:
        return require(user, roles="admin", admin_scope=any_of)
    except AccessError as e:
        raise ApiError(e.status, e.error, **e.extra)


def _reason(payload: Dict[str, Any]) -> str:
    r = str(payload.get("reason") or "").strip()
    if not 5 <= len(r) <= 500:
        raise ApiError(422, "Please give a reason (5 to 500 characters).",
                       field_errors={"reason": "5 to 500 characters"})
    return r


def _int(v: Any, name: str) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        raise ApiError(422, f"{name} is required.", field_errors={name: "required"})


def _page(query: Dict[str, str]) -> Tuple[int, int]:
    try:
        page = max(1, int(query.get("page") or 1))
    except ValueError:
        page = 1
    try:
        size = min(200, max(1, int(query.get("page_size") or 25)))
    except ValueError:
        size = 25
    return page, size


def _paginate(items: List[Any], query: Dict[str, str]) -> Dict[str, Any]:
    page, size = _page(query)
    return {"items": items[(page - 1) * size: page * size], "page": page, "page_size": size, "total": len(items)}


def mask_email(email: str) -> str:
    if "@" not in (email or ""):
        return email or ""
    name, dom = email.split("@", 1)
    return (name[:1] + "***@" + dom) if name else "***@" + dom


def audit(actor: Optional[Dict[str, Any]], action: str, target_type: str = "", target_id: Any = "",
          reason: str = "", scope: str = "", result: str = "success", details: Optional[Dict[str, Any]] = None,
          ip: str = "") -> None:
    ip_masked = ".".join(ip.split(".")[:3] + ["x"]) if ip.count(".") == 3 else (ip[:12] + "…" if ip else "")
    from .websec import redact          # never a password, token, code, key or prompt in the log
    details = redact(details or {})
    with connect() as con:
        con.execute("INSERT INTO audit_log (at, actor_id, actor_email, scope, action, target_type, target_id, reason,"
                    " result, details, ip) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (_now(), (actor or {}).get("id"), (actor or {}).get("email", ""), scope, action, target_type,
                     str(target_id), reason, result, json.dumps(details or {}, default=str), ip_masked))


def _user_row(con, user_id: int):
    row = con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        raise ApiError(404, "User not found.")
    return row


def _flags_upsert(con, user_id: int, **fields) -> None:
    cols = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    upd = ", ".join(f"{k}=excluded.{k}" for k in fields)
    con.execute(f"INSERT INTO user_flags (user_id, {cols}) VALUES (?, {marks}) "
                f"ON CONFLICT(user_id) DO UPDATE SET {upd}", (user_id, *fields.values()))


def _super_admin_ids(con) -> List[int]:
    out = []
    for r in con.execute("SELECT u.id, u.role, f.scopes FROM users u LEFT JOIN user_flags f ON f.user_id=u.id "
                         "WHERE u.role='admin'").fetchall():
        if "super_admin" in accounts.scopes_of("admin", r):
            fl = con.execute("SELECT * FROM user_flags WHERE user_id=?", (r["id"],)).fetchone()
            if not accounts.is_suspended(fl):
                out.append(int(r["id"]))
    return out


# ----------------------------------------------------------------------------------------------- overview
def _db_probe() -> Tuple[bool, float]:
    t0 = time.time()
    try:
        with connect() as con:
            con.execute("SELECT 1 AS ok").fetchone()
        return True, round((time.time() - t0) * 1000, 1)
    except Exception:
        return False, round((time.time() - t0) * 1000, 1)


def overview(user, query, payload, ip) -> Response:
    _need(user, *ADMIN_SCOPES)
    now = _now()
    d7, d30 = now - 7 * 86400, now - 30 * 86400
    today = _day(now)
    with connect() as con:
        users = con.execute("SELECT u.id, u.email, u.role, u.created_at, f.suspended, f.suspended_until, f.last_seen_at "
                            "FROM users u LEFT JOIN user_flags f ON f.user_id=u.id").fetchall()
        vers = con.execute("SELECT v.status, v.created_at, p.owner_id FROM versions v LEFT JOIN projects p "
                           "ON p.root_id=v.root_id WHERE v.created_at >= ?", (d30,)).fetchall()
        jobs = con.execute("SELECT status, created_at, updated_at FROM jobs WHERE created_at >= ?", (d30,)).fetchall()
        queued = con.execute("SELECT COUNT(*) AS n FROM jobs WHERE status='queued'").fetchone()["n"]
        running = con.execute("SELECT COUNT(*) AS n FROM jobs WHERE status='running'").fetchone()["n"]
        pend = con.execute("SELECT COUNT(*) AS n FROM pending_changes WHERE status='pending'").fetchone()["n"]
        quota_hits = con.execute("SELECT COUNT(*) AS n FROM usage WHERE day=? AND designs >= ?",
                                 (today, accounts.daily_limit())).fetchone()["n"]
    # real users only: test / demo / QA accounts (and their designs) are left out of the dashboard figures
    from .purge import is_test_email, hide_test_accounts
    test_ids = {u["id"] for u in users if u["role"] != "admin" and is_test_email(u["email"])} \
        if hide_test_accounts() else set()
    users = [u for u in users if u["id"] not in test_ids]
    vers = [v for v in vers if v["owner_id"] not in test_ids]
    by_role = {r: 0 for r in PLATFORM_ROLES}
    suspended = active7 = new7 = 0
    for u in users:
        by_role[u["role"]] = by_role.get(u["role"], 0) + 1
        if u["suspended"] and (u["suspended_until"] is None or float(u["suspended_until"]) > now):
            suspended += 1
        if u["last_seen_at"] and float(u["last_seen_at"]) >= d7:
            active7 += 1
        if float(u["created_at"]) >= d7:
            new7 += 1
    designs_today = sum(1 for v in vers if _day(float(v["created_at"])) == today)
    designs_7 = sum(1 for v in vers if float(v["created_at"]) >= d7)
    pass_30 = sum(1 for v in vers if str(v["status"]).upper() == "PASS")
    done = [j for j in jobs if j["status"] == "completed"]
    avg_s = round(sum(float(j["updated_at"]) - float(j["created_at"]) for j in done) / len(done), 1) if done else None
    failed_24h = sum(1 for j in jobs if j["status"] == "failed" and float(j["updated_at"]) >= now - 86400)
    series = []
    for i in range(29, -1, -1):
        day = _day(now - i * 86400)
        series.append({"day": day,
                       "designs": sum(1 for v in vers if _day(float(v["created_at"])) == day),
                       "pass": sum(1 for v in vers if _day(float(v["created_at"])) == day
                                   and str(v["status"]).upper() == "PASS"),
                       "signups": sum(1 for u in users if _day(float(u["created_at"])) == day)})
    ok, ms = _db_probe()
    ai_ok = bool(__import__("generation.ai_provider", fromlist=["active_key"]).active_key())
    attention = []
    if failed_24h:
        attention.append({"kind": "failed_jobs", "count": failed_24h, "label": f"{failed_24h} design job(s) failed in 24 h",
                          "link": "/admin/projects?tab=jobs&status=failed"})
    if quota_hits:
        attention.append({"kind": "quota_hits", "count": quota_hits, "label": f"{quota_hits} user(s) hit today's design limit",
                          "link": "/admin/users"})
    if pend:
        attention.append({"kind": "pending_changes", "count": pend, "label": f"{pend} change(s) awaiting approval",
                          "link": "/admin"})
    if not ok or ms > 1000:
        attention.append({"kind": "database", "count": 1, "label": f"Database slow or unreachable ({ms} ms)",
                          "link": "/admin/settings"})
    if not ai_ok:
        attention.append({"kind": "ai", "count": 1, "label": "AI model key is not configured (offline reading only)",
                          "link": "/admin/settings"})
    return 200, {
        "users": {"total": len(users), "test_accounts_hidden": len(test_ids), "new_7d": new7, "active_7d": active7, "suspended": suspended, "by_role": by_role},
        "designs": {"today": designs_today, "last_7d": designs_7, "last_30d": len(vers),
                    "pass_rate_30d": round(pass_30 / len(vers), 3) if vers else None, "avg_seconds_30d": avg_s},
        "jobs": {"queued": queued, "running": running, "failed_24h": failed_24h},
        "queues": {"pending_changes": pend, "quota_hits_today": quota_hits, "open_verifications": None,
                   "open_complaints": None, "reported_messages": None},
        "system": {"database": db.backend(), "database_ok": ok, "database_ms": ms, "ai_model_configured": ai_ok,
                   "require_auth": os.environ.get("ARCHAI_REQUIRE_AUTH", "0") not in ("0", "", "false"),
                   "daily_limit": accounts.daily_limit(), "workers": int(os.environ.get("ARCHAI_DESIGN_WORKERS", "2")),
                   "maintenance_mode": bool(settings.get("maintenance_mode")), "version": "1.0"},
        "needs_attention": attention,
        "series_30d": series,
    }, JSON


# ----------------------------------------------------------------------------------------------- users
def _user_summary(con, r, now: float) -> Dict[str, Any]:
    fl = con.execute("SELECT * FROM user_flags WHERE user_id=?", (r["id"],)).fetchone()
    nproj = con.execute("SELECT COUNT(*) AS n FROM projects WHERE owner_id=? AND deleted=0", (r["id"],)).fetchone()["n"]
    today = con.execute("SELECT designs FROM usage WHERE user_id=? AND day=?", (r["id"], _day(now))).fetchone()
    total = con.execute("SELECT COALESCE(SUM(designs),0) AS n FROM usage WHERE user_id=?", (r["id"],)).fetchone()["n"]
    return {"id": r["id"], "email": r["email"], "email_masked": mask_email(r["email"]), "name": r["name"],
            "role": r["role"], "scopes": accounts.scopes_of(r["role"], fl),
            "suspended": accounts.is_suspended(fl, now),
            "suspended_until": (fl["suspended_until"] if fl is not None and accounts.is_suspended(fl, now) else None),
            "created_at": r["created_at"], "last_seen_at": fl["last_seen_at"] if fl is not None else None,
            "projects": int(nproj), "designs_today": int(today["designs"]) if today else 0,
            "designs_total": int(total), "daily_limit": accounts.daily_limit()}


def _user_summaries(con, rows, now: float) -> List[Dict[str, Any]]:
    """_user_summary for many users with four queries in total instead of four per user (the Users page made
    hundreds of database round-trips once there were a few dozen accounts)."""
    rows = list(rows)
    ids = [r["id"] for r in rows]
    flags: Dict[Any, Any] = {}
    nproj: Dict[Any, int] = {}
    today: Dict[Any, int] = {}
    total: Dict[Any, int] = {}
    day = _day(now)
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        ph = ",".join("?" * len(part))
        for f in con.execute(f"SELECT * FROM user_flags WHERE user_id IN ({ph})", tuple(part)).fetchall():
            flags[f["user_id"]] = f
        for x in con.execute(f"SELECT owner_id, COUNT(*) AS n FROM projects WHERE deleted=0 AND owner_id IN ({ph}) "
                             f"GROUP BY owner_id", tuple(part)).fetchall():
            nproj[x["owner_id"]] = int(x["n"])
        for x in con.execute(f"SELECT user_id, designs FROM usage WHERE day=? AND user_id IN ({ph})",
                             (day,) + tuple(part)).fetchall():
            today[x["user_id"]] = int(x["designs"] or 0)
        for x in con.execute(f"SELECT user_id, COALESCE(SUM(designs),0) AS n FROM usage WHERE user_id IN ({ph}) "
                             f"GROUP BY user_id", tuple(part)).fetchall():
            total[x["user_id"]] = int(x["n"])
    limit = accounts.daily_limit()
    out = []
    for r in rows:
        fl = flags.get(r["id"])
        susp = accounts.is_suspended(fl, now)
        out.append({"id": r["id"], "email": r["email"], "email_masked": mask_email(r["email"]), "name": r["name"],
                    "role": r["role"], "scopes": accounts.scopes_of(r["role"], fl), "suspended": susp,
                    "suspended_until": fl["suspended_until"] if fl is not None and susp else None,
                    "created_at": r["created_at"], "last_seen_at": fl["last_seen_at"] if fl is not None else None,
                    "projects": nproj.get(r["id"], 0), "designs_today": today.get(r["id"], 0),
                    "designs_total": total.get(r["id"], 0), "daily_limit": limit})
    return out


def users_list(user, query, payload, ip) -> Response:
    _need(user, "user_manager", "analyst")
    q = (query.get("q") or "").strip().lower()
    role = query.get("role") or ""
    status = query.get("status") or ""
    now = _now()
    with connect() as con:
        rows = con.execute("SELECT * FROM users ORDER BY created_at DESC LIMIT 5000").fetchall()
        # test / demo / QA accounts are hidden unless asked for (?include_test=1)
        from .purge import is_test_email, hide_test_accounts
        if hide_test_accounts() and str(query.get("include_test") or "") not in ("1", "true", "yes"):
            rows = [r for r in rows if r["role"] == "admin" or not is_test_email(r["email"])]
        items = _user_summaries(con, rows, now)
        for it in items:
            it["is_test"] = it["role"] != "admin" and is_test_email(it["email"])
    if q:
        items = [u for u in items if q in u["email"].lower() or q in (u["name"] or "").lower()]
    if role:
        items = [u for u in items if u["role"] == role]
    if status in ("active", "suspended"):
        items = [u for u in items if u["suspended"] == (status == "suspended")]
    sort = query.get("sort") or "created"
    key = {"created": lambda u: u["created_at"], "last_seen": lambda u: u["last_seen_at"] or 0,
           "designs": lambda u: u["designs_total"], "email": lambda u: u["email"]}.get(sort.lstrip("-"))
    if key:
        items.sort(key=key, reverse=not sort.startswith("-") if sort != "email" else False)
    return 200, _paginate(items, query), JSON


def user_detail(user, query, payload, ip) -> Response:
    _need(user, "user_manager", "analyst")
    uid = _int(query.get("id"), "id")
    now = _now()
    with connect() as con:
        r = _user_row(con, uid)
        summary = _user_summary(con, r, now)
        fl = con.execute("SELECT * FROM user_flags WHERE user_id=?", (uid,)).fetchone()
        summary["suspended_reason"] = fl["suspended_reason"] if fl is not None and summary["suspended"] else None
        projs = con.execute("SELECT root_id, title, latest_version, updated_at, deleted FROM projects WHERE owner_id=? "
                            "ORDER BY updated_at DESC LIMIT 200", (uid,)).fetchall()
        proj_items = []
        for p in projs:
            st = con.execute("SELECT status FROM versions WHERE root_id=? ORDER BY version DESC LIMIT 1",
                             (p["root_id"],)).fetchone()
            proj_items.append({"root_id": p["root_id"], "title": p["title"] or p["root_id"],
                               "status": st["status"] if st else "", "latest_version": p["latest_version"],
                               "updated_at": p["updated_at"], "deleted": bool(p["deleted"])})
        usage = {r2["day"]: int(r2["designs"]) for r2 in
                 con.execute("SELECT day, designs FROM usage WHERE user_id=?", (uid,)).fetchall()}
        sess = con.execute("SELECT token_hash, created_at, expires_at FROM sessions WHERE user_id=? AND expires_at > ? "
                           "ORDER BY created_at DESC", (uid, now)).fetchall()
        aud = con.execute("SELECT * FROM audit_log WHERE target_type='user' AND target_id=? ORDER BY at DESC LIMIT 30",
                          (str(uid),)).fetchall()
    usage_30 = [{"day": _day(now - i * 86400), "designs": usage.get(_day(now - i * 86400), 0)} for i in range(29, -1, -1)]
    sessions = [{"session_id": "s_" + s["token_hash"][:12], "created_at": s["created_at"], "expires_at": s["expires_at"]}
                for s in sess]
    return 200, {"user": summary, "projects": proj_items, "usage_30d": usage_30, "sessions": sessions,
                 "sessions_active": len(sessions), "recent_audit": [_audit_item(a) for a in aud]}, JSON


def _guard_target(con, actor, uid: int, row) -> None:
    if int(actor["id"]) == uid:
        raise ApiError(409, "You can't change your own account here. Ask another administrator.")


def user_role(user, query, payload, ip) -> Response:
    scope = _need(user, "user_manager")
    reason = _reason(payload)
    uid = _int(payload.get("user_id"), "user_id")
    role = str(payload.get("role") or "")
    if role not in USER_ROLES_SETTABLE:
        raise ApiError(422, "Unknown role.", field_errors={"role": "choose " + ", ".join(USER_ROLES_SETTABLE)})
    with connect() as con:
        row = _user_row(con, uid)
        _guard_target(con, user, uid, row)
        if role == "admin" or row["role"] == "admin":
            _need(user, "super_admin")
            if row["role"] == "admin" and role != "admin" and _super_admin_ids(con) == [uid]:
                raise ApiError(409, "This is the last super admin. Make someone else super admin first.")
        if row["role"] == role:
            return 200, {"success": True, "unchanged": True}, JSON
        con.execute("UPDATE users SET role=? WHERE id=?", (role, uid))
        if role == "admin":
            _flags_upsert(con, uid, scopes="[]")          # new admins start with no scopes (least privilege)
        elif row["role"] == "admin":
            _flags_upsert(con, uid, scopes=None)
    audit(user, "user.role", "user", uid, reason, scope, details={"from": row["role"], "to": role}, ip=ip)
    return 200, {"success": True}, JSON


def user_suspend(user, query, payload, ip) -> Response:
    scope = _need(user, "user_manager")
    reason = _reason(payload)
    uid = _int(payload.get("user_id"), "user_id")
    suspend = bool(payload.get("suspended", True))
    duration = str(payload.get("duration") or "indefinite")
    if suspend and duration not in SUSPEND_DURATIONS:
        raise ApiError(422, "Unknown duration.", field_errors={"duration": "24h, 7d, 30d or indefinite"})
    with connect() as con:
        row = _user_row(con, uid)
        _guard_target(con, user, uid, row)
        if suspend and row["role"] == "admin":
            _need(user, "super_admin")
            if _super_admin_ids(con) == [uid]:
                raise ApiError(409, "This is the last super admin and can't be suspended.")
        if suspend:
            secs = SUSPEND_DURATIONS[duration]
            _flags_upsert(con, uid, suspended=1, suspended_until=(_now() + secs) if secs else None,
                          suspended_reason=reason)
            con.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        else:
            _flags_upsert(con, uid, suspended=0, suspended_until=None, suspended_reason=None)
    audit(user, "user.suspend" if suspend else "user.unsuspend", "user", uid, reason, scope,
          details={"duration": duration} if suspend else {}, ip=ip)
    return 200, {"success": True}, JSON


def user_logout(user, query, payload, ip) -> Response:
    scope = _need(user, "user_manager")
    reason = _reason(payload)
    uid = _int(payload.get("user_id"), "user_id")
    with connect() as con:
        _user_row(con, uid)
        n = con.execute("DELETE FROM sessions WHERE user_id=?", (uid,)).rowcount
    audit(user, "user.logout", "user", uid, reason, scope, details={"sessions_revoked": n}, ip=ip)
    return 200, {"success": True, "sessions_revoked": n}, JSON


def user_session_revoke(user, query, payload, ip) -> Response:
    scope = _need(user, "user_manager")
    reason = _reason(payload)
    uid = _int(payload.get("user_id"), "user_id")
    sid = str(payload.get("session_id") or "")
    if not sid.startswith("s_") or len(sid) != 14:
        raise ApiError(422, "Unknown session.", field_errors={"session_id": "invalid"})
    with connect() as con:
        n = con.execute("DELETE FROM sessions WHERE user_id=? AND token_hash LIKE ?", (uid, sid[2:] + "%")).rowcount
    if not n:
        raise ApiError(404, "That session no longer exists.")
    audit(user, "user.session_revoke", "user", uid, reason, scope, details={"session_id": sid}, ip=ip)
    return 200, {"success": True}, JSON


def user_reset_quota(user, query, payload, ip) -> Response:
    scope = _need(user, "user_manager")
    reason = _reason(payload)
    uid = _int(payload.get("user_id"), "user_id")
    with connect() as con:
        _user_row(con, uid)
        con.execute("DELETE FROM usage WHERE user_id=? AND day=?", (uid, _day(_now())))
    audit(user, "user.reset_quota", "user", uid, reason, scope, ip=ip)
    return 200, {"success": True}, JSON


def user_anonymise(user, query, payload, ip) -> Response:
    scope = _need(user, "super_admin")
    reason = _reason(payload)
    uid = _int(payload.get("user_id"), "user_id")
    with connect() as con:
        row = _user_row(con, uid)
        _guard_target(con, user, uid, row)
        if row["role"] == "admin":
            raise ApiError(409, "Remove the admin role before anonymising this account.")
    pc = _create_pending(user, "user.anonymise", {"user_id": uid, "email_masked": mask_email(row["email"])},
                         "super_admin", reason)
    audit(user, "pending.create", "user", uid, reason, scope, details={"kind": "user.anonymise", "id": pc}, ip=ip)
    return 202, {"pending_change_id": pc, "status": "pending_approval"}, JSON


def _do_anonymise(uid: int) -> Dict[str, Any]:
    with connect() as con:
        con.execute("UPDATE users SET email=?, name='', pw_hash=? WHERE id=?",
                    (f"deleted-{uid}-{secrets.token_hex(4)}@anonymised.invalid", "disabled$" + secrets.token_hex(16), uid))
        con.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        _flags_upsert(con, uid, suspended=1, suspended_until=None, suspended_reason="Account anonymised")
        con.execute("UPDATE projects SET deleted=1, updated_at=? WHERE owner_id=?", (_now(), uid))
    return {"user_id": uid}


# ----------------------------------------------------------------------------------------------- roles & admins
def roles(user, query, payload, ip) -> Response:
    _need(user, *ADMIN_SCOPES)
    with connect() as con:
        admins = con.execute("SELECT u.id, u.role, f.scopes FROM users u LEFT JOIN user_flags f ON f.user_id=u.id "
                             "WHERE u.role='admin'").fetchall()
    holders = {s: 0 for s in ADMIN_SCOPES}
    for a in admins:
        for s in accounts.scopes_of("admin", a):
            holders[s] += 1
    return 200, {
        "platform_matrix": {"capabilities": [{"key": k, "label": l} for k, l, _ in CAPABILITIES],
                            "roles": {r: [k for k, _l, rs in CAPABILITIES if r in rs] for r in PLATFORM_ROLES}},
        "scopes": [{"scope": s, "description": SCOPE_INFO[s], "holders": holders[s]} for s in ADMIN_SCOPES],
    }, JSON


def admins_list(user, query, payload, ip) -> Response:
    _need(user, *ADMIN_SCOPES)
    now = _now()
    with connect() as con:
        rows = con.execute("SELECT * FROM users WHERE role='admin' ORDER BY created_at").fetchall()
        items = _user_summaries(con, rows, now)
    return 200, {"items": items, "page": 1, "page_size": len(items), "total": len(items)}, JSON


def admin_scopes(user, query, payload, ip) -> Response:
    scope = _need(user, "super_admin")
    reason = _reason(payload)
    uid = _int(payload.get("user_id"), "user_id")
    new = payload.get("scopes")
    if not isinstance(new, list) or any(s not in ADMIN_SCOPES for s in new):
        raise ApiError(422, "Unknown scope.", field_errors={"scopes": "choose from " + ", ".join(ADMIN_SCOPES)})
    new = list(dict.fromkeys(new))
    with connect() as con:
        row = _user_row(con, uid)
        _guard_target(con, user, uid, row)
        if row["role"] != "admin":
            raise ApiError(409, "Give this user the admin role first.")
        fl = con.execute("SELECT * FROM user_flags WHERE user_id=?", (uid,)).fetchone()
        old = accounts.scopes_of("admin", fl)
        if "super_admin" in old and "super_admin" not in new and _super_admin_ids(con) == [uid]:
            raise ApiError(409, "This is the last super admin. Make someone else super admin first.")
    if "super_admin" in new and "super_admin" not in old:
        pc = _create_pending(user, "admin.scopes", {"user_id": uid, "scopes": new, "previous": old,
                                                     "email_masked": mask_email(row["email"])}, "super_admin", reason)
        audit(user, "pending.create", "user", uid, reason, scope, details={"kind": "admin.scopes", "id": pc,
                                                                            "to": new}, ip=ip)
        return 202, {"pending_change_id": pc, "status": "pending_approval"}, JSON
    _set_scopes(uid, new)
    audit(user, "admin.scopes", "user", uid, reason, scope, details={"from": old, "to": new}, ip=ip)
    return 200, {"success": True, "scopes": new}, JSON


def _set_scopes(uid: int, new: List[str]) -> Dict[str, Any]:
    with connect() as con:
        _flags_upsert(con, uid, scopes=json.dumps(new))
    return {"user_id": uid, "scopes": new}


# ----------------------------------------------------------------------------------------------- pending changes
_REJECT: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}
_APPLY: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
    "user.anonymise": lambda p: _do_anonymise(int(p["user_id"])),
    "admin.scopes": lambda p: _set_scopes(int(p["user_id"]), list(p["scopes"])),
}


def _create_pending(user, kind: str, payload: Dict[str, Any], required_scope: str, reason: str) -> str:
    pc = "pc_" + uuid.uuid4().hex[:12]
    with connect() as con:
        con.execute("INSERT INTO pending_changes (id, kind, payload, required_scope, created_by, created_by_email, "
                    "reason, status, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    (pc, kind, json.dumps(payload), required_scope, user["id"], user.get("email", ""), reason,
                     "pending", _now()))
    return pc


def _pending_item(r) -> Dict[str, Any]:
    return {"id": r["id"], "kind": r["kind"], "payload": json.loads(r["payload"] or "{}"),
            "required_scope": r["required_scope"], "created_by": {"id": r["created_by"], "email": r["created_by_email"]},
            "reason": r["reason"], "status": r["status"], "created_at": r["created_at"],
            "decided_by": r["decided_by"], "decided_at": r["decided_at"], "decision_reason": r["decision_reason"]}


def pending_list(user, query, payload, ip) -> Response:
    _need(user, *ADMIN_SCOPES)
    status = query.get("status") or "pending"
    with connect() as con:
        rows = con.execute("SELECT * FROM pending_changes WHERE status=? ORDER BY created_at DESC", (status,)).fetchall()
    items = [dict(_pending_item(r), can_decide=(_has(user, r["required_scope"]) and r["created_by"] != user["id"]))
             for r in rows]
    return 200, _paginate(items, query), JSON


def pending_decide(approve: bool):
    def _h(user, query, payload, ip) -> Response:
        reason = _reason(payload)
        pid = str(payload.get("id") or "")
        with connect() as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                r = con.execute("SELECT * FROM pending_changes WHERE id=?", (pid,)).fetchone()
                if not r or r["status"] != "pending":
                    raise ApiError(404, "This change is not waiting for approval.")
                scope = _need(user, r["required_scope"])
                if r["created_by"] == user["id"]:
                    raise ApiError(409, "A second administrator must approve this. You can't approve your own change.")
                con.execute("UPDATE pending_changes SET status=?, decided_by=?, decided_at=?, decision_reason=? "
                            "WHERE id=?", ("approved" if approve else "rejected", user["id"], _now(), reason, pid))
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
        if approve:
            result = _APPLY[r["kind"]](json.loads(r["payload"]))
        else:
            result = _REJECT[r["kind"]](json.loads(r["payload"])) if r["kind"] in _REJECT else {}
        audit(user, "pending.approve" if approve else "pending.reject", "pending_change", pid, reason, scope,
              details={"kind": r["kind"], "result": result}, ip=ip)
        return 200, {"success": True, "status": "approved" if approve else "rejected"}, JSON
    return _h


# ----------------------------------------------------------------------------------------------- projects & jobs
def projects_list(user, query, payload, ip) -> Response:
    _need(user, "moderator", "analyst")
    q = (query.get("q") or "").strip().lower()
    status = (query.get("status") or "").upper()
    owner = query.get("owner_id")
    deleted = query.get("deleted")
    with connect() as con:
        rows = con.execute("SELECT p.*, u.email AS owner_email FROM projects p LEFT JOIN users u ON u.id=p.owner_id "
                           "ORDER BY p.updated_at DESC LIMIT 5000").fetchall()
        counts_rows = con.execute("SELECT root_id, COUNT(*) AS n FROM versions GROUP BY root_id").fetchall()
        counts_map = {r["root_id"]: int(r["n"]) for r in counts_rows}
        latest_rows = con.execute(
            "SELECT v.root_id, v.status FROM versions v "
            "JOIN (SELECT root_id, MAX(version) AS mv FROM versions GROUP BY root_id) m "
            "ON v.root_id=m.root_id AND v.version=m.mv"
        ).fetchall()
        latest_map = {r["root_id"]: r["status"] for r in latest_rows}
        items = []
        for p in rows:
            rid = p["root_id"]
            items.append({"root_id": rid, "title": p["title"] or rid,
                          "brief": (p["brief"] or "")[:200],
                          "owner": {"id": p["owner_id"], "email_masked": mask_email(p["owner_email"] or "")}
                          if p["owner_id"] is not None else None,
                          "status": latest_map.get(rid, ""), "latest_version": p["latest_version"],
                          "versions": counts_map.get(rid, 0), "created_at": p["created_at"], "updated_at": p["updated_at"],
                          "deleted": bool(p["deleted"])})
    if q:
        items = [i for i in items if q in i["title"].lower() or q in i["brief"].lower() or q in i["root_id"].lower()]
    if status:
        items = [i for i in items if str(i["status"]).upper() == status]
    if owner:
        items = [i for i in items if i["owner"] and str(i["owner"]["id"]) == str(owner)]
    if deleted in ("0", "1"):
        items = [i for i in items if i["deleted"] == (deleted == "1")]
    return 200, _paginate(items, query), JSON


def _project_exists(root: str) -> Dict[str, Any]:
    with connect() as con:
        r = con.execute("SELECT * FROM projects WHERE root_id=?", (root,)).fetchone()
    if not r:
        raise ApiError(404, "Project not found.")
    return dict(r)


def project_view(user, query, payload, ip) -> Response:
    scope = _need(user, "moderator")
    reason = _reason(payload)
    root = str(payload.get("root_id") or "")
    _project_exists(root)
    audit(user, "project.view", "project", root, reason, scope, ip=ip)
    return 200, {"design_url": f"/app/workspace?project_id={root}&admin=1",
                 "api_url": f"/api/project?project_id={root}"}, JSON


def project_hide(hide: bool):
    def _h(user, query, payload, ip) -> Response:
        scope = _need(user, "moderator")
        reason = _reason(payload)
        root = str(payload.get("root_id") or "")
        _project_exists(root)
        with connect() as con:
            con.execute("UPDATE projects SET deleted=?, updated_at=? WHERE root_id=?", (1 if hide else 0, _now(), root))
        audit(user, "project.hide" if hide else "project.restore", "project", root, reason, scope, ip=ip)
        return 200, {"success": True}, JSON
    return _h


def jobs_list(user, query, payload, ip) -> Response:
    _need(user, "moderator", "analyst")
    status = query.get("status") or ""
    status = {"done": "completed"}.get(status, status)
    with connect() as con:
        if status:
            rows = con.execute("SELECT j.*, u.email AS owner_email FROM jobs j LEFT JOIN users u ON u.id=j.owner_id "
                               "WHERE j.status=? ORDER BY j.created_at DESC LIMIT 2000", (status,)).fetchall()
        else:
            rows = con.execute("SELECT j.*, u.email AS owner_email FROM jobs j LEFT JOIN users u ON u.id=j.owner_id "
                               "ORDER BY j.created_at DESC LIMIT 2000").fetchall()
    items = [{"job_id": r["job_id"],
              "owner": {"id": r["owner_id"], "email_masked": mask_email(r["owner_email"] or "")}
              if r["owner_id"] is not None else None,
              "status": r["status"], "stage": r["stage"], "progress": r["progress"], "created_at": r["created_at"],
              "updated_at": r["updated_at"],
              "seconds": round(float(r["updated_at"]) - float(r["created_at"]), 1)
              if r["status"] in ("completed", "failed") else None,
              "error": r["error"]} for r in rows]
    return 200, _paginate(items, query), JSON


def pro_jobs_list(user, query, payload, ip) -> Response:
    """Every professional-work job (open, awarded, closed) with its owner and bids, for the admin Jobs & Bids tab.
    Filters: status, q (title / city / owner name), page, page_size."""
    _need(user, "moderator", "analyst")
    from .pro_work import init_pro_tables
    init_pro_tables()
    status = str(query.get("status") or "").strip().lower()
    needle = str(query.get("q") or "").strip().lower()
    with connect() as con:
        sql = ("SELECT j.*, u.name AS owner_name, u.email AS owner_email FROM pro_jobs j "
               "LEFT JOIN users u ON u.id=j.owner_id")
        args: list = []
        if status:
            sql += " WHERE j.status=?"
            args.append(status)
        rows = con.execute(sql + " ORDER BY j.created_at DESC LIMIT 2000", tuple(args)).fetchall()
        ids = [int(r["id"]) for r in rows]
        bids: Dict[int, List[Dict[str, Any]]] = {}
        for i in range(0, len(ids), 200):
            part = ids[i:i + 200]
            qs = ",".join("?" for _ in part)
            for b in con.execute(
                    f"SELECT b.*, u.name AS pro_name, u.role AS pro_role FROM pro_bids b "
                    f"LEFT JOIN users u ON u.id=b.pro_id WHERE b.job_id IN ({qs}) ORDER BY b.amount",
                    tuple(part)).fetchall():
                bids.setdefault(int(b["job_id"]), []).append({
                    "id": b["id"], "pro_id": b["pro_id"], "pro_name": b["pro_name"] or "", "pro_role": b["pro_role"] or "",
                    "amount": b["amount"], "days": b["days"], "status": b["status"], "created_at": b["created_at"]})
    items = []
    for r in rows:
        jb = bids.get(int(r["id"]), [])
        item = {"id": r["id"], "title": r["title"], "kind": r["kind"], "city": r["city"], "plot_size": r["plot_size"],
                "budget_min": r["budget_min"], "budget_max": r["budget_max"], "status": r["status"],
                "deadline": r["deadline"], "project_id": r["project_id"],
                "owner_id": r["owner_id"], "owner_name": r["owner_name"] or "",
                "owner_email_masked": mask_email(r["owner_email"] or ""),
                "bids_count": len(jb), "bids": jb,
                "lowest_bid": min((b["amount"] for b in jb), default=None),
                "created_at": r["created_at"], "updated_at": r["updated_at"]}
        if needle and needle not in " ".join(str(item[k] or "") for k in ("title", "city", "owner_name")).lower():
            continue
        items.append(item)
    counts: Dict[str, int] = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    out = _paginate(items, query)
    if isinstance(out, dict):
        out["status_counts"] = counts
        out["success"] = True
    return 200, out, JSON


def _extract_job_root_id(raw_result: Any, raw_events: Any) -> Optional[str]:
    for raw in (raw_result, raw_events):
        if not raw:
            continue
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(data, dict):
                rid = data.get("root_id") or data.get("project_id")
                if rid:
                    return str(rid)
            elif isinstance(data, list):
                for ev in reversed(data):
                    if isinstance(ev, dict):
                        rid = ev.get("root_id") or ev.get("project_id")
                        if rid:
                            return str(rid)
        except Exception:
            pass
    return None


def quality_watch(user, query, payload, ip) -> Response:
    _need(user, "moderator", "analyst")
    since = _now() - 30 * 86400
    with connect() as con:
        failed = con.execute("SELECT error, COUNT(*) AS n, MAX(updated_at) AS last FROM jobs WHERE status='failed' "
                             "AND updated_at >= ? GROUP BY error ORDER BY n DESC LIMIT 50", (since,)).fetchall()
        failed_jobs = con.execute("SELECT error, result, events FROM jobs WHERE status='failed' AND updated_at >= ? "
                                  "ORDER BY updated_at DESC LIMIT 200", (since,)).fetchall()
        not_pass = con.execute("SELECT v.root_id, v.version, v.status, v.created_at, p.title FROM versions v "
                               "JOIN projects p ON p.root_id=v.root_id WHERE v.created_at >= ? AND v.status <> 'PASS' "
                               "ORDER BY v.created_at DESC LIMIT 200", (since,)).fetchall()
    err_root_map: Dict[str, Optional[str]] = {}
    for fj in failed_jobs:
        ek = (fj["error"] or "unknown")[:300]
        if ek not in err_root_map:
            rid = _extract_job_root_id(fj["result"], fj["events"])
            if rid:
                err_root_map[ek] = rid
    failed_list = [{"reason": (r["error"] or "unknown")[:300], "count": int(r["n"]), "last_at": r["last"],
                    "root_id": err_root_map.get((r["error"] or "unknown")[:300])} for r in failed]
    not_pass_list = [dict(r) for r in not_pass]
    items: List[Dict[str, Any]] = []
    for idx, f in enumerate(failed_list):
        items.append({
            "id": f"fail:{idx}",
            "kind": "failed_job",
            "pattern": f["reason"],
            "issue": f["reason"],
            "occurrences": f["count"],
            "last_at": f["last_at"],
            "root_id": f.get("root_id"),
            "version": None,
        })
    for npv in not_pass_list:
        label = f"{npv.get('title') or npv.get('root_id')} (v{npv.get('version')} · {npv.get('status')})"
        items.append({
            "id": f"ver:{npv.get('root_id')}:{npv.get('version')}",
            "kind": "non_pass_version",
            "pattern": label,
            "issue": label,
            "occurrences": 1,
            "last_at": npv.get("created_at"),
            "root_id": npv.get("root_id"),
            "version": int(npv.get("version")) if npv.get("version") is not None else None,
        })
    out = _paginate(items, query)
    out["failed_job_reasons"] = failed_list
    out["non_pass_versions"] = not_pass_list
    return 200, out, JSON


def quality_report(user, query, payload, ip) -> Response:
    scope = _need(user, "moderator", "analyst")
    note = str(payload.get("note") or "").strip()
    ids = payload.get("project_ids") or []
    if not note or not isinstance(ids, list):
        raise ApiError(422, "Add a note and the project IDs.", field_errors={"note": "required"})
    audit(user, "quality.report", "project", ",".join(map(str, ids))[:500], note[:500], scope,
          details={"project_ids": ids[:100]}, ip=ip)
    return 200, {"success": True}, JSON


# ----------------------------------------------------------------------------------------------- audit
def _audit_item(a) -> Dict[str, Any]:
    try:
        det = json.loads(a["details"] or "{}")
    except Exception:
        det = {}
    return {"id": a["id"], "at": a["at"], "actor": {"id": a["actor_id"], "email": a["actor_email"]},
            "scope": a["scope"], "action": a["action"], "target_type": a["target_type"], "target_id": a["target_id"],
            "reason": a["reason"], "result": a["result"], "details": det, "ip": a["ip"]}


def _audit_rows(user, query) -> List[Dict[str, Any]]:
    _need(user, *ADMIN_SCOPES)
    with connect() as con:
        rows = con.execute("SELECT * FROM audit_log ORDER BY at DESC LIMIT 20000").fetchall()
    items = [_audit_item(a) for a in rows]
    if not _has(user, "super_admin"):
        mine = set(_scopes(user))
        items = [i for i in items if i["scope"] in mine or i["actor"]["id"] == user["id"]]
    for k in ("actor_id", "action", "target_type", "target_id", "result"):
        v = query.get(k)
        if v:
            if k == "actor_id":
                items = [i for i in items if str(i["actor"]["id"]) == v]
            elif k == "action":
                items = [i for i in items if i["action"].startswith(v)]
            else:
                items = [i for i in items if str(i[k]) == v]
    for k, cmp in (("from", lambda i, t: i["at"] >= t), ("to", lambda i, t: i["at"] <= t)):
        v = query.get(k)
        if v:
            try:
                t = float(v) if v.replace(".", "").isdigit() else _dt.datetime.fromisoformat(v).replace(
                    tzinfo=_dt.timezone.utc).timestamp() + (86399 if k == "to" and len(v) == 10 else 0)
                items = [i for i in items if cmp(i, t)]
            except ValueError:
                pass
    return items


def audit_list(user, query, payload, ip) -> Response:
    return 200, _paginate(_audit_rows(user, query), query), JSON


def audit_export(user, query, payload, ip) -> Response:
    items = _audit_rows(user, query)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["time_utc", "actor", "scope", "action", "target_type", "target_id", "reason", "result", "details"])
    for i in items:
        w.writerow([_dt.datetime.fromtimestamp(i["at"], _dt.timezone.utc).isoformat(timespec="seconds"),
                    i["actor"]["email"], i["scope"], i["action"], i["target_type"], i["target_id"], i["reason"],
                    i["result"], json.dumps(i["details"])])
    audit(user, "audit.export", "audit", "", "export", _scopes(user)[0] if _scopes(user) else "",
          details={"rows": len(items)}, ip=ip)
    return 200, buf.getvalue(), "text/csv; charset=utf-8"


# ----------------------------------------------------------------------------------------------- settings
_SYSTEM_COUNTS_CACHE: Dict[str, Any] = {"at": 0.0, "counts": {}, "designs_stored": 0, "total_versions": 0}
_REG_COUNTS_CACHE: Optional[Dict[str, int]] = None


def _parse_db_provider_region(db_url: Optional[str] = None) -> Dict[str, str]:
    raw_url = (db_url if db_url is not None else os.environ.get("DATABASE_URL") or "").strip()
    if not raw_url or (db_url is None and db.backend() == "sqlite"):
        return {"provider": "SQLite", "region": "local"}
    from urllib.parse import urlparse
    host = ""
    try:
        host = (urlparse(raw_url).hostname or "").lower()
    except Exception:
        host = ""
    provider = "Neon PostgreSQL" if "neon.tech" in host else "PostgreSQL"
    m_reg = re.search(r"\b([a-z]{2}-[a-z]+-\d+)\b", host)
    region = m_reg.group(1) if m_reg else "unknown"
    return {"provider": provider, "region": region}


def _table_counts_cached() -> Dict[str, Any]:
    now = _now()
    if now - float(_SYSTEM_COUNTS_CACHE.get("at") or 0) < 60.0 and _SYSTEM_COUNTS_CACHE.get("counts"):
        return {
            "table_counts": dict(_SYSTEM_COUNTS_CACHE["counts"]),
            "designs_stored": _SYSTEM_COUNTS_CACHE["designs_stored"],
            "total_versions": _SYSTEM_COUNTS_CACHE["total_versions"],
            "cached": True,
        }
    counts: Dict[str, Optional[int]] = {}
    designs_stored = 0
    total_versions = 0
    with connect() as con:
        for tbl in db.TABLES:
            try:
                counts[tbl] = int(con.execute(f"SELECT COUNT(*) AS n FROM {tbl}").fetchone()["n"])
            except Exception:
                counts[tbl] = None
        try:
            designs_stored = int(con.execute("SELECT COUNT(*) AS n FROM versions WHERE design_json IS NOT NULL").fetchone()["n"])
            total_versions = int(con.execute("SELECT COUNT(*) AS n FROM versions").fetchone()["n"])
        except Exception:
            pass
    _SYSTEM_COUNTS_CACHE.update({
        "at": now,
        "counts": counts,
        "designs_stored": designs_stored,
        "total_versions": total_versions,
    })
    return {
        "table_counts": dict(counts),
        "designs_stored": designs_stored,
        "total_versions": total_versions,
        "cached": False,
    }


def _regulation_counts_by_authority() -> Dict[str, int]:
    global _REG_COUNTS_CACHE
    if _REG_COUNTS_CACHE is not None:
        return dict(_REG_COUNTS_CACHE)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    reg_path = os.path.join(root, "data", "d2_regulations", "regulation_clauses.jsonl")
    counts: Dict[str, int] = {}
    try:
        if os.path.exists(reg_path):
            with open(reg_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    auth = row.get("authority")
                    if auth:
                        counts[auth] = counts.get(auth, 0) + 1
    except Exception:
        counts = {}
    _REG_COUNTS_CACHE = dict(sorted(counts.items(), key=lambda kv: -kv[1]))
    return dict(_REG_COUNTS_CACHE)


def _rag_status() -> Dict[str, Any]:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bm_path = os.path.join(root, "data", "rag_db", "index_info.json")
    vec_path = os.path.join(root, "data", "rag_index", "vector", "info.json")
    bm = {}
    vec = {}
    try:
        if os.path.exists(bm_path):
            with open(bm_path, "r", encoding="utf-8") as fh:
                bm = json.load(fh)
    except Exception:
        bm = {}
    try:
        if os.path.exists(vec_path):
            with open(vec_path, "r", encoding="utf-8") as fh:
                vec = json.load(fh)
    except Exception:
        vec = {}
    return {
        "index_used": "data/rag_db (BM25Retriever — live generation)",
        "bm25_docs": bm.get("docs"),
        "bm25_built_at": bm.get("built"),
        "last_built": bm.get("built"),
        "vector_docs": vec.get("count"),
        "vector_backend": vec.get("backend"),
        "vector_built_at": vec.get("built_at"),
        "rag_ready": bool(bm.get("docs")),
        "regulations_by_authority": _regulation_counts_by_authority(),
    }


def system_status(user, query, payload, ip) -> Response:
    from . import admin_api_b2
    _need(user, "data_steward", "analyst", "super_admin")
    ok, ms = _db_probe()
    prov = _parse_db_provider_region()
    db_counts = _table_counts_cached()
    rag = _rag_status()
    return 200, {
        "database": {
            "provider": prov["provider"],
            "region": prov["region"],
            "ok": ok,
            "latency_ms": ms,
            "table_counts": db_counts["table_counts"],
            "designs_stored": db_counts["designs_stored"],
            "total_versions": db_counts["total_versions"],
            "counts_cached": db_counts["cached"],
        },
        "rag": rag,
        "rebuild": admin_api_b2.get_rebuild_state(),
        "can_rebuild": _has(user, "data_steward"),
    }, JSON


def settings_get(user, query, payload, ip) -> Response:
    _need(user, *ADMIN_SCOPES)
    ok, ms = _db_probe()
    out = settings.describe()
    rag = _rag_status()
    out["server_info"] = {"database": db.describe().split(":")[0], "database_ok": ok, "database_ms": ms,
                          "rag": rag,
                          "workers": int(os.environ.get("ARCHAI_DESIGN_WORKERS", "2")),
                          "allowed_origin": os.environ.get("ARCHAI_ALLOWED_ORIGIN", "*"),
                          "max_body_mb": round(int(os.environ.get("ARCHAI_MAX_BODY_BYTES", str(2 * 1024 * 1024)))
                                               / 1048576, 1),
                          "require_auth": os.environ.get("ARCHAI_REQUIRE_AUTH", "0") not in ("0", "", "false"),
                          "ai_model_configured": bool(__import__("generation.ai_provider", fromlist=["active_key"]).active_key()),
                          "started_at": SERVER_STARTED_AT, "uptime_s": round(_now() - SERVER_STARTED_AT)}
    out["can_edit"] = _has(user, "super_admin")
    return 200, out, JSON


def settings_post(user, query, payload, ip) -> Response:
    scope = _need(user, "super_admin")
    reason = _reason(payload)
    changes = payload.get("changes")
    try:
        diff = settings.update(changes, user["id"])
    except settings.SettingsError as e:
        raise ApiError(422, "Some values are not valid.", field_errors=e.field_errors)
    if diff:
        audit(user, "settings.update", "settings", ",".join(d["key"] for d in diff), reason, scope,
              details={"changes": diff}, ip=ip)
    return 200, {"applied": [d["key"] for d in diff], "requires_restart": [], "changes": diff}, JSON


def public_config(user, query, payload, ip) -> Response:
    out = settings.public_values()
    try:
        from .plans import billing_enabled as _billing_on
        out["billing_enabled"] = _billing_on()
    except Exception:
        out["billing_enabled"] = False
    try:
        from . import captcha as _cap
        out["turnstile_site_key"] = _cap.site_key() if _cap.enabled() else ""
    except Exception:
        out["turnstile_site_key"] = ""
    try:
        from . import admin_api_b2
        out["gallery"] = admin_api_b2.public_gallery()
    except Exception:
        out["gallery"] = {}
    return 200, out, JSON


# ----------------------------------------------------------------------------------------------- router
SERVER_STARTED_AT = time.time()

ROUTES: Dict[Tuple[str, str], Callable] = {
    ("GET", "overview"): overview,
    ("GET", "pending-changes"): pending_list,
    ("POST", "pending-change/approve"): pending_decide(True),
    ("POST", "pending-change/reject"): pending_decide(False),
    ("GET", "audit"): audit_list,
    ("GET", "audit/export"): audit_export,
    ("GET", "users"): users_list,
    ("GET", "user"): user_detail,
    ("POST", "user/role"): user_role,
    ("POST", "user/suspend"): user_suspend,
    ("POST", "user/logout"): user_logout,
    ("POST", "user/reset-quota"): user_reset_quota,
    ("POST", "user/session/revoke"): user_session_revoke,
    ("POST", "user/anonymise"): user_anonymise,
    ("GET", "roles"): roles,
    ("GET", "admins"): admins_list,
    ("POST", "admin/scopes"): admin_scopes,
    ("GET", "projects"): projects_list,
    ("POST", "project/view"): project_view,
    ("POST", "project/hide"): project_hide(True),
    ("POST", "project/restore"): project_hide(False),
    ("GET", "jobs"): jobs_list,
    ("GET", "pro_jobs"): pro_jobs_list,
    ("GET", "quality-watch"): quality_watch,
    ("POST", "quality-watch/report"): quality_report,
    ("GET", "settings"): settings_get,
    ("POST", "settings"): settings_post,
    ("GET", "system-status"): system_status,
}


def handle(method: str, path: str, query: Dict[str, str], payload: Dict[str, Any],
           user: Optional[Dict[str, Any]], ip: str = "") -> Response:
    """Routes /api/admin/* and /api/config/public. Returns (status, body, content_type)."""
    from . import admin_api_b2   # registers the batch 2 routes
    from . import community      # registers verification, marketplace, moderation, complaints
    if path == "/api/config/public" and method == "GET":
        return public_config(user, query, payload, ip)
    sub = path[len("/api/admin/"):].strip("/")
    if method == "GET" and sub == "report/file":
        return admin_api_b2.report_file(query or {})
    if method == "GET" and sub == "verification/document/file":
        return community.document_file(query or {})
    fn = ROUTES.get((method, sub))
    if fn is None:
        return 501, {
            "success": False, "error": "This admin feature is not enabled on the server yet.", "endpoint": sub}, JSON
    if not user:
        return 401, {"success": False, "error": "Please log in to continue.", "auth_required": True}, JSON
    if user.get("role") != "admin":
        return 403, {"success": False, "error": "This area is for administrators."}, JSON
    try:
        return fn(user, query or {}, payload or {}, ip)
    except ApiError as e:
        if e.status == 403:
            try:
                audit(user, "denied." + sub.replace("/", "."), "endpoint", sub, "", "", result="denied", ip=ip)
            except Exception:
                pass
        return e.status, dict({"success": False, "error": e.error}, **e.extra), JSON
    finally:
        if method != "GET":
            admin_api_b2.clear_public_cache()        # template/gallery edits show at once
