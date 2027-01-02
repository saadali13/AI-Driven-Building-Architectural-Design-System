"""Website 3: Professional work cycle — jobs, bids, quotations, contracts, milestones, site logs,
consultations, portfolio, availability, and pro dashboard stats.

All endpoints require a signed-in user via ``store.access.require()``, enforce role and
participant/owner checks (404 for others' IDs, 403 for wrong roles), store money in PKR
integers, and write a notice to the other party on every state change.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from .access import AccessError, is_verified_professional, require
from .db import connect

PRO_ROLES = ("architect", "contractor")
JOB_KINDS = ("design_review", "full_design", "construction", "renovation", "consultation")
SITE_STAGES = (
    "excavation",
    "foundation",
    "plinth",
    "structure_gf",
    "structure_ff",
    "roof",
    "plaster",
    "finishing",
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS pro_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    project_id TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT 'full_design',
    title TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'Islamabad',
    plot_size TEXT NOT NULL DEFAULT '10 Marla',
    budget_min INTEGER NOT NULL DEFAULT 0,
    budget_max INTEGER NOT NULL DEFAULT 0,
    deadline TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open',
    description TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_bids (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    pro_id INTEGER NOT NULL,
    amount INTEGER NOT NULL DEFAULT 0,
    days INTEGER NOT NULL DEFAULT 14,
    message TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'sent',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_quotations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER,
    project_id TEXT NOT NULL DEFAULT '',
    pro_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT 'Quotation',
    items_json TEXT NOT NULL DEFAULT '[]',
    total INTEGER NOT NULL DEFAULT 0,
    valid_until TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_contracts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER,
    client_id INTEGER NOT NULL,
    pro_id INTEGER NOT NULL,
    bid_id INTEGER,
    quotation_id INTEGER,
    title TEXT NOT NULL DEFAULT '',
    total INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'active',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_milestones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    amount INTEGER NOT NULL DEFAULT 0,
    due_date TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    evidence_json TEXT NOT NULL DEFAULT '[]',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_site_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_id INTEGER NOT NULL,
    author_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT 'excavation',
    percent INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT '',
    photos_json TEXT NOT NULL DEFAULT '[]',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_consultations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pro_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    requested_by INTEGER NOT NULL DEFAULT 0,
    project_id TEXT NOT NULL DEFAULT '',
    start_at TEXT NOT NULL,
    minutes INTEGER NOT NULL DEFAULT 30,
    mode TEXT NOT NULL DEFAULT 'video',
    status TEXT NOT NULL DEFAULT 'requested',
    notes TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_portfolio_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pro_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT '',
    year TEXT NOT NULL DEFAULT '',
    plot_size TEXT NOT NULL DEFAULT '',
    images_json TEXT NOT NULL DEFAULT '[]',
    description TEXT NOT NULL DEFAULT '',
    hidden INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_availability (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pro_id INTEGER NOT NULL,
    weekday INTEGER NOT NULL,
    start_hhmm TEXT NOT NULL,
    end_hhmm TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
"""


_INIT_DONE: set = set()


def _schema_for_backend() -> str:
    """The DDL above is SQLite's; on PostgreSQL (Neon) AUTOINCREMENT does not exist and REAL is only float4."""
    from store import db as _db
    if _db.backend() != "postgres":
        return _SCHEMA
    s = _SCHEMA.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY")
    s = s.replace(" REAL ", " DOUBLE PRECISION ")
    return s


def init_pro_tables(con=None) -> None:
    from store import db as _db
    key = _db.backend() + ":" + (_db.database_url() or str(_db.db_path()))

    def _run(c) -> None:
        for stmt in [s.strip() for s in _schema_for_backend().split(";") if s.strip()]:
            c.execute(stmt)
        if _db.backend() == "postgres":      # row-level security on the new tables too (db.secure_all_tables)
            try:
                _db.secure_all_tables(c)
            except Exception as e_rls:
                print(f"[db] row-level security check skipped: {type(e_rls).__name__}")
        try:
            c.execute("ALTER TABLE pro_consultations ADD COLUMN requested_by INTEGER NOT NULL DEFAULT 0")
        except Exception:
            pass
        try:
            c.execute("ALTER TABLE pro_portfolio_items ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0")
        except Exception:
            pass

    if con is not None:
        _run(con)
        return
    if key in _INIT_DONE:
        return
    with connect() as c:
        _run(c)
    _INIT_DONE.add(key)


def is_pro_path(path: str) -> bool:
    return path == "/api/pro" or path.startswith("/api/pro/")


def _now() -> float:
    return time.time()


def _int(v: Any, default: int = 0) -> int:
    try:
        return int(round(float(v)))
    except Exception:
        return default


def _json_loads(raw: Any, fallback: Any) -> Any:
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw or "")
    except Exception:
        return fallback


def _notify(con, user_id: int, title: str, body: str = "", link: str = "", kind: str = "pro_work") -> None:
    try:
        con.execute(
            "INSERT INTO notices(id, user_id, kind, title, body, link, created_at) VALUES(?,?,?,?,?,?,?)",
            (uuid.uuid4().hex, int(user_id), kind, title[:200], body[:400], link[:300], _now()),
        )
        from . import emails
        emails.for_notice(int(user_id), kind, title, body, link)
    except Exception:
        pass


def _user_name(con, uid: int) -> str:
    row = con.execute("SELECT name, email FROM users WHERE id=?", (int(uid),)).fetchone()
    if not row:
        return f"User #{uid}"
    return (row["name"] or row["email"] or f"User #{uid}") if isinstance(row, dict) or hasattr(row, "keys") else str(row[0] or row[1])


def _user_role(con, uid: int) -> str:
    row = con.execute("SELECT role FROM users WHERE id=?", (int(uid),)).fetchone()
    if not row:
        return "homeowner"
    r = str(row["role"] if isinstance(row, dict) or hasattr(row, "keys") else row[0] or "homeowner").lower()
    return "homeowner" if r == "customer" else r


