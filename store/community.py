"""Professional verification, marketplace, messaging with moderation, complaints and user notices.

Two sides in one module:
  * user endpoints   (/api/verification/*, /api/marketplace/*, /api/messages/*, /api/complaint*, /api/report,
                      /api/me/notices*)  -> handle_user()
  * admin endpoints  (/api/admin/verification*, marketplace/*, moderation/*, complaint*)  -> registered into
                      store.admin_api.ROUTES (scopes, reasons, audit log as in the other admin batches)

Privacy rules kept here:
  * verification documents are private files under instance/uploads; admins open them through a short-lived
    signed link and every opening is audited. No CNIC images are asked for - only professional registrations.
  * admins never browse private chats: they see a message only when someone reported it (or the automatic filter
    flagged it), with at most five messages of context, and that opening is audited.
  * ArchiCraft does not hold payments: complaint "payment" category gets guidance only.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import os
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from . import admin_api as A
from . import accounts, settings
from .access import AccessError, is_verified_professional, require
from .db import connect, instance_dir

JSON = A.JSON
KINDS = ("architect", "contractor")
PRO_ROLES = KINDS
PROVIDER_ONLY_CATEGORIES = {"structural_engineers", "interior_designers", "electrical_plumbing", "materials", "provider", "providers"}
FIELDS = {
    "architect": {"required": ["pcatp_number", "name_on_certificate", "registration_valid_until", "firm_name", "firm_address"],
                  "optional": ["portfolio_url", "city", "phone"]},
    "contractor": {"required": ["pec_licence_number", "pec_category", "company_name", "ntn", "office_address", "phone"],
                   "optional": ["past_projects", "city", "website"]},
}
CHECKLIST = {
    "architect": ["PCATP registration number found on the public register", "Name on certificate matches the account",
                  "Registration valid until a future date", "Firm name and address confirmed"],
    "contractor": ["PEC constructor licence number and category confirmed", "Company registration / NTN confirmed",
                   "Office address confirmed", "Contact confirmed"],
}
DOC_MIME = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}
DOC_MAX_BYTES = 5 * 1024 * 1024
DOC_MAX_COUNT = 6
REPORT_REASONS = ("spam", "harassment", "fraud", "off_platform_payment", "inappropriate", "other")
COMPLAINT_CATEGORIES = ("service_quality", "payment", "fraud", "abusive_behaviour", "design_or_estimate", "account", "other")
PRIORITIES = ("low", "normal", "high", "urgent")
COMPLAINT_STATUSES = ("new", "assigned", "waiting_on_user", "investigating", "resolved", "closed")
SLA_FIRST_RESPONSE_H = 24
SLA_RESOLUTION_D = 7
DEFAULT_CATEGORIES = [("architects", "Architects"), ("structural_engineers", "Structural engineers"),
                      ("contractors", "Contractors & builders"), ("interior_designers", "Interior designers"),
                      ("electrical_plumbing", "Electrical & plumbing engineers"), ("materials", "Material suppliers")]
CATEGORY_ALIASES = {"engineers": "structural_engineers", "structural": "structural_engineers",
                    "interiors": "interior_designers", "interior": "interior_designers", "suppliers": "materials",
                    "material_suppliers": "materials", "contractor": "contractors", "architect": "architects",
                    "mep": "electrical_plumbing"}
DEFAULT_RULES = {"keywords": ["advance payment outside", "pay me directly", "whatsapp me", "easypaisa", "jazzcash"],
                 "block_links": True, "flag_phone_numbers": True}
_SIGN_KEY = (os.environ.get("ARCHAI_DOWNLOAD_SECRET") or uuid.uuid4().hex + uuid.uuid4().hex).encode()
_RATE: Dict[int, List[float]] = {}


class UserError(Exception):
    def __init__(self, status: int, error: str, **extra):
        super().__init__(error)
        self.status, self.error, self.extra = status, error, extra


def _now() -> float:
    return time.time()


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _j(v, default):
    try:
        return json.loads(v) if v else default
    except Exception:
        return default


def _text(payload, key, lo, hi, label=None) -> str:
    v = str(payload.get(key) or "").strip()
    if not lo <= len(v) <= hi:
        raise UserError(422, f"{label or key} must be {lo} to {hi} characters.", field_errors={key: f"{lo}-{hi} characters"})
    return v


def _feature(name: str, label: str) -> None:
    if not settings.get(name):
        raise UserError(403, f"{label} is not open yet.", feature=name)


def notify(user_id: int, kind: str, title: str, body: str = "", link: Optional[str] = None) -> None:
    with connect() as con:
        con.execute("INSERT INTO notices (id, user_id, kind, title, body, link, created_at) VALUES (?,?,?,?,?,?,?)",
                    (_id("nt"), user_id, kind, title[:200], body[:2000], link, _now()))
    _email_too(user_id, kind, title, body, link)


def _email_too(user_id: int, kind: str, title: str, body: str, link: Optional[str]) -> None:
    """The same news by email, for a person who is not on the site (store/emails.py decides whether and how)."""
    try:
        from . import emails
        emails.for_notice(user_id, kind, title, body, link)
    except Exception as e:
        print(f"[email] notice not queued: {type(e).__name__}")


def _user_brief(con, uid) -> Optional[Dict[str, Any]]:
    if uid is None:
        return None
    r = con.execute("SELECT id, name, email, role FROM users WHERE id=?", (uid,)).fetchone()
    return {"id": r["id"], "name": r["name"], "email_masked": A.mask_email(r["email"]), "role": r["role"]} if r else None


def verified_badge(con, user_id: int) -> Optional[Dict[str, Any]]:
    r = con.execute("SELECT kind, valid_until FROM verifications WHERE user_id=? AND status='approved' "
                    "ORDER BY decided_at DESC LIMIT 1", (user_id,)).fetchone()
    if r and (r["valid_until"] is None or float(r["valid_until"]) > _now()):
        return {"kind": r["kind"], "valid_until": r["valid_until"]}
    return None


def _sign(kind: str, rid: str, exp: int) -> str:
    return hmac.new(_SIGN_KEY, f"{kind}.{rid}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def _upload_dir(vid: str):
    d = instance_dir() / "uploads" / "verification" / re.sub(r"[^A-Za-z0-9_]", "", vid)
    d.mkdir(parents=True, exist_ok=True)
    return d


_MSG_IMG_MIME = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
_MSG_IMG_MAX_BYTES = 5 * 1024 * 1024
_MSG_IMG_MAX_COUNT = 4


def _msg_upload_dir(cid: str):
    d = instance_dir() / "message_files" / re.sub(r"[^A-Za-z0-9_]", "", cid)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _strip_exif(data: bytes, ext: str) -> bytes:
    """Re-encode image without EXIF metadata (preserving orientation). Reject if re-encoding fails."""
    try:
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im)
            buf = io.BytesIO()
            fmt = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP"}[ext]
            if fmt == "JPEG" and im.mode in ("RGBA", "P"):
                im = im.convert("RGB")
            im.save(buf, format=fmt)
            out = buf.getvalue()
            if not out:
                raise ValueError("empty image output")
            return out
    except Exception:
        raise UserError(422, "This image could not be processed, please try another one.",
                        field_errors={"attachments": "image_processing"})


# ================================================================================================ USER SIDE
# ------------------------------------------------------------------------------------------------ verification
def _app_public(con, r, include_notes=False) -> Dict[str, Any]:
    docs = con.execute("SELECT id, name, mime, size_bytes, created_at FROM verification_documents WHERE verification_id=? "
                       "ORDER BY created_at", (r["id"],)).fetchall()
    timeline = [t for t in _j(r["timeline"], []) if include_notes or not t.get("internal")]
    out = {"id": r["id"], "kind": r["kind"], "status": r["status"], "fields": _j(r["fields"], {}),
           "documents": [dict(d) for d in docs], "timeline": timeline, "valid_until": r["valid_until"],
           "submitted_at": r["submitted_at"], "decided_at": r["decided_at"], "updated_at": r["updated_at"],
           "required_fields": FIELDS[r["kind"]]["required"], "optional_fields": FIELDS[r["kind"]]["optional"]}
    if r["status"] == "approved" and r["valid_until"] and float(r["valid_until"]) < _now():
        out["status"] = "expired"
    return out


def _tl(r, event: str, by: str, text: str = "", internal: bool = False) -> str:
    t = _j(r["timeline"], [])
    t.append({"at": _now(), "event": event, "by": by, "text": text[:2000], "internal": internal})
    return json.dumps(t[-200:])


def v_apply(user, q, p):
    _feature("feature_verification", "Verification")
    if user["role"] not in PRO_ROLES:
        raise UserError(403, "Only architect and contractor accounts can apply for verification.")
    kind = user["role"]
    fields_in = p.get("fields") if isinstance(p.get("fields"), dict) else {}
    allowed = FIELDS[kind]["required"] + FIELDS[kind]["optional"]
    fields = {k: str(v).strip()[:300] for k, v in fields_in.items() if k in allowed and str(v).strip()}
    if fields.get("registration_valid_until") and not re.match(r"^\d{4}-\d{2}-\d{2}$", fields["registration_valid_until"]):
        raise UserError(422, "Use the date format YYYY-MM-DD.", field_errors={"registration_valid_until": "YYYY-MM-DD"})
    with connect() as con:
        r = con.execute("SELECT * FROM verifications WHERE user_id=? AND status IN ('draft','needs_info') "
                        "ORDER BY created_at DESC LIMIT 1", (user["id"],)).fetchone()
        busy = con.execute("SELECT status FROM verifications WHERE user_id=? AND status IN ('submitted','in_review')",
                           (user["id"],)).fetchone()
        if busy:
            raise UserError(409, "Your application is being reviewed. You'll get a notice when it's decided.")
        now = _now()
        if r:
            merged = dict(_j(r["fields"], {}), **fields)
            con.execute("UPDATE verifications SET fields=?, updated_at=? WHERE id=?", (json.dumps(merged), now, r["id"]))
            vid = r["id"]
        else:
            vid = _id("vf")
            con.execute("INSERT INTO verifications (id, user_id, kind, status, fields, timeline, created_at, updated_at) "
                        "VALUES (?,?,?,?,?,?,?,?)", (vid, user["id"], kind, "draft", json.dumps(fields),
                                                     json.dumps([{"at": now, "event": "created", "by": "applicant"}]), now, now))
        return 200, _app_public(con, con.execute("SELECT * FROM verifications WHERE id=?", (vid,)).fetchone())


def _own_app(con, user, vid, statuses=None):
    r = con.execute("SELECT * FROM verifications WHERE id=? AND user_id=?", (str(vid or ""), user["id"])).fetchone()
    if not r:
        raise UserError(404, "Application not found.")
    if statuses and r["status"] not in statuses:
        raise UserError(409, "This application can't be changed now.")
    return r


def v_document(user, q, p):
    _feature("feature_verification", "Verification")
    mime = str(p.get("mime") or "").lower()
    if mime not in DOC_MIME:
        ext = str(p.get("name") or "").lower().rsplit(".", 1)[-1]
        mime = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}.get(ext, mime)
    if mime not in DOC_MIME:
        raise UserError(422, "Upload a PDF, JPG or PNG.", field_errors={"mime": "pdf, jpg or png"})
    try:
        data = base64.b64decode(str(p.get("data_base64") or ""), validate=True)
    except Exception:
        raise UserError(422, "The file could not be read.", field_errors={"data_base64": "base64"})
    if not data or len(data) > DOC_MAX_BYTES:
        raise UserError(422, "Each file must be under 5 MB.", field_errors={"data_base64": "max 5 MB"})
    magic = {"pdf": data[:4] == b"%PDF", "jpg": data[:3] == b"\xff\xd8\xff", "png": data[:8] == b"\x89PNG\r\n\x1a\n"}
    if not magic[DOC_MIME[mime]]:
        raise UserError(422, "The file content does not match its type.", field_errors={"data_base64": "type mismatch"})
    # Website 1, Phase 2: licence documents are PDFs. Photos only when the operator allows them
    # (ARCHAI_LICENCE_IMAGES=1), and then re-encoded so nothing hidden after the pixels is stored.
    if DOC_MIME[mime] != "pdf":
        if os.environ.get("ARCHAI_LICENCE_IMAGES") != "1":
            raise UserError(422, "Upload your licence as a PDF.", field_errors={"mime": "pdf only"})
        try:
            from .websec import reencode_image
            data = reencode_image(data, DOC_MIME[mime])
        except Exception:
            raise UserError(422, "The image could not be read.", field_errors={"data_base64": "unreadable image"})
    # "/OpenAction [1 0 R /XYZ ...]" only says which page to show first: LibreOffice writes it in every PDF
    elif re.search(rb"/(JavaScript|JS|Launch|EmbeddedFile|AA)\b|/OpenAction\b(?!\s*\[)", data):
        raise UserError(422, "This PDF contains scripts or attachments. Please print it to a plain PDF and upload "
                             "that.", field_errors={"data_base64": "active content"})
    name = re.sub(r"[^\w.\- ()]", "_", str(p.get("name") or "document"))[:100]
    with connect() as con:
        r = _own_app(con, user, p.get("verification_id") or p.get("id"), ("draft", "needs_info"))
        n = con.execute("SELECT COUNT(*) AS n FROM verification_documents WHERE verification_id=?", (r["id"],)).fetchone()["n"]
        if n >= DOC_MAX_COUNT:
            raise UserError(409, f"At most {DOC_MAX_COUNT} documents per application.")
        did = _id("vd")
        from . import file_store as _fs
        _fs.write_through(_upload_dir(r["id"]) / f"{did}.{DOC_MIME[mime]}", data, owner_id=user["id"],
                          kind="verification_doc", mime=mime)
        con.execute("INSERT INTO verification_documents (id, verification_id, user_id, name, mime, size_bytes, sha256, "
                    "created_at) VALUES (?,?,?,?,?,?,?,?)", (did, r["id"], user["id"], name, mime, len(data),
                                                             hashlib.sha256(data).hexdigest(), _now()))
    return 200, {"id": did, "name": name, "size_bytes": len(data)}


def v_document_remove(user, q, p):
    with connect() as con:
        d = con.execute("SELECT * FROM verification_documents WHERE id=? AND user_id=?", (str(p.get("id") or ""), user["id"])).fetchone()
        if not d:
            raise UserError(404, "Document not found.")
        _own_app(con, user, d["verification_id"], ("draft", "needs_info"))
        con.execute("DELETE FROM verification_documents WHERE id=?", (d["id"],))   # file kept on disk as a record
    return 200, {"success": True}


def v_submit(user, q, p):
    _feature("feature_verification", "Verification")
    with connect() as con:
        r = _own_app(con, user, p.get("verification_id") or p.get("id"), ("draft", "needs_info"))
        f = _j(r["fields"], {})
        missing = [k for k in FIELDS[r["kind"]]["required"] if not f.get(k)]
        ndocs = con.execute("SELECT COUNT(*) AS n FROM verification_documents WHERE verification_id=?", (r["id"],)).fetchone()["n"]
        if missing or not ndocs:
            raise UserError(422, "Fill in every required field and upload at least one registration document.",
                            field_errors=dict({k: "required" for k in missing}, **({} if ndocs else {"documents": "at least one"})))
        msg = str(p.get("message") or "")[:1000]
        con.execute("UPDATE verifications SET status='submitted', submitted_at=?, updated_at=?, timeline=? WHERE id=?",
                    (_now(), _now(), _tl(r, "resubmitted" if r["status"] == "needs_info" else "submitted", "applicant", msg), r["id"]))
        return 200, _app_public(con, con.execute("SELECT * FROM verifications WHERE id=?", (r["id"],)).fetchone())


def v_mine(user, q, p):
    with connect() as con:
        rows = con.execute("SELECT * FROM verifications WHERE user_id=? ORDER BY created_at DESC", (user["id"],)).fetchall()
        return 200, {"applications": [_app_public(con, r) for r in rows], "badge": verified_badge(con, user["id"]),
                     "kind": user["role"] if user["role"] in PRO_ROLES else None,
                     "fields": FIELDS.get(user["role"]), "enabled": bool(settings.get("feature_verification"))}


# ------------------------------------------------------------------------------------------------ marketplace
def _ensure_categories(con) -> None:
    if not con.execute("SELECT COUNT(*) AS n FROM mk_categories").fetchone()["n"]:
        for i, (cid, name) in enumerate(DEFAULT_CATEGORIES):
            con.execute("INSERT INTO mk_categories (id, name, ord) VALUES (?,?,?)", (cid, name, i))


def _in(ids) -> str:
    return ",".join("?" * len(ids))


def _listing_items(con, rows, admin=False, owner_view=False) -> List[Dict[str, Any]]:
    """Listing cards for many rows with a fixed number of queries (owners, review stats, verification badges and,
    for admins, report counts are each fetched in one batch). One query per listing per field made the marketplace
    pages take seconds on a hosted database."""
    rows = list(rows)
    if not rows:
        return []
    lids = [r["id"] for r in rows]
    oids = sorted({r["owner_id"] for r in rows if r["owner_id"] is not None})
    owners: Dict[Any, Dict[str, Any]] = {}
    badges: Dict[Any, Optional[Dict[str, Any]]] = {}
    stats: Dict[Any, Any] = {}
    reports: Dict[Any, int] = {}
    now = _now()
    for i in range(0, len(oids), 500):
        part = oids[i:i + 500]
        for u in con.execute(f"SELECT id, name, email, role FROM users WHERE id IN ({_in(part)})", tuple(part)).fetchall():
            owners[u["id"]] = {"id": u["id"], "name": u["name"], "email_masked": A.mask_email(u["email"]), "role": u["role"]}
        # newest approved verification per owner (same rule as verified_badge)
        for v in con.execute(f"SELECT user_id, kind, valid_until, decided_at FROM verifications WHERE status='approved' "
                             f"AND user_id IN ({_in(part)}) ORDER BY decided_at DESC", tuple(part)).fetchall():
            if v["user_id"] in badges:
                continue
            ok = v["valid_until"] is None or float(v["valid_until"]) > now
            badges[v["user_id"]] = {"kind": v["kind"], "valid_until": v["valid_until"]} if ok else None
    for i in range(0, len(lids), 500):
        part = lids[i:i + 500]
        for x in con.execute(f"SELECT listing_id, COUNT(*) AS n, AVG(rating) AS avg FROM mk_reviews WHERE hidden=0 "
                             f"AND listing_id IN ({_in(part)}) GROUP BY listing_id", tuple(part)).fetchall():
            stats[x["listing_id"]] = x
        if admin:
            for x in con.execute(f"SELECT target_id, COUNT(*) AS n FROM abuse_reports WHERE kind='listing' "
                                 f"AND target_id IN ({_in(part)}) GROUP BY target_id", tuple(part)).fetchall():
                reports[x["target_id"]] = int(x["n"])
    try:
        from .plans import pro_plan_users
        pros = pro_plan_users(con, oids)
    except Exception:
        pros = set()
    try:        # architects' own design-review price (store/design_review.py)
        from .design_review import offers_for
        offers = offers_for(con, oids)
    except Exception:
        offers = {}
    out = []
    for r in rows:
        owner = owners.get(r["owner_id"])
        rv = stats.get(r["id"])
        item = {"id": r["id"], "category_id": r["category_id"], "category": r["category_id"], "title": r["title"],
                "description": r["description"], "city": r["city"], "price_text": r["price_text"], "status": r["status"],
                "featured": bool(r["featured"]), "pro": r["owner_id"] in pros,
                "owner": {"id": owner["id"], "name": owner["name"], "role": owner["role"]} if owner else None,
                "verified": badges.get(r["owner_id"]), "reviews": int(rv["n"]) if rv else 0,
                "rating": round(float(rv["avg"]), 1) if rv and rv["avg"] is not None else None,
                "created_at": r["created_at"], "updated_at": r["updated_at"],
                "review_offer": offers.get(r["owner_id"]) if owner and owner["role"] == "architect" else None}
        if admin or owner_view:
            item["admin_message"] = r["admin_message"]
        if admin and owner:
            item["owner"]["email_masked"] = owner["email_masked"]
            item["reports"] = reports.get(r["id"], 0)
        out.append(item)
    return out


def _listing_item(con, r, admin=False, owner_view=False) -> Dict[str, Any]:
    return _listing_items(con, [r], admin=admin, owner_view=owner_view)[0]


def mk_categories(user, q, p):
    _feature("feature_marketplace", "The marketplace")
    with connect() as con:
        _ensure_categories(con)
        rows = con.execute("SELECT * FROM mk_categories WHERE archived=0 ORDER BY ord").fetchall()
    items = [{"id": r["id"], "name": r["name"]} for r in rows if r["id"] not in PROVIDER_ONLY_CATEGORIES]
    return 200, {"items": items}


def mk_listings(user, q, p):
    _feature("feature_marketplace", "The marketplace")
    with connect() as con:
        rows = con.execute("SELECT l.*, u.email AS owner_email FROM mk_listings l LEFT JOIN users u ON u.id=l.owner_id "
                           "WHERE l.status='live' ORDER BY l.featured DESC, l.updated_at DESC LIMIT 1000").fetchall()
        from .purge import is_test_email, hide_test_accounts
        if hide_test_accounts():
            rows = [r for r in rows if not is_test_email(r["owner_email"] or "")]   # real professionals only
        items = _listing_items(con, rows)
    items = [
        i for i in items
        if i["verified"]
        and i.get("category_id") not in PROVIDER_ONLY_CATEGORIES
        and (i.get("owner") or {}).get("role") != "provider"
    ]          # only verified architects/contractors are shown
    for k in ("category", "city"):
        v = (q.get(k) or "").strip().lower()
        if v:
            items = [i for i in items if str(i["category_id" if k == "category" else "city"]).lower() == v]
    s = (q.get("q") or "").strip().lower()
    if s:
        items = [i for i in items if s in (i["title"] + " " + i["description"]).lower()]
    # featured first, then Professional / Studio plan holders, then the rest (each group newest first)
    items.sort(key=lambda i: (not i.get("featured"), not i.get("pro")))
    return 200, A._paginate(items, q)


def mk_listing(user, q, p):
    _feature("feature_marketplace", "The marketplace")
    with connect() as con:
        r = con.execute("SELECT * FROM mk_listings WHERE id=?", (str(q.get("id") or ""),)).fetchone()
        mine = bool(r and user and r["owner_id"] == user["id"])
        if not r or (r["status"] != "live" and not mine):
            raise UserError(404, "Listing not found.")
        item = _listing_item(con, r, owner_view=mine)
        revs = con.execute("SELECT r.*, u.name FROM mk_reviews r JOIN users u ON u.id=r.author_id WHERE r.listing_id=? "
                           "AND r.hidden=0 ORDER BY r.created_at DESC LIMIT 200", (r["id"],)).fetchall()
    item["review_items"] = [{"id": x["id"], "rating": x["rating"], "text": x["text"], "author": x["name"],
                             "created_at": x["created_at"]} for x in revs]
    return 200, item


def mk_my_listings(user, q, p):
    with connect() as con:
        rows = con.execute("SELECT * FROM mk_listings WHERE owner_id=? AND status<>'removed' ORDER BY updated_at DESC",
                           (user["id"],)).fetchall()
        return 200, {"items": _listing_items(con, rows, owner_view=True), "verified": verified_badge(con, user["id"])}


def mk_listing_save(user, q, p):
    _feature("feature_marketplace", "The marketplace")
    if user["role"] not in PRO_ROLES:
        raise UserError(403, "Only professional accounts can list services.")
    title = _text(p, "title", 5, 120, "Title")
    desc = _text(p, "description", 20, 3000, "Description")
    city = str(p.get("city") or "").strip()[:60]
    price = str(p.get("price_text") or "").strip()[:120]
    with connect() as con:
        _ensure_categories(con)
        # the listings page sends `category` (and some older short names); accept them as the same ids
        raw = str(p.get("category_id") or p.get("category") or "").strip().lower()
        raw = CATEGORY_ALIASES.get(raw, raw)
        if raw in PROVIDER_ONLY_CATEGORIES:
            raise UserError(
                422,
                "This category is no longer offered. Choose Architects or Contractors & builders.",
                field_errors={"category_id": "retired"},
            )
        cat = con.execute("SELECT * FROM mk_categories WHERE id=? AND archived=0", (raw,)).fetchone()
        if not cat:
            raise UserError(422, "Choose a category.", field_errors={"category_id": "required"})
        now = _now()
        if p.get("id"):
            r = con.execute("SELECT * FROM mk_listings WHERE id=? AND owner_id=?", (str(p["id"]), user["id"])).fetchone()
            if not r or r["status"] == "removed":
                raise UserError(404, "Listing not found.")
            if r["status"] in ("rejected_final",):
                raise UserError(409, "This listing can't be edited.")
            con.execute("UPDATE mk_listings SET category_id=?, title=?, description=?, city=?, price_text=?, status='pending', "
                        "updated_at=? WHERE id=?", (cat["id"], title, desc, city, price, now, r["id"]))
            lid = r["id"]
        else:
            # a second click (or a retry on a slow connection) must not create the same listing again
            same = con.execute("SELECT * FROM mk_listings WHERE owner_id=? AND category_id=? AND LOWER(title)=LOWER(?) "
                               "AND description=? AND status<>'removed' ORDER BY created_at DESC LIMIT 1",
                               (user["id"], cat["id"], title, desc)).fetchone()
            if same:
                return 200, dict(_listing_item(con, same, owner_view=True), duplicate=True,
                                 note="You already have this listing, so no new copy was made.")
            n = con.execute("SELECT COUNT(*) AS n FROM mk_listings WHERE owner_id=? AND status<>'removed'",
                            (user["id"],)).fetchone()["n"]
            if n >= 10:
                raise UserError(409, "You can have at most 10 listings.")
            lid = _id("ls")
            con.execute("INSERT INTO mk_listings (id, owner_id, category_id, title, description, city, price_text, status, "
                        "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (lid, user["id"], cat["id"], title, desc, city, price, "pending", now, now))
        return 200, dict(_listing_item(con, con.execute("SELECT * FROM mk_listings WHERE id=?", (lid,)).fetchone(), owner_view=True),
                         note="Your listing will be reviewed before it appears. Only verified professionals are shown.")


def mk_listing_remove(user, q, p):
    """The owner takes a listing down. It is kept (status 'removed') for reviews and admin history, but no longer
    shows anywhere and no longer counts toward the 10-listing limit."""
    _feature("feature_marketplace", "The marketplace")
    with connect() as con:
        r = con.execute("SELECT * FROM mk_listings WHERE id=? AND owner_id=?", (str(p.get("id") or ""), user["id"])).fetchone()
        if not r:
            raise UserError(404, "Listing not found.")
        con.execute("UPDATE mk_listings SET status='removed', featured=0, updated_at=? WHERE id=?", (_now(), r["id"]))
    return 200, {"ok": True, "id": r["id"]}


def mk_review(user, q, p):
    _feature("feature_marketplace", "The marketplace")
    try:
        rating = int(p.get("rating"))
    except (TypeError, ValueError):
        rating = 0
    if not 1 <= rating <= 5:
        raise UserError(422, "Give a rating from 1 to 5.", field_errors={"rating": "1-5"})
    text = str(p.get("text") or "").strip()[:2000]
    with connect() as con:
        l = con.execute("SELECT * FROM mk_listings WHERE id=? AND status='live'", (str(p.get("listing_id") or ""),)).fetchone()
        if not l:
            raise UserError(404, "Listing not found.")
        if l["owner_id"] == user["id"]:
            raise UserError(409, "You can't review your own listing.")
        require(user, roles=("homeowner", "admin"))
        # only people who actually dealt with the professional may review: a conversation in which the
        # professional has replied (stops drive-by and fake reviews)
        a, b = sorted((user["id"], l["owner_id"]))
        c = con.execute("SELECT id FROM conversations WHERE a_id=? AND b_id=?", (a, b)).fetchone()
        replied = c and con.execute("SELECT 1 FROM messages WHERE conversation_id=? AND sender_id=? AND hidden=0 LIMIT 1",
                                    (c["id"], l["owner_id"])).fetchone()
        # ...or a design review: the professional commented on one of this homeowner's projects shared with them
        reviewed = con.execute("SELECT 1 FROM project_comments c JOIN projects pr ON pr.root_id=c.root_id "
                               "WHERE c.author_id=? AND pr.owner_id=? LIMIT 1", (l["owner_id"], user["id"])).fetchone()
        if not replied and not reviewed:
            raise UserError(403, "You can review a professional after they have replied to your messages or "
                                 "reviewed a design you shared with them.", field_errors={"listing_id": "no conversation"})
        old = con.execute("SELECT id FROM mk_reviews WHERE listing_id=? AND author_id=?", (l["id"], user["id"])).fetchone()
        if old:
            con.execute("UPDATE mk_reviews SET rating=?, text=?, created_at=? WHERE id=?", (rating, text, _now(), old["id"]))
            rid = old["id"]
        else:
            rid = _id("rv")
            con.execute("INSERT INTO mk_reviews (id, listing_id, author_id, rating, text, created_at) VALUES (?,?,?,?,?,?)",
                        (rid, l["id"], user["id"], rating, text, _now()))
    return 200, {"id": rid, "success": True}


# ------------------------------------------------------------------------------------------------ messaging
def _rules() -> Dict[str, Any]:
    with connect() as con:
        r = con.execute("SELECT value FROM settings WHERE key='_moderation_rules'").fetchone()
    return dict(DEFAULT_RULES, **(_j(r["value"], {}) if r else {}))


def scan(text: str, rules: Optional[Dict[str, Any]] = None) -> List[str]:
    rules = rules or _rules()
    t = text.lower()
    flags = [f"keyword:{k}" for k in rules.get("keywords", []) if k and k.lower() in t]
    if rules.get("block_links") and re.search(r"(https?://|www\.)\S+", t):
        flags.append("link")
    if rules.get("flag_phone_numbers") and re.search(r"(\+92|0)3\d{2}[\s\-]?\d{7}", t):
        flags.append("phone_number")
    return flags


def _rate_ok(uid: int, limit=30, window=600) -> bool:
    now = _now()
    hits = [t for t in _RATE.get(uid, []) if t > now - window]
    if len(hits) >= limit:
        _RATE[uid] = hits
        return False
    hits.append(now)
    _RATE[uid] = hits
    return True


def _conv_for(con, user, cid):
    c = con.execute("SELECT * FROM conversations WHERE id=?", (str(cid or ""),)).fetchone()
    if not c or user["id"] not in (c["a_id"], c["b_id"]):
        raise UserError(404, "Conversation not found.")
    return c


def _att_public(con, att, viewer_id: int, proj_cache: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if att["kind"] == "image":
        exp = int(_now()) + 900
        sig = _sign("ma", f"{att['id']}.{viewer_id}", exp)
        return {
            "id": att["id"],
            "kind": "image",
            "mime": att["mime"],
            "size_bytes": att["size_bytes"],
            "url": f"/api/messages/attachment/file?id={att['id']}&uid={viewer_id}&exp={exp}&sig={sig}",
        }
    rid = att["root_id"] or ""
    if proj_cache is not None and rid in proj_cache:
        card = proj_cache[rid]
    else:
        try:
            from . import projects as P
            card = P.summary(rid) or {}
        except Exception:
            card = {}
        if proj_cache is not None:
            proj_cache[rid] = card
    return {
        "id": att["id"],
        "kind": "design",
        "project_id": rid,
        "title": card.get("title") or rid,
        "version": card.get("latest_version") or 1,
        "plan_image": card.get("plan_image") or card.get("thumbnail"),
    }


def _validate_msg_attachments(raw_atts) -> List[Dict[str, Any]]:
    if raw_atts is None:
        return []
    if not isinstance(raw_atts, list):
        raise UserError(422, "Invalid attachments list.", field_errors={"attachments": "list"})
    out: List[Dict[str, Any]] = []
    img_count = 0
    for item in raw_atts:
        if not isinstance(item, dict):
            raise UserError(422, "Invalid attachment item.", field_errors={"attachments": "object"})
        kind = str(item.get("kind") or "").lower()
        if kind == "image":
            img_count += 1
            if img_count > _MSG_IMG_MAX_COUNT:
                raise UserError(422, f"At most {_MSG_IMG_MAX_COUNT} images per message.", field_errors={"attachments": "max 4 images"})
            try:
                data = base64.b64decode(str(item.get("data_base64") or ""), validate=True)
            except Exception:
                raise UserError(422, "The image could not be read.", field_errors={"attachments": "base64"})
            if not data or len(data) > _MSG_IMG_MAX_BYTES:
                raise UserError(422, "Each image must be under 5 MB.", field_errors={"attachments": "max 5 MB"})
            detected_mime = None
            if data[:3] == b"\xff\xd8\xff":
                detected_mime = "image/jpeg"
            elif data[:8] == b"\x89PNG\r\n\x1a\n":
                detected_mime = "image/png"
            elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                detected_mime = "image/webp"
            if not detected_mime:
                raise UserError(422, "Upload a JPG, PNG or WEBP image.", field_errors={"attachments": "jpg, png or webp"})
            ext = _MSG_IMG_MIME[detected_mime]
            clean = _strip_exif(data, ext)
            out.append({"kind": "image", "mime": detected_mime, "ext": ext, "bytes": clean})
        elif kind == "design":
            pid = str(item.get("project_id") or "").strip()
            if not pid:
                raise UserError(422, "Pick a design to attach.", field_errors={"attachments": "project_id"})
            out.append({"kind": "design", "project_id": pid})
        else:
            raise UserError(422, "Unsupported attachment type.", field_errors={"attachments": "kind"})
    return out


def msg_send(user, q, p):
    if user.get("role") in ("architect", "contractor"):
        require(user, roles=("architect", "contractor"), verified=True)
    _feature("feature_messaging", "Messaging")
    atts = _validate_msg_attachments(p.get("attachments"))
    raw_text = str(p.get("text") or "").strip()
    if atts and not raw_text:
        text = ""
    else:
        text = _text(p, "text", 1, 2000, "Message")
    if not _rate_ok(user["id"]):
        raise UserError(429, "You're sending messages too quickly. Please wait a few minutes.")
    with connect() as con:
        if p.get("conversation_id"):
            c = _conv_for(con, user, p["conversation_id"])
        elif p.get("project_id") and not p.get("listing_id"):
            from . import projects as P
            root = P.root_for(str(p.get("project_id") or ""))
            sh = con.execute("SELECT owner_id FROM project_shares WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
                             (root, user["id"])).fetchone() if root else None
            if not sh:
                raise UserError(403, "You can only message the homeowner of a design shared with you.")
            a, b = sorted((user["id"], sh["owner_id"]))
            c = con.execute("SELECT * FROM conversations WHERE a_id=? AND b_id=?", (a, b)).fetchone()
            if not c:
                cid = _id("cv")
                con.execute("INSERT INTO conversations (id, a_id, b_id, created_at, updated_at) VALUES (?,?,?,?,?)",
                            (cid, a, b, _now(), _now()))
                c = con.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        else:
            l = con.execute("SELECT * FROM mk_listings WHERE id=? AND status='live'", (str(p.get("listing_id") or ""),)).fetchone()
            if not l:
                raise UserError(422, "Start a conversation from a professional's listing.", field_errors={"listing_id": "required"})
            if l["owner_id"] == user["id"]:
                raise UserError(409, "That's your own listing.")
            a, b = sorted((user["id"], l["owner_id"]))
            c = con.execute("SELECT * FROM conversations WHERE a_id=? AND b_id=?", (a, b)).fetchone()
            if not c:
                cid = _id("cv")
                con.execute("INSERT INTO conversations (id, a_id, b_id, created_at, updated_at) VALUES (?,?,?,?,?)",
                            (cid, a, b, _now(), _now()))
                c = con.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        to = c["b_id"] if c["a_id"] == user["id"] else c["a_id"]
        # Validate design ownership before writing
        design_projs = []
        for a_item in atts:
            if a_item["kind"] == "design":
                design_projs.append(_own_root(con, user, a_item["project_id"]))
        flags = scan(text) if text else []
        mid = _id("ms")
        now = _now()
        con.execute("INSERT INTO messages (id, conversation_id, sender_id, text, flags, created_at) VALUES (?,?,?,?,?,?)",
                    (mid, c["id"], user["id"], text, json.dumps(flags), now))
        saved_atts = []
        proj_cache: Dict[str, Any] = {}
        d_idx = 0
        for a_item in atts:
            aid = _id("ma")
            if a_item["kind"] == "image":
                fname = f"{aid}.{a_item['ext']}"
                fpath = _msg_upload_dir(c["id"]) / fname
                from . import file_store as _fs
                _fs.write_through(fpath, a_item["bytes"], owner_id=user["id"], kind="message")
                rel_path = f"{re.sub(r'[^A-Za-z0-9_]', '', c['id'])}/{fname}"
                con.execute("INSERT INTO message_attachments (id, message_id, kind, file_path, mime, size_bytes, created_at) "
                            "VALUES (?,?,?,?,?,?,?)", (aid, mid, "image", rel_path, a_item["mime"], len(a_item["bytes"]), now))
                saved_atts.append(_att_public(con, {"id": aid, "kind": "image", "mime": a_item["mime"], "size_bytes": len(a_item["bytes"])}, user["id"], proj_cache))
            else:
                proj = design_projs[d_idx]
                d_idx += 1
                con.execute("INSERT INTO message_attachments (id, message_id, kind, root_id, mime, size_bytes, created_at) "
                            "VALUES (?,?,?,?,?,?,?)", (aid, mid, "design", proj["root_id"], "application/json", 0, now))
                # Grant read-only share access if not already shared
                active = con.execute("SELECT 1 FROM project_shares WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
                                     (proj["root_id"], to)).fetchone()
                if not active:
                    n = con.execute("SELECT COUNT(*) AS n FROM project_shares WHERE root_id=? AND revoked_at IS NULL",
                                    (proj["root_id"],)).fetchone()["n"]
                    if n < MAX_SHARES_PER_PROJECT:
                        con.execute("INSERT INTO project_shares (id, root_id, owner_id, user_id, message, created_at) VALUES (?,?,?,?,?,?)",
                                    (_id("sh"), proj["root_id"], user["id"], to, text[:1000], now))
                saved_atts.append(_att_public(con, {"id": aid, "kind": "design", "root_id": proj["root_id"]}, user["id"], proj_cache))
        con.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now, c["id"]))
        _mark_read(con, c["id"], user["id"])                 # the sender has read their own thread
        rd = con.execute("SELECT last_read_at, last_notified_at FROM conversation_reads WHERE conversation_id=? AND user_id=?",
                         (c["id"], to)).fetchone()
        # one notice per conversation until the recipient reads it (no notice flood for a busy chat)
        notify_now = not rd or rd["last_notified_at"] <= rd["last_read_at"]
        if notify_now:
            _mark_read(con, c["id"], to, notified=True)
        if flags:
            con.execute("INSERT INTO abuse_reports (id, kind, target_id, reporter_id, reported_user_id, reason, details, "
                        "auto_flags, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                        (_id("ab"), "message", mid, None, user["id"], "auto_flag", f"Sent to user {to}",
                         json.dumps(flags), now))
    if notify_now:
        preview = text[:140] if text else ("[Design shared]" if any(a["kind"] == "design" for a in atts) else "[Image attached]")
        notify(to, "message", f"New message from {user.get('name') or 'a user'}", preview,
               f"/requests?conversation={c['id']}")
    out = {"id": mid, "conversation_id": c["id"], "attachments": saved_atts}
    if flags:
        out["warning"] = ("Keep payments and contact on ArchiCraft where you can: messages with links, phone numbers or "
                          "payment requests are checked to protect both sides.")
    return 200, out


def _mark_read(con, cid: str, uid: int, notified: bool = False) -> None:
    now = _now()
    row = con.execute("SELECT 1 FROM conversation_reads WHERE conversation_id=? AND user_id=?", (cid, uid)).fetchone()
    col = "last_notified_at" if notified else "last_read_at"
    if row:
        con.execute(f"UPDATE conversation_reads SET {col}=? WHERE conversation_id=? AND user_id=?", (now, cid, uid))
    else:
        con.execute(f"INSERT INTO conversation_reads (conversation_id, user_id, {col}) VALUES (?,?,?)", (cid, uid, now))


def _badges(con, uids) -> Dict[Any, Optional[Dict[str, Any]]]:
    """verified_badge for many users in one query per 500 users."""
    out: Dict[Any, Optional[Dict[str, Any]]] = {}
    uids = sorted({u for u in uids if u is not None})
    now = _now()
    for i in range(0, len(uids), 500):
        part = uids[i:i + 500]
        for v in con.execute(f"SELECT user_id, kind, valid_until, decided_at FROM verifications WHERE status='approved' "
                             f"AND user_id IN ({_in(part)}) ORDER BY decided_at DESC", tuple(part)).fetchall():
            if v["user_id"] in out:
                continue
            ok = v["valid_until"] is None or float(v["valid_until"]) > now
            out[v["user_id"]] = {"kind": v["kind"], "valid_until": v["valid_until"]} if ok else None
    return out


def msg_conversations(user, q, p):
    _feature("feature_messaging", "Messaging")
    me = user["id"]
    with connect() as con:
        rows = con.execute("SELECT * FROM conversations WHERE a_id=? OR b_id=? ORDER BY updated_at DESC LIMIT 200",
                           (me, me)).fetchall()
        cids = [c["id"] for c in rows]
        others = {c["id"]: (c["b_id"] if c["a_id"] == me else c["a_id"]) for c in rows}
        people: Dict[Any, Dict[str, Any]] = {}
        last: Dict[Any, Any] = {}
        unread: Dict[Any, int] = {}
        if cids:
            # a fixed number of queries for the whole list (was five per conversation)
            oids = sorted({o for o in others.values() if o is not None})
            if oids:
                for u in con.execute(f"SELECT id, name, role FROM users WHERE id IN ({_in(oids)})", tuple(oids)).fetchall():
                    people[u["id"]] = u
            badges = _badges(con, oids)
            for m in con.execute(f"SELECT id, conversation_id, text, hidden, sender_id, created_at FROM messages m "
                                 f"WHERE conversation_id IN ({_in(cids)}) AND created_at = (SELECT MAX(created_at) "
                                 f"FROM messages x WHERE x.conversation_id = m.conversation_id)", tuple(cids)).fetchall():
                last.setdefault(m["conversation_id"], m)
            last_mids = [m["id"] for m in last.values() if m and not m["text"]]
            last_att_kind: Dict[str, str] = {}
            if last_mids:
                for a in con.execute(f"SELECT message_id, kind FROM message_attachments WHERE message_id IN ({_in(last_mids)})",
                                     tuple(last_mids)).fetchall():
                    last_att_kind.setdefault(a["message_id"], a["kind"])
            for x in con.execute(f"SELECT m.conversation_id, COUNT(*) AS n FROM messages m LEFT JOIN conversation_reads r "
                                 f"ON r.conversation_id = m.conversation_id AND r.user_id = ? "
                                 f"WHERE m.conversation_id IN ({_in(cids)}) AND m.sender_id <> ? "
                                 f"AND m.created_at > COALESCE(r.last_read_at, 0) GROUP BY m.conversation_id",
                                 (me,) + tuple(cids) + (me,)).fetchall():
                unread[x["conversation_id"]] = int(x["n"])
        items = []
        for c in rows:
            o = people.get(others[c["id"]])
            lm = last.get(c["id"])
            if lm:
                if lm["hidden"]:
                    ltxt = "[removed by a moderator]"
                elif lm["text"]:
                    ltxt = lm["text"][:140]
                else:
                    k = last_att_kind.get(lm["id"])
                    ltxt = "[Design shared]" if k == "design" else "[Image]" if k == "image" else ""
            else:
                ltxt = None
            items.append({"id": c["id"], "with": {"id": o["id"], "name": o["name"], "role": o["role"],
                                                  "verified": badges.get(o["id"])} if o else None,
                          "last_message": ltxt,
                          "last_from_me": bool(lm and lm["sender_id"] == me),
                          "last_at": lm["created_at"] if lm else None,
                          "unread": unread.get(c["id"], 0), "updated_at": c["updated_at"]})
    return 200, {"items": items, "unread_total": sum(i["unread"] for i in items)}


def msg_thread(user, q, p):
    _feature("feature_messaging", "Messaging")
    with connect() as con:
        c = _conv_for(con, user, q.get("conversation_id"))
        rows = con.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at LIMIT 1000", (c["id"],)).fetchall()
        _mark_read(con, c["id"], user["id"])                 # opening the thread reads it
        other_id = c["b_id"] if c["a_id"] == user["id"] else c["a_id"]
        other = _user_brief(con, other_id)
        other_badge = verified_badge(con, other_id) if other else None
        rd_other = con.execute("SELECT last_read_at FROM conversation_reads WHERE conversation_id=? AND user_id=?",
                               (c["id"], other_id)).fetchone()
        other_read_at = float(rd_other["last_read_at"] or 0) if rd_other else 0.0
        mids = [m["id"] for m in rows]
        atts_by_msg: Dict[str, List[Dict[str, Any]]] = {}
        if mids:
            proj_cache: Dict[str, Any] = {}
            for a in con.execute(f"SELECT * FROM message_attachments WHERE message_id IN ({_in(mids)}) ORDER BY created_at",
                                 tuple(mids)).fetchall():
                atts_by_msg.setdefault(a["message_id"], []).append(_att_public(con, a, user["id"], proj_cache))
    return 200, {"conversation_id": c["id"],
                 "with": {"id": other["id"], "name": other["name"], "role": other["role"],
                          "verified": other_badge} if other else None,
                 "messages": [
        {"id": m["id"], "mine": m["sender_id"] == user["id"],
         "text": "[removed by a moderator]" if m["hidden"] else m["text"],
         "hidden": bool(m["hidden"]),
         "seen": bool(m["sender_id"] == user["id"] and other_read_at >= float(m["created_at"])),
         "attachments": [] if m["hidden"] else atts_by_msg.get(m["id"], []),
         "created_at": m["created_at"]} for m in rows]}


def msg_attachment_file(user, q, p) -> Tuple[int, Any, str]:
    aid = str(q.get("id") or "")
    uid = str(q.get("uid") or "")
    exp = str(q.get("exp") or "0")
    sig = str(q.get("sig") or "")
    if not re.match(r"^ma_[0-9a-f]{12}$", aid) or not uid.isdigit() or not exp.isdigit() \
            or int(exp) < _now() or not hmac.compare_digest(sig, _sign("ma", f"{aid}.{uid}", int(exp))):
        return 403, {"success": False, "error": "This link has expired."}, JSON
    if user and str(user.get("id")) != uid:
        return 403, {"success": False, "error": "You do not have access to this attachment."}, JSON
    with connect() as con:
        row = con.execute(
            "SELECT a.*, c.a_id, c.b_id FROM message_attachments a "
            "JOIN messages m ON m.id=a.message_id "
            "JOIN conversations c ON c.id=m.conversation_id WHERE a.id=?",
            (aid,),
        ).fetchone()
    if not row or row["kind"] != "image":
        return 404, {"success": False, "error": "Attachment not found."}, JSON
    if int(uid) not in (row["a_id"], row["b_id"]):
        return 403, {"success": False, "error": "You do not have access to this attachment."}, JSON
    fpath = instance_dir() / "message_files" / str(row["file_path"] or "")
    from . import file_store as _fs
    data = _fs.read_through(fpath) if ".." not in str(row["file_path"] or "") else None
    if data is None:
        return 404, {"success": False, "error": "File missing."}, JSON
    return 200, data, row["mime"] or "application/octet-stream"


def report_create(user, q, p):
    kind = str(p.get("kind") or "")
    reason = str(p.get("reason") or "")
    if kind not in ("message", "review", "listing", "user"):
        raise UserError(422, "Choose what you're reporting.", field_errors={"kind": "message, review, listing or user"})
    if reason not in REPORT_REASONS:
        raise UserError(422, "Choose a reason.", field_errors={"reason": ", ".join(REPORT_REASONS)})
    tid = str(p.get("target_id") or "")
    with connect() as con:
        if kind == "message":
            m = con.execute("SELECT * FROM messages WHERE id=?", (tid,)).fetchone()
            if not m:
                raise UserError(404, "Message not found.")
            _conv_for(con, user, m["conversation_id"])      # only someone in the conversation can report it
            reported = m["sender_id"]
        elif kind == "review":
            r = con.execute("SELECT * FROM mk_reviews WHERE id=?", (tid,)).fetchone()
            if not r:
                raise UserError(404, "Review not found.")
            reported = r["author_id"]
        elif kind == "listing":
            r = con.execute("SELECT * FROM mk_listings WHERE id=?", (tid,)).fetchone()
            if not r:
                raise UserError(404, "Listing not found.")
            reported = r["owner_id"]
        else:
            r = con.execute("SELECT id FROM users WHERE id=?", (tid,)).fetchone()
            if not r:
                raise UserError(404, "User not found.")
            reported = r["id"]
        if reported == user["id"]:
            raise UserError(409, "You can't report yourself.")
        if con.execute("SELECT 1 FROM abuse_reports WHERE kind=? AND target_id=? AND reporter_id=? AND status='open'",
                       (kind, tid, user["id"])).fetchone():
            return 200, {"success": True, "duplicate": True}
        con.execute("INSERT INTO abuse_reports (id, kind, target_id, reporter_id, reported_user_id, reason, details, created_at) "
                    "VALUES (?,?,?,?,?,?,?,?)", (_id("ab"), kind, tid, user["id"], reported, reason,
                                                 str(p.get("details") or "")[:1000], _now()))
    return 200, {"success": True, "message": "Thank you. A moderator will look at this."}


# ------------------------------------------------------------------------------------------------ complaints
def _sla(r) -> Dict[str, Any]:
    now = _now()
    first_due = float(r["created_at"]) + SLA_FIRST_RESPONSE_H * 3600
    res_due = float(r["created_at"]) + SLA_RESOLUTION_D * 86400
    open_ = r["status"] not in ("resolved", "closed")
    return {"first_response_due": first_due, "resolution_due": res_due,
            "first_response_breached": (r["first_response_at"] or now) > first_due if (r["first_response_at"] or open_) else False,
            "resolution_breached": open_ and now > res_due}


def _complaint_public(con, r, admin=False) -> Dict[str, Any]:
    tl = [t for t in _j(r["timeline"], []) if admin or not t.get("internal")]
    out = {"id": r["id"], "subject": r["subject"], "category": r["category"], "priority": r["priority"],
           "status": r["status"], "resolution": r["resolution"], "rating": r["rating"], "timeline": tl,
           "project_id": r["project_id"], "listing_id": r["listing_id"], "created_at": r["created_at"],
           "updated_at": r["updated_at"], "resolved_at": r["resolved_at"], "sla": _sla(r)}
    if r["category"] == "payment":
        out["guidance"] = ("ArchiCraft does not hold or move payments, so it can't refund money. We can review the "
                           "conduct of the other party and act on their account; for money owed, keep receipts and "
                           "messages and contact the bank, the payment service or the consumer court.")
    if admin:
        out["reporter"] = _user_brief(con, r["reporter_id"])
        out["against"] = _user_brief(con, r["against_user_id"])
        out["assignee"] = _user_brief(con, r["assignee_id"])
    return out


def c_create(user, q, p):
    subject = _text(p, "subject", 5, 150, "Subject")
    desc = _text(p, "description", 20, 5000, "Description")
    cat = str(p.get("category") or "")
    if cat not in COMPLAINT_CATEGORIES:
        raise UserError(422, "Choose a category.", field_errors={"category": ", ".join(COMPLAINT_CATEGORIES)})
    with connect() as con:
        open_n = con.execute("SELECT COUNT(*) AS n FROM complaints WHERE reporter_id=? AND status NOT IN ('resolved','closed')",
                             (user["id"],)).fetchone()["n"]
        if open_n >= 5:
            raise UserError(429, "You have 5 open complaints. Please wait for those to be handled.")
        against = None
        if p.get("against_user_id"):
            a = con.execute("SELECT id FROM users WHERE id=?", (int(p["against_user_id"]),)).fetchone()
            against = a["id"] if a else None
        cid = "CMP-" + uuid.uuid4().hex[:8].upper()
        now = _now()
        con.execute("INSERT INTO complaints (id, reporter_id, against_user_id, subject, category, priority, status, project_id, "
                    "listing_id, timeline, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cid, user["id"], against, subject, cat, "high" if cat == "fraud" else "normal", "new",
                     str(p.get("project_id") or "")[:120] or None, str(p.get("listing_id") or "")[:40] or None,
                     json.dumps([{"at": now, "event": "opened", "by": "user", "text": desc}]), now, now))
        _email_too(user["id"], "complaint_opened", f"We received complaint {cid}", f"Subject: {subject}", f"/complaints/{cid}")
        return 200, _complaint_public(con, con.execute("SELECT * FROM complaints WHERE id=?", (cid,)).fetchone())


def _own_complaint(con, user, cid):
    r = con.execute("SELECT * FROM complaints WHERE id=? AND reporter_id=?", (str(cid or ""), user["id"])).fetchone()
    if not r:
        raise UserError(404, "Complaint not found.")
    return r


def c_mine(user, q, p):
    with connect() as con:
        rows = con.execute("SELECT * FROM complaints WHERE reporter_id=? ORDER BY updated_at DESC", (user["id"],)).fetchall()
        return 200, {"items": [_complaint_public(con, r) for r in rows], "categories": list(COMPLAINT_CATEGORIES)}


def c_get(user, q, p):
    with connect() as con:
        return 200, _complaint_public(con, _own_complaint(con, user, q.get("id")))


def c_reply(user, q, p):
    text = _text(p, "text", 2, 5000, "Reply")
    with connect() as con:
        r = _own_complaint(con, user, p.get("id"))
        status = r["status"]
        if status == "closed" or (status == "resolved" and _now() - float(r["resolved_at"] or 0) > 14 * 86400):
            raise UserError(409, "This complaint is closed. Please open a new one.")
        new_status = "assigned" if status in ("waiting_on_user", "resolved") and r["assignee_id"] else (
            "new" if status == "resolved" else status)
        con.execute("UPDATE complaints SET timeline=?, status=?, updated_at=? WHERE id=?",
                    (_tl(r, "user_reply" if status != "resolved" else "reopened", "user", text), new_status, _now(), r["id"]))
        return 200, _complaint_public(con, con.execute("SELECT * FROM complaints WHERE id=?", (r["id"],)).fetchone())


def c_rate(user, q, p):
    try:
        rating = int(p.get("rating"))
    except (TypeError, ValueError):
        rating = 0
    if not 1 <= rating <= 5:
        raise UserError(422, "Give a rating from 1 to 5.", field_errors={"rating": "1-5"})
    with connect() as con:
        r = _own_complaint(con, user, p.get("id"))
        if r["status"] not in ("resolved", "closed"):
            raise UserError(409, "You can rate once the complaint is resolved.")
        con.execute("UPDATE complaints SET rating=? WHERE id=?", (rating, r["id"]))
    return 200, {"success": True}


# ------------------------------------------------------------------------------------------------ notices
def c_detail(user, q, p):
    """The complaints page's shape: {complaint, timeline, guidance} (plus the flat fields, as /api/complaint gives)."""
    st, pub = c_get(user, q, p)
    return st, dict(pub, complaint={k: v for k, v in pub.items() if k not in ("timeline", "guidance")},
                    timeline=pub.get("timeline") or [], guidance=pub.get("guidance"))


