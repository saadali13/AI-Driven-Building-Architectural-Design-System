"""Architect design review: the homeowner sends a design to an architect of their choice, the architect checks it
against the society's / authority's rules and stamps it with their own government-registered stamp outside
ArchiCraft (AutoCAD or any other tool), then gives it to the homeowner.

ArchiCraft takes no fee and prints no stamp: the website is a design tool, not an approving body.
Each verified architect sets their own review price, turnaround and terms (review_offers); the marketplace and
the design workspace list architects who offer reviews. Payment is between the homeowner and the architect.

Request status: requested -> accepted -> approved | changes_requested
                requested -> declined (architect) | cancelled (homeowner)
An accepted request lets that architect open the design and export clean PDF / AutoCAD (DXF) files of it, whatever
their own plan, so they can finish and stamp the drawings in their own software.
"""
from __future__ import annotations

import secrets
import time
from typing import Any, Dict, List, Optional

from .db import connect

OPEN = ("requested", "accepted")
EXPORT_OK = ("accepted", "approved", "changes_requested")
RESULTS = {"approve": "approved", "changes": "changes_requested"}
MAX_PRICE_PKR = 10_000_000

_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS review_offers (user_id INTEGER PRIMARY KEY, price_pkr INTEGER NOT NULL, "
    "turnaround_days INTEGER NOT NULL DEFAULT 7, description TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL "
    "DEFAULT 1, updated_at REAL NOT NULL)",
    "CREATE TABLE IF NOT EXISTS architect_reviews (id TEXT PRIMARY KEY, root_id TEXT NOT NULL, version INTEGER NOT "
    "NULL, owner_id INTEGER NOT NULL, architect_id INTEGER NOT NULL, status TEXT NOT NULL, price_pkr INTEGER NOT NULL "
    "DEFAULT 0, message TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', created_at REAL NOT NULL, "
    "updated_at REAL NOT NULL, decided_at REAL)",
    "CREATE INDEX IF NOT EXISTS architect_reviews_root ON architect_reviews (root_id)",
    "CREATE INDEX IF NOT EXISTS architect_reviews_arch ON architect_reviews (architect_id)",
)
_READY: set = set()


class ReviewError(Exception):
    def __init__(self, status: int, error: str):
        super().__init__(error)
        self.status, self.error = status, error


def _table(c: Any) -> None:
    from . import db as _db
    key = _db.backend() + ":" + (_db.database_url() or str(_db.db_path()))
    if key in _READY:
        return
    for sql in _SCHEMA:
        c.execute(sql.replace(" REAL", " DOUBLE PRECISION") if _db.backend() == "postgres" else sql)
    if _db.backend() == "postgres":
        for t in ("review_offers", "architect_reviews"):
            c.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    _READY.add(key)


def _uid(user: Optional[Dict[str, Any]]) -> int:
    if not user or not user.get("id"):
        raise ReviewError(401, "Please log in to continue.")
    return int(user["id"])


def _verified_architect(con: Any, uid: int) -> bool:
    from .access import is_verified_professional
    row = con.execute("SELECT role FROM users WHERE id=?", (uid,)).fetchone()
    return bool(row) and row["role"] == "architect" and is_verified_professional(uid, "architect", con=con)


def _offer_dict(r: Any) -> Dict[str, Any]:
    return {"price_pkr": int(r["price_pkr"]), "turnaround_days": int(r["turnaround_days"]),
            "description": r["description"], "active": bool(r["active"])}