def _role_link(con, uid: int, kind: str) -> str:
    r = _user_role(con, uid)
    if r == "architect":
        mapping = {
            "bids": "/app/architect/my-bids",
            "quotations": "/app/architect/quotations",
            "contracts": "/app/architect/clients",
            "earnings": "/app/architect/earnings",
            "consultations": "/app/architect/consultations",
        }
        return mapping.get(kind, "/app/architect")
    if r == "contractor":
        mapping = {
            "bids": "/app/contractor/my-bids",
            "quotations": "/app/contractor/quotations",
            "contracts": "/app/contractor/contracts",
            "earnings": "/app/contractor/earnings",
            "consultations": "/app/contractor",
        }
        return mapping.get(kind, "/app/contractor")
    mapping = {
        "bids": "/app/homeowner/jobs",
        "quotations": "/app/homeowner/jobs",
        "contracts": "/app/homeowner/jobs",
        "earnings": "/app/homeowner/jobs",
        "consultations": "/app/homeowner/jobs",
    }
    return mapping.get(kind, "/app/homeowner/jobs")


def _pro_clients(con, pro_id: int) -> List[Dict[str, Any]]:
    seen: Dict[int, Dict[str, Any]] = {}
    for row in con.execute(
        "SELECT DISTINCT client_id FROM pro_contracts WHERE pro_id=?",
        (int(pro_id),),
    ).fetchall():
        cid = int(_row_dict(row)["client_id"])
        if cid not in seen:
            u = con.execute("SELECT id, name, email FROM users WHERE id=?", (cid,)).fetchone()
            ud = _row_dict(u)
            if ud:
                seen[cid] = {
                    "id": cid,
                    "name": ud.get("name") or ud.get("email") or f"User #{cid}",
                    "email": ud.get("email") or "",
                    "source": "contract",
                }
    for row in con.execute(
        """SELECT DISTINCT j.owner_id AS client_id FROM pro_bids b
           JOIN pro_jobs j ON j.id = b.job_id
           WHERE b.pro_id=?""",
        (int(pro_id),),
    ).fetchall():
        cid = int(_row_dict(row)["client_id"])
        if cid not in seen:
            u = con.execute("SELECT id, name FROM users WHERE id=?", (cid,)).fetchone()
            ud = _row_dict(u)
            if ud:
                seen[cid] = {
                    "id": cid,
                    "name": ud.get("name") or f"User #{cid}",
                    "source": "bid",
                }
    return list(seen.values())


def _one(row: Any) -> Any:
    """First column of a result row: SQLite rows index by number, Postgres rows (dict_row) by name."""
    if row is None:
        return None
    if isinstance(row, dict) or hasattr(row, "keys"):
        vals = list(row.values()) if isinstance(row, dict) else [row[k] for k in row.keys()]
        return vals[0] if vals else None
    return row[0]


def _row_dict(row) -> Dict[str, Any]:
    return dict(row) if row is not None else {}


def _err(status: int, msg: str) -> Tuple[int, Dict[str, Any], str]:
    return status, {"success": False, "error": msg}, "application/json"


def _ok(data: Dict[str, Any], status: int = 200) -> Tuple[int, Dict[str, Any], str]:
    out = {"success": True}
    out.update(data)
    return status, out, "application/json"


def _verified_pro_or_err(user: Optional[Dict[str, Any]], role: str) -> Optional[Tuple[int, Dict[str, Any], str]]:
    require(user, roles=PRO_ROLES)
    if not is_verified_professional(int(user["id"]), role):  # type: ignore[index]
        return 403, {"success": False, "error": "Get verified first", "verification_required": True}, "application/json"
    return None


def _validate_evidence_list(raw: Any, label: str = "Evidence") -> Tuple[Optional[List[str]], Optional[str]]:
    if raw is None:
        return [], None
    if not isinstance(raw, list):
        return None, f"{label} must be a list of URLs or /output/... paths."
    if len(raw) > 10:
        return None, f"{label} can have at most 10 items."
    cleaned: List[str] = []
    for item in raw:
        if not isinstance(item, str):
            return None, f"{label} items must be strings."
        s = item.strip()
        if not s:
            continue
        if len(s) > 500:
            return None, f"{label} items must be at most 500 characters."
        low = s.lower()
        if low.startswith("data:"):
            return None, f"{label} cannot contain data: URIs."
        if not (low.startswith("https://") or low.startswith("http://") or s.startswith("/output/")):
            return None, f"{label} items must be http(s) URLs or /output/... paths."
        cleaned.append(s)
    return cleaned, None