def n_list(user, q, p):
    with connect() as con:
        rows = con.execute("SELECT * FROM notices WHERE user_id=? ORDER BY created_at DESC LIMIT 200", (user["id"],)).fetchall()
    items = [dict(r) for r in rows]
    return 200, {"items": items, "unread": sum(1 for i in items if not i["read_at"])}


def n_read(user, q, p):
    ids = p.get("ids")
    with connect() as con:
        if ids == "all" or p.get("all"):
            con.execute("UPDATE notices SET read_at=? WHERE user_id=? AND read_at IS NULL", (_now(), user["id"]))
        else:
            for i in (ids or [])[:500]:
                con.execute("UPDATE notices SET read_at=? WHERE id=? AND user_id=?", (_now(), str(i), user["id"]))
    return 200, {"success": True}


# ------------------------------------------------------------------------------------------------ project sharing
MAX_SHARES_PER_PROJECT = 20


def _own_root(con, user, project_id):
    from . import projects as P
    root = P.root_for(project_id) if project_id else None
    r = con.execute("SELECT * FROM projects WHERE root_id=? AND deleted=0", (root,)).fetchone() if root else None
    if not r or r["owner_id"] != user["id"]:
        raise UserError(404, "Project not found.")
    return r


def _share_item(con, r, for_owner=True) -> Dict[str, Any]:
    other = _user_brief(con, r["user_id"] if for_owner else r["owner_id"])
    item = {"id": r["id"], "project_id": r["root_id"], "message": r["message"], "created_at": r["created_at"],
            "revoked_at": r["revoked_at"], "active": r["revoked_at"] is None}
    if other:
        item["with" if for_owner else "owner"] = {"id": other["id"], "name": other["name"], "role": other["role"],
                                                 "verified": verified_badge(con, other["id"])}
    return item