# --------------------------------------------------------------------------------------------- architect offer
def get_offer(user: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    uid = _uid(user)
    with connect() as c:
        _table(c)
        r = c.execute("SELECT * FROM review_offers WHERE user_id=?", (uid,)).fetchone()
    return _offer_dict(r) if r else None


def save_offer(user: Optional[Dict[str, Any]], price_pkr: Any, turnaround_days: Any = 7, description: str = "",
               active: Any = True) -> Dict[str, Any]:
    """A verified architect sets their own design-review price (PKR), turnaround and what is included."""
    uid = _uid(user)
    try:
        price = int(round(float(price_pkr)))
        days = int(turnaround_days or 7)
    except (TypeError, ValueError):
        raise ReviewError(422, "Enter the price in PKR and the turnaround in days.")
    if not 0 < price <= MAX_PRICE_PKR:
        raise ReviewError(422, "The price must be more than 0 PKR.")
    if not 1 <= days <= 90:
        raise ReviewError(422, "Turnaround must be 1 to 90 days.")
    desc = str(description or "").strip()[:1000]
    with connect() as c:
        _table(c)
        if not _verified_architect(c, uid):
            raise ReviewError(403, "Only verified architects can offer design reviews. Get verified first.")
        c.execute("INSERT INTO review_offers (user_id, price_pkr, turnaround_days, description, active, updated_at) "
                  "VALUES (?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET price_pkr=excluded.price_pkr, "
                  "turnaround_days=excluded.turnaround_days, description=excluded.description, "
                  "active=excluded.active, updated_at=excluded.updated_at",
                  (uid, price, days, desc, 1 if active else 0, time.time()))
        return _offer_dict(c.execute("SELECT * FROM review_offers WHERE user_id=?", (uid,)).fetchone())


def offers_for(con: Any, user_ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """Active offers of these users (marketplace cards), in one query."""
    _table(con)
    ids = sorted({int(u) for u in user_ids if u is not None})
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    rows = con.execute(f"SELECT * FROM review_offers WHERE active=1 AND user_id IN ({marks})", tuple(ids)).fetchall()
    return {int(r["user_id"]): _offer_dict(r) for r in rows}


def architects(city: str = "", limit: int = 50) -> List[Dict[str, Any]]:
    """Verified architects who offer design reviews, cheapest first (city match first when a city is given)."""
    from .access import is_verified_professional
    with connect() as c:
        _table(c)
        rows = c.execute("SELECT o.*, u.name, u.role, COALESCE(p.city, '') AS city FROM review_offers o JOIN users u "
                         "ON u.id=o.user_id LEFT JOIN user_profiles p ON p.user_id=o.user_id WHERE o.active=1 AND "
                         "u.role='architect' ORDER BY o.price_pkr LIMIT ?", (int(limit) * 3,)).fetchall()
        out = []
        for r in rows:
            if not is_verified_professional(int(r["user_id"]), "architect", con=c):
                continue
            listing = c.execute("SELECT id FROM mk_listings WHERE owner_id=? AND status='live' ORDER BY updated_at "
                                "DESC LIMIT 1", (r["user_id"],)).fetchone()
            out.append(dict(_offer_dict(r), architect_id=int(r["user_id"]), name=r["name"] or "Architect",
                            city=r["city"] or "", listing_id=listing["id"] if listing else None))
    want = (city or "").strip().lower()
    if want:
        out.sort(key=lambda a: (a["city"].lower() != want, a["price_pkr"]))
    return out[:limit]


# ------------------------------------------------------------------------------------------------- homeowner
def _public(r: Any, names: Optional[Dict[int, str]] = None) -> Dict[str, Any]:
    d = dict(r)
    out = {k: d.get(k) for k in ("id", "root_id", "version", "status", "price_pkr", "message", "notes",
                                  "created_at", "updated_at", "decided_at", "architect_id", "owner_id")}
    if names is not None:
        out["architect_name"] = names.get(int(d["architect_id"]), "Architect")
        out["owner_name"] = names.get(int(d["owner_id"]), "Homeowner")
    return out


def _names(con: Any, ids: List[int]) -> Dict[int, str]:
    ids = sorted({int(i) for i in ids})
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    return {int(r["id"]): (r["name"] or "") for r in
            con.execute(f"SELECT id, name FROM users WHERE id IN ({marks})", tuple(ids)).fetchall()}


def request(user: Optional[Dict[str, Any]], root_id: str, architect_id: Any, message: str = "",
            version: Optional[int] = None) -> Dict[str, Any]:
    """The owner sends one version to an architect who offers reviews; the design is shared with them."""
    from . import projects as P
    uid = _uid(user)
    root_id = str(root_id or "").strip()
    owner = P.owner_of(root_id)
    if owner is None:
        raise ReviewError(404, "Project not found.")
    if int(owner) != uid:
        raise ReviewError(403, "Only the owner of this design can send it for review.")
    try:
        aid = int(architect_id)
    except (TypeError, ValueError):
        raise ReviewError(422, "Choose an architect.")
    with connect() as c:
        _table(c)
        proj = c.execute("SELECT latest_version, title FROM projects WHERE root_id=? AND deleted=0", (root_id,)).fetchone()
        if not proj:
            raise ReviewError(404, "Project not found.")
        ver = int(version or proj["latest_version"])
        if not 1 <= ver <= int(proj["latest_version"]):
            raise ReviewError(422, "That version does not exist.")
        offer = c.execute("SELECT * FROM review_offers WHERE user_id=? AND active=1", (aid,)).fetchone()
        if not offer or not _verified_architect(c, aid):
            raise ReviewError(404, "This architect does not offer design reviews at the moment.")
        open_ = c.execute("SELECT * FROM architect_reviews WHERE root_id=? AND version=? AND architect_id=? AND status "
                          "IN ('requested','accepted')", (root_id, ver, aid)).fetchone()
        if open_:
            return _public(open_, _names(c, [open_["architect_id"], open_["owner_id"]]))
        rid = "ar_" + secrets.token_hex(6)
        now = time.time()
        c.execute("INSERT INTO architect_reviews (id, root_id, version, owner_id, architect_id, status, price_pkr, "
                  "message, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (rid, root_id, ver, uid, aid, "requested", int(offer["price_pkr"]),
                   str(message or "").strip()[:1000], now, now))
        # the architect can open the design (view only until the homeowner hires them)
        if not c.execute("SELECT 1 AS x FROM project_shares WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
                         (root_id, aid)).fetchone():
            c.execute("INSERT INTO project_shares (id, root_id, owner_id, user_id, message, created_at) VALUES "
                      "(?,?,?,?,?,?)", ("sh" + secrets.token_hex(6), root_id, uid, aid,
                                        "Design review request", now))
        row = c.execute("SELECT * FROM architect_reviews WHERE id=?", (rid,)).fetchone()
        out = _public(row, _names(c, [aid, uid]))
    _notify(aid, "New design review request",
            f"{user.get('name') or 'A homeowner'} asked you to review {proj['title'] or root_id} (version {ver}) "
            f"for PKR {int(offer['price_pkr']):,}.", "/app/architect/reviews")
    return out


def status_for(user: Optional[Dict[str, Any]], root_id: str) -> Dict[str, Any]:
    from . import projects as P
    if not user or not P.can_access(user, root_id, True):
        raise ReviewError(404, "Project not found.")
    with connect() as c:
        _table(c)
        rows = c.execute("SELECT * FROM architect_reviews WHERE root_id=? ORDER BY created_at DESC LIMIT 30",
                         (root_id,)).fetchall()
        names = _names(c, [r["architect_id"] for r in rows] + [r["owner_id"] for r in rows])
        proj = c.execute("SELECT latest_version FROM projects WHERE root_id=?", (root_id,)).fetchone()
    return {"latest_version": int(proj["latest_version"]) if proj else None,
            "reviews": [_public(r, names) for r in rows]}


def cancel(user: Optional[Dict[str, Any]], review_id: str) -> Dict[str, Any]:
    uid = _uid(user)
    with connect() as c:
        _table(c)
        r = c.execute("SELECT * FROM architect_reviews WHERE id=?", (str(review_id),)).fetchone()
        if not r or int(r["owner_id"]) != uid:
            raise ReviewError(404, "Review request not found.")
        if r["status"] != "requested":
            raise ReviewError(409, "Only a request the architect has not accepted yet can be cancelled.")
        c.execute("UPDATE architect_reviews SET status='cancelled', updated_at=? WHERE id=?", (time.time(), r["id"]))
        return _public(c.execute("SELECT * FROM architect_reviews WHERE id=?", (r["id"],)).fetchone())


# ------------------------------------------------------------------------------------------------- architect
def inbox(user: Optional[Dict[str, Any]], status: str = "open") -> List[Dict[str, Any]]:
    uid = _uid(user)
    with connect() as c:
        _table(c)
        if status == "open":
            rows = c.execute("SELECT * FROM architect_reviews WHERE architect_id=? AND status IN ('requested','accepted') "
                             "ORDER BY created_at", (uid,)).fetchall()
        else:
            rows = c.execute("SELECT * FROM architect_reviews WHERE architect_id=? ORDER BY created_at DESC LIMIT 100",
                             (uid,)).fetchall()
        names = _names(c, [r["owner_id"] for r in rows] + [uid])
        titles = {}
        for r in rows:
            if r["root_id"] not in titles:
                t = c.execute("SELECT title FROM projects WHERE root_id=?", (r["root_id"],)).fetchone()
                titles[r["root_id"]] = (t["title"] if t else "") or r["root_id"]
    return [dict(_public(r, names), project_title=titles.get(r["root_id"], "")) for r in rows]


def respond(user: Optional[Dict[str, Any]], review_id: str, action: str, notes: str = "") -> Dict[str, Any]:
    """accept / decline a request, or finish an accepted one: approve (the architect stamps it outside ArchiCraft)
    or changes (what the homeowner should change)."""
    uid = _uid(user)
    notes = str(notes or "").strip()[:2000]
    with connect() as c:
        _table(c)
        r = c.execute("SELECT * FROM architect_reviews WHERE id=?", (str(review_id),)).fetchone()
        if not r or int(r["architect_id"]) != uid:
            raise ReviewError(404, "Review request not found.")
        now = time.time()
        if action in ("accept", "decline"):
            if r["status"] != "requested":
                raise ReviewError(409, "This request was already answered.")
            new = "accepted" if action == "accept" else "declined"
            c.execute("UPDATE architect_reviews SET status=?, notes=?, updated_at=? WHERE id=?",
                      (new, notes, now, r["id"]))
        elif action in RESULTS:
            if r["status"] != "accepted":
                raise ReviewError(409, "Accept the request before you finish the review.")
            if action == "changes" and len(notes) < 10:
                raise ReviewError(422, "Tell the homeowner what to change (at least 10 characters).")
            c.execute("UPDATE architect_reviews SET status=?, notes=?, updated_at=?, decided_at=? WHERE id=?",
                      (RESULTS[action], notes, now, now, r["id"]))
        else:
            raise ReviewError(422, "Unknown action.")
        row = c.execute("SELECT * FROM architect_reviews WHERE id=?", (r["id"],)).fetchone()
        names = _names(c, [row["architect_id"], row["owner_id"]])
    msg = {"accepted": ("Your design review was accepted", "The architect is checking your design."),
           "declined": ("Your design review was declined", notes or "The architect cannot take this review."),
           "approved": ("Your design was approved by the architect",
                        "The architect will give you the stamped drawings. " + notes),
           "changes_requested": ("The architect asked for changes", notes)}[row["status"]]
    _notify(int(row["owner_id"]), msg[0], msg[1].strip(), f"/app/workspace?project_id={row['root_id']}&tab=cost")
    return _public(row, names)


def can_export(user: Optional[Dict[str, Any]], root_id: Optional[str]) -> bool:
    """An architect reviewing this design may export clean PDF and AutoCAD files of it."""
    if not user or not user.get("id") or not root_id or user.get("role") != "architect":
        return False
    with connect() as c:
        _table(c)
        return c.execute("SELECT 1 AS x FROM architect_reviews WHERE root_id=? AND architect_id=? AND status IN "
                         "('accepted','approved','changes_requested')", (root_id, int(user["id"]))).fetchone() is not None


def _notify(uid: int, title: str, body: str, link: str) -> None:
    try:
        from .community import notify
        notify(int(uid), "design_review", title, body, link)
    except Exception as e:
        print(f"[design review] notice not sent: {type(e).__name__}")