def handle_pro(
    method: str,
    path: str,
    query: Dict[str, str],
    payload: Dict[str, Any],
    user: Optional[Dict[str, Any]],
) -> Tuple[int, Dict[str, Any], str]:
    try:
        require(user)
    except AccessError as ae:
        return ae.status, {"success": False, "error": ae.error, **ae.extra}, "application/json"

    uid = int(user["id"])
    role = str(user.get("role") or "homeowner")
    if role == "customer":
        role = "homeowner"

    init_pro_tables()

    try:
        # ------------------------------------------------------------------ JOBS
        if path == "/api/pro/jobs" and method == "GET":
            city = (query.get("city") or "").strip().lower()
            kind = (query.get("kind") or "").strip()
            mine = query.get("mine") == "1"
            with connect() as c:
                if mine:
                    rows = c.execute(
                        "SELECT * FROM pro_jobs WHERE owner_id=? ORDER BY created_at DESC", (uid,)
                    ).fetchall()
                else:
                    rows = c.execute(
                        "SELECT * FROM pro_jobs WHERE status='open' OR owner_id=? ORDER BY created_at DESC",
                        (uid,),
                    ).fetchall()
                items = []
                for r in rows:
                    d = _row_dict(r)
                    if city and city not in str(d.get("city", "")).lower():
                        continue
                    if kind and d.get("kind") != kind:
                        continue
                    bid_cnt = c.execute(
                        "SELECT COUNT(*) AS n FROM pro_bids WHERE job_id=?", (d["id"],)
                    ).fetchone()
                    d["bids_count"] = int(bid_cnt["n"] if isinstance(bid_cnt, dict) or hasattr(bid_cnt, "keys") else bid_cnt[0])
                    d["owner_name"] = _user_name(c, d["owner_id"])
                    items.append(d)
                return _ok({"items": items})

        if path == "/api/pro/jobs" and method == "POST":
            require(user, roles=("homeowner", "customer"))
            title = str(payload.get("title") or "").strip()
            if len(title) < 3:
                return _err(400, "Job title must be at least 3 characters.")
            kind = str(payload.get("kind") or "full_design").strip()
            if kind not in JOB_KINDS:
                kind = "full_design"
            now = _now()
            with connect() as c:
                cur = c.execute(
                    """INSERT INTO pro_jobs(owner_id, project_id, kind, title, city, plot_size,
                       budget_min, budget_max, deadline, status, description, created_at, updated_at)
                       VALUES(?,?,?,?,?,?,?,?,?,'open',?,?,?)""",
                    (
                        uid,
                        str(payload.get("project_id") or ""),
                        kind,
                        title[:160],
                        str(payload.get("city") or "").strip()[:80],
                        str(payload.get("plot_size") or "").strip()[:80],
                        max(0, _int(payload.get("budget_min"))),
                        max(0, _int(payload.get("budget_max"))),
                        str(payload.get("deadline") or "")[:40],
                        str(payload.get("description") or "")[:2000],
                        now,
                        now,
                    ),
                )
                job_id = cur.lastrowid
                row = _row_dict(c.execute("SELECT * FROM pro_jobs WHERE id=?", (job_id,)).fetchone())
                return _ok({"job": row}, 201)

        if path == "/api/pro/jobs/detail" and method == "GET":
            jid = _int(query.get("id"))
            with connect() as c:
                job = c.execute("SELECT * FROM pro_jobs WHERE id=?", (jid,)).fetchone()
                if not job:
                    return _err(404, "Job not found.")
                jd = _row_dict(job)
                if jd["owner_id"] == uid or role == "admin":
                    bids = [_row_dict(b) for b in c.execute("SELECT * FROM pro_bids WHERE job_id=? ORDER BY created_at DESC", (jid,)).fetchall()]
                else:
                    bids = [_row_dict(b) for b in c.execute("SELECT * FROM pro_bids WHERE job_id=? AND pro_id=?", (jid, uid)).fetchall()]
                for b in bids:
                    b["pro_name"] = _user_name(c, b["pro_id"])
                jd["owner_name"] = _user_name(c, jd["owner_id"])
                return _ok({"job": jd, "bids": bids})

        if path == "/api/pro/jobs/close" and method == "POST":
            require(user, roles=("homeowner", "customer"))
            jid = _int(payload.get("job_id") or payload.get("id"))
            with connect() as c:
                job = c.execute("SELECT * FROM pro_jobs WHERE id=?", (jid,)).fetchone()
                if not job or _row_dict(job)["owner_id"] != uid:
                    return _err(404, "Job not found.")
                c.execute("UPDATE pro_jobs SET status='closed', updated_at=? WHERE id=?", (_now(), jid))
                return _ok({"job_id": jid, "status": "closed"})

        # ------------------------------------------------------------------ BIDS
        if path == "/api/pro/bids" and method == "POST":
            ver_err = _verified_pro_or_err(user, role)
            if ver_err:
                return ver_err
            jid = _int(payload.get("job_id"))
            amount = max(0, _int(payload.get("amount")))
            days = max(1, _int(payload.get("days"), 14))
            message = str(payload.get("message") or "").strip()[:1000]
            if amount <= 0:
                return _err(400, "Bid amount (PKR) must be greater than zero.")
            with connect() as c:
                job = c.execute("SELECT * FROM pro_jobs WHERE id=?", (jid,)).fetchone()
                if not job:
                    return _err(404, "Job not found.")
                jd = _row_dict(job)
                if jd["owner_id"] == uid:
                    return _err(403, "You cannot bid on your own job.")
                if jd["status"] != "open":
                    return _err(400, "This job is no longer accepting bids.")
                now = _now()
                existing_bid = c.execute(
                    "SELECT * FROM pro_bids WHERE job_id=? AND pro_id=?",
                    (jid, uid),
                ).fetchone()
                if existing_bid:
                    bid_id = _row_dict(existing_bid)["id"]
                    c.execute(
                        "UPDATE pro_bids SET amount=?, days=?, message=?, status='sent', updated_at=? WHERE id=?",
                        (amount, days, message, now, bid_id),
                    )
                    bid = _row_dict(c.execute("SELECT * FROM pro_bids WHERE id=?", (bid_id,)).fetchone())
                    return _ok({"bid": bid, "updated": True}, 200)
                cur = c.execute(
                    "INSERT INTO pro_bids(job_id, pro_id, amount, days, message, status, created_at, updated_at) VALUES(?,?,?,?,?,'sent',?,?)",
                    (jid, uid, amount, days, message, now, now),
                )
                bid = _row_dict(c.execute("SELECT * FROM pro_bids WHERE id=?", (cur.lastrowid,)).fetchone())
                _notify(
                    c,
                    jd["owner_id"],
                    f"New bid on {jd['title']}",
                    f"{_user_name(c, uid)} bid Rs {amount:,} ({days} days).",
                    _role_link(c, jd["owner_id"], "bids"),
                )
                return _ok({"bid": bid}, 201)

        if path == "/api/pro/bids/mine" and method == "GET":
            require(user, roles=PRO_ROLES)
            with connect() as c:
                rows = c.execute(
                    """SELECT b.*, j.title AS job_title, j.city AS job_city, j.plot_size AS plot_size, j.status AS job_status
                       FROM pro_bids b LEFT JOIN pro_jobs j ON j.id = b.job_id
                       WHERE b.pro_id=? ORDER BY b.created_at DESC""",
                    (uid,),
                ).fetchall()
                return _ok({"items": [_row_dict(r) for r in rows]})

        if path == "/api/pro/bids/decide" and method == "POST":
            bid_id = _int(payload.get("bid_id"))
            decision = str(payload.get("decision") or "").strip().lower()
            with connect() as c:
                bid = c.execute("SELECT * FROM pro_bids WHERE id=?", (bid_id,)).fetchone()
                if not bid:
                    return _err(404, "Bid not found.")
                bd = _row_dict(bid)
                if decision == "withdraw":
                    if bd["pro_id"] != uid:
                        return _err(404, "Bid not found.")
                    c.execute("UPDATE pro_bids SET status='withdrawn', updated_at=? WHERE id=?", (_now(), bid_id))
                    return _ok({"bid_id": bid_id, "status": "withdrawn"})

                require(user, roles=("homeowner", "customer"))
                job = c.execute("SELECT * FROM pro_jobs WHERE id=?", (bd["job_id"],)).fetchone()
                if not job or _row_dict(job)["owner_id"] != uid:
                    return _err(404, "Bid not found.")
                jd = _row_dict(job)
                if decision not in ("shortlisted", "shortlist", "accepted", "accept", "rejected", "reject"):
                    return _err(400, "Invalid decision.")
                norm = {"shortlist": "shortlisted", "accept": "accepted", "reject": "rejected"}.get(decision, decision)
                now = _now()
                c.execute("UPDATE pro_bids SET status=?, updated_at=? WHERE id=?", (norm, now, bid_id))
                contract = None
                if norm == "accepted":
                    if jd["status"] != "open":
                        return _err(409, "This job is no longer open for awarding.")
                    c.execute("UPDATE pro_jobs SET status='awarded', updated_at=? WHERE id=?", (now, jd["id"]))
                    other_bids = [
                        _row_dict(ob)
                        for ob in c.execute(
                            "SELECT id, pro_id FROM pro_bids WHERE job_id=? AND id!=? AND status IN ('sent','shortlisted')",
                            (jd["id"], bid_id),
                        ).fetchall()
                    ]
                    c.execute(
                        "UPDATE pro_bids SET status='rejected', updated_at=? WHERE job_id=? AND id!=? AND status IN ('sent','shortlisted')",
                        (now, jd["id"], bid_id),
                    )
                    for ob in other_bids:
                        _notify(
                            c,
                            ob["pro_id"],
                            "Your bid was rejected",
                            f"Job '{jd['title']}' was awarded to another professional.",
                            _role_link(c, ob["pro_id"], "bids"),
                        )
                    cur = c.execute(
                        """INSERT INTO pro_contracts(job_id, client_id, pro_id, bid_id, title, total, status, created_at, updated_at)
                           VALUES(?,?,?,?,?,?,'active',?,?)""",
                        (jd["id"], uid, bd["pro_id"], bid_id, jd["title"], bd["amount"], now, now),
                    )
                    contract = _row_dict(c.execute("SELECT * FROM pro_contracts WHERE id=?", (cur.lastrowid,)).fetchone())
                _notify(
                    c,
                    bd["pro_id"],
                    f"Your bid was {norm}",
                    f"Job: {jd['title']}",
                    _role_link(c, bd["pro_id"], "bids"),
                )
                return _ok({"bid_id": bid_id, "status": norm, "contract": contract})

        # ------------------------------------------------------------------ QUOTATIONS
        if path == "/api/pro/quotations" and method == "GET":
            with connect() as c:
                rows = c.execute(
                    "SELECT * FROM pro_quotations WHERE pro_id=? OR client_id=? ORDER BY created_at DESC",
                    (uid, uid),
                ).fetchall()
                items = []
                for r in rows:
                    d = _row_dict(r)
                    d["items"] = _json_loads(d.pop("items_json", "[]"), [])
                    d["pro_name"] = _user_name(c, d["pro_id"])
                    d["client_name"] = _user_name(c, d["client_id"])
                    items.append(d)
                return _ok({"items": items})

        if path == "/api/pro/quotations" and method == "POST":
            ver_err = _verified_pro_or_err(user, role)
            if ver_err:
                return ver_err
            client_id = _int(payload.get("client_id"))
            if client_id <= 0:
                return _err(400, "client_id is required.")
            items_in = payload.get("items") or []
            norm_items = []
            total = 0
            for it in items_in:
                qty = max(0.0, float(it.get("qty") or 0))
                rate = max(0, _int(it.get("rate")))
                amt = int(round(qty * rate))
                total += amt
                norm_items.append({
                    "description": str(it.get("description") or "")[:200],
                    "qty": qty,
                    "unit": str(it.get("unit") or "unit")[:30],
                    "rate": rate,
                    "amount": amt,
                })
            status = "sent" if payload.get("send") else "draft"
            now = _now()
            with connect() as c:
                allowed_clients = {cl["id"] for cl in _pro_clients(c, uid)}
                if client_id not in allowed_clients:
                    return _err(403, "You can only send this to your own clients.")
                qid = _int(payload.get("id"))
                if qid > 0:
                    existing = c.execute("SELECT * FROM pro_quotations WHERE id=?", (qid,)).fetchone()
                    if not existing or _row_dict(existing)["pro_id"] != uid:
                        return _err(404, "Quotation not found.")
                    c.execute(
                        "UPDATE pro_quotations SET title=?, items_json=?, total=?, valid_until=?, status=?, updated_at=? WHERE id=?",
                        (
                            str(payload.get("title") or "Quotation")[:160],
                            json.dumps(norm_items),
                            total,
                            str(payload.get("valid_until") or "")[:40],
                            status,
                            now,
                            qid,
                        ),
                    )
                else:
                    cur = c.execute(
                        """INSERT INTO pro_quotations(job_id, project_id, pro_id, client_id, title, items_json, total, valid_until, status, created_at, updated_at)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            _int(payload.get("job_id")) or None,
                            str(payload.get("project_id") or ""),
                            uid,
                            client_id,
                            str(payload.get("title") or "Quotation")[:160],
                            json.dumps(norm_items),
                            total,
                            str(payload.get("valid_until") or "")[:40],
                            status,
                            now,
                            now,
                        ),
                    )
                    qid = cur.lastrowid
                if status == "sent":
                    _notify(c, client_id, "New quotation received", f"Total: Rs {total:,}", _role_link(c, client_id, "quotations"))
                row = _row_dict(c.execute("SELECT * FROM pro_quotations WHERE id=?", (qid,)).fetchone())
                row["items"] = _json_loads(row.pop("items_json", "[]"), [])
                return _ok({"quotation": row}, 201)

        if path == "/api/pro/quotations/decide" and method == "POST":
            require(user, roles=("homeowner", "customer"))
            qid = _int(payload.get("quotation_id"))
            decision = str(payload.get("decision") or "").strip().lower()
            if decision not in ("accepted", "accept", "declined", "decline"):
                return _err(400, "Invalid decision.")
            norm = {"accept": "accepted", "decline": "declined"}.get(decision, decision)
            with connect() as c:
                row = c.execute("SELECT * FROM pro_quotations WHERE id=?", (qid,)).fetchone()
                if not row or _row_dict(row)["client_id"] != uid:
                    return _err(404, "Quotation not found.")
                qd = _row_dict(row)
                now = _now()
                c.execute("UPDATE pro_quotations SET status=?, updated_at=? WHERE id=?", (norm, now, qid))
                contract = None
                if norm == "accepted":
                    cur = c.execute(
                        """INSERT INTO pro_contracts(job_id, client_id, pro_id, quotation_id, title, total, status, created_at, updated_at)
                           VALUES(?,?,?,?,?,?,'active',?,?)""",
                        (qd["job_id"], uid, qd["pro_id"], qid, qd["title"], qd["total"], now, now),
                    )
                    contract = _row_dict(c.execute("SELECT * FROM pro_contracts WHERE id=?", (cur.lastrowid,)).fetchone())
                _notify(c, qd["pro_id"], f"Quotation {norm}", qd["title"], _role_link(c, qd["pro_id"], "quotations"))
                return _ok({"quotation_id": qid, "status": norm, "contract": contract})

        # ------------------------------------------------------------------ CONTRACTS & MILESTONES
        if path == "/api/pro/contracts/mine" and method == "GET":
            with connect() as c:
                rows = c.execute(
                    "SELECT * FROM pro_contracts WHERE client_id=? OR pro_id=? ORDER BY created_at DESC",
                    (uid, uid),
                ).fetchall()
                items = []
                for r in rows:
                    d = _row_dict(r)
                    d["client_name"] = _user_name(c, d["client_id"])
                    d["pro_name"] = _user_name(c, d["pro_id"])
                    d["milestones"] = [
                        _row_dict(m)
                        for m in c.execute("SELECT * FROM pro_milestones WHERE contract_id=? ORDER BY id ASC", (d["id"],)).fetchall()
                    ]
                    items.append(d)
                return _ok({"items": items})

        if path == "/api/pro/milestones" and method == "GET":
            cid = _int(query.get("contract_id"))
            with connect() as c:
                ct = c.execute("SELECT * FROM pro_contracts WHERE id=?", (cid,)).fetchone()
                if not ct or (_row_dict(ct)["client_id"] != uid and _row_dict(ct)["pro_id"] != uid and role != "admin"):
                    return _err(404, "Contract not found.")
                rows = [_row_dict(m) for m in c.execute("SELECT * FROM pro_milestones WHERE contract_id=? ORDER BY id ASC", (cid,)).fetchall()]
                return _ok({"items": rows})

        if path == "/api/pro/milestones" and method == "POST":
            action = str(payload.get("action") or "create").strip().lower()
            now = _now()
            with connect() as c:
                if action == "create":
                    cid = _int(payload.get("contract_id"))
                    ct = c.execute("SELECT * FROM pro_contracts WHERE id=?", (cid,)).fetchone()
                    if not ct or (_row_dict(ct)["client_id"] != uid and _row_dict(ct)["pro_id"] != uid):
                        return _err(404, "Contract not found.")
                    cd = _row_dict(ct)
                    title = str(payload.get("title") or "").strip()
                    if not title:
                        return _err(400, "Milestone title is required.")
                    if _int(payload.get("amount")) < 0:
                        return _err(400, "The milestone amount cannot be less than zero.")
                    amount = max(0, _int(payload.get("amount")))
                    cur = c.execute(
                        "INSERT INTO pro_milestones(contract_id, title, amount, due_date, status, evidence_json, created_at, updated_at) VALUES(?,?,?,?,'pending','[]',?,?)",
                        (cid, title[:160], amount, str(payload.get("due_date") or "")[:40], now, now),
                    )
                    other = cd["pro_id"] if uid == cd["client_id"] else cd["client_id"]
                    _notify(c, other, f"Milestone added: {title}", f"Rs {amount:,}", _role_link(c, other, "contracts"))
                    return _ok({"milestone": _row_dict(c.execute("SELECT * FROM pro_milestones WHERE id=?", (cur.lastrowid,)).fetchone())}, 201)

                mid = _int(payload.get("milestone_id"))
                m = c.execute("SELECT * FROM pro_milestones WHERE id=?", (mid,)).fetchone()
                if not m:
                    return _err(404, "Milestone not found.")
                md = _row_dict(m)
                ct = c.execute("SELECT * FROM pro_contracts WHERE id=?", (md["contract_id"],)).fetchone()
                if not ct or (_row_dict(ct)["client_id"] != uid and _row_dict(ct)["pro_id"] != uid):
                    return _err(404, "Milestone not found.")
                cd = _row_dict(ct)

                cur_status = str(md.get("status") or "pending")

                if action == "update":
                    if cur_status not in ("pending", "rejected"):
                        return _err(409, f"Cannot update a milestone in '{cur_status}' status.")
                    new_title = str(payload.get("title") if "title" in payload else md["title"]).strip()
                    if not new_title:
                        return _err(400, "Milestone title is required.")
                    new_amount = max(0, _int(payload.get("amount"), md["amount"])) if "amount" in payload else md["amount"]
                    c.execute(
                        "UPDATE pro_milestones SET title=?, amount=?, updated_at=? WHERE id=?",
                        (new_title[:160], new_amount, now, mid),
                    )
                    other = cd["pro_id"] if uid == cd["client_id"] else cd["client_id"]
                    _notify(c, other, f"Milestone updated: {new_title[:160]}", f"Rs {new_amount:,}", _role_link(c, other, "contracts"))
                    return _ok({"milestone": _row_dict(c.execute("SELECT * FROM pro_milestones WHERE id=?", (mid,)).fetchone())})

                if action == "submit":
                    if cd["pro_id"] != uid:
                        return _err(403, "Only the assigned professional can submit a milestone.")
                    if cur_status not in ("pending", "rejected"):
                        return _err(409, f"Cannot submit a milestone in '{cur_status}' status.")
                    ev_list, ev_err = _validate_evidence_list(payload.get("evidence"), "Evidence")
                    if ev_err:
                        return _err(400, ev_err)
                    c.execute("UPDATE pro_milestones SET status='submitted', evidence_json=?, updated_at=? WHERE id=?", (json.dumps(ev_list), now, mid))
                    _notify(c, cd["client_id"], f"Milestone submitted: {md['title']}", "Ready for your approval.", _role_link(c, cd["client_id"], "contracts"))
                    return _ok({"milestone_id": mid, "status": "submitted"})

                if action == "approve":
                    if cd["client_id"] != uid:
                        return _err(403, "Only the homeowner can approve a milestone.")
                    if cur_status != "submitted":
                        return _err(409, f"Cannot approve a milestone in '{cur_status}' status.")
                    c.execute("UPDATE pro_milestones SET status='approved', updated_at=? WHERE id=?", (now, mid))
                    _notify(c, cd["pro_id"], f"Milestone approved: {md['title']}", f"Rs {md['amount']:,}", _role_link(c, cd["pro_id"], "earnings"))
                    return _ok({"milestone_id": mid, "status": "approved"})

                if action == "reject":
                    if cd["client_id"] != uid:
                        return _err(403, "Only the homeowner can reject a milestone.")
                    if cur_status != "submitted":
                        return _err(409, f"Cannot reject a milestone in '{cur_status}' status.")
                    c.execute("UPDATE pro_milestones SET status='rejected', updated_at=? WHERE id=?", (now, mid))
                    _notify(c, cd["pro_id"], f"Milestone rejected: {md['title']}", "Please review and resubmit.", _role_link(c, cd["pro_id"], "contracts"))
                    return _ok({"milestone_id": mid, "status": "rejected"})

                if action == "mark_paid":
                    if cd["client_id"] != uid:
                        return _err(403, "Only the homeowner can mark a milestone paid.")
                    if cur_status != "approved":
                        return _err(409, f"Cannot mark paid a milestone in '{cur_status}' status.")
                    c.execute("UPDATE pro_milestones SET status='paid', updated_at=? WHERE id=?", (now, mid))
                    _notify(c, cd["pro_id"], f"Milestone paid: {md['title']}", f"Rs {md['amount']:,}", _role_link(c, cd["pro_id"], "earnings"))
                    return _ok({"milestone_id": mid, "status": "paid"})

                return _err(400, "Unknown milestone action.")

        # ------------------------------------------------------------------ SITE LOGS
        if path == "/api/pro/site_logs" and method == "GET":
            cid = _int(query.get("contract_id"))
            with connect() as c:
                ct = c.execute("SELECT * FROM pro_contracts WHERE id=?", (cid,)).fetchone()
                if not ct or (_row_dict(ct)["client_id"] != uid and _row_dict(ct)["pro_id"] != uid and role != "admin"):
                    return _err(404, "Contract not found.")
                rows = []
                for r in c.execute("SELECT * FROM pro_site_logs WHERE contract_id=? ORDER BY created_at DESC", (cid,)).fetchall():
                    d = _row_dict(r)
                    d["photos"] = _json_loads(d.pop("photos_json", "[]"), [])
                    d["author_name"] = _user_name(c, d["author_id"])
                    rows.append(d)
                return _ok({"items": rows})

        if path == "/api/pro/site_logs" and method == "POST":
            require(user, roles=PRO_ROLES)
            cid = _int(payload.get("contract_id"))
            with connect() as c:
                ct = c.execute("SELECT * FROM pro_contracts WHERE id=?", (cid,)).fetchone()
                if not ct or _row_dict(ct)["pro_id"] != uid:
                    return _err(404, "Contract not found.")
                cd = _row_dict(ct)
                stage = str(payload.get("stage") or "excavation").strip()
                if stage not in SITE_STAGES:
                    stage = "excavation"
                pct = max(0, min(100, _int(payload.get("percent"))))
                note = str(payload.get("note") or "")
                if len(note) > 2000:
                    return _err(400, "Note must be 2000 characters or fewer.")
                photos_list, photos_err = _validate_evidence_list(payload.get("photos"), "Photos")
                if photos_err:
                    return _err(400, photos_err)
                now = _now()
                cur = c.execute(
                    "INSERT INTO pro_site_logs(contract_id, author_id, date, stage, percent, note, photos_json, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (
                        cid,
                        uid,
                        str(payload.get("date") or time.strftime("%Y-%m-%d"))[:20],
                        stage,
                        pct,
                        note,
                        json.dumps(photos_list),
                        now,
                        now,
                    ),
                )
                _notify(c, cd["client_id"], f"New site log: {stage} ({pct}%)", str(payload.get("note") or "")[:120], _role_link(c, cd["client_id"], "contracts"))
                row = _row_dict(c.execute("SELECT * FROM pro_site_logs WHERE id=?", (cur.lastrowid,)).fetchone())
                row["photos"] = _json_loads(row.pop("photos_json", "[]"), [])
                return _ok({"site_log": row}, 201)

        # ------------------------------------------------------------------ CONSULTATIONS
        if path == "/api/pro/consultations" and method == "GET":
            with connect() as c:
                rows = c.execute(
                    "SELECT * FROM pro_consultations WHERE pro_id=? OR client_id=? ORDER BY start_at ASC",
                    (uid, uid),
                ).fetchall()
                items = []
                for r in rows:
                    d = _row_dict(r)
                    d["pro_name"] = _user_name(c, d["pro_id"])
                    d["client_name"] = _user_name(c, d["client_id"])
                    items.append(d)
                return _ok({"items": items})

        if path == "/api/pro/consultations" and method == "POST":
            action = str(payload.get("action") or "request").strip().lower()
            now = _now()
            with connect() as c:
                if action == "request":
                    has_pro_payload = _int(payload.get("pro_id")) > 0
                    has_client_payload = _int(payload.get("client_id")) > 0
                    if has_pro_payload and has_client_payload:
                        return _err(403, "Cannot specify both pro_id and client_id in a consultation request.")
                    if role in PRO_ROLES:
                        if has_pro_payload:
                            return _err(403, "Professionals cannot specify pro_id.")
                        pro_id = uid
                        client_id = _int(payload.get("client_id"))
                        if client_id <= 0:
                            return _err(400, "client_id is required.")
                        other_row = c.execute("SELECT id, role FROM users WHERE id=?", (client_id,)).fetchone()
                        if not other_row:
                            return _err(403, "Target homeowner account not found.")
                        other_role = str(_row_dict(other_row).get("role") or "")
                        if other_role not in ("homeowner", "customer"):
                            return _err(403, "Consultations must be booked with a homeowner.")
                        if client_id not in {cl["id"] for cl in _pro_clients(c, uid)}:
                            return _err(403, "You can only send this to your own clients.")
                    elif role == "homeowner":
                        if has_client_payload:
                            return _err(403, "Homeowners cannot specify client_id.")
                        client_id = uid
                        pro_id = _int(payload.get("pro_id"))
                        if pro_id <= 0:
                            return _err(400, "pro_id is required.")
                        other_row = c.execute("SELECT id, role FROM users WHERE id=?", (pro_id,)).fetchone()
                        if not other_row:
                            return _err(403, "Target professional account not found.")
                        other_role = str(_row_dict(other_row).get("role") or "")
                        if other_role not in PRO_ROLES:
                            return _err(403, "Consultations must be booked with an architect or contractor.")
                    else:
                        return _err(403, "Only homeowners and professionals can book consultations.")

                    notes = str(payload.get("notes") or "")
                    if len(notes) > 2000:
                        return _err(400, "Notes must be 2000 characters or fewer.")
                    cur = c.execute(
                        "INSERT INTO pro_consultations(pro_id, client_id, requested_by, project_id, start_at, minutes, mode, status, notes, created_at, updated_at) VALUES(?,?,?,?,?,?,?,'requested',?,?,?)",
                        (
                            pro_id,
                            client_id,
                            uid,
                            str(payload.get("project_id") or ""),
                            str(payload.get("start_at") or "")[:40],
                            max(15, min(180, _int(payload.get("minutes"), 30))),
                            str(payload.get("mode") or "video")[:20],
                            notes,
                            now,
                            now,
                        ),
                    )
                    other = pro_id if uid == client_id else client_id
                    _notify(c, other, "Consultation requested", str(payload.get("start_at") or ""), _role_link(c, other, "consultations"))
                    return _ok({"consultation": _row_dict(c.execute("SELECT * FROM pro_consultations WHERE id=?", (cur.lastrowid,)).fetchone())}, 201)

                cid = _int(payload.get("consultation_id"))
                row = c.execute("SELECT * FROM pro_consultations WHERE id=?", (cid,)).fetchone()
                if not row or (_row_dict(row)["pro_id"] != uid and _row_dict(row)["client_id"] != uid):
                    return _err(404, "Consultation not found.")
                cd = _row_dict(row)
                cur_status = str(cd.get("status") or "requested")
                if action not in ("confirm", "done", "cancel"):
                    return _err(400, "Invalid consultation action.")
                if action == "confirm":
                    if cur_status != "requested":
                        return _err(409, f"Cannot confirm a consultation in '{cur_status}' status.")
                    if cd.get("requested_by") and int(cd["requested_by"]) == uid:
                        return _err(409, "Only the other party can confirm a consultation request.")
                elif action == "done":
                    if uid != int(cd["pro_id"]):
                        return _err(409, "Only the professional can mark a consultation done.")
                    if cur_status != "confirmed":
                        return _err(409, f"Cannot mark done a consultation in '{cur_status}' status.")
                elif action == "cancel":
                    if cur_status not in ("requested", "confirmed"):
                        return _err(409, f"Cannot cancel a consultation in '{cur_status}' status.")
                next_st = {"confirm": "confirmed", "done": "done", "cancel": "cancelled"}[action]
                c.execute("UPDATE pro_consultations SET status=?, updated_at=? WHERE id=?", (next_st, now, cid))
                other = cd["pro_id"] if uid == cd["client_id"] else cd["client_id"]
                _notify(c, other, f"Consultation {next_st}", cd["start_at"], _role_link(c, other, "consultations"))
                return _ok({"consultation_id": cid, "status": next_st})

        # ------------------------------------------------------------------ CLIENTS PICKER
        if path == "/api/pro/clients" and method == "GET":
            require(user, roles=PRO_ROLES)
            with connect() as c:
                return _ok({"items": _pro_clients(c, uid)})

        # ------------------------------------------------------------------ PORTFOLIO & AVAILABILITY
        if path == "/api/pro/portfolio" and method == "GET":
            target_id = _int(query.get("pro_id"), uid)
            with connect() as c:
                sql = (
                    "SELECT * FROM pro_portfolio_items WHERE pro_id=? ORDER BY created_at DESC"
                    if target_id == uid
                    else "SELECT * FROM pro_portfolio_items WHERE pro_id=? AND hidden=0 ORDER BY created_at DESC"
                )
                rows = []
                for r in c.execute(sql, (target_id,)).fetchall():
                    d = _row_dict(r)
                    d["images"] = _json_loads(d.pop("images_json", "[]"), [])
                    d["hidden"] = bool(d.get("hidden", 0))
                    rows.append(d)
                return _ok({"items": rows})

        if path == "/api/pro/portfolio" and method == "POST":
            require(user, roles=PRO_ROLES)
            act = str(payload.get("action") or "create").strip().lower()
            if act == "delete":
                pid = _int(payload.get("id"))
                with connect() as c:
                    row = c.execute("SELECT * FROM pro_portfolio_items WHERE id=?", (pid,)).fetchone()
                    if not row or _row_dict(row)["pro_id"] != uid:
                        return _err(404, "Portfolio item not found.")
                    c.execute("DELETE FROM pro_portfolio_items WHERE id=?", (pid,))
                    return _ok({"deleted": pid})
            if act == "toggle_hide":
                pid = _int(payload.get("id"))
                with connect() as c:
                    row = c.execute("SELECT * FROM pro_portfolio_items WHERE id=?", (pid,)).fetchone()
                    if not row or _row_dict(row)["pro_id"] != uid:
                        return _err(404, "Portfolio item not found.")
                    cur_hidden = int(_row_dict(row).get("hidden") or 0)
                    new_hidden = 1 if ("hidden" not in payload and not cur_hidden) or payload.get("hidden") is True else 0
                    if "hidden" in payload:
                        new_hidden = 1 if payload.get("hidden") else 0
                    c.execute("UPDATE pro_portfolio_items SET hidden=?, updated_at=? WHERE id=?", (new_hidden, _now(), pid))
                    updated = _row_dict(c.execute("SELECT * FROM pro_portfolio_items WHERE id=?", (pid,)).fetchone())
                    updated["images"] = _json_loads(updated.pop("images_json", "[]"), [])
                    updated["hidden"] = bool(updated.get("hidden", 0))
                    return _ok({"item": updated})
            if act == "update":
                pid = _int(payload.get("id"))
                title = str(payload.get("title") or "").strip()
                if not title:
                    return _err(400, "Title is required.")
                now = _now()
                with connect() as c:
                    row = c.execute("SELECT * FROM pro_portfolio_items WHERE id=?", (pid,)).fetchone()
                    if not row or _row_dict(row)["pro_id"] != uid:
                        return _err(404, "Portfolio item not found.")
                    c.execute(
                        "UPDATE pro_portfolio_items SET title=?, city=?, year=?, plot_size=?, images_json=?, description=?, updated_at=? WHERE id=?",
                        (
                            title[:160],
                            str(payload.get("city") or "")[:80],
                            str(payload.get("year") or "")[:10],
                            str(payload.get("plot_size") or "")[:60],
                            json.dumps(payload.get("images") or []),
                            str(payload.get("description") or "")[:1000],
                            now,
                            pid,
                        ),
                    )
                    updated = _row_dict(c.execute("SELECT * FROM pro_portfolio_items WHERE id=?", (pid,)).fetchone())
                    updated["images"] = _json_loads(updated.pop("images_json", "[]"), [])
                    updated["hidden"] = bool(updated.get("hidden", 0))
                    return _ok({"item": updated})
            title = str(payload.get("title") or "").strip()
            if not title:
                return _err(400, "Title is required.")
            now = _now()
            with connect() as c:
                cur = c.execute(
                    "INSERT INTO pro_portfolio_items(pro_id, title, city, year, plot_size, images_json, description, hidden, created_at, updated_at) VALUES(?,?,?,?,?,?,?,0,?,?)",
                    (
                        uid,
                        title[:160],
                        str(payload.get("city") or "")[:80],
                        str(payload.get("year") or "")[:10],
                        str(payload.get("plot_size") or "")[:60],
                        json.dumps(payload.get("images") or []),
                        str(payload.get("description") or "")[:1000],
                        now,
                        now,
                    ),
                )
                row = _row_dict(c.execute("SELECT * FROM pro_portfolio_items WHERE id=?", (cur.lastrowid,)).fetchone())
                row["images"] = _json_loads(row.pop("images_json", "[]"), [])
                row["hidden"] = bool(row.get("hidden", 0))
                return _ok({"item": row}, 201)

        if path == "/api/pro/availability" and method == "GET":
            target_id = _int(query.get("pro_id"), uid)
            with connect() as c:
                rows = [_row_dict(r) for r in c.execute("SELECT * FROM pro_availability WHERE pro_id=? ORDER BY weekday ASC", (target_id,)).fetchall()]
                return _ok({"items": rows})

        if path == "/api/pro/availability" and method in ("POST", "PUT"):
            require(user, roles=PRO_ROLES)
            slots = payload.get("slots") or []
            now = _now()
            with connect() as c:
                c.execute("DELETE FROM pro_availability WHERE pro_id=?", (uid,))
                for s in slots:
                    c.execute(
                        "INSERT INTO pro_availability(pro_id, weekday, start_hhmm, end_hhmm, created_at, updated_at) VALUES(?,?,?,?,?,?)",
                        (uid, max(0, min(6, _int(s.get("weekday")))), str(s.get("start_hhmm") or "10:00")[:10], str(s.get("end_hhmm") or "17:00")[:10], now, now),
                    )
                rows = [_row_dict(r) for r in c.execute("SELECT * FROM pro_availability WHERE pro_id=? ORDER BY weekday ASC", (uid,)).fetchall()]
                return _ok({"items": rows})

        # ------------------------------------------------------------------ STATS
        if path == "/api/pro/stats" and method == "GET":
            month_start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp()
            with connect() as c:
                open_jobs = _one(c.execute("SELECT COUNT(*) FROM pro_jobs WHERE status='open'").fetchone())
                bids_sent = _one(c.execute("SELECT COUNT(*) FROM pro_bids WHERE pro_id=?", (uid,)).fetchone())
                active_bids = _one(c.execute(
                    "SELECT COUNT(*) FROM pro_bids WHERE pro_id=? AND status IN ('sent','shortlisted')",
                    (uid,),
                ).fetchone())
                bids_won = _one(c.execute("SELECT COUNT(*) FROM pro_bids WHERE pro_id=? AND status='accepted'", (uid,)).fetchone())
                active_contracts = _one(c.execute(
                    "SELECT COUNT(*) FROM pro_contracts WHERE (pro_id=? OR client_id=?) AND status='active'",
                    (uid, uid),
                ).fetchone())
                milestones_waiting = _one(c.execute(
                    """SELECT COUNT(*) FROM pro_milestones m
                       JOIN pro_contracts ct ON ct.id = m.contract_id
                       WHERE ct.pro_id=? AND m.status IN ('pending','submitted','rejected')""",
                    (uid,),
                ).fetchone())
                paid_row = _one(c.execute(
                    """SELECT COALESCE(SUM(m.amount), 0) FROM pro_milestones m
                       JOIN pro_contracts ct ON ct.id = m.contract_id
                       WHERE ct.pro_id=? AND m.status='paid'""",
                    (uid,),
                ).fetchone())
                month_paid_row = _one(c.execute(
                    """SELECT COALESCE(SUM(m.amount), 0) FROM pro_milestones m
                       JOIN pro_contracts ct ON ct.id = m.contract_id
                       WHERE ct.pro_id=? AND m.status='paid' AND m.updated_at >= ?""",
                    (uid, month_start),
                ).fetchone())
                pending_row = _one(c.execute(
                    """SELECT COALESCE(SUM(m.amount), 0) FROM pro_milestones m
                       JOIN pro_contracts ct ON ct.id = m.contract_id
                       WHERE ct.pro_id=? AND m.status IN ('pending','submitted','approved')""",
                    (uid,),
                ).fetchone())
                return _ok({
                    "open_jobs": int(open_jobs or 0),
                    "bids_sent": int(bids_sent or 0),
                    "active_bids": int(active_bids or 0),
                    "bids_won": int(bids_won or 0),
                    "active_contracts": int(active_contracts or 0),
                    "milestones_waiting": int(milestones_waiting or 0),
                    "earnings_paid_pkr": int(paid_row or 0),
                    "earnings_this_month_pkr": int(month_paid_row or 0),
                    "earnings_pending_pkr": int(pending_row or 0),
                })

        return _err(404, "Unknown pro_work endpoint.")
    except AccessError as ae:
        return ae.status, {"success": False, "error": ae.error, **ae.extra}, "application/json"