def sh_create(user, q, p):
    require(user, roles=("homeowner", "admin"))
    msg = str(p.get("message") or "").strip()[:1000]
    with connect() as con:
        proj = _own_root(con, user, p.get("project_id"))
        target = None
        if p.get("listing_id"):
            l = con.execute("SELECT owner_id FROM mk_listings WHERE id=? AND status='live'", (str(p["listing_id"]),)).fetchone()
            if not l:
                raise UserError(404, "This professional's listing is not available any more.")
            target = con.execute("SELECT * FROM users WHERE id=?", (l["owner_id"],)).fetchone()
        elif p.get("email"):
            target = con.execute("SELECT * FROM users WHERE lower(email)=lower(?)", (str(p["email"]).strip(),)).fetchone()
        else:
            raise UserError(422, "Enter the person's email or share from a professional's listing.",
                            field_errors={"email": "required"})
        if not target:
            raise UserError(404, "No ArchiCraft account uses this email. Ask them to sign up first.",
                            field_errors={"email": "no account"})
        if target["id"] == user["id"]:
            raise UserError(409, "That's your own account.")
        if target["role"] == "admin":
            raise UserError(409, "Projects can't be shared with administrator accounts.")
        active = con.execute("SELECT * FROM project_shares WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
                             (proj["root_id"], target["id"])).fetchone()
        if active:
            return 200, dict(_share_item(con, active), already_shared=True)
        n = con.execute("SELECT COUNT(*) AS n FROM project_shares WHERE root_id=? AND revoked_at IS NULL",
                        (proj["root_id"],)).fetchone()["n"]
        if n >= MAX_SHARES_PER_PROJECT:
            raise UserError(409, f"A project can be shared with at most {MAX_SHARES_PER_PROJECT} people.")
        sid = _id("sh")
        con.execute("INSERT INTO project_shares (id, root_id, owner_id, user_id, message, created_at) VALUES (?,?,?,?,?,?)",
                    (sid, proj["root_id"], user["id"], target["id"], msg, _now()))
        item = _share_item(con, con.execute("SELECT * FROM project_shares WHERE id=?", (sid,)).fetchone())
    notify(target["id"], "share", f"{user.get('name') or 'A homeowner'} shared a design with you",
           (proj["title"] or proj["root_id"]) + (f" - {msg}" if msg else ""), "/shared")
    return 200, item


def sh_project(user, q, p):
    require(user, roles=("homeowner", "admin"))
    with connect() as con:
        proj = _own_root(con, user, q.get("project_id"))
        rows = con.execute("SELECT * FROM project_shares WHERE root_id=? ORDER BY created_at DESC", (proj["root_id"],)).fetchall()
        return 200, {"items": [_share_item(con, r) for r in rows]}


def sh_sent(user, q, p):
    """Designs I shared for review, newest first (optionally only with one professional: ?with_user=<id>), with how
    many comments that reviewer has left (open / resolved). Lets the homeowner see where each review stands."""
    args: list = [user["id"]]
    extra = ""
    if str(q.get("with_user") or "").strip():
        try:
            args.append(int(str(q.get("with_user"))))
        except ValueError:
            raise UserError(422, "Unknown professional.")
        extra = " AND s.user_id=?"
    with connect() as con:
        rows = con.execute("SELECT s.*, p.title FROM project_shares s JOIN projects p ON p.root_id=s.root_id "
                           "WHERE s.owner_id=? AND s.revoked_at IS NULL AND p.deleted=0" + extra +
                           " ORDER BY s.created_at DESC LIMIT 200", tuple(args)).fetchall()
        roots = sorted({r["root_id"] for r in rows})
        counts: Dict[Any, Dict[str, int]] = {}
        last: Dict[Any, float] = {}
        if roots:
            for c in con.execute(f"SELECT root_id, author_id, status, COUNT(*) AS n, MAX(created_at) AS m FROM project_comments "
                                 f"WHERE parent_id IS NULL AND root_id IN ({_in(roots)}) GROUP BY root_id, author_id, status",
                                 tuple(roots)).fetchall():
                k = (c["root_id"], c["author_id"])
                counts.setdefault(k, {"open": 0, "resolved": 0})
                counts[k]["resolved" if c["status"] == "resolved" else "open"] += int(c["n"])
                last[k] = max(last.get(k, 0.0), float(c["m"] or 0))
        people: Dict[Any, Any] = {}
        replied_at: Dict[Any, float] = {}
        uids = sorted({r["user_id"] for r in rows})
        if uids:
            for u in con.execute(f"SELECT id, name, role FROM users WHERE id IN ({_in(uids)})", tuple(uids)).fetchall():
                people[u["id"]] = {"id": u["id"], "name": u["name"], "role": u["role"]}
            for m in con.execute(
                f"SELECT m.sender_id, MAX(m.created_at) AS last_at FROM messages m "
                f"JOIN conversations c ON c.id=m.conversation_id "
                f"WHERE (c.a_id=? OR c.b_id=?) AND m.sender_id IN ({_in(uids)}) GROUP BY m.sender_id",
                (user["id"], user["id"]) + tuple(uids),
            ).fetchall():
                replied_at[m["sender_id"]] = float(m["last_at"] or 0)
    items = []
    for r in rows:
        k = (r["root_id"], r["user_id"])
        cm = counts.get(k, {"open": 0, "resolved": 0})
        total = cm["open"] + cm["resolved"]
        rep_ts = replied_at.get(r["user_id"], 0.0)
        if rep_ts > float(r["created_at"] or 0):
            status = "replied"
        elif total > 0:
            status = "reviewed"
        else:
            status = "waiting"
        items.append({"id": r["id"], "project_id": r["root_id"], "title": r["title"] or r["root_id"],
                      "message": r["message"], "created_at": r["created_at"], "with": people.get(r["user_id"]),
                      "comments": dict(cm, total=total), "last_comment_at": last.get(k), "status": status})
    return 200, {"items": items}


def sh_revoke(user, q, p):
    with connect() as con:
        r = con.execute("SELECT * FROM project_shares WHERE id=? AND owner_id=?", (str(p.get("share_id") or ""), user["id"])).fetchone()
        if not r:
            raise UserError(404, "Share not found.")
        if r["revoked_at"] is None:
            con.execute("UPDATE project_shares SET revoked_at=? WHERE id=?", (_now(), r["id"]))
    return 200, {"success": True}


def sh_hire(user, q, p):
    """Homeowner hires a verified architect on a project, unlocking edit rights until the job closes."""
    require(user, roles=("homeowner", "admin"))
    msg = str(p.get("message") or "").strip()[:1000]
    with connect() as con:
        proj = _own_root(con, user, p.get("project_id"))
        target = None
        if p.get("listing_id"):
            l = con.execute("SELECT owner_id FROM mk_listings WHERE id=? AND status='live'", (str(p["listing_id"]),)).fetchone()
            if not l:
                raise UserError(404, "This professional's listing is not available any more.")
            target = con.execute("SELECT * FROM users WHERE id=?", (l["owner_id"],)).fetchone()
        elif p.get("user_id") is not None:
            target = con.execute("SELECT * FROM users WHERE id=?", (int(p["user_id"]),)).fetchone()
        elif p.get("email"):
            target = con.execute("SELECT * FROM users WHERE lower(email)=lower(?)", (str(p["email"]).strip(),)).fetchone()
        else:
            raise UserError(422, "Select a verified architect to hire.", field_errors={"email": "required"})
        if not target:
            raise UserError(404, "Architect account not found.")
        if target["role"] != "architect":
            raise UserError(403, "Only a verified architect can be granted design edit rights.")
        if not is_verified_professional(int(target["id"]), "architect", con=con):
            raise UserError(403, "Only a verified architect can be hired to edit a design.", verification_required=True)
        existing = con.execute(
            "SELECT * FROM project_shares WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
            (proj["root_id"], target["id"]),
        ).fetchone()
        if existing:
            con.execute(
                "UPDATE project_shares SET access_role='hired_architect', closed_at=NULL WHERE id=?",
                (existing["id"],),
            )
            sid = existing["id"]
        else:
            sid = _id("sh")
            con.execute(
                "INSERT INTO project_shares (id, root_id, owner_id, user_id, message, created_at, access_role, closed_at) "
                "VALUES (?,?,?,?,?,?,?,NULL)",
                (sid, proj["root_id"], user["id"], target["id"], msg, _now(), "hired_architect"),
            )
        item = _share_item(con, con.execute("SELECT * FROM project_shares WHERE id=?", (sid,)).fetchone())
        item["access_role"] = "hired_architect"
        item["read_only"] = False
    notify(target["id"], "share", f"{user.get('name') or 'A homeowner'} hired you on a design",
           (proj["title"] or proj["root_id"]) + (f" - {msg}" if msg else ""), "/shared")
    return 200, item


def sh_close(user, q, p):
    """Homeowner closes a hired architect engagement, revoking edit rights."""
    require(user, roles=("homeowner", "admin"))
    with connect() as con:
        proj = _own_root(con, user, p.get("project_id"))
        uid = p.get("user_id")
        if uid is not None:
            con.execute(
                "UPDATE project_shares SET closed_at=?, access_role='viewer' "
                "WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
                (_now(), proj["root_id"], int(uid)),
            )
        else:
            con.execute(
                "UPDATE project_shares SET closed_at=?, access_role='viewer' "
                "WHERE root_id=? AND access_role='hired_architect' AND revoked_at IS NULL",
                (_now(), proj["root_id"]),
            )
    return 200, {"success": True, "closed": True}


def sh_with_me(user, q, p):
    if user.get("role") in ("architect", "contractor"):
        require(user, roles=("architect", "contractor"), verified=True)
    from . import projects as P
    with connect() as con:
        rows = con.execute("SELECT s.*, p.deleted FROM project_shares s JOIN projects p ON p.root_id=s.root_id "
                           "WHERE s.user_id=? AND s.revoked_at IS NULL AND p.deleted=0 ORDER BY s.created_at DESC",
                           (user["id"],)).fetchall()
        items = []
        for r in rows:
            it = _share_item(con, r, for_owner=False)
            try:
                card = P.summary(r["root_id"]) or {}
            except Exception:
                card = {}
            it["project"] = {k: card.get(k) for k in ("project_id", "title", "status", "latest_version", "updated_at",
                                                     "plot", "style", "images", "thumbnail", "plan_image", "front_elevation",
                                                     "total_cost_pkr") if k in card}
            try:
                is_hired = (user.get("role") == "architect" and r["access_role"] == "hired_architect" and r["closed_at"] is None)
            except Exception:
                is_hired = False
            it["access_role"] = "hired_architect" if is_hired else "viewer"
            it["read_only"] = not is_hired
            items.append(it)
    return 200, {"items": items}



# ------------------------------------------------------------------------------------------------ design reviews
# Comments on a project by its owner and the people it is shared with (architects, contractors): pinned to a floor and
# a point (feet) or a room, threaded one level, resolvable. Stored on the server, so both sides see the same thing.
MAX_COMMENTS_PER_PROJECT = 1000


def _review_access(con, user, project_id) -> Tuple[Dict[str, Any], str]:
    from . import projects as P
    root = P.root_for(str(project_id or "")) if project_id else None
    r = con.execute("SELECT * FROM projects WHERE root_id=? AND deleted=0", (root,)).fetchone() if root else None
    if not r:
        raise UserError(404, "Project not found.")
    if r["owner_id"] == user["id"]:
        return dict(r), "owner"
    if user.get("role") in ("architect", "contractor") and not is_verified_professional(int(user["id"]), user.get("role"), con=con):
        raise UserError(403, "Only verified professionals can open client designs.", verification_required=True)
    if con.execute("SELECT 1 FROM project_shares WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
                   (r["root_id"], user["id"])).fetchone():
        return dict(r), "reviewer"
    raise UserError(404, "Project not found.")


def _comment_item(con, c, me_id) -> Dict[str, Any]:
    a = _user_brief(con, c["author_id"]) or {}
    return {"id": c["id"], "project_id": c["root_id"], "version": c["version"], "parent_id": c["parent_id"],
            "floor": c["floor"], "pin": {"x_ft": c["x_ft"], "y_ft": c["y_ft"]} if c["pinned"] else None,
            "room_id": c["room_id"], "text": c["text"], "status": c["status"], "created_at": c["created_at"],
            "resolved_at": c["resolved_at"] or None,
            "author": {"id": a.get("id"), "name": a.get("name"), "role": a.get("role"),
                       "verified": verified_badge(con, c["author_id"]) if a else None},
            "mine": c["author_id"] == me_id}


def rv_comments(user, q, p):
    with connect() as con:
        proj, my_role = _review_access(con, user, q.get("project_id"))
        rows = con.execute("SELECT * FROM project_comments WHERE root_id=? ORDER BY created_at", (proj["root_id"],)).fetchall()
        items = [_comment_item(con, c, user["id"]) for c in rows]
    status = q.get("status") or "all"
    if status in ("open", "resolved"):
        keep = {c["id"] for c in items if c["parent_id"] is None and c["status"] == status}
        items = [c for c in items if c["id"] in keep or c["parent_id"] in keep]
    return 200, {"project_id": proj["root_id"], "my_role": my_role, "items": items,
                 "open": sum(1 for c in items if c["parent_id"] is None and c["status"] == "open")}


def _num_or_none(v, lo, hi, name):
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise UserError(422, f"{name} must be a number.", field_errors={name: "number"})
    if not lo <= f <= hi:
        raise UserError(422, f"{name} is out of range.", field_errors={name: f"{lo}..{hi}"})
    return f


def rv_add(user, q, p):
    text = str(p.get("text") or "").strip()
    text = "".join(ch for ch in text if ch == "\n" or ch.isprintable())[:2000]
    if not text:
        raise UserError(422, "Write a comment first.", field_errors={"text": "required"})
    floor = _num_or_none(p.get("floor"), 0, 20, "floor")
    x = _num_or_none(p.get("x_ft"), -50, 600, "x_ft")
    y = _num_or_none(p.get("y_ft"), -50, 600, "y_ft")
    if (x is None) != (y is None):
        raise UserError(422, "A pin needs both x_ft and y_ft.", field_errors={"x_ft": "both"})
    room_id = str(p.get("room_id") or "").strip()[:80] or None
    with connect() as con:
        proj, my_role = _review_access(con, user, p.get("project_id"))
        n = con.execute("SELECT COUNT(*) AS n FROM project_comments WHERE root_id=?", (proj["root_id"],)).fetchone()["n"]
        if n >= MAX_COMMENTS_PER_PROJECT:
            raise UserError(409, "This project has reached the comment limit.")
        parent = None
        if p.get("parent_id"):
            parent = con.execute("SELECT * FROM project_comments WHERE id=? AND root_id=?",
                                 (str(p["parent_id"]), proj["root_id"])).fetchone()
            if not parent or parent["parent_id"]:
                raise UserError(404, "Comment not found.")
        try:
            version = int(p.get("version") or proj.get("latest_version") or 0)
        except (TypeError, ValueError):
            version = 0
        cid = _id("cm")
        con.execute("INSERT INTO project_comments (id, root_id, version, author_id, parent_id, floor, x_ft, y_ft, pinned, "
                    "room_id, text, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cid, proj["root_id"], version, user["id"], parent["id"] if parent else None,
                     int(floor) if floor is not None else (parent["floor"] if parent else None),
                     x or 0.0, y or 0.0, 1 if x is not None else 0, room_id, text, "open", _now()))
        if parent and parent["status"] == "resolved":
            con.execute("UPDATE project_comments SET status='open', resolved_at=0, resolved_by=NULL WHERE id=?", (parent["id"],))
        item = _comment_item(con, con.execute("SELECT * FROM project_comments WHERE id=?", (cid,)).fetchone(), user["id"])
        reviewers = [r["user_id"] for r in con.execute(
            "SELECT user_id FROM project_shares WHERE root_id=? AND revoked_at IS NULL", (proj["root_id"],)).fetchall()]
        if my_role == "reviewer" and proj["owner_id"] != user["id"]:
            a_id, b_id = sorted((user["id"], proj["owner_id"]))
            conv = con.execute("SELECT id FROM conversations WHERE a_id=? AND b_id=?", (a_id, b_id)).fetchone()
            now_msg = _now()
            if not conv:
                cv_id = _id("cv")
                con.execute("INSERT INTO conversations (id, a_id, b_id, created_at, updated_at) VALUES (?,?,?,?,?)",
                            (cv_id, a_id, b_id, now_msg, now_msg))
            else:
                cv_id = conv["id"]
                con.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now_msg, cv_id))
            mid = _id("ms")
            title_txt = proj.get("title") or proj["root_id"]
            con.execute("INSERT INTO messages (id, conversation_id, sender_id, text, flags, created_at) VALUES (?,?,?,?,?,?)",
                        (mid, cv_id, user["id"], f"Review feedback on {title_txt}: {text}"[:2000], "[]", now_msg))
            con.execute("INSERT INTO message_attachments (id, message_id, kind, root_id, mime, size_bytes, created_at) "
                        "VALUES (?,?,?,?,?,?,?)", (_id("ma"), mid, "design", proj["root_id"], "application/json", 0, now_msg))
            _mark_read(con, cv_id, user["id"])
    who = user.get("name") or "Someone"
    title = proj.get("title") or proj["root_id"]
    link = f"/workspace/{proj['root_id']}?tab=2d&comments=1"
    targets = set()
    if parent and parent["author_id"] != user["id"]:
        targets.add(parent["author_id"])
    if my_role == "reviewer":
        targets.add(proj["owner_id"])
    elif not parent:
        targets.update(reviewers)
    for t in targets - {user["id"]}:
        notify(t, "review", f"{who} commented on {title}", text[:140], link)
    return 200, item


def rv_resolve(user, q, p):
    reopen = bool(p.get("reopen"))
    with connect() as con:
        c = con.execute("SELECT * FROM project_comments WHERE id=?", (str(p.get("comment_id") or ""),)).fetchone()
        if not c:
            raise UserError(404, "Comment not found.")
        proj, my_role = _review_access(con, user, c["root_id"])
        if c["parent_id"]:
            raise UserError(409, "Resolve the first comment of the thread.")
        if my_role != "owner" and c["author_id"] != user["id"]:
            raise UserError(403, "Only the project owner or the comment's author can resolve it.")
        if reopen:
            con.execute("UPDATE project_comments SET status='open', resolved_at=0, resolved_by=NULL WHERE id=?", (c["id"],))
        else:
            con.execute("UPDATE project_comments SET status='resolved', resolved_at=?, resolved_by=? WHERE id=?",
                        (_now(), user["id"], c["id"]))
        item = _comment_item(con, con.execute("SELECT * FROM project_comments WHERE id=?", (c["id"],)).fetchone(), user["id"])
    return 200, item


def rv_delete(user, q, p):
    with connect() as con:
        c = con.execute("SELECT * FROM project_comments WHERE id=?", (str(p.get("comment_id") or ""),)).fetchone()
        if not c or c["author_id"] != user["id"]:
            raise UserError(404, "Comment not found.")
        _review_access(con, user, c["root_id"])
        has_replies = con.execute("SELECT 1 FROM project_comments WHERE parent_id=? LIMIT 1", (c["id"],)).fetchone()
        if has_replies:
            con.execute("UPDATE project_comments SET text='[deleted by its author]' WHERE id=?", (c["id"],))
        else:
            con.execute("DELETE FROM project_comments WHERE id=?", (c["id"],))
    return 200, {"success": True}


def rv_summary(user, q, p):
    """Projects I review (shared with me) and my own projects that have comments, with open-thread counts."""
    from . import projects as P
    with connect() as con:
        shared = con.execute("SELECT s.root_id, s.created_at, s.owner_id FROM project_shares s JOIN projects p ON "
                             "p.root_id=s.root_id WHERE s.user_id=? AND s.revoked_at IS NULL AND p.deleted=0 "
                             "ORDER BY s.created_at DESC", (user["id"],)).fetchall()
        own = con.execute("SELECT DISTINCT c.root_id FROM project_comments c JOIN projects p ON p.root_id=c.root_id "
                          "WHERE p.owner_id=? AND p.deleted=0", (user["id"],)).fetchall()

        def counts(root):
            tops = con.execute("SELECT status, author_id, created_at FROM project_comments WHERE root_id=? AND parent_id IS NULL",
                               (root,)).fetchall()
            last = con.execute("SELECT MAX(created_at) AS m FROM project_comments WHERE root_id=?", (root,)).fetchone()["m"]
            return {"open": sum(1 for t in tops if t["status"] == "open"),
                    "resolved": sum(1 for t in tops if t["status"] == "resolved"),
                    "mine": sum(1 for t in tops if t["author_id"] == user["id"]), "last_comment_at": last}

        def card(root):
            try:
                s = P.summary(root) or {}
            except Exception:
                s = {}
            return {k: s.get(k) for k in ("project_id", "title", "plot", "style", "thumbnail", "plan_image", "images",
                                          "latest_version", "updated_at") if k in s}

        reviewing = []
        for r in shared:
            o = _user_brief(con, r["owner_id"]) or {}
            reviewing.append(dict(project=card(r["root_id"]), project_id=r["root_id"], shared_at=r["created_at"],
                                  owner={"id": o.get("id"), "name": o.get("name")}, **counts(r["root_id"])))
        mine = [dict(project=card(r["root_id"]), project_id=r["root_id"], **counts(r["root_id"])) for r in own]
    return 200, {"reviewing": reviewing, "my_projects": mine,
                 "totals": {"reviewing": len(reviewing), "open_on_reviewing": sum(x["open"] for x in reviewing),
                            "open_on_mine": sum(x["open"] for x in mine)}}


def _price_catalog() -> List[Dict[str, Any]]:
    """What a contractor can price: one line per item, unit and finish, with the rate in use in each city."""
    from . import admin_api_b2 as B2
    out: Dict[str, Dict[str, Any]] = {}
    for r in B2._costs():
        cid = str(r.get("cost_id") or "").strip()
        if not cid or not r.get("rate_pkr"):
            continue
        g = B2.price_group(r)
        raw_cat, unit = str(r.get("category") or "").lower(), str(r.get("unit") or "")
        tier = str(r.get("quality_tier") or "").lower()
        label = str(r.get("item_en") or cid) + (f", {tier} finish" if tier in ("economy", "standard", "premium") else "")
        it = out.setdefault(g, {
            "group": g, "item_key": cid, "label": label, "category": "labour" if "lab" in raw_cat else "material",
            "kind": "labour" if "lab" in raw_cat else "rate" if "composite" in raw_cat else "material",
            "unit": unit, "current_rate_pkr": r.get("rate_pkr"), "city": r.get("city") or "", "rates": {}})
        c = str(r.get("city") or "")
        cur = it["rates"].get(c)
        new = {"rate_pkr": r.get("rate_pkr"), "date": r.get("rate_date"), "approved": bool(r.get("contractor_approved"))}
        if not cur or (new["approved"], str(new["date"] or "")) > (cur["approved"], str(cur["date"] or "")):
            it["rates"][c] = new
    return list(out.values())


def cp_list(user, q, p):
    require(user, roles=("contractor", "admin"))
    with connect() as con:
        rows = con.execute("SELECT * FROM price_submissions WHERE user_id=? ORDER BY updated_at DESC LIMIT 200",
                           (user["id"],)).fetchall()
        badge = verified_badge(con, user["id"])
    return 200, {
        "items": [dict(r) for r in rows],
        "catalog": _price_catalog(),
        "verified": bool(badge and badge.get("kind") == "contractor"),
    }


def cp_save(user, q, p):
    require(user, roles="contractor", verified=True)
    with connect() as con:
        cat = str(p.get("category") or "").strip().lower()
        if cat not in ("material", "labour"):
            raise UserError(422, "Category must be material or labour.", field_errors={"category": "material or labour"})
        item_key = str(p.get("item_key") or "").strip()[:80]
        from . import admin_api_b2 as B2
        base = next((r for r in B2._costs() if r.get("cost_id") == item_key), None) if item_key else None
        cat_item = next((c for c in _price_catalog() if base and c["group"] == B2.price_group(base)), None)
        if not cat_item:
            raise UserError(422, "Pick an item from the price list.", field_errors={"item_key": "required"})
        try:
            rate = float(p.get("rate_pkr"))
        except (TypeError, ValueError):
            rate = 0.0
        if not (1.0 <= rate <= 10_000_000.0):
            raise UserError(422, "Rate must be between PKR 1 and PKR 10,000,000.", field_errors={"rate_pkr": "1..10000000"})
        city = str(p.get("city") or "").strip()[:40]
        if not city:
            raise UserError(422, "Enter a city.", field_errors={"city": "required"})
        eff = str(p.get("effective_from") or "").strip()[:20] or time.strftime("%Y-%m-%d")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", eff):
            raise UserError(422, "Effective date must be YYYY-MM-DD.", field_errors={"effective_from": "YYYY-MM-DD"})
        notes = str(p.get("notes") or "").strip()[:300]
        now = _now()
        sid = str(p.get("id") or "").strip()
        if sid:
            cur = con.execute("SELECT * FROM price_submissions WHERE id=? AND user_id=?", (sid, user["id"])).fetchone()
            if not cur:
                raise UserError(404, "Price submission not found.")
            if cur["status"] != "pending":
                raise UserError(409, "Only pending submissions can be edited. Submit a new row instead.")
            dup = con.execute(
                "SELECT id FROM price_submissions WHERE user_id=? AND item_key=? AND lower(city)=lower(?) "
                "AND status='pending' AND id<>?",
                (user["id"], item_key, city, sid),
            ).fetchone()
            if dup:
                raise UserError(409, "You already have a pending submission for this item and city.")
            con.execute(
                "UPDATE price_submissions SET category=?, item_key=?, item_label=?, unit=?, rate_pkr=?, city=?, "
                "effective_from=?, notes=?, updated_at=? WHERE id=?",
                (cat, item_key, cat_item["label"], cat_item["unit"], rate, city, eff, notes, now, sid),
            )
        else:
            dup = con.execute(
                "SELECT id FROM price_submissions WHERE user_id=? AND item_key=? AND lower(city)=lower(?) AND status='pending'",
                (user["id"], item_key, city),
            ).fetchone()
            if dup:
                raise UserError(409, "You already have a pending submission for this item and city. Edit the pending row instead.")
            sid = _id("ps")
            con.execute(
                "INSERT INTO price_submissions (id, user_id, category, item_key, item_label, unit, rate_pkr, city, "
                "effective_from, notes, status, admin_note, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (sid, user["id"], cat, item_key, cat_item["label"], cat_item["unit"], rate, city, eff, notes,
                 "pending", "", now, now),
            )
        row = dict(con.execute("SELECT * FROM price_submissions WHERE id=?", (sid,)).fetchone())
    return 200, {"item": row}


def me_profile(user, q, p):
    try:
        prof = accounts.profile(user["id"])
    except accounts.AuthError as e:
        raise UserError(e.status, str(e))
    with connect() as con:
        prof["verified"] = verified_badge(con, user["id"])
    return 200, prof


def me_profile_save(user, q, p):
    try:
        prof = accounts.update_profile(user["id"], str(p.get("name") or ""),
                                       phone=p.get("phone"), city=p.get("city"), bio=p.get("bio"))
    except accounts.AuthError as e:
        raise UserError(422, str(e), field_errors={getattr(e, "field", "name"): str(e)})
    with connect() as con:
        prof["verified"] = verified_badge(con, user["id"])
    return 200, prof


def me_password(user, q, p):
    try:
        return 200, accounts.change_password(user["id"], str(p.get("current_password") or ""), str(p.get("new_password") or ""),
                                             mfa=bool(user.get("session_mfa")))
    except accounts.AuthError as e:
        raise UserError(422, str(e),
                        field_errors={"current_password" if e.status == 401 else "new_password": str(e)})


USER_ROUTES = {
    ("POST", "/api/shares/create"): sh_create,
    ("POST", "/api/shares/hire"): sh_hire,
    ("POST", "/api/shares/close"): sh_close,
    ("GET", "/api/shares/project"): sh_project,
    ("POST", "/api/shares/revoke"): sh_revoke,
    ("GET", "/api/shares/with-me"): sh_with_me,
    ("GET", "/api/shares/sent"): sh_sent,
    ("GET", "/api/reviews/comments"): rv_comments,
    ("POST", "/api/reviews/comments/add"): rv_add,
    ("POST", "/api/reviews/comments/resolve"): rv_resolve,
    ("POST", "/api/reviews/comments/delete"): rv_delete,
    ("GET", "/api/reviews/summary"): rv_summary,
    ("GET", "/api/contractor/prices"): cp_list,
    ("POST", "/api/contractor/prices/save"): cp_save,
    ("GET", "/api/me/profile"): me_profile,
    ("POST", "/api/me/profile"): me_profile_save,
    ("POST", "/api/me/password"): me_password,
    ("GET", "/api/verification/mine"): v_mine,
    ("POST", "/api/verification/apply"): v_apply,
    ("POST", "/api/verification/save"): v_apply,                    # same action, the page's name for it
    ("POST", "/api/verification/document"): v_document,
    ("POST", "/api/verification/document/remove"): v_document_remove,
    ("POST", "/api/verification/document/delete"): v_document_remove,
    ("POST", "/api/verification/submit"): v_submit,
    ("GET", "/api/marketplace/categories"): mk_categories,
    ("GET", "/api/marketplace/listings"): mk_listings,
    ("GET", "/api/marketplace/listing"): mk_listing,
    ("GET", "/api/marketplace/my-listings"): mk_my_listings,
    ("POST", "/api/marketplace/listing/save"): mk_listing_save,
    ("POST", "/api/marketplace/listing/remove"): mk_listing_remove,
    ("POST", "/api/marketplace/review"): mk_review,
    ("GET", "/api/messages/conversations"): msg_conversations,
    ("GET", "/api/messages/thread"): msg_thread,
    ("GET", "/api/messages/attachment/file"): msg_attachment_file,
    ("POST", "/api/messages/send"): msg_send,
    ("POST", "/api/report"): report_create,
    ("POST", "/api/complaints/create"): c_create,
    ("GET", "/api/complaints/mine"): c_mine,
    ("GET", "/api/complaint"): c_get,
    ("POST", "/api/complaint/reply"): c_reply,
    ("POST", "/api/complaint/rate"): c_rate,
    ("GET", "/api/complaints/detail"): c_detail,                    # the page's names for the same actions
    ("POST", "/api/complaints/reply"): c_reply,
    ("POST", "/api/complaints/rate"): c_rate,
    ("GET", "/api/me/notices"): n_list,
    ("POST", "/api/me/notices/read"): n_read,
}
PUBLIC_GET = {"/api/marketplace/categories", "/api/marketplace/listings", "/api/marketplace/listing",
              "/api/messages/attachment/file"}
USER_PREFIXES = ("/api/verification/", "/api/marketplace/", "/api/messages/", "/api/complaint", "/api/report",
                 "/api/me/notices", "/api/me/profile", "/api/me/password", "/api/shares/", "/api/reviews/",
                 "/api/contractor/")


def is_user_path(path: str) -> bool:
    return path.startswith(USER_PREFIXES)


def handle_user(method: str, path: str, query: Dict[str, str], payload: Dict[str, Any],
                user: Optional[Dict[str, Any]]) -> Tuple[int, Any, str]:
    fn = USER_ROUTES.get((method, path))
    if fn is None:
        return 404, {"success": False, "error": "Not found."}, JSON
    if not user and not (method == "GET" and path in PUBLIC_GET):
        return 401, {"success": False, "error": "Please log in to continue.", "auth_required": True}, JSON
    try:
        res = fn(user, query or {}, payload or {})
        if isinstance(res, tuple) and len(res) == 3:
            return res[0], res[1], res[2]
        status, body = res
        return status, body, JSON
    except (UserError, AccessError) as e:
        return e.status, dict({"success": False, "error": e.error}, **e.extra), JSON


# ================================================================================================ ADMIN SIDE
# ------------------------------------------------------------------------------------------------ verification
def _vrow(con, vid):
    r = con.execute("SELECT * FROM verifications WHERE id=?", (str(vid or ""),)).fetchone()
    if not r:
        raise A.ApiError(404, "Application not found.")
    return r


def _mask_ids(fields: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(fields)
    for k in ("pcatp_number", "pec_licence_number", "pec_registration", "ntn"):
        if out.get(k):
            out[k] = "•••" + str(out[k])[-4:]
    return out


def ad_verifications(user, query, payload, ip):
    A._need(user, "verifier")
    kind = query.get("kind")
    status = query.get("status")
    now = _now()
    with connect() as con:
        rows = con.execute("SELECT * FROM verifications WHERE status<>'draft' ORDER BY submitted_at").fetchall()
        items = []
        for r in rows:
            if kind and r["kind"] != kind:
                continue
            st = r["status"]
            if st == "approved" and r["valid_until"] and float(r["valid_until"]) < now:
                st = "expired"
            age_h = (now - float(r["submitted_at"] or r["created_at"])) / 3600
            items.append({"id": r["id"], "kind": r["kind"], "status": st, "applicant": _user_brief(con, r["user_id"]),
                          "fields": _mask_ids(_j(r["fields"], {})), "assignee": _user_brief(con, r["assignee_id"]),
                          "submitted_at": r["submitted_at"], "valid_until": r["valid_until"], "updated_at": r["updated_at"],
                          "age_hours": round(age_h, 1), "sla_breached": st in ("submitted", "in_review") and age_h > 48,
                          "documents": con.execute("SELECT COUNT(*) AS n FROM verification_documents WHERE verification_id=?",
                                                   (r["id"],)).fetchone()["n"]})
    if status == "new":
        items = [i for i in items if i["status"] == "submitted"]
    elif status == "expiring":
        days = int(query.get("expiring_days") or 30)
        items = [i for i in items if i["status"] == "approved" and i["valid_until"] and float(i["valid_until"]) < now + days * 86400]
    elif status:
        items = [i for i in items if i["status"] == status]
    if query.get("assignee") == "me":
        items = [i for i in items if i["assignee"] and i["assignee"]["id"] == user["id"]]
    counts = {}
    for i in items:
        counts[i["status"]] = counts.get(i["status"], 0) + 1
    out = A._paginate(items, query)
    out["sla_hours"] = 48
    return 200, out, JSON


def ad_verification(user, query, payload, ip):
    scope = A._need(user, "verifier")
    with connect() as con:
        r = _vrow(con, query.get("id"))
        app = _app_public(con, r, include_notes=True)
        app["applicant"] = _user_brief(con, r["user_id"])
        app["assignee"] = _user_brief(con, r["assignee_id"])
        app["checklist"] = {"items": CHECKLIST[r["kind"]], "values": _j(r["checklist"], {})}
        app["notes"] = _j(r["notes"], [])
        app["register_links"] = {"architect": "https://www.pcatp.org.pk/", "contractor": "https://www.pec.org.pk/"}.get(r["kind"])
        # the admin page reads detail.application.id / .status / .fields: same data, also under "application"
        app["application"] = {k: app[k] for k in ("id", "kind", "status", "fields", "valid_until", "submitted_at",
                                                   "decided_at", "updated_at", "required_fields", "optional_fields")
                              if k in app}
        app["application"].update(applicant_name=(app["applicant"] or {}).get("name"),
                                  applicant_role=(app["applicant"] or {}).get("role"))
    A.audit(user, "verification.view", "verification", r["id"], "", scope, ip=ip)
    return 200, app, JSON


def ad_verification_document(user, query, payload, ip):
    scope = A._need(user, "verifier")
    with connect() as con:
        d = con.execute("SELECT * FROM verification_documents WHERE id=?", (str(query.get("id") or ""),)).fetchone()
    if not d:
        raise A.ApiError(404, "Document not found.")
    exp = int(_now()) + 300
    A.audit(user, "verification.document_open", "verification", d["verification_id"], "", scope,
            details={"document": d["id"], "name": d["name"]}, ip=ip)
    return 200, {"url": f"/api/admin/verification/document/file?id={d['id']}&exp={exp}&sig={_sign('vd', d['id'], exp)}",
                 "expires_at": exp, "name": d["name"], "mime": d["mime"]}, JSON


def document_file(query) -> Tuple[int, Any, str]:
    did, exp, sig = str(query.get("id") or ""), str(query.get("exp") or "0"), str(query.get("sig") or "")
    if not re.match(r"^vd_[0-9a-f]{12}$", did) or not exp.isdigit() or int(exp) < _now() \
            or not hmac.compare_digest(sig, _sign("vd", did, int(exp))):
        return 403, {"success": False, "error": "This link has expired."}, JSON
    with connect() as con:
        d = con.execute("SELECT * FROM verification_documents WHERE id=?", (did,)).fetchone()
    if not d:
        return 404, {"success": False, "error": "Document not found."}, JSON
    p = _upload_dir(d["verification_id"]) / f"{did}.{DOC_MIME.get(d['mime'], 'bin')}"
    from . import file_store as _fs
    data = _fs.read_through(p)
    if data is None:
        return 404, {"success": False, "error": "File missing."}, JSON
    return 200, data, d["mime"]


def ad_verification_assign(user, query, payload, ip):
    scope = A._need(user, "verifier")
    aid = payload.get("assignee_id") or user["id"]
    with connect() as con:
        r = _vrow(con, payload.get("id"))
        who = con.execute("SELECT id, role FROM users WHERE id=?", (int(aid),)).fetchone()
        if not who or who["role"] != "admin":
            raise A.ApiError(422, "Assign to an administrator.", field_errors={"assignee_id": "admin"})
        st = "in_review" if r["status"] == "submitted" else r["status"]
        con.execute("UPDATE verifications SET assignee_id=?, status=?, updated_at=?, timeline=? WHERE id=?",
                    (who["id"], st, _now(), _tl(r, "assigned", user.get("email", ""), internal=True), r["id"]))
    A.audit(user, "verification.assign", "verification", r["id"], "", scope, details={"assignee_id": who["id"]}, ip=ip)
    return 200, {"success": True, "status": st}, JSON


def ad_verification_checklist(user, query, payload, ip):
    scope = A._need(user, "verifier")
    items = payload.get("items") if isinstance(payload.get("items"), dict) else {}
    with connect() as con:
        r = _vrow(con, payload.get("id"))
        valid = set(CHECKLIST[r["kind"]])
        cur = _j(r["checklist"], {})
        for k, v in items.items():
            if k in valid and isinstance(v, dict):
                cur[k] = {"ok": bool(v.get("ok")), "note": str(v.get("note") or "")[:500], "by": user.get("email"), "at": _now()}
        con.execute("UPDATE verifications SET checklist=?, updated_at=? WHERE id=?", (json.dumps(cur), _now(), r["id"]))
    A.audit(user, "verification.checklist", "verification", r["id"], "", scope, ip=ip)
    return 200, {"success": True, "values": cur}, JSON


def ad_verification_note(user, query, payload, ip):
    scope = A._need(user, "verifier")
    text = str(payload.get("text") or "").strip()
    if not 2 <= len(text) <= 2000:
        raise A.ApiError(422, "Write a note (2 to 2000 characters).", field_errors={"text": "2-2000"})
    with connect() as con:
        r = _vrow(con, payload.get("id"))
        notes = _j(r["notes"], [])
        notes.append({"at": _now(), "by": user.get("email"), "text": text})
        con.execute("UPDATE verifications SET notes=?, updated_at=? WHERE id=?", (json.dumps(notes[-200:]), _now(), r["id"]))
    A.audit(user, "verification.note", "verification", r["id"], "", scope, ip=ip)
    return 200, {"success": True}, JSON


def ad_verification_decide(user, query, payload, ip):
    scope = A._need(user, "verifier")
    decision = str(payload.get("decision") or "")
    if decision not in ("approve", "request_info", "reject", "revoke"):
        raise A.ApiError(422, "Unknown decision.", field_errors={"decision": "approve, request_info, reject or revoke"})
    message = str(payload.get("message") or "").strip()
    if decision != "approve" and len(message) < 5:
        raise A.ApiError(422, "Write a message to the applicant (at least 5 characters).", field_errors={"message": "required"})
    with connect() as con:
        r = _vrow(con, payload.get("id"))
        allowed = {"approve": ("submitted", "in_review"), "request_info": ("submitted", "in_review"),
                   "reject": ("submitted", "in_review", "needs_info"), "revoke": ("approved",)}[decision]
        if r["status"] not in allowed:
            raise A.ApiError(409, f"This application is {r['status']}; it can't be {decision.replace('_', ' ')}d now.")
        valid_until = None
        if decision == "approve" and isinstance(payload.get("checklist"), dict):
            # ticks sent together with the decision are saved first (one step for the admin)
            cur = _j(r["checklist"], {})
            for k, v in payload["checklist"].items():
                if k in CHECKLIST[r["kind"]] and isinstance(v, dict):
                    cur[k] = {"ok": bool(v.get("ok")), "note": str(v.get("note") or "")[:500], "by": user.get("email"), "at": _now()}
            con.execute("UPDATE verifications SET checklist=? WHERE id=?", (json.dumps(cur), r["id"]))
            r = _vrow(con, r["id"])
        if decision == "approve":
            checks = _j(r["checklist"], {})
            missing = [k for k in CHECKLIST[r["kind"]] if not (checks.get(k) or {}).get("ok")]
            if missing:
                raise A.ApiError(409, "Tick every checklist item before approving. Still open: " + "; ".join(missing) + ".",
                                 field_errors={"checklist": missing})
            vu = str(payload.get("valid_until") or "").strip()
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", vu):
                raise A.ApiError(422, "Set the date the verification is valid until.", field_errors={"valid_until": "YYYY-MM-DD"})
            import datetime as _dt
            valid_until = _dt.datetime.fromisoformat(vu).replace(tzinfo=_dt.timezone.utc).timestamp() + 86399
            if valid_until < _now():
                raise A.ApiError(422, "The valid-until date must be in the future.", field_errors={"valid_until": "future date"})
        new = {"approve": "approved", "request_info": "needs_info", "reject": "rejected", "revoke": "revoked"}[decision]
        con.execute("UPDATE verifications SET status=?, valid_until=?, decided_at=?, updated_at=?, timeline=? WHERE id=?",
                    (new, valid_until if decision == "approve" else r["valid_until"], _now(), _now(),
                     _tl(r, new, "ArchiCraft verification team", message), r["id"]))
        if decision in ("revoke",):
            con.execute("UPDATE mk_listings SET status='hidden', admin_message=?, updated_at=? WHERE owner_id=? AND status='live'",
                        ("Hidden because the verification was revoked.", _now(), r["user_id"]))
    titles = {"approve": "You're verified", "request_info": "More information needed for your verification",
              "reject": "Your verification was not approved", "revoke": "Your verification was revoked"}
    notify(r["user_id"], "verification", titles[decision], message, "/verification")
    A.audit(user, "verification." + decision, "verification", r["id"], message[:500], scope, details={"status": new}, ip=ip)
    return 200, {"success": True, "status": new}, JSON


# ------------------------------------------------------------------------------------------------ marketplace (admin)
def ad_listings(user, query, payload, ip):
    A._need(user, "moderator", "analyst")
    with connect() as con:
        _ensure_categories(con)
        rows = con.execute("SELECT * FROM mk_listings ORDER BY updated_at DESC LIMIT 5000").fetchall()
        items = _listing_items(con, rows, admin=True)
    for k in ("status", "category"):
        v = query.get(k)
        if v:
            items = [i for i in items if str(i["status" if k == "status" else "category_id"]) == v]
    if query.get("verified") in ("0", "1"):
        items = [i for i in items if bool(i["verified"]) == (query["verified"] == "1")]
    return 200, A._paginate(items, query), JSON


def ad_listing_decide(user, query, payload, ip):
    scope = A._need(user, "moderator")
    reason = A._reason(payload)
    decision = str(payload.get("decision") or "")
    target = {"approve": "live", "request_changes": "changes_requested", "reject": "rejected", "hide": "hidden",
              "restore": "live"}.get(decision)
    if not target:
        raise A.ApiError(422, "Unknown decision.", field_errors={"decision": "approve, request_changes, reject, hide, restore"})
    msg = str(payload.get("message") or "").strip()[:1000]
    with connect() as con:
        r = con.execute("SELECT * FROM mk_listings WHERE id=?", (str(payload.get("id") or ""),)).fetchone()
        if not r:
            raise A.ApiError(404, "Listing not found.")
        if target == "live" and not verified_badge(con, r["owner_id"]):
            raise A.ApiError(409, "The owner is not verified, so the listing can't go live. Verify them first.")
        con.execute("UPDATE mk_listings SET status=?, admin_message=?, updated_at=? WHERE id=?", (target, msg or None, _now(), r["id"]))
    notify(r["owner_id"], "listing", {"live": "Your listing is live", "changes_requested": "Changes requested on your listing",
                                      "rejected": "Your listing was not approved", "hidden": "Your listing was hidden"}[target],
           msg or reason, "/marketplace/my-listings")
    A.audit(user, "marketplace." + decision, "listing", r["id"], reason, scope, ip=ip)
    return 200, {"success": True, "status": target}, JSON


def ad_categories(user, query, payload, ip):
    A._need(user, "moderator", "analyst")
    with connect() as con:
        _ensure_categories(con)
        rows = con.execute("SELECT c.*, (SELECT COUNT(*) FROM mk_listings l WHERE l.category_id=c.id AND l.status='live') AS live "
                           "FROM mk_categories c ORDER BY ord").fetchall()
    return 200, {"items": [{"id": r["id"], "name": r["name"], "ord": r["ord"], "archived": bool(r["archived"]),
                            "live_listings": int(r["live"])} for r in rows]}, JSON


def ad_category_save(user, query, payload, ip):
    scope = A._need(user, "moderator")
    reason = A._reason(payload)
    name = str(payload.get("name") or "").strip()
    if not 2 <= len(name) <= 60:
        raise A.ApiError(422, "Name: 2 to 60 characters.", field_errors={"name": "2-60"})
    cid = str(payload.get("id") or "").strip() or re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40]
    with connect() as con:
        _ensure_categories(con)
        con.execute("INSERT INTO mk_categories (id, name, ord, archived) VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                    "name=excluded.name, ord=excluded.ord, archived=excluded.archived",
                    (cid, name, int(payload.get("ord") or 0), 1 if payload.get("archived") else 0))
    A.audit(user, "marketplace.category", "category", cid, reason, scope, details={"name": name}, ip=ip)
    return 200, {"success": True, "id": cid}, JSON


def ad_featured(user, query, payload, ip):
    scope = A._need(user, "moderator")
    reason = A._reason(payload)
    cat = str(payload.get("category") or "")
    ids = payload.get("listing_ids") or []
    if not isinstance(ids, list) or len(ids) > 6:
        raise A.ApiError(422, "Choose up to 6 listings.", field_errors={"listing_ids": "max 6"})
    with connect() as con:
        for lid in ids:
            l = con.execute("SELECT * FROM mk_listings WHERE id=? AND category_id=? AND status='live'", (str(lid), cat)).fetchone()
            if not l or not verified_badge(con, l["owner_id"]):
                raise A.ApiError(409, f"Listing {lid} is not a live listing of a verified professional in this category.")
        con.execute("UPDATE mk_listings SET featured=0 WHERE category_id=?", (cat,))
        for lid in ids:
            con.execute("UPDATE mk_listings SET featured=1 WHERE id=?", (str(lid),))
    A.audit(user, "marketplace.featured", "category", cat, reason, scope, details={"listing_ids": ids}, ip=ip)
    return 200, {"success": True}, JSON


def ad_reviews(user, query, payload, ip):
    A._need(user, "moderator")
    with connect() as con:
        rows = con.execute("SELECT r.*, l.title FROM mk_reviews r JOIN mk_listings l ON l.id=r.listing_id "
                           "ORDER BY r.created_at DESC LIMIT 5000").fetchall()
        items = []
        for r in rows:
            n = con.execute("SELECT COUNT(*) AS n FROM abuse_reports WHERE kind='review' AND target_id=?", (r["id"],)).fetchone()["n"]
            if query.get("reported") in ("1", "true") and not n:
                continue
            items.append({"id": r["id"], "listing": {"id": r["listing_id"], "title": r["title"]}, "rating": r["rating"],
                          "text": r["text"], "hidden": bool(r["hidden"]), "reports": int(n),
                          "author": _user_brief(con, r["author_id"]), "created_at": r["created_at"]})
    return 200, A._paginate(items, query), JSON


def ad_review_hide(user, query, payload, ip):
    scope = A._need(user, "moderator")
    reason = A._reason(payload)
    hide = payload.get("hidden", True) is not False
    with connect() as con:
        r = con.execute("SELECT * FROM mk_reviews WHERE id=?", (str(payload.get("id") or ""),)).fetchone()
        if not r:
            raise A.ApiError(404, "Review not found.")
        con.execute("UPDATE mk_reviews SET hidden=? WHERE id=?", (1 if hide else 0, r["id"]))
    A.audit(user, "marketplace.review_" + ("hide" if hide else "restore"), "review", r["id"], reason, scope, ip=ip)
    return 200, {"success": True}, JSON


# ------------------------------------------------------------------------------------------------ moderation
def ad_cases(user, query, payload, ip):
    A._need(user, "moderator")
    status = query.get("status") or "open"
    kind = query.get("type")
    with connect() as con:
        rows = con.execute("SELECT * FROM abuse_reports WHERE status=? ORDER BY created_at DESC LIMIT 5000", (status,)).fetchall()
        items = [{"id": r["id"], "kind": r["kind"], "target_id": r["target_id"], "reason": r["reason"],
                  "auto": r["reporter_id"] is None, "auto_flags": _j(r["auto_flags"], []), "status": r["status"],
                  "reporter": _user_brief(con, r["reporter_id"]), "reported_user": _user_brief(con, r["reported_user_id"]),
                  "decision": r["decision"], "created_at": r["created_at"]} for r in rows if not kind or r["kind"] == kind]
    return 200, A._paginate(items, query), JSON


def ad_case(user, query, payload, ip):
    scope = A._need(user, "moderator")
    with connect() as con:
        r = con.execute("SELECT * FROM abuse_reports WHERE id=?", (str(query.get("id") or ""),)).fetchone()
        if not r:
            raise A.ApiError(404, "Case not found.")
        out = {"id": r["id"], "kind": r["kind"], "reason": r["reason"], "details": r["details"],
               "auto_flags": _j(r["auto_flags"], []), "status": r["status"], "decision": r["decision"],
               "reporter": _user_brief(con, r["reporter_id"]), "reported_user": _user_brief(con, r["reported_user_id"]),
               "created_at": r["created_at"], "content": None, "context": []}
        if r["kind"] == "message":
            m = con.execute("SELECT * FROM messages WHERE id=?", (r["target_id"],)).fetchone()
            if m:
                allm = con.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at", (m["conversation_id"],)).fetchall()
                idx = [x["id"] for x in allm].index(m["id"])
                ctx = allm[max(0, idx - 5): idx + 6]
                out["content"] = {"id": m["id"], "text": m["text"], "hidden": bool(m["hidden"]), "sender_id": m["sender_id"]}
                out["context"] = [{"id": x["id"], "sender_id": x["sender_id"], "text": x["text"], "hidden": bool(x["hidden"]),
                                   "created_at": x["created_at"], "reported": x["id"] == m["id"]} for x in ctx]
        elif r["kind"] == "review":
            x = con.execute("SELECT * FROM mk_reviews WHERE id=?", (r["target_id"],)).fetchone()
            out["content"] = {"id": x["id"], "text": x["text"], "rating": x["rating"], "hidden": bool(x["hidden"])} if x else None
        elif r["kind"] == "listing":
            x = con.execute("SELECT * FROM mk_listings WHERE id=?", (r["target_id"],)).fetchone()
            out["content"] = {"id": x["id"], "title": x["title"], "description": x["description"], "status": x["status"]} if x else None
        prev = con.execute("SELECT COUNT(*) AS n FROM abuse_reports WHERE reported_user_id=? AND id<>?",
                           (r["reported_user_id"], r["id"])).fetchone()["n"]
        out["previous_cases_against_user"] = int(prev)
    A.audit(user, "moderation.view", "case", r["id"], "", scope, ip=ip)
    return 200, out, JSON


def ad_case_decide(user, query, payload, ip):
    scope = A._need(user, "moderator")
    reason = A._reason(payload)
    decision = str(payload.get("decision") or "")
    if decision not in ("dismiss", "hide", "warn", "suspend", "escalate"):
        raise A.ApiError(422, "Unknown decision.", field_errors={"decision": "dismiss, hide, warn, suspend or escalate"})
    with connect() as con:
        r = con.execute("SELECT * FROM abuse_reports WHERE id=?", (str(payload.get("id") or ""),)).fetchone()
        if not r:
            raise A.ApiError(404, "Case not found.")
        if r["status"] != "open":
            raise A.ApiError(409, "This case is already decided.")
    result = {}
    if decision == "hide":
        with connect() as con:
            if r["kind"] == "message":
                con.execute("UPDATE messages SET hidden=1 WHERE id=?", (r["target_id"],))
            elif r["kind"] == "review":
                con.execute("UPDATE mk_reviews SET hidden=1 WHERE id=?", (r["target_id"],))
            elif r["kind"] == "listing":
                con.execute("UPDATE mk_listings SET status='hidden', admin_message=?, updated_at=? WHERE id=?",
                            ("Hidden after a report.", _now(), r["target_id"]))
            else:
                raise A.ApiError(409, "A user can't be hidden; warn or suspend instead.")
    elif decision == "warn":
        msg = str(payload.get("message") or "").strip()
        if len(msg) < 5:
            raise A.ApiError(422, "Write the warning message.", field_errors={"message": "required"})
        notify(r["reported_user_id"], "warning", "A warning from ArchiCraft moderators", msg)
    elif decision == "suspend":
        st, body, _ = A.user_suspend(user, {}, {"user_id": r["reported_user_id"], "reason": reason,
                                                "duration": payload.get("duration") or "7d"}, ip)
        result["suspend"] = body
    elif decision == "escalate":
        with connect() as con:
            cid = "CMP-" + uuid.uuid4().hex[:8].upper()
            con.execute("INSERT INTO complaints (id, reporter_id, against_user_id, subject, category, priority, status, timeline, "
                        "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (cid, r["reporter_id"] or user["id"], r["reported_user_id"], f"Escalated moderation case {r['id']}",
                         "abusive_behaviour" if r["reason"] != "fraud" else "fraud", "high", "new",
                         json.dumps([{"at": _now(), "event": "escalated", "by": user.get("email"), "text": reason,
                                      "internal": True}]), _now(), _now()))
        result["complaint_id"] = cid
    with connect() as con:
        con.execute("UPDATE abuse_reports SET status='closed', decision=?, decided_by=?, decided_at=? WHERE id=?",
                    (decision, user["id"], _now(), r["id"]))
    A.audit(user, "moderation." + decision, "case", r["id"], reason, scope, details=result, ip=ip)
    return 200, dict({"success": True}, **result), JSON


def ad_rules_get(user, query, payload, ip):
    A._need(user, "moderator", "data_steward")
    rules = _rules()
    return 200, dict(rules, test=scan(str(query.get("test") or ""), rules) if query.get("test") else None), JSON


def ad_rules_set(user, query, payload, ip):
    scope = A._need(user, "moderator", "data_steward")
    reason = A._reason(payload)
    kw = payload.get("keywords")
    if not isinstance(kw, list) or len(kw) > 300 or not all(isinstance(k, str) and 2 <= len(k.strip()) <= 60 for k in kw):
        raise A.ApiError(422, "Keywords: a list of up to 300 phrases (2 to 60 characters each).", field_errors={"keywords": "list"})
    lr = payload.get("link_rules") or {}
    rules = {"keywords": sorted({k.strip().lower() for k in kw}), "block_links": bool(lr.get("block_links", True)),
             "flag_phone_numbers": bool(lr.get("flag_phone_numbers", True))}
    with connect() as con:
        con.execute("INSERT INTO settings (key, value, updated_at, updated_by) VALUES (?,?,?,?) ON CONFLICT(key) DO UPDATE "
                    "SET value=excluded.value, updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                    ("_moderation_rules", json.dumps(rules), _now(), user["id"]))
    A.audit(user, "moderation.rules", "settings", "moderation", reason, scope, details={"keywords": len(rules["keywords"])}, ip=ip)
    return 200, dict(rules, success=True), JSON


# ------------------------------------------------------------------------------------------------ complaints (admin)
def _crow(con, cid):
    r = con.execute("SELECT * FROM complaints WHERE id=?", (str(cid or ""),)).fetchone()
    if not r:
        raise A.ApiError(404, "Complaint not found.")
    return r


def ad_complaints(user, query, payload, ip):
    A._need(user, "support")
    with connect() as con:
        rows = con.execute("SELECT * FROM complaints ORDER BY created_at DESC LIMIT 5000").fetchall()
        items = []
        for r in rows:
            c = _complaint_public(con, r, admin=True)
            c.pop("timeline", None)
            items.append(c)
    for k in ("status", "priority", "category"):
        v = query.get(k)
        if v:
            items = [i for i in items if i[k] == v]
    if query.get("assignee") == "me":
        items = [i for i in items if i["assignee"] and i["assignee"]["id"] == user["id"]]
    if query.get("sla") == "breached":
        items = [i for i in items if i["sla"]["first_response_breached"] or i["sla"]["resolution_breached"]]
    order = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
    items.sort(key=lambda i: (i["status"] in ("resolved", "closed"), order.get(i["priority"], 9), i["created_at"]))
    return 200, A._paginate(items, query), JSON


def ad_complaint(user, query, payload, ip):
    scope = A._need(user, "support")
    with connect() as con:
        r = _crow(con, query.get("id"))
        out = _complaint_public(con, r, admin=True)
        out["history"] = {"filed_by_reporter": int(con.execute("SELECT COUNT(*) AS n FROM complaints WHERE reporter_id=?",
                                                                (r["reporter_id"],)).fetchone()["n"]),
                          "against_this_user": int(con.execute("SELECT COUNT(*) AS n FROM complaints WHERE against_user_id=?",
                                                                (r["against_user_id"],)).fetchone()["n"]) if r["against_user_id"] else 0}
    A.audit(user, "complaint.view", "complaint", r["id"], "", scope, ip=ip)
    return 200, out, JSON


def _c_update(user, cid, event, text="", internal=False, **cols):
    with connect() as con:
        r = _crow(con, cid)
        sets = ", ".join(f"{k}=?" for k in cols)
        vals = list(cols.values())
        con.execute(f"UPDATE complaints SET {sets + ', ' if sets else ''}timeline=?, updated_at=? WHERE id=?",
                    (*vals, _tl(r, event, user.get("email", ""), text, internal), _now(), r["id"]))
    return r


def ad_c_assign(user, query, payload, ip):
    scope = A._need(user, "support")
    aid = int(payload.get("assignee_id") or user["id"])
    with connect() as con:
        who = con.execute("SELECT id, role FROM users WHERE id=?", (aid,)).fetchone()
        r = _crow(con, payload.get("id"))
    if not who or who["role"] != "admin":
        raise A.ApiError(422, "Assign to an administrator.", field_errors={"assignee_id": "admin"})
    _c_update(user, r["id"], "assigned", internal=True, assignee_id=aid,
              status="assigned" if r["status"] == "new" else r["status"])
    A.audit(user, "complaint.assign", "complaint", r["id"], "", scope, details={"assignee_id": aid}, ip=ip)
    return 200, {"success": True}, JSON


def ad_c_priority(user, query, payload, ip):
    scope = A._need(user, "support")
    pr = str(payload.get("priority") or "")
    if pr not in PRIORITIES:
        raise A.ApiError(422, "Unknown priority.", field_errors={"priority": ", ".join(PRIORITIES)})
    r = _c_update(user, payload.get("id"), f"priority:{pr}", internal=True, priority=pr)
    A.audit(user, "complaint.priority", "complaint", r["id"], "", scope, details={"priority": pr}, ip=ip)
    return 200, {"success": True}, JSON


def ad_c_reply(user, query, payload, ip):
    scope = A._need(user, "support")
    text = str(payload.get("text") or "").strip()
    if not 2 <= len(text) <= 5000:
        raise A.ApiError(422, "Write a reply.", field_errors={"text": "2-5000"})
    with connect() as con:
        r = _crow(con, payload.get("id"))
    to = int(payload.get("to") or r["reporter_id"])
    if to not in (r["reporter_id"], r["against_user_id"]):
        raise A.ApiError(422, "Reply to the person who filed it or the other party.", field_errors={"to": "party"})
    first = r["first_response_at"] or _now()
    _c_update(user, r["id"], "staff_reply" + ("" if to == r["reporter_id"] else "_to_other_party"), text,
              first_response_at=first, status="waiting_on_user" if r["status"] in ("new", "assigned", "investigating") else r["status"])
    notify(to, "complaint", f"Update on complaint {r['id']}", text, f"/complaints/{r['id']}")
    A.audit(user, "complaint.reply", "complaint", r["id"], "", scope, details={"to": to}, ip=ip)
    return 200, {"success": True}, JSON


def ad_c_note(user, query, payload, ip):
    scope = A._need(user, "support")
    text = str(payload.get("text") or "").strip()
    if not 2 <= len(text) <= 5000:
        raise A.ApiError(422, "Write a note.", field_errors={"text": "2-5000"})
    r = _c_update(user, payload.get("id"), "internal_note", text, internal=True)
    A.audit(user, "complaint.note", "complaint", r["id"], "", scope, ip=ip)
    return 200, {"success": True}, JSON


def ad_c_status(user, query, payload, ip):
    scope = A._need(user, "support")
    st = str(payload.get("status") or "")
    if st not in COMPLAINT_STATUSES:
        raise A.ApiError(422, "Unknown status.", field_errors={"status": ", ".join(COMPLAINT_STATUSES)})
    resolution = str(payload.get("resolution") or "").strip()
    if st == "resolved" and len(resolution) < 10:
        raise A.ApiError(422, "Write the resolution summary (what was done).", field_errors={"resolution": "required"})
    extra = {"status": st}
    if st == "resolved":
        extra.update(resolution=resolution[:3000], resolved_at=_now())
    r = _c_update(user, payload.get("id"), f"status:{st}", resolution if st == "resolved" else "", **extra)
    if st == "resolved":
        notify(r["reporter_id"], "complaint", f"Complaint {r['id']} resolved", resolution, f"/complaints/{r['id']}")
    A.audit(user, "complaint.status", "complaint", r["id"], resolution[:500], scope, details={"status": st}, ip=ip)
    return 200, {"success": True}, JSON


# ------------------------------------------------------------------------------------------------ dashboard + reports
def queue_counts() -> Dict[str, int]:
    with connect() as con:
        return {"open_verifications": int(con.execute("SELECT COUNT(*) AS n FROM verifications WHERE status IN "
                                                      "('submitted','in_review')").fetchone()["n"]),
                "open_complaints": int(con.execute("SELECT COUNT(*) AS n FROM complaints WHERE status NOT IN "
                                                   "('resolved','closed')").fetchone()["n"]),
                "reported_messages": int(con.execute("SELECT COUNT(*) AS n FROM abuse_reports WHERE status='open'").fetchone()["n"]),
                "pending_listings": int(con.execute("SELECT COUNT(*) AS n FROM mk_listings WHERE status='pending'").fetchone()["n"])}


_base_overview = A.ROUTES[("GET", "overview")]


def _overview_with_queues(user, query, payload, ip):
    st, body, ct = _base_overview(user, query, payload, ip)
    if st == 200:
        q = queue_counts()
        body["queues"].update(q)
        for key, label, link in (("open_verifications", "verification request(s) waiting", "/admin/verification/architects"),
                                 ("open_complaints", "open complaint(s)", "/admin/complaints"),
                                 ("reported_messages", "open moderation case(s)", "/admin/moderation"),
                                 ("pending_listings", "listing(s) waiting for review", "/admin/marketplace")):
            if q[key]:
                body["needs_attention"].append({"kind": key, "count": q[key], "label": f"{q[key]} {label}", "link": link})
    return st, body, ct


if getattr(A.ROUTES[("GET", "overview")], "__name__", "") != "_overview_with_queues":
    A.ROUTES[("GET", "overview")] = _overview_with_queues

A.ROUTES.update({
    ("GET", "verifications"): ad_verifications,
    ("GET", "verification"): ad_verification,
    ("GET", "verification/document"): ad_verification_document,
    ("POST", "verification/assign"): ad_verification_assign,
    ("POST", "verification/checklist"): ad_verification_checklist,
    ("POST", "verification/note"): ad_verification_note,
    ("POST", "verification/decide"): ad_verification_decide,
    ("GET", "marketplace/listings"): ad_listings,
    ("POST", "marketplace/listing/decide"): ad_listing_decide,
    ("GET", "marketplace/categories"): ad_categories,
    ("POST", "marketplace/category/save"): ad_category_save,
    ("POST", "marketplace/featured"): ad_featured,
    ("GET", "marketplace/reviews"): ad_reviews,
    ("POST", "marketplace/review/hide"): ad_review_hide,
    ("GET", "moderation/cases"): ad_cases,
    ("GET", "moderation/case"): ad_case,
    ("POST", "moderation/case/decide"): ad_case_decide,
    ("GET", "moderation/rules"): ad_rules_get,
    ("POST", "moderation/rules"): ad_rules_set,
    ("GET", "complaints"): ad_complaints,
    ("GET", "complaint"): ad_complaint,
    ("POST", "complaint/assign"): ad_c_assign,
    ("POST", "complaint/priority"): ad_c_priority,
    ("POST", "complaint/reply"): ad_c_reply,
    ("POST", "complaint/note"): ad_c_note,
    ("POST", "complaint/status"): ad_c_status,
})


# reports for these features (Reports page)
from . import admin_api_b2 as _B


def _community_report_rows(rtype, frm, to, user):
    import datetime as _dt
    iso = lambda t: _dt.datetime.fromtimestamp(float(t), _dt.timezone.utc).isoformat(timespec="seconds") if t else ""
    with connect() as con:
        if rtype == "verification":
            rows = con.execute("SELECT * FROM verifications WHERE created_at BETWEEN ? AND ? AND status<>'draft'", (frm, to)).fetchall()
            return (["id", "kind", "status", "submitted_utc", "decided_utc", "hours_to_decision"],
                    [[r["id"], r["kind"], r["status"], iso(r["submitted_at"]), iso(r["decided_at"]),
                      round((float(r["decided_at"]) - float(r["submitted_at"])) / 3600, 1) if r["decided_at"] and r["submitted_at"] else ""]
                     for r in rows])
        if rtype == "complaints":
            rows = con.execute("SELECT * FROM complaints WHERE created_at BETWEEN ? AND ?", (frm, to)).fetchall()
            return (["id", "category", "priority", "status", "created_utc", "first_response_breached", "resolution_breached",
                     "resolved_utc", "rating"],
                    [[r["id"], r["category"], r["priority"], r["status"], iso(r["created_at"]),
                      _sla(r)["first_response_breached"], _sla(r)["resolution_breached"], iso(r["resolved_at"]), r["rating"]]
                     for r in rows])
        rows = con.execute("SELECT * FROM mk_listings WHERE created_at BETWEEN ? AND ?", (frm, to)).fetchall()
        return (["id", "category", "status", "city", "created_utc", "verified_owner"],
                [[r["id"], r["category_id"], r["status"], r["city"], iso(r["created_at"]), bool(verified_badge(con, r["owner_id"]))]
                 for r in rows])


if "verification" in _B.NOT_YET:
    _B.REPORT_TYPES.update({"verification": "Verification summary", "complaints": "Complaints & SLA",
                            "marketplace": "Marketplace"})
    _B.NOT_YET.clear()
    _orig_rows = _B._report_rows

    def _rows(rtype, frm, to, user):
        if rtype in ("verification", "complaints", "marketplace"):
            return _community_report_rows(rtype, frm, to, user)
        return _orig_rows(rtype, frm, to, user)
    _B._report_rows = _rows
