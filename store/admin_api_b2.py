"""Administrator API, batch 2: analytics, reports, templates, datasets, building regulations, cost configuration,
AI services. Registered into store.admin_api.ROUTES (same scopes, reasons, audit log and two-person rule).

Ground rules kept here:
  * data/ source files are never written; regulation and cost changes are versions in the app database laid over
    the source rows (store.knowledge), each with its citation, published only after a second admin approves.
  * a value without a source is labelled engineering_default_unverified and is never a verified quote.
  * evaluation / Q&A / synthetic material stays out of the search index (locked).
  * the AI key is write-only: it is never returned, logged or put in the audit log.
"""
from __future__ import annotations

import csv
import datetime as _dt
import glob
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import time
import uuid
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple

from . import admin_api as A
from . import db, knowledge
from .db import connect, instance_dir

ROOT = db.ROOT_DIR
RULES_PATH = ROOT / "data" / "rules" / "rules_table.jsonl"
COSTS_PATH = ROOT / "data" / "d4_costs" / "costs.jsonl"
FACTORS_PATH = ROOT / "data" / "d5_boq" / "quantity_factors.jsonl"
DOCS_PATH = ROOT / "data" / "rag_db" / "docs.jsonl"
BM25_INFO = ROOT / "data" / "rag_db" / "index_info.json"
VECTOR_INFO = ROOT / "data" / "rag_index" / "vector" / "info.json"
VERIFIED_DIR = ROOT / "dataset" / "verified_designs"
LOCKED_MARKERS = ("d9_qa", "d11_eval", "synthetic_unverified", "d10_", "citation type 'synthetic'", "synthetic")
STALE_DAYS = 180
JSON = A.JSON
STATIC_TEMPLATES: List[Dict[str, Any]] = []
_SIGN_KEY = (os.environ.get("ARCHAI_DOWNLOAD_SECRET") or secrets.token_hex(32)).encode()
_FILE_CACHE: Dict[str, Tuple[float, Any]] = {}


def set_static_templates(items: List[Dict[str, Any]]) -> None:
    global STATIC_TEMPLATES
    if items and not STATIC_TEMPLATES:
        STATIC_TEMPLATES = [dict(t) for t in items]


# ------------------------------------------------------------------------------------------------ helpers
def _jsonl(path) -> List[Dict[str, Any]]:
    key = str(path)
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return []
    hit = _FILE_CACHE.get(key)
    if hit and hit[0] == mt:
        return hit[1]
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    _FILE_CACHE[key] = (mt, rows)
    return rows


def _json_file(path) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _period(query: Dict[str, str], default_days: int = 30) -> Tuple[float, float]:
    now = time.time()

    def _p(v, end=False):
        if not v:
            return None
        try:
            return float(v)
        except ValueError:
            try:
                t = _dt.datetime.fromisoformat(v).replace(tzinfo=_dt.timezone.utc).timestamp()
                return t + 86399 if end and len(v) == 10 else t
            except ValueError:
                return None
    to = _p(query.get("to"), True) or now
    days = query.get("days")
    frm = _p(query.get("from")) or (to - (int(days) if days and days.isdigit() else default_days) * 86400)
    return frm, to


def _days(frm: float, to: float) -> List[str]:
    out, t = [], frm
    while t <= to + 1:
        out.append(A._day(t))
        t += 86400
    return list(dict.fromkeys(out))[-400:]


def _num(v, name, lo=None, hi=None) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise A.ApiError(422, f"{name} must be a number.", field_errors={name: "number"})
    if (lo is not None and x < lo) or (hi is not None and x > hi):
        raise A.ApiError(422, f"{name} is out of range.", field_errors={name: f"between {lo} and {hi}"})
    return x


def _date(v, name) -> str:
    v = str(v or "").strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
        raise A.ApiError(422, f"{name} must be a date (YYYY-MM-DD).", field_errors={name: "YYYY-MM-DD"})
    return v


def _version_designs(frm: float, to: float, limit: int = 3000) -> List[Dict[str, Any]]:
    """Version rows in the period with a few fields read from the stored design (plot, storeys, style...)."""
    with connect() as con:
        rows = con.execute("SELECT v.root_id, v.version, v.status, v.source, v.created_at, p.owner_id "
                           "FROM versions v JOIN projects p ON p.root_id=v.root_id WHERE v.created_at BETWEEN ? AND ? "
                           "ORDER BY v.created_at DESC LIMIT ?", (frm, to, limit)).fetchall()
    out = []
    for r in rows:
        d = {}
        try:
            with open(instance_dir() / "designs" / r["root_id"] / f"v{int(r['version'])}.json", encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            pass
        plot = d.get("plot") if isinstance(d.get("plot"), dict) else {}
        w, l = plot.get("width_ft"), plot.get("length_ft")
        cons = d.get("consistency") if isinstance(d.get("consistency"), dict) else {}
        out.append({"root_id": r["root_id"], "version": r["version"], "status": r["status"], "source": r["source"],
                    "created_at": float(r["created_at"]), "owner_id": r["owner_id"],
                    "plot": _plot_label(w, l), "storeys": d.get("floors"),
                    "style": (d.get("front") or {}).get("style") if isinstance(d.get("front"), dict) else d.get("style"),
                    "authority": d.get("authority") or (d.get("site") or {}).get("authority") if isinstance(d.get("site"), dict) else d.get("authority"),
                    "consistency_ok": cons.get("ok") if cons else None})
    return out


def _plot_label(w, l) -> str:
    try:
        area = float(w) * float(l)
    except (TypeError, ValueError):
        return "Unknown"
    marla = area / 225.0
    for name, lo, hi in (("3 Marla", 0, 4), ("5 Marla", 4, 6), ("7 Marla", 6, 8.5), ("10 Marla", 8.5, 14),
                         ("1 Kanal", 14, 28)):
        if lo <= marla < hi:
            return name
    return "2 Kanal +"


# ------------------------------------------------------------------------------------------------ analytics
def analytics_overview(user, query, payload, ip):
    A._need(user, "analyst")
    frm, to = _period(query)
    span = to - frm

    def stats(a, b):
        vs = _version_designs(a, b)
        with connect() as con:
            signups = con.execute("SELECT COUNT(*) AS n FROM users WHERE created_at BETWEEN ? AND ?", (a, b)).fetchone()["n"]
            jobs = con.execute("SELECT status, created_at, updated_at FROM jobs WHERE created_at BETWEEN ? AND ?",
                               (a, b)).fetchall()
        done = [j for j in jobs if j["status"] == "completed"]
        return {"designs": len(vs), "signups": int(signups),
                "pass_rate": round(sum(v["status"] == "PASS" for v in vs) / len(vs), 3) if vs else None,
                "avg_seconds": round(sum(float(j["updated_at"]) - float(j["created_at"]) for j in done) / len(done), 1)
                if done else None,
                "failed_jobs": sum(j["status"] == "failed" for j in jobs),
                "designers": len({v["owner_id"] for v in vs if v["owner_id"] is not None})}
    cur = stats(frm, to)
    prev = stats(frm - span, frm) if query.get("compare") in ("1", "true") else None
    now = time.time()
    with connect() as con:
        seen = [float(r["last_seen_at"]) for r in con.execute("SELECT last_seen_at FROM user_flags WHERE last_seen_at IS NOT NULL").fetchall()]
    active = {"dau": sum(s >= now - 86400 for s in seen), "wau": sum(s >= now - 7 * 86400 for s in seen),
              "mau": sum(s >= now - 30 * 86400 for s in seen)}
    vs = _version_designs(frm, to)
    with connect() as con:
        users = con.execute("SELECT created_at FROM users WHERE created_at BETWEEN ? AND ?", (frm, to)).fetchall()
    series = [{"day": d, "designs": sum(A._day(v["created_at"]) == d for v in vs),
               "pass": sum(A._day(v["created_at"]) == d and v["status"] == "PASS" for v in vs),
               "signups": sum(A._day(float(u["created_at"])) == d for u in users)} for d in _days(frm, to)]
    return 200, {"from": frm, "to": to, "current": cur, "previous": prev, "active_users": active, "series": series,
                 "note": "Active users are counted from each account's last activity (current snapshot)."}, JSON


def analytics_funnel(user, query, payload, ip):
    A._need(user, "analyst")
    frm, to = _period(query)
    with connect() as con:
        users = [int(r["id"]) for r in con.execute("SELECT id FROM users WHERE created_at BETWEEN ? AND ? AND role<>'admin'",
                                                    (frm, to)).fetchall()]
        ids = set(users)
        jobs = con.execute("SELECT owner_id, status FROM jobs WHERE owner_id IS NOT NULL").fetchall()
        vers = con.execute("SELECT p.owner_id, v.status, v.source FROM versions v JOIN projects p ON p.root_id=v.root_id "
                           "WHERE p.owner_id IS NOT NULL").fetchall()
    started = {int(j["owner_id"]) for j in jobs} & ids
    generated = {int(v["owner_id"]) for v in vers} & ids
    passed = {int(v["owner_id"]) for v in vers if v["status"] == "PASS"} & ids
    front = {int(v["owner_id"]) for v in vers if v["source"] == "front_change"} & ids
    edited = {int(v["owner_id"]) for v in vers if v["source"] not in ("generate", "front_change")} & ids
    steps = [("Signed up", len(ids)), ("Started a design", len(started)), ("Design generated", len(generated)),
             ("Design passed all checks", len(passed)), ("Chose a front", len(front)), ("Edited the design", len(edited))]
    out, prev = [], None
    for name, n in steps:
        out.append({"step": name, "users": n, "drop_off_pct": round(100 * (1 - n / prev), 1) if prev else None})
        prev = n or None
    return 200, {"from": frm, "to": to, "steps": out,
                 "note": "Cohort: accounts created in the period (administrators excluded)."}, JSON


def analytics_quality(user, query, payload, ip):
    A._need(user, "analyst")
    frm, to = _period(query)
    vs = _version_designs(frm, to)
    with connect() as con:
        jobs = con.execute("SELECT status, error, created_at, updated_at FROM jobs WHERE created_at BETWEEN ? AND ?",
                           (frm, to)).fetchall()
    per_day = []
    for d in _days(frm, to):
        dv = [v for v in vs if A._day(v["created_at"]) == d]
        per_day.append({"day": d, "pass": sum(v["status"] == "PASS" for v in dv),
                        "other": sum(v["status"] != "PASS" for v in dv),
                        "failed_jobs": sum(j["status"] == "failed" and A._day(float(j["created_at"])) == d for j in jobs)})
    reasons = Counter((j["error"] or "Unknown error").split("\n")[0][:160] for j in jobs if j["status"] == "failed")
    done = [j for j in jobs if j["status"] == "completed"]
    avg_by_day = []
    for d in _days(frm, to):
        dj = [float(j["updated_at"]) - float(j["created_at"]) for j in done if A._day(float(j["created_at"])) == d]
        avg_by_day.append({"day": d, "seconds": round(sum(dj) / len(dj), 1) if dj else None})

    def dist(key):
        c = Counter(str(v[key]) if v[key] not in (None, "") else "Unknown" for v in vs)
        return [{"label": k, "total": n, "pass": sum(1 for v in vs if (str(v[key]) if v[key] not in (None, "") else "Unknown") == k
                                                     and v["status"] == "PASS")} for k, n in c.most_common()]
    return 200, {"from": frm, "to": to,
                 "totals": {"versions": len(vs), "pass": sum(v["status"] == "PASS" for v in vs),
                            "failed_jobs": sum(j["status"] == "failed" for j in jobs)},
                 "consistency_failures": sum(v["consistency_ok"] is False for v in vs),
                 "per_day": per_day, "top_refusals": [{"reason": r, "count": n} for r, n in reasons.most_common(10)],
                 "avg_seconds_by_day": avg_by_day, "by_plot": dist("plot"), "by_storeys": dist("storeys"),
                 "by_style": dist("style"), "by_authority": dist("authority"),
                 "note": "Questions and refusals are not saved as versions; failed jobs show the reasons."}, JSON


def analytics_engagement(user, query, payload, ip):
    A._need(user, "analyst")
    frm, to = _period(query, 90)
    vs = _version_designs(frm, to, 10000)
    owners = Counter(v["owner_id"] for v in vs if v["owner_id"] is not None)
    roots = Counter(v["root_id"] for v in vs)
    sources = Counter({"generate": "New design", "front_change": "Front changed", "edit": "Edited", "regenerate": "New layout",
                       "fix": "Error fixed", "choice": "Your choice applied", "refine": "Requirements refined"}.get(v["source"], v["source"] or "Other")
                      for v in vs)
    with connect() as con:
        users = con.execute("SELECT id, created_at FROM users WHERE role<>'admin' AND created_at BETWEEN ? AND ?",
                            (frm, to)).fetchall()
    week = lambda t: _dt.datetime.fromtimestamp(t, _dt.timezone.utc).strftime("%G-W%V")
    cohorts = defaultdict(set)
    for u in users:
        cohorts[week(float(u["created_at"]))].add(int(u["id"]))
    activity = defaultdict(set)
    for v in vs:
        if v["owner_id"] is not None:
            activity[int(v["owner_id"])].add(int((v["created_at"]) // (7 * 86400)))
    table = []
    for wk, ids in sorted(cohorts.items()):
        base = None
        counts = []
        for k in range(0, 8):
            n = 0
            for uid in ids:
                weeks = sorted(activity.get(uid, []))
                if weeks and (base := weeks[0]) is not None and (base + k) in weeks:
                    n += 1
            counts.append(n)
        table.append({"cohort": wk, "users": len(ids), "active_by_week": counts})
    return 200, {"from": frm, "to": to,
                 "designs_per_active_user": round(sum(owners.values()) / len(owners), 2) if owners else None,
                 "versions_per_project": round(sum(roots.values()) / len(roots), 2) if roots else None,
                 "edit_types": [{"type": k, "count": n} for k, n in sources.most_common()],
                 "retention": table,
                 "note": "Retention: weeks counted from each user's first saved design."}, JSON


def _telemetry(frm: float, to: float) -> List[Dict[str, Any]]:
    log_dir = os.environ.get("ARCHAI_LOGS_DIR") or str(ROOT / "output" / "logs")
    rows = []
    for path in glob.glob(os.path.join(log_dir, "gemini_calls_*.jsonl"))[:5000]:
        try:
            if os.path.getmtime(path) < frm:
                continue
            with open(path, encoding="utf-8") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                        t = _dt.datetime.fromisoformat(str(r.get("start_time")).replace("Z", "+00:00")).timestamp()
                    except Exception:
                        continue
                    if frm <= t <= to:
                        r["_t"] = t
                        rows.append(r)
        except OSError:
            continue
    return rows


def analytics_ai(user, query, payload, ip):
    A._need(user, "analyst")
    frm, to = _period(query)
    rows = _telemetry(frm, to)
    per_day = []
    for d in _days(frm, to):
        dr = [r for r in rows if A._day(r["_t"]) == d]
        per_day.append({"day": d, "calls": len(dr), "errors": sum(r.get("outcome") != "ok" for r in dr)})
    toks = [((r.get("token_counts") or {}).get("total") or (r.get("token_counts") or {}).get("total_tokens"))
            for r in rows]
    toks = [t for t in toks if isinstance(t, (int, float))]
    lat = [float(r.get("latency_ms") or 0) for r in rows if r.get("outcome") == "ok"]
    return 200, {"from": frm, "to": to, "calls": len(rows), "errors": sum(r.get("outcome") != "ok" for r in rows),
                 "error_rate": round(sum(r.get("outcome") != "ok" for r in rows) / len(rows), 3) if rows else None,
                 "avg_latency_ms": round(sum(lat) / len(lat)) if lat else None,
                 "avg_tokens": round(sum(toks) / len(toks)) if toks else None,
                 "by_model": [{"model": m, "calls": n} for m, n in Counter(r.get("model") for r in rows).most_common()],
                 "by_purpose": [{"purpose": m, "calls": n} for m, n in Counter(r.get("purpose") for r in rows).most_common()],
                 "per_day": per_day, "estimated_cost": None,
                 "note": "From the call log (no prompts or keys are logged). Cost is not estimated: prices vary by plan."}, JSON


# ------------------------------------------------------------------------------------------------ reports
REPORT_TYPES = {"users": "Users & growth", "designs": "Design activity & quality", "audit": "Audit summary",
                "ai": "AI usage", "cost_changes": "Cost-rate changes", "regulation_changes": "Regulation changes"}
NOT_YET = {"verification": "Verification summary", "complaints": "Complaints & SLA", "marketplace": "Marketplace"}


def _report_rows(rtype: str, frm: float, to: float, user) -> Tuple[List[str], List[List[Any]]]:
    iso = lambda t: _dt.datetime.fromtimestamp(float(t), _dt.timezone.utc).isoformat(timespec="seconds") if t else ""
    if rtype == "users":
        full = A._has(user, "user_manager")
        with connect() as con:
            rows = con.execute("SELECT u.*, f.last_seen_at, f.suspended FROM users u LEFT JOIN user_flags f ON f.user_id=u.id "
                               "WHERE u.created_at BETWEEN ? AND ? ORDER BY u.created_at", (frm, to)).fetchall()
        return (["id", "email", "role", "created_utc", "last_seen_utc", "suspended"],
                [[r["id"], r["email"] if full else A.mask_email(r["email"]), r["role"], iso(r["created_at"]),
                  iso(r["last_seen_at"]), bool(r["suspended"])] for r in rows])
    if rtype == "designs":
        vs = _version_designs(frm, to, 20000)
        return (["created_utc", "project", "version", "status", "source", "plot", "storeys", "style", "consistency_ok"],
                [[iso(v["created_at"]), v["root_id"], v["version"], v["status"], v["source"], v["plot"], v["storeys"],
                  v["style"], v["consistency_ok"]] for v in vs])
    if rtype == "audit":
        items = [i for i in A._audit_rows(user, {}) if frm <= i["at"] <= to]
        return (["time_utc", "actor", "scope", "action", "target_type", "target_id", "reason", "result"],
                [[iso(i["at"]), i["actor"]["email"], i["scope"], i["action"], i["target_type"], i["target_id"],
                  i["reason"], i["result"]] for i in items])
    if rtype == "ai":
        rows = _telemetry(frm, to)
        return (["time_utc", "model", "purpose", "outcome", "http_status", "latency_ms"],
                [[iso(r["_t"]), r.get("model"), r.get("purpose"), r.get("outcome"), r.get("http_status"),
                  r.get("latency_ms")] for r in rows])
    kind = "cost" if rtype == "cost_changes" else "rule"
    ch = [c for c in knowledge.all_changes(kind) if frm <= c["created_at"] <= to]
    return (["created_utc", "item", "status", "published_utc", "reason", "change"],
            [[iso(c["created_at"]), c["item_key"], c["status"], iso(c["published_at"]), c["reason"],
              json.dumps(c["patch"])] for c in ch])


def reports_list(user, query, payload, ip):
    A._need(user, "analyst")
    with connect() as con:
        rows = con.execute("SELECT * FROM reports ORDER BY created_at DESC LIMIT 500").fetchall()
    items = [{k: r[k] for k in ("id", "type", "status", "rows", "size_bytes", "created_by_email", "created_at", "error")}
             | {"params": json.loads(r["params"] or "{}"), "type_label": REPORT_TYPES.get(r["type"], r["type"])}
             for r in rows]
    out = A._paginate(items, query)
    out["types"] = [{"type": k, "label": v, "available": True} for k, v in REPORT_TYPES.items()] + \
                   [{"type": k, "label": v, "available": False} for k, v in NOT_YET.items()]
    out["formats"] = ["csv"]
    return 200, out, JSON


def reports_generate(user, query, payload, ip):
    scope = A._need(user, "analyst")
    rtype = str(payload.get("type") or "")
    if rtype in NOT_YET:
        raise A.ApiError(501, f"{NOT_YET[rtype]} reports need that feature first.")
    if rtype not in REPORT_TYPES:
        raise A.ApiError(422, "Unknown report type.", field_errors={"type": ", ".join(REPORT_TYPES)})
    if str(payload.get("format") or "csv") != "csv":
        raise A.ApiError(422, "Only CSV is available for now.", field_errors={"format": "csv"})
    frm, to = _period({"from": payload.get("from"), "to": payload.get("to"), "days": str(payload.get("days") or "")})
    rid = "rp_" + uuid.uuid4().hex[:12]
    header, rows = _report_rows(rtype, frm, to, user)
    d = instance_dir() / "reports"
    d.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    (d / f"{rid}.csv").write_bytes(data)
    with connect() as con:
        con.execute("INSERT INTO reports (id, type, params, status, rows, size_bytes, file_name, created_by, "
                    "created_by_email, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (rid, rtype, json.dumps({"from": frm, "to": to}), "ready", len(rows), len(data), f"{rid}.csv",
                     user["id"], user.get("email", ""), time.time()))
    A.audit(user, "report.generate", "report", rid, "", scope, details={"type": rtype, "rows": len(rows)}, ip=ip)
    return 200, {"id": rid, "status": "ready", "rows": len(rows), "job_id": None}, JSON


def _sign(rid: str, exp: int) -> str:
    return hmac.new(_SIGN_KEY, f"{rid}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def report_download(user, query, payload, ip):
    scope = A._need(user, "analyst")
    rid = str(query.get("id") or "")
    with connect() as con:
        r = con.execute("SELECT * FROM reports WHERE id=?", (rid,)).fetchone()
    if not r or r["status"] != "ready":
        raise A.ApiError(404, "Report not found.")
    exp = int(time.time()) + 300
    A.audit(user, "report.download", "report", rid, "", scope, ip=ip)
    return 200, {"url": f"/api/admin/report/file?id={rid}&exp={exp}&sig={_sign(rid, exp)}", "expires_at": exp}, JSON


def report_file(query) -> Tuple[int, Any, str]:
    """Signed, short-lived link (no login header needed so the browser can download it)."""
    rid, exp, sig = str(query.get("id") or ""), str(query.get("exp") or "0"), str(query.get("sig") or "")
    if not re.match(r"^rp_[0-9a-f]{12}$", rid) or not exp.isdigit() or int(exp) < time.time() \
            or not hmac.compare_digest(sig, _sign(rid, int(exp))):
        return 403, {"success": False, "error": "This download link has expired. Generate a new one."}, JSON
    p = instance_dir() / "reports" / f"{rid}.csv"
    if not p.exists():
        return 404, {"success": False, "error": "Report not found."}, JSON
    return 200, p.read_text(encoding="utf-8"), "text/csv; charset=utf-8"


# ------------------------------------------------------------------------------------------------ templates
TEMPLATE_FIELDS = ("name", "category", "plot_width_ft", "plot_length_ft", "authority", "style", "floors", "bedrooms",
                   "bathrooms", "description", "highlights", "prompt")


_SEEDED: set = set()
_PUBLIC_TPL: Dict[str, Any] = {"at": 0.0, "items": None}
_PUBLIC_TPL_TTL = 30.0


def clear_public_cache() -> None:
    """Called after every write request, so template edits show at once."""
    _PUBLIC_TPL["at"] = 0.0


def _seed_templates() -> None:
    from .db import describe as _where
    key = _where()
    if not STATIC_TEMPLATES or key in _SEEDED:
        return
    _SEEDED.add(key)        # checked once per database per server start (it ran on every /api/templates call)
    with connect() as con:
        now = time.time()
        rows = {r["id"]: r for r in con.execute("SELECT id, data, history FROM admin_templates").fetchall()}
        for t in STATIC_TEMPLATES:
            old = rows.get(t["id"])
            if old is not None:
                # a built-in template that no administrator has touched follows the built-in list
                acts = {h.get("action") for h in json.loads(old["history"] or "[]")}
                if acts == {"imported"} and json.loads(old["data"]) != t:
                    con.execute("UPDATE admin_templates SET data=?, validation=?, validated_at=NULL, history=?, updated_at=? WHERE id=?",
                                (json.dumps(t), json.dumps({"status": "not_validated"}),
                                 json.dumps([{"at": now, "action": "imported", "by": None, "snapshot": t}]), now, t["id"]))
                continue
            hist = [{"at": now, "action": "imported", "by": None, "snapshot": t}]
            con.execute("INSERT INTO admin_templates (id, data, status, ever_published, validation, history, created_at, "
                        "updated_at) VALUES (?,?,?,?,?,?,?,?)",
                        (t["id"], json.dumps(t), "published", 1, json.dumps({"status": "not_validated"}),
                         json.dumps(hist), now, now))


def _refresh_validation(con, r) -> Dict[str, Any]:
    val = json.loads(r["validation"] or "null")
    if r["validation_job_id"] and (not val or val.get("status") in ("running", "queued")):
        from . import jobs as store_jobs
        job = store_jobs.get(r["validation_job_id"])
        if job:
            if job["status"] == "completed":
                res = job.get("result") or {}
                cons = res.get("consistency") if isinstance(res.get("consistency"), dict) else {}
                if res.get("project_id") and res.get("images"):
                    try:    # the passing build becomes the template's finished design
                        from . import template_designs as _td
                        res.setdefault("project_title", json.loads(r["data"]).get("name"))
                        _td.save_design(r["id"], res)
                    except Exception as _e_td:
                        print(f"[templates] design not kept: {type(_e_td).__name__}")
                val = {"status": str(res.get("status") or "UNKNOWN"), "consistency_ok": cons.get("ok"),
                       "project_id": res.get("project_id"), "images": res.get("images"),
                       "front_elevation": res.get("front_elevation"), "scene3d_url": res.get("scene3d_url"),
                       "total_cost_pkr": res.get("total_cost_pkr") or (res.get("design_cost") or {}).get("grand_total_pkr")
                       if isinstance(res.get("design_cost"), dict) else res.get("total_cost_pkr"),
                       "message": res.get("message") or res.get("error")}
            elif job["status"] == "failed":
                val = {"status": "FAILED", "message": job.get("error")}
            else:
                val = {"status": job["status"], "progress": job.get("progress"), "stage": job.get("stage")}
            con.execute("UPDATE admin_templates SET validation=?, validated_at=? WHERE id=?",
                        (json.dumps(val), time.time() if val.get("status") not in ("queued", "running") else None, r["id"]))
    return val or {"status": "not_validated"}


def _tpl_item(con, r, full=False) -> Dict[str, Any]:
    d = json.loads(r["data"])
    val = _refresh_validation(con, r)
    item = {"id": r["id"], "name": d.get("name"), "category": d.get("category"),
            "plot_width_ft": d.get("plot_width_ft"), "plot_length_ft": d.get("plot_length_ft"),
            "floors": d.get("floors"), "bedrooms": d.get("bedrooms"), "bathrooms": d.get("bathrooms"),
            "style": d.get("style"), "status": r["status"], "ever_published": bool(r["ever_published"]),
            "validation": val, "validated_at": r["validated_at"], "updated_at": r["updated_at"],
            "can_publish": val.get("status") == "PASS" and val.get("consistency_ok") is True}
    if full:
        item["data"] = d
        item["history"] = [{k: h.get(k) for k in ("at", "action", "by", "reason")} | {"snapshot": h.get("snapshot")}
                           for h in json.loads(r["history"] or "[]")]
    return item


def templates_list(user, query, payload, ip):
    A._need(user, "data_steward")
    _seed_templates()
    with connect() as con:
        rows = con.execute("SELECT * FROM admin_templates WHERE status<>'deleted' ORDER BY id").fetchall()
        items = [_tpl_item(con, r) for r in rows]
    st = query.get("status")
    if st:
        items = [i for i in items if i["status"] == st]
    return 200, A._paginate(items, query), JSON


def _tpl_row(con, tid):
    r = con.execute("SELECT * FROM admin_templates WHERE id=?", (str(tid or ""),)).fetchone()
    if not r or r["status"] == "deleted":
        raise A.ApiError(404, "Template not found.")
    return r


def template_get(user, query, payload, ip):
    A._need(user, "data_steward")
    _seed_templates()
    with connect() as con:
        return 200, _tpl_item(con, _tpl_row(con, query.get("id")), full=True), JSON


def _clean_template(t: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(t, dict):
        raise A.ApiError(422, "template is required.", field_errors={"template": "required"})
    errs = {}
    name = str(t.get("name") or "").strip()
    if not 3 <= len(name) <= 80:
        errs["name"] = "3 to 80 characters"
    prompt = str(t.get("prompt") or "").strip()
    if not 20 <= len(prompt) <= 1500:
        errs["prompt"] = "20 to 1500 characters (this is what the system reads)"
    out = {"name": name, "prompt": prompt, "description": str(t.get("description") or "")[:600],
           "category": str(t.get("category") or "")[:40], "style": str(t.get("style") or "")[:40],
           "authority": str(t.get("authority") or "")[:40],
           "highlights": [str(h)[:60] for h in (t.get("highlights") or [])][:10]}
    for k, lo, hi in (("plot_width_ft", 10, 200), ("plot_length_ft", 15, 400), ("floors", 1, 4), ("bedrooms", 1, 12),
                      ("bathrooms", 1, 14)):
        try:
            v = float(t.get(k))
            if not lo <= v <= hi:
                raise ValueError
            out[k] = int(v) if k in ("floors", "bedrooms", "bathrooms") else v
        except (TypeError, ValueError):
            errs[k] = f"between {lo} and {hi}"
    if errs:
        raise A.ApiError(422, "Some template fields are not valid.", field_errors=errs)
    out["plot_area_sqft"] = round(out["plot_width_ft"] * out["plot_length_ft"], 1)
    out["plot_dimensions_ft"] = f"{out['plot_width_ft']:g} x {out['plot_length_ft']:g}"
    return out


def _hist_add(con, r, action, user, reason="", snapshot=None):
    h = json.loads(r["history"] or "[]")
    h.append({"at": time.time(), "action": action, "by": user.get("email") if user else None, "reason": reason,
              "snapshot": snapshot})
    return json.dumps(h[-100:])


def template_save(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    t = payload.get("template") or {}
    clean = _clean_template(t)
    tid = str(t.get("id") or "").strip()
    now = time.time()
    with connect() as con:
        if tid:
            r = _tpl_row(con, tid)
            old = json.loads(r["data"])
            clean["id"] = tid
            hist = _hist_add(con, r, "edit", user, reason, old)
            # an edited template must pass validation again before it can be published again
            con.execute("UPDATE admin_templates SET data=?, status=?, validation=?, validation_job_id=NULL, history=?, "
                        "updated_at=? WHERE id=?", (json.dumps(clean), "draft", json.dumps({"status": "not_validated"}),
                                                     hist, now, tid))
        else:
            tid = "tpl_" + re.sub(r"[^a-z0-9]+", "_", clean["name"].lower()).strip("_")[:30] + "_" + uuid.uuid4().hex[:4]
            clean["id"] = tid
            con.execute("INSERT INTO admin_templates (id, data, status, validation, history, created_at, updated_at) "
                        "VALUES (?,?,?,?,?,?,?)", (tid, json.dumps(clean), "draft", json.dumps({"status": "not_validated"}),
                                                    json.dumps([{"at": now, "action": "created", "by": user.get("email"),
                                                                 "reason": reason}]), now, now))
    A.audit(user, "template.save", "template", tid, reason, scope, ip=ip)
    return 200, {"success": True, "id": tid, "status": "draft"}, JSON


VALIDATE_FN = None   # tests replace this; default runs the real generator


def _run_generation(prompt: str):
    from generation.gemini_cad_engine import synthesize_from_prompt
    return synthesize_from_prompt(prompt, api_key=None)


def template_validate(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = str(payload.get("reason") or "validate template")
    from . import jobs as store_jobs
    with connect() as con:
        r = _tpl_row(con, payload.get("id"))
        prompt = json.loads(r["data"]).get("prompt") or ""
    jid = "tplval_" + uuid.uuid4().hex[:12]
    store_jobs.create(jid, owner_id=user["id"], request={"template_id": r["id"], "kind": "template_validation"})
    fn = VALIDATE_FN or _run_generation
    store_jobs.submit(jid, lambda cb: fn(prompt))
    with connect() as con:
        con.execute("UPDATE admin_templates SET validation=?, validation_job_id=? WHERE id=?",
                    (json.dumps({"status": "queued"}), jid, r["id"]))
    A.audit(user, "template.validate", "template", r["id"], reason, scope, details={"job_id": jid}, ip=ip)
    return 200, {"job_id": jid, "status": "queued"}, JSON


def _tpl_status(new_status: str, action: str):
    def _h(user, query, payload, ip):
        scope = A._need(user, "data_steward")
        reason = A._reason(payload)
        with connect() as con:
            r = _tpl_row(con, payload.get("id"))
            if new_status == "published":
                val = _refresh_validation(con, r)
                if not (val.get("status") == "PASS" and val.get("consistency_ok") is True):
                    raise A.ApiError(409, "Publish is allowed only after the latest validation passed all checks "
                                          "(PASS and plan, elevation and 3D consistent).")
            con.execute("UPDATE admin_templates SET status=?, ever_published=?, history=?, updated_at=? WHERE id=?",
                        (new_status, 1 if (new_status == "published" or r["ever_published"]) else 0,
                         _hist_add(con, r, action, user, reason, json.loads(r["data"]) if new_status == "published" else None),
                         time.time(), r["id"]))
        A.audit(user, "template." + action, "template", r["id"], reason, scope, ip=ip)
        return 200, {"success": True, "status": new_status}, JSON
    return _h


def template_delete(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    with connect() as con:
        r = _tpl_row(con, payload.get("id"))
    if r["ever_published"]:
        pc = A._create_pending(user, "template.delete", {"id": r["id"], "name": json.loads(r["data"]).get("name")},
                               "data_steward", reason)
        A.audit(user, "pending.create", "template", r["id"], reason, scope, details={"kind": "template.delete", "id": pc}, ip=ip)
        return 202, {"pending_change_id": pc, "status": "pending_approval"}, JSON
    _do_template_delete(r["id"])
    A.audit(user, "template.delete", "template", r["id"], reason, scope, ip=ip)
    return 200, {"success": True}, JSON


def _do_template_delete(tid: str) -> Dict[str, Any]:
    with connect() as con:   # kept as a record, hidden everywhere
        con.execute("UPDATE admin_templates SET status='deleted', updated_at=? WHERE id=?", (time.time(), tid))
    return {"id": tid}


def gallery_set(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    plot = str(payload.get("plot") or "")
    if plot not in ("3m", "5m", "7m", "10m", "1k"):
        raise A.ApiError(422, "Choose a plot size.", field_errors={"plot": "3m, 5m, 7m, 10m or 1k"})
    with connect() as con:
        r = _tpl_row(con, payload.get("template_id"))
        val = _refresh_validation(con, r)
        if not (r["status"] == "published" and val.get("status") == "PASS" and val.get("images")):
            raise A.ApiError(409, "Only a published template with a passing validation (and its images) can be shown.")
        cur = con.execute("SELECT value FROM settings WHERE key='_gallery'").fetchone()
        gal = json.loads(cur["value"]) if cur else {}
        gal[plot] = {"template_id": r["id"], "name": json.loads(r["data"]).get("name"), "images": val.get("images"),
                     "front_elevation": val.get("front_elevation"), "project_id": val.get("project_id")}
        con.execute("INSERT INTO settings (key, value, updated_at, updated_by) VALUES (?,?,?,?) ON CONFLICT(key) DO UPDATE "
                    "SET value=excluded.value, updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                    ("_gallery", json.dumps(gal), time.time(), user["id"]))
    from . import settings as _st
    _st.invalidate()
    A.audit(user, "gallery.set", "template", r["id"], reason, scope, details={"plot": plot}, ip=ip)
    return 200, {"success": True}, JSON


def public_templates() -> List[Dict[str, Any]]:
    """What GET /api/templates serves (cached for 30 s; cleared after any write)."""
    if _PUBLIC_TPL["items"] is not None and time.time() - _PUBLIC_TPL["at"] < _PUBLIC_TPL_TTL:
        return _PUBLIC_TPL["items"]
    items = _public_templates_uncached()
    _PUBLIC_TPL.update(at=time.time(), items=items)
    return items


def _public_templates_uncached() -> List[Dict[str, Any]]:
    """Published templates (their published snapshot), else the built-in list."""
    try:
        with connect() as con:
            rows = con.execute("SELECT * FROM admin_templates WHERE status='published' ORDER BY id").fetchall()
    except Exception:
        rows = []
    from . import template_designs as _td
    if not rows:
        return [dict(t, built=_td.built_info(t.get("id"))) for t in STATIC_TEMPLATES]
    out = []
    for r in rows:
        snap = None
        for h in reversed(json.loads(r["history"] or "[]")):
            if h.get("action") in ("publish", "imported") and h.get("snapshot"):
                snap = h["snapshot"]
                break
        item = dict(snap or json.loads(r["data"]))
        item["id"] = r["id"]
        item["built"] = _td.built_info(r["id"])     # the finished design users open and change (not a prompt)
        out.append(item)
    return out


def public_gallery() -> Dict[str, Any]:
    # served on every page load (/api/config/public): read from the settings cache, not a separate query
    from . import settings as _st
    gal = _st.stored_value("_gallery")
    return gal if isinstance(gal, dict) else {}


# ------------------------------------------------------------------------------------------------ datasets
def _parse_meta(v) -> Dict[str, Any]:
    if isinstance(v, dict):
        return v
    try:
        return json.loads(v)
    except Exception:
        try:
            import ast
            return ast.literal_eval(v)
        except Exception:
            return {}


def _locked(doc: Dict[str, Any]) -> Optional[str]:
    blob = (doc.get("id", "") + " " + doc.get("collection", "") + " " + json.dumps(doc.get("citation", ""), default=str)
            + " " + json.dumps(doc.get("meta", ""), default=str)).lower()
    for m in LOCKED_MARKERS:
        if m in blob:
            return m
    return None


def datasets_sources(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    groups: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for d in _jsonl(DOCS_PATH):
        meta, cit = _parse_meta(d.get("meta")), _parse_meta(d.get("citation"))
        doc_id = meta.get("doc_id") or (d.get("id", "").split(":")[1] if ":" in d.get("id", "") else d.get("collection"))
        key = (d.get("collection", ""), str(doc_id))
        g = groups.setdefault(key, {"id": f"{key[0]}:{key[1]}", "collection": key[0], "doc_id": key[1],
                                    "title": cit.get("document") or meta.get("document") or key[1],
                                    "authority": meta.get("authority"), "city": meta.get("city"),
                                    "citation_type": cit.get("type"), "in_force": meta.get("in_force"),
                                    "chunks": 0, "excluded_chunks": 0, "lock_reason": None})
        g["chunks"] += 1
        lk = _locked(d)
        if lk:
            g["excluded_chunks"] += 1
            g["lock_reason"] = lk
    items = []
    for g in groups.values():
        g["status"] = "excluded" if g["excluded_chunks"] == g["chunks"] else ("partly_excluded" if g["excluded_chunks"] else "indexed")
        g["locked"] = bool(g["lock_reason"])
        items.append(g)
    st, auth = query.get("status"), query.get("authority")
    if st:
        items = [i for i in items if i["status"] == st]
    if auth:
        items = [i for i in items if (i["authority"] or "").upper() == auth.upper()]
    items.sort(key=lambda i: (i["collection"], str(i["title"])))
    out = A._paginate(items, query)
    out["locked_rule"] = ("Evaluation sets (d11), Q&A pairs (d9), prompt sets (d10) and synthetic material are never "
                          "indexed or cited. This cannot be changed from the console.")
    return 200, out, JSON


_REBUILD_LOCK = __import__("threading").Lock()
_REBUILD_STATE: Dict[str, Any] = {
    "running": False,
    "started_at": None,
    "finished_at": None,
    "last_error": None,
    "last_result": None,
}


def get_rebuild_state() -> Dict[str, Any]:
    with _REBUILD_LOCK:
        return dict(_REBUILD_STATE)


def _run_vector_rebuild_job(live_dir: Optional[str] = None, backend: str = "auto") -> None:
    import shutil
    import tempfile
    from generation.rag import hybrid_rag, vector_store

    target_dir = os.path.abspath(str(live_dir or vector_store.INDEX_DIR))
    parent_dir = os.path.dirname(target_dir)
    os.makedirs(parent_dir, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix=f"{os.path.basename(target_dir)}_tmp_", dir=parent_dir)
    prev_dir = f"{target_dir}_prev"
    moved_live = False
    try:
        info = vector_store.build(backend=backend, out_dir=tmp_dir)
        count = int(info.get("count") or 0)
        if count <= 0:
            raise RuntimeError("Vector index build produced 0 documents.")
        info_path = os.path.join(tmp_dir, "info.json")
        if not os.path.isfile(info_path):
            raise RuntimeError("Vector index build did not write info.json.")
        with open(info_path, "r", encoding="utf-8") as f:
            written_info = json.load(f)
        if int(written_info.get("count") or 0) <= 0:
            raise RuntimeError("Written info.json reports 0 documents.")

        vs_test = vector_store.VectorStore(tmp_dir)
        hits = vs_test.vector_search("setback", k=3)
        if not hits:
            raise RuntimeError("Vector index verification search returned no hits.")

        if os.path.exists(target_dir):
            if os.path.exists(prev_dir):
                shutil.rmtree(prev_dir)
            os.replace(target_dir, prev_dir)
            moved_live = True
        os.replace(tmp_dir, target_dir)
        moved_live = False

        vector_store.VectorStore.clear_cache()
        hybrid_rag.clear_caches()

        with _REBUILD_LOCK:
            _REBUILD_STATE["running"] = False
            _REBUILD_STATE["finished_at"] = A._now()
            _REBUILD_STATE["last_error"] = None
            _REBUILD_STATE["last_result"] = f"completed ({count} docs, {info.get('backend')})"
    except Exception as exc:
        if moved_live and os.path.exists(prev_dir) and not os.path.exists(target_dir):
            try:
                os.replace(prev_dir, target_dir)
            except Exception:
                pass
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)
        with _REBUILD_LOCK:
            _REBUILD_STATE["running"] = False
            _REBUILD_STATE["finished_at"] = A._now()
            _REBUILD_STATE["last_error"] = f"{type(exc).__name__}: {exc}"
            _REBUILD_STATE["last_result"] = "failed"


def datasets_index(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    bm = _json_file(BM25_INFO)
    vec = _json_file(VECTOR_INFO)
    return 200, {"bm25": {"documents": bm.get("docs"), "by_collection": bm.get("by_collection"),
                          "vocabulary": bm.get("vocab"), "built_at": bm.get("built"),
                          "read_only": True, "note": "Built offline; no rebuild from the console."},
                 "vector": {"backend": vec.get("backend"), "dimensions": vec.get("dims"), "documents_indexed": vec.get("count"),
                            "excluded": vec.get("excluded"), "built_at": vec.get("built_at"),
                            "build_seconds": vec.get("seconds"), "excluded_markers": vec.get("excluded_markers")},
                 "rebuild_available": True,
                 "rebuild": get_rebuild_state(),
                 "rebuild_command": "python -m generation.rag.vector_store build",
                 "note": "Vector index rebuilds in a temporary directory and swaps atomically after verification."}, JSON


def datasets_rebuild(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = str((payload or {}).get("reason") or "").strip()
    if len(reason) < 10:
        raise A.ApiError(422, "Provide a reason of at least 10 characters.", field_errors={"reason": "min 10 chars"})
    with _REBUILD_LOCK:
        if _REBUILD_STATE["running"]:
            raise A.ApiError(409, "An index rebuild is already running.")
        _REBUILD_STATE["running"] = True
        _REBUILD_STATE["started_at"] = A._now()
        _REBUILD_STATE["finished_at"] = None
        _REBUILD_STATE["last_error"] = None
        _REBUILD_STATE["last_result"] = "running"
    A.audit(user, "rag.rebuild", "dataset", "data/rag_index/vector", reason[:500], scope, ip=ip)
    t = __import__("threading").Thread(target=_run_vector_rebuild_job, daemon=True)
    t.start()
    return 202, {"success": True, "rebuild": get_rebuild_state()}, JSON


def datasets_retrieval_test(user, query, payload, ip):
    scope = A._need(user, "data_steward", "analyst")
    q = str(payload.get("question") or "").strip()
    if not 3 <= len(q) <= 300:
        raise A.ApiError(422, "Type a question (3 to 300 characters).", field_errors={"question": "3 to 300 characters"})
    try:
        from generation.rag.hybrid_rag import retrieve_bylaw_text
        hits = retrieve_bylaw_text(q, top_k=int(payload.get("top_k") or 8), authority=payload.get("authority") or None)
    except Exception as e:
        raise A.ApiError(503, f"Search is not available right now ({type(e).__name__}).")
    results = []
    for h in hits or []:
        cit = _parse_meta(h.get("citation")) if isinstance(h, dict) else {}
        results.append({"doc": h.get("id") or h.get("doc_id"), "score": round(float(h.get("score") or 0), 4),
                        "collection": h.get("collection"), "source": cit.get("document") or h.get("source"),
                        "text": str(h.get("text") or "")[:400]})
    A.audit(user, "dataset.retrieval_test", "dataset", "search", q[:200], scope, ip=ip)
    return 200, {"question": q, "results": results}, JSON


def _verified_index() -> List[Dict[str, Any]]:
    p = VERIFIED_DIR / "index.jsonl"
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()] if p.exists() else []


def datasets_verified(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    items = [i for i in _verified_index() if not i.get("removed")]
    out = A._paginate(items, query)
    out["label"] = "Generated by ArchiCraft AI and checked; not a real built house. Never used as a rule, price or citation."
    return 200, out, JSON


def datasets_verified_add(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    root = str(payload.get("root_id") or "")
    with connect() as con:
        p = con.execute("SELECT * FROM projects WHERE root_id=?", (root,)).fetchone()
        if not p:
            raise A.ApiError(404, "Project not found.")
        ver = int(payload.get("version") or p["latest_version"])
    from . import projects as store_projects
    d = store_projects.load_version_design(root, ver)
    if not d:
        raise A.ApiError(404, "That version was not found.")
    cons = d.get("consistency") if isinstance(d.get("consistency"), dict) else {}
    if str(d.get("status")).upper() != "PASS" or cons.get("ok") is not True:
        raise A.ApiError(409, "Only designs that passed every check (PASS, plan/elevation/3D consistent) can join the dataset.")
    entry_id = "vd_" + uuid.uuid4().hex[:10]
    folder = VERIFIED_DIR / entry_id
    folder.mkdir(parents=True, exist_ok=True)
    keep = {k: d.get(k) for k in ("project_id", "status", "plot", "floors", "style", "brief", "front", "consistency",
                                  "design_cost", "images", "front_elevation", "scene3d_url", "requirements")}
    keep["dataset_label"] = "generated_by_archicraft_not_a_real_building"
    with open(folder / "design.json", "w", encoding="utf-8") as f:
        json.dump(keep, f, default=str)
    plot = d.get("plot") if isinstance(d.get("plot"), dict) else {}
    entry = {"id": entry_id, "root_id": root, "version": ver, "design_id": d.get("project_id"),
             "plot": _plot_label(plot.get("width_ft"), plot.get("length_ft")), "style": (d.get("front") or {}).get("style")
             if isinstance(d.get("front"), dict) else d.get("style"), "added_at": time.time(),
             "added_by": user.get("email"), "label": keep["dataset_label"]}
    VERIFIED_DIR.mkdir(parents=True, exist_ok=True)
    with open(VERIFIED_DIR / "index.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    A.audit(user, "dataset.verified_add", "project", root, reason, scope, details={"entry": entry_id, "version": ver}, ip=ip)
    return 200, {"success": True, "id": entry_id}, JSON


def datasets_verified_remove(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    eid = str(payload.get("id") or "")
    items = _verified_index()
    hit = False
    for i in items:
        if i["id"] == eid and not i.get("removed"):
            i["removed"], i["removed_at"], i["removed_by"] = True, time.time(), user.get("email")
            hit = True
    if not hit:
        raise A.ApiError(404, "Dataset entry not found.")
    tmp = VERIFIED_DIR / f"index.jsonl.tmp{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        for i in items:
            f.write(json.dumps(i) + "\n")
    os.replace(tmp, VERIFIED_DIR / "index.jsonl")
    A.audit(user, "dataset.verified_remove", "dataset", eid, reason, scope, ip=ip)
    return 200, {"success": True}, JSON


def datasets_not_yet(user, query, payload, ip):
    A._need(user, "data_steward")
    raise A.ApiError(501, "Uploading and approving new source documents is not enabled yet.")


# ------------------------------------------------------------------------------------------------ regulations
def _rules() -> List[Dict[str, Any]]:
    return knowledge.overlay_rules([dict(r) for r in _jsonl(RULES_PATH)])


def _rule_item(r: Dict[str, Any]) -> Dict[str, Any]:
    lo, hi, ex = r.get("plot_min_marla"), r.get("plot_max_marla"), r.get("plot_size_exact_marla") or r.get("plot_exact_marla")
    applies = r.get("plot_label") or (f"{ex} marla" if ex else (f"{lo}–{hi} marla" if lo is not None or hi is not None else "all plots"))
    return {"id": r.get("rule_id"), "authority": r.get("authority"), "city": r.get("city"),
            "topic": r.get("category") or r.get("parameter"), "parameter": r.get("parameter"),
            "value": r.get("value"), "value_text": r.get("value_text"), "unit": r.get("value_unit"),
            "applies_to": applies, "condition": r.get("condition"), "status": r.get("status"),
            "verified_quote": r.get("status") == knowledge.VERIFIED_RULE,
            "citation_type": "verified quote" if r.get("status") == knowledge.VERIFIED_RULE else (r.get("status") or "").replace("_", " "),
            "source": r.get("document"), "clause": r.get("clause"), "page": r.get("pdf_page"),
            "changed_in_console": bool(r.get("changed_by_admin")), "effective_date": r.get("effective_date")}


def regulations_list(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    items = [_rule_item(r) for r in _rules()]
    auth, topic, ver, q = query.get("authority"), query.get("topic"), query.get("verified"), (query.get("q") or "").lower()
    if auth:
        items = [i for i in items if (i["authority"] or "").upper() == auth.upper()]
    if topic:
        items = [i for i in items if topic.lower() in str(i["topic"]).lower() or topic.lower() in str(i["parameter"]).lower()]
    if ver in ("1", "true"):
        items = [i for i in items if i["verified_quote"]]
    if q:
        items = [i for i in items if q in json.dumps(i).lower()]
    out = A._paginate(items, query)
    out["authorities"] = sorted({i["authority"] for i in (_rule_item(r) for r in _rules()) if i["authority"]})
    return 200, out, JSON


def _find_rule(rid) -> Dict[str, Any]:
    for r in _rules():
        if r.get("rule_id") == rid:
            return r
    raise A.ApiError(404, "Rule not found.")


def regulation_get(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    r = _find_rule(query.get("id"))
    return 200, dict(_rule_item(r), quote=r.get("quote"), history=knowledge.history("rule", r["rule_id"]),
                     used_by="Plot setbacks, coverage, heights and room checks for every new design in this authority."), JSON


def regulation_impact(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    r = _find_rule(query.get("id"))
    same = [x for x in _rules() if x.get("parameter") == r.get("parameter") and x.get("authority") == r.get("authority")]
    with connect() as con:
        tpl = con.execute("SELECT COUNT(*) AS n FROM admin_templates WHERE status='published'").fetchone()["n"]
    new = query.get("value")
    return 200, {"rule_id": r["rule_id"], "old_value": r.get("value"), "new_value": new, "unit": r.get("value_unit"),
                 "same_parameter_rules": len(same), "published_templates": int(tpl),
                 "note": "Applies to new designs and re-validations. Saved projects keep the checks they were made with; "
                         "re-validate templates after publishing."}, JSON


def regulation_propose(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    rid = payload.get("id")
    cit = payload.get("citation") or {}
    eff = _date(payload.get("effective_date"), "effective_date")
    errs = {}
    val = payload.get("value")
    if val in (None, ""):
        errs["value"] = "required"
    ctype = str(cit.get("type") or "")
    if ctype == "verified_quote":
        if not str(cit.get("source_doc") or "").strip():
            errs["citation.source_doc"] = "required for a verified quote"
        if not str(cit.get("page") or "").strip():
            errs["citation.page"] = "required for a verified quote"
        if len(str(cit.get("quote") or "").strip()) < 10:
            errs["citation.quote"] = "paste the exact text from the source (at least 10 characters)"
    elif ctype not in ("engineering_default", ""):
        errs["citation.type"] = "verified_quote or engineering_default"
    if errs:
        raise A.ApiError(422, "Some fields are missing.", field_errors=errs)
    try:
        value = float(val)
    except (TypeError, ValueError):
        value = str(val)[:200]
    patch = {"value": value, "effective_date": eff, "changed_by_admin": True,
             "status": knowledge.VERIFIED_RULE if ctype == "verified_quote" else knowledge.UNVERIFIED}
    if payload.get("unit"):
        patch["value_unit"] = str(payload["unit"])[:20]
    if payload.get("applies_to"):
        patch["plot_label"] = str(payload["applies_to"])[:80]
    if ctype == "verified_quote":
        patch.update({"document": str(cit["source_doc"])[:300], "pdf_page": str(cit["page"])[:20],
                      "quote": str(cit["quote"])[:2000], "clause": str(cit.get("clause") or "")[:40] or None})
    if rid:
        old = _find_rule(rid)
        key = old["rule_id"]
    else:
        if not payload.get("authority") or not payload.get("parameter"):
            raise A.ApiError(422, "A new rule needs an authority and a parameter.",
                             field_errors={"authority": "required", "parameter": "required"})
        key = "RA" + uuid.uuid4().hex[:6].upper()
        patch.update({"rule_id": key, "authority": str(payload["authority"])[:30], "parameter": str(payload["parameter"])[:60]})
        old = {}
    vid = knowledge.create_version("rule", key, patch, user["id"], reason)
    pc = A._create_pending(user, "knowledge.publish", {"kind": "rule", "version_ids": [vid], "items": [key],
                                                         "old": {k: old.get(k) for k in patch}, "new": patch},
                           "data_steward", reason)
    knowledge.set_pending_change([vid], pc)
    A.audit(user, "regulation.propose", "rule", key, reason, scope, details={"pending_change": pc, "patch": patch}, ip=ip)
    return 202, {"pending_change_id": pc, "status": "pending_approval", "version_id": vid}, JSON


# ------------------------------------------------------------------------------------------------ costs
def _costs() -> List[Dict[str, Any]]:
    return knowledge.overlay_costs([dict(r) for r in _jsonl(COSTS_PATH)])


def _cost_item(r: Dict[str, Any]) -> Dict[str, Any]:
    src = r.get("source") if isinstance(r.get("source"), dict) else {}
    try:
        age = (time.time() - _dt.datetime.fromisoformat(str(r.get("rate_date"))).replace(tzinfo=_dt.timezone.utc).timestamp()) / 86400
    except ValueError:
        age = None
    status = str(r.get("status") or "")
    return {"id": r.get("cost_id"), "item": r.get("item_en"), "category": r.get("category"), "unit": r.get("unit"),
            "rate_pkr": r.get("rate_pkr"), "rate_min_pkr": r.get("rate_min_pkr"), "rate_max_pkr": r.get("rate_max_pkr"),
            "city": r.get("city"), "tier": r.get("quality_tier"), "rate_date": r.get("rate_date"), "status": status,
            "status_label": "engineering default, unverified" if status == knowledge.UNVERIFIED or "synthetic" in status
            else "sourced", "source_doc": src.get("document") or r.get("source_doc"), "source_url": src.get("url"),
            "stale": age is not None and age > STALE_DAYS, "age_days": round(age) if age is not None else None,
            "changed_in_console": bool(r.get("changed_by_admin"))}


def costs_rates(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    items = [_cost_item(r) for r in _costs()]
    city, st, stale, q = query.get("city"), query.get("status"), query.get("stale"), (query.get("q") or "").lower()
    if city:
        items = [i for i in items if (i["city"] or "").lower() == city.lower()]
    if st:
        items = [i for i in items if i["status"] == st or i["status_label"] == st]
    if stale in ("1", "true"):
        items = [i for i in items if i["stale"]]
    if q:
        items = [i for i in items if q in str(i["item"]).lower()]
    out = A._paginate(items, query)
    out["stale_after_days"] = STALE_DAYS
    return 200, out, JSON


def costs_factors(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    items = []
    for r in _jsonl(FACTORS_PATH):
        st = str(r.get("status") or "")
        items.append({"id": r.get("factor_id"), "element": r.get("element") or r.get("item_en"), "trade": r.get("trade"),
                      "basis": r.get("quantity_basis"), "coefficient": r.get("coefficient"),
                      "unit": f"{r.get('unit_out') or r.get('unit') or ''} per {r.get('unit_in') or ''}".strip(),
                      "wastage_pct": r.get("wastage_pct"), "status": st,
                      "status_label": "synthetic - not used" if "synthetic" in st else st.replace("_", " "),
                      "notes": r.get("notes")})
    out = A._paginate(items, query)
    out["read_only"] = "Quantity factors change through an engineer-reviewed data update, not the console."
    return 200, out, JSON


def costs_allowances(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    try:
        from generation.design_cost import FRONT_ALLOWANCE
    except Exception:
        FRONT_ALLOWANCE = {}
    items = []
    for k, v in FRONT_ALLOWANCE.items():
        if isinstance(v, dict):
            items.append({"id": k, **{kk: vv for kk, vv in v.items() if isinstance(vv, (str, int, float, bool))},
                          "status_label": "engineering default, unverified"})
        else:
            items.append({"id": k, "rate_pkr": v, "status_label": "engineering default, unverified"})
    return 200, {"items": items, "page": 1, "page_size": len(items), "total": len(items),
                 "note": "Front works have no sourced unit price yet; they are shown separately from the sourced total. "
                         "Replace with a contractor quote."}, JSON


def costs_cities(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    counts = Counter((r.get("city") or "National") for r in _costs())
    mult = {}
    for r in _costs():
        m = re.search(r"multiplier\s+([\d\.]+)", str(r.get("notes") or ""), re.I)
        if m and r.get("city"):
            mult[r["city"]] = float(m.group(1))
    items = [{"city": c, "rates": n, "multiplier": mult.get(c)} for c, n in counts.most_common()]
    return 200, {"items": items, "page": 1, "page_size": len(items), "total": len(items)}, JSON


def _find_cost(cid) -> Dict[str, Any]:
    for r in _costs():
        if r.get("cost_id") == cid:
            return r
    raise A.ApiError(404, "Rate not found.")


def cost_get(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    r = _find_cost(query.get("id"))
    hist = knowledge.history("cost", r["cost_id"])
    series = [{"date": h["patch"].get("rate_date"), "rate_pkr": h["patch"].get("rate_pkr"), "status": h["status"]}
              for h in reversed(hist)]
    return 200, dict(_cost_item(r), notes=r.get("notes"), history=hist, rate_series=series,
                     used_by="Sourced construction total of every new cost estimate that picks this item."), JSON


def cost_impact(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    r = _find_cost(query.get("id"))
    new = _num(query.get("value"), "value", 1)
    old = float(r.get("rate_pkr") or 0)
    return 200, {"id": r["cost_id"], "item": r.get("item_en"), "unit": r.get("unit"), "old_rate_pkr": old,
                 "new_rate_pkr": new, "change_pct": round(100 * (new - old) / old, 1) if old else None,
                 "note": "Estimates that use this item change by this percentage for that item's share of the total. "
                         "Saved projects are priced again the next time they are opened."}, JSON


def _cost_patch(payload: Dict[str, Any], row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    value = _num(payload.get("value"), "value", 1, 10_000_000)
    eff = _date(payload.get("effective_date"), "effective_date")
    src = payload.get("source") or {}
    ref = str(src.get("ref") or "").strip()
    sdate = str(src.get("date") or "").strip()
    stype = str(src.get("type") or "")
    if ref and stype not in ("document", "url", "quotation"):
        raise A.ApiError(422, "Source type must be document, url or quotation.", field_errors={"source.type": "required"})
    if ref and sdate:
        _date(sdate, "source.date")
    patch = {"rate_pkr": value, "rate_date": eff, "changed_by_admin": True,
             "status": knowledge.SOURCED_COST if ref else knowledge.UNVERIFIED}
    if ref:
        patch["source"] = {"document": ref[:300], "type": stype, "date": sdate or eff,
                           "url": ref if stype == "url" else None}
        patch["source_doc"] = ref[:300]
    if payload.get("city"):
        patch["city"] = str(payload["city"])[:40]
    return patch


def cost_propose(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    cid = payload.get("id")
    if cid:
        old = _find_cost(cid)
        key = old["cost_id"]
        patch = _cost_patch(payload, old)
    else:
        if not payload.get("item") or not payload.get("unit"):
            raise A.ApiError(422, "A new rate needs an item name and a unit.", field_errors={"item": "required", "unit": "required"})
        key = "cost_a" + uuid.uuid4().hex[:6]
        patch = _cost_patch(payload, None)
        patch.update({"cost_id": key, "item_en": str(payload["item"])[:200], "unit": str(payload["unit"])[:40],
                      "category": str(payload.get("category") or "material_only")[:40]})
        old = {}
    vid = knowledge.create_version("cost", key, patch, user["id"], reason)
    pc = A._create_pending(user, "knowledge.publish", {"kind": "cost", "version_ids": [vid], "items": [key],
                                                         "old": {k: old.get(k) for k in patch}, "new": patch},
                           "data_steward", reason)
    knowledge.set_pending_change([vid], pc)
    A.audit(user, "cost.propose", "cost", key, reason, scope, details={"pending_change": pc, "patch": patch}, ip=ip)
    return 202, {"pending_change_id": pc, "status": "pending_approval", "version_id": vid}, JSON


def costs_bulk_upload(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    text = str(payload.get("csv") or "")
    if not text.strip() or len(text) > 500_000:
        raise A.ApiError(422, "Paste the CSV text (cost_id, rate_pkr, effective_date, source_type, source_ref, source_date).",
                         field_errors={"csv": "required"})
    rows = list(csv.DictReader(io.StringIO(text)))
    results, patches = [], []
    for i, row in enumerate(rows[:2000], start=2):
        errs = []
        try:
            old = _find_cost((row.get("cost_id") or "").strip())
            patch = _cost_patch({"value": row.get("rate_pkr"), "effective_date": (row.get("effective_date") or "").strip(),
                                 "source": {"type": (row.get("source_type") or "").strip(), "ref": row.get("source_ref"),
                                            "date": (row.get("source_date") or "").strip()}}, old)
            patches.append((old["cost_id"], patch, old))
        except A.ApiError as e:
            errs.append(e.error)
        results.append({"row": i, "cost_id": row.get("cost_id"), "ok": not errs, "errors": errs})
    if not rows or any(not r["ok"] for r in results):
        return 422, {"success": False, "error": "Fix the rows with errors, then upload again. Nothing was changed.",
                     "rows": results}, JSON
    vids = [knowledge.create_version("cost", k, p, user["id"], reason) for k, p, _o in patches]
    pc = A._create_pending(user, "knowledge.publish", {"kind": "cost", "version_ids": vids, "items": [k for k, _p, _o in patches],
                                                         "count": len(vids)}, "data_steward", reason)
    knowledge.set_pending_change(vids, pc)
    A.audit(user, "cost.bulk_propose", "cost", f"{len(vids)} rates", reason, scope, details={"pending_change": pc}, ip=ip)
    return 202, {"rows": results, "pending_change_id": pc, "status": "pending_approval"}, JSON


def price_group(r: Dict[str, Any]) -> str:
    """One thing a builder can price: the item, its unit and its finish. The same group has a row per city and source."""
    tier = str(r.get("quality_tier") or "").lower()
    return "|".join([str(r.get("item_en") or "").strip().lower(), str(r.get("unit") or "").strip().lower(),
                     tier if tier in ("economy", "standard", "premium") else ""])


def _match_cost_row(item_key: str, city: str = "", rows: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """The rate in use now for this item in this city: an approved contractor price, else the newest sourced row of the
    city, else the country-wide row. None when the city has no rate of its own and there is no country-wide one."""
    rows = _costs() if rows is None else rows
    base = next((r for r in rows if r.get("cost_id") == item_key), None)
    if not base:
        return None
    same = [r for r in rows if price_group(r) == price_group(base)]
    want = city.strip().lower()
    here = [r for r in same if str(r.get("city") or "").lower() == want] if want else [base]
    if not here:
        here = [r for r in same if "pakistan" in str(r.get("city") or "").lower()]
    if not here:
        return None
    return max(here, key=lambda r: (bool(r.get("contractor_approved")), r.get("cost_id") == item_key, str(r.get("rate_date") or "")))


def _approved_key(base: Dict[str, Any], city: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", f"{price_group(base)}-{city}".lower()).strip("-")
    return f"contractor-{slug}"[:120]


def _put_live(r: Dict[str, Any], uid: int, reason: str) -> str:
    """An approved contractor price becomes its own row of the price list (item + city). The sourced website rows stay
    as they are, so a price from Karachi never replaces the price of Lahore and the change can be taken back."""
    rows = _costs()
    base = next((x for x in rows if x.get("cost_id") == r["item_key"]), None)
    if not base:
        raise A.ApiError(409, "This item is no longer in the price list.")
    day = r["effective_from"] or time.strftime("%Y-%m-%d")
    who = r["contractor_name"] or "Contractor"
    key = _approved_key(base, r["city"])
    patch = {k: base.get(k) for k in ("category", "item_en", "unit", "quality_tier", "item_ur", "includes") if base.get(k) is not None}
    patch.update({"cost_id": key, "rate_pkr": float(r["rate_pkr"]), "rate_date": day, "city": r["city"], "changed_by_admin": True,
                  "contractor_approved": True, "contractor_name": who, "approved_on": time.strftime("%Y-%m-%d"), "submission_id": r["id"],
                  "withdrawn": False, "status": knowledge.SOURCED_COST, "notes": r["notes"] or "",
                  "source": {"document": f"{who}, verified contractor on ArchiCraft", "type": "quotation", "date": day, "url": None},
                  "source_doc": f"Contractor price: {r['notes'] or who}"[:300]})
    vid = knowledge.create_version("cost", key, patch, uid, reason)
    knowledge.decide([vid], True)
    return vid


def _sample_total(city: str) -> Optional[int]:
    """What the quick estimate says for the same sample house (the measured plan of a real design), to show an
    administrator how far a price moves it."""
    try:
        from generation.design_cost import estimate
        with open(os.path.join(ROOT, "data", "costs", "sample_quantities.json"), encoding="utf-8") as f:
            q = json.load(f)
        return estimate({}, city=city, tier="standard", quantities=q["quantities"])["summary"]["grand_total_pkr"]
    except Exception:
        return None


def costs_submissions(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    status_f = str(query.get("status") or "").strip().lower()
    city_f = str(query.get("city") or "").strip().lower()
    with connect() as con:
        rows = con.execute(
            "SELECT p.*, u.name AS contractor_name, u.email AS contractor_email "
            "FROM price_submissions p LEFT JOIN users u ON u.id=p.user_id "
            "ORDER BY CASE p.status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END, p.created_at DESC LIMIT 300"
        ).fetchall()
        from . import community as C
        badges = C._badges(con, [r["user_id"] for r in rows])
    items, price_rows = [], _costs()
    for r in rows:
        if status_f and r["status"] != status_f:
            continue
        if city_f and (r["city"] or "").lower() != city_f:
            continue
        cur = _match_cost_row(r["item_key"], r["city"], price_rows)
        cur_rate = float(cur["rate_pkr"]) if cur and cur.get("rate_pkr") else None
        sub_rate = float(r["rate_pkr"])
        diff_pct = round(100.0 * (sub_rate - cur_rate) / cur_rate, 1) if cur_rate else None
        items.append({
            **dict(r),
            "contractor_verified": bool(badges.get(r["user_id"])),
            "current_rate_pkr": cur_rate,
            "current_city": (cur or {}).get("city"),
            "current_source": ((cur or {}).get("source") or {}).get("document"),
            "diff_pct": diff_pct,
            "flagged": diff_pct is not None and abs(diff_pct) > 20.0,
        })
    return 200, A._paginate(items, query), JSON


def costs_submission_decide(user, query, payload, ip):
    """Approve puts the price in use at once: every estimate of that city, new and saved, is worked out with it."""
    scope = A._need(user, "data_steward")
    sid = str(payload.get("id") or "").strip()
    decision = str(payload.get("decision") or "").strip().lower()
    reason = A._reason(payload)
    if decision not in ("approve", "reject"):
        raise A.ApiError(422, "Decision must be approve or reject.", field_errors={"decision": "approve or reject"})
    with connect() as con:
        r = con.execute("SELECT p.*, u.name AS contractor_name FROM price_submissions p LEFT JOIN users u ON u.id=p.user_id "
                        "WHERE p.id=?", (sid,)).fetchone()
    if not r:
        raise A.ApiError(404, "Price submission not found.")
    if r["status"] != "pending":
        raise A.ApiError(409, f"Submission is already {r['status']}.")
    now = time.time()
    new_status = "approved" if decision == "approve" else "rejected"
    with connect() as con:          # the WHERE keeps two administrators from deciding the same row
        n = con.execute("UPDATE price_submissions SET status=?, admin_note=?, reviewed_by=?, reviewed_at=?, updated_at=? "
                        "WHERE id=? AND status='pending'", (new_status, reason, user["id"], now, now, sid)).rowcount
    if not n:
        raise A.ApiError(409, "Another administrator has just decided this price.")
    before = after = None
    if decision == "approve":
        before = _sample_total(r["city"])
        _apply_rows([r], user, reason, now)
        after = _sample_total(r["city"])
    A.audit(user, f"costs.submission_{new_status}", "price_submission", sid, reason, scope,
            details={"item_key": r["item_key"], "city": r["city"], "rate_pkr": r["rate_pkr"]}, ip=ip)
    try:
        from . import community as C
        C.notify(
            r["user_id"],
            "cost_submission",
            f"Price {new_status}: {r['item_label'] or r['item_key']}",
            f"PKR {r['rate_pkr']:,.0f} in {r['city']}. " + ("It is now used in cost estimates. " if decision == "approve" else "") + reason,
            "/app/contractor/prices",
        )
    except Exception:
        pass
    return 200, {"id": sid, "status": new_status, "in_use": decision == "approve", "sample_before_pkr": before, "sample_after_pkr": after}, JSON


def _apply_rows(rows, user, reason: str, now: float) -> List[str]:
    vids = []
    for r in rows:
        vids.append(_put_live(r, user["id"], reason))
        with connect() as con:
            con.execute("UPDATE price_submissions SET status='superseded', updated_at=? WHERE item_key=? AND lower(city)=lower(?) "
                        "AND status='approved' AND applied_at IS NOT NULL AND id<>?", (now, r["item_key"], r["city"], r["id"]))
            con.execute("UPDATE price_submissions SET applied_at=?, updated_at=? WHERE id=?", (now, now, r["id"]))
    return vids


def costs_submission_withdraw(user, query, payload, ip):
    """Takes an approved contractor price out of use; the estimates go back to the sourced rate."""
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    sid = str(payload.get("id") or "").strip()
    with connect() as con:
        r = con.execute("SELECT * FROM price_submissions WHERE id=?", (sid,)).fetchone()
    live = next((x for x in _costs() if x.get("submission_id") == sid), None)
    if not r or not live:
        raise A.ApiError(409, "This price is not in use.")
    vid = knowledge.create_version("cost", live["cost_id"], {"withdrawn": True}, user["id"], reason)
    knowledge.decide([vid], True)
    with connect() as con:
        con.execute("UPDATE price_submissions SET status='superseded', admin_note=?, updated_at=? WHERE id=?", (reason, time.time(), sid))
    A.audit(user, "costs.submission_withdrawn", "price_submission", sid, reason, scope, details={"cost_id": live["cost_id"]}, ip=ip)
    return 200, {"id": sid, "status": "superseded"}, JSON


# ------------------------------------------------------------------------------------------- builders' own websites
def costs_market(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    from generation import builder_quotes as bq
    return 200, bq.admin_list(), JSON


def costs_market_check(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    from generation import builder_quotes as bq
    started = bq.check_in_background()
    A.audit(user, "costs.market_check", "builder_rates", "all", "Check every builder's page now", scope, ip=ip)
    return 202, {"started": started}, JSON


def costs_market_save(user, query, payload, ip):
    """A new figure read on a builder's page (or a new builder), or `remove`: shown to clients once an administrator saves it."""
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    from generation import builder_quotes as bq
    rid = str(payload.get("id") or "").strip()
    old = next((r for r in bq.rows() if r["rate_id"] == rid), None) if rid else None
    if rid and not old:
        raise A.ApiError(404, "Builder rate not found.")
    if payload.get("remove"):
        if not old:
            raise A.ApiError(422, "Choose the rate to remove.")
        patch = {"status": "removed"}
    else:
        low, high = _num(payload.get("low"), "low", 100, 40_000), _num(payload.get("high") or payload.get("low"), "high", 100, 40_000)
        if high < low:
            raise A.ApiError(422, "The high rate must not be below the low rate.", field_errors={"high": "too low"})
        patch = {"low_pkr_sqft": f"{low:g}", "high_pkr_sqft": f"{high:g}", "read_on": time.strftime("%Y-%m-%d"), "read_at": time.time(), "status": "published",
                 "source_date": _date(payload.get("page_date") or time.strftime("%Y-%m-%d"), "page_date")}
        if not old:
            name, city, url = (str(payload.get(k) or "").strip() for k in ("builder", "city", "url"))
            sc = str(payload.get("scope") or "")
            errs = {k: "required" for k, v in (("builder", name), ("city", city)) if not v}
            if not re.match(r"^https://[^\s/]+\.[^\s]+$", url):
                errs["url"] = "https address of the page"
            if sc not in bq.SCOPES:
                errs["scope"] = "grey, finishing, turnkey or labour"
            if errs:
                raise A.ApiError(422, "Fill the builder's name, city, scope and the https address of the page.", field_errors=errs)
            tier = str(payload.get("tier") or "")
            rid = "br_a" + uuid.uuid4().hex[:6]
            patch.update({"rate_id": rid, "builder": name[:120], "city": city[:60], "url": url[:400], "scope": sc,
                          "tier": tier if tier in ("economy", "standard", "premium") else "", "min_marla": "0", "max_marla": "0",
                          "includes": str(payload.get("includes") or "")[:300], "excludes": str(payload.get("excludes") or "")[:300],
                          "office": str(payload.get("office") or "")[:200], "phone": "", "note": ""})
    vid = knowledge.create_version("builder", rid, patch, user["id"], reason)
    knowledge.decide([vid], True)
    A.audit(user, "costs.market_remove" if payload.get("remove") else "costs.market_save", "builder_rate", rid, reason, scope,
            details={"patch": patch, "old": {k: (old or {}).get(k) for k in ("low_pkr_sqft", "high_pkr_sqft")}}, ip=ip)
    return 200, {"id": rid}, JSON


def costs_apply_preview(user, query, payload, ip):
    A._need(user, "data_steward", "analyst")
    with connect() as con:
        rows = con.execute(
            "SELECT p.*, u.name AS contractor_name FROM price_submissions p "
            "LEFT JOIN users u ON u.id=p.user_id "
            "WHERE p.status='approved' AND p.applied_at IS NULL ORDER BY p.reviewed_at ASC"
        ).fetchall()
    changes = []
    for r in rows:
        cur = _match_cost_row(r["item_key"], r["city"])
        old_rate = float(cur["rate_pkr"]) if cur and cur.get("rate_pkr") else None
        new_rate = float(r["rate_pkr"])
        diff_pct = round(100.0 * (new_rate - old_rate) / old_rate, 1) if old_rate else None
        changes.append({
            "id": r["id"],
            "item_key": r["item_key"],
            "item_label": r["item_label"] or r["item_key"],
            "unit": r["unit"],
            "city": r["city"],
            "old_rate_pkr": old_rate,
            "new_rate_pkr": new_rate,
            "diff_pct": diff_pct,
            "contractor_name": r["contractor_name"] or "Contractor",
            "effective_from": r["effective_from"],
        })
    return 200, {"items": changes, "total": len(changes)}, JSON


def costs_apply_approved(user, query, payload, ip):
    scope = A._need(user, "data_steward")
    reason = A._reason(payload)
    now = time.time()
    with connect() as con:
        rows = con.execute(
            "SELECT p.*, u.name AS contractor_name FROM price_submissions p "
            "LEFT JOIN users u ON u.id=p.user_id "
            "WHERE p.status='approved' AND p.applied_at IS NULL ORDER BY p.reviewed_at ASC"
        ).fetchall()
    if not rows:
        raise A.ApiError(409, "No approved unapplied price submissions to apply.")
    vids = _apply_rows(rows, user, reason, now)
    applied_ids = [r["id"] for r in rows]
    A.audit(user, "costs.apply_approved", "price_submission", ",".join(applied_ids), reason, scope,
            details={"count": len(applied_ids), "versions": vids}, ip=ip)
    return 200, {"applied": len(applied_ids), "versions": vids}, JSON


def contractor_check_for_city(city: str) -> Optional[Dict[str, Any]]:
    if not city:
        return None
    try:
        with connect() as con:
            rows = con.execute(
                "SELECT effective_from, reviewed_at, created_at FROM price_submissions "
                "WHERE lower(city)=lower(?) AND status IN ('approved', 'superseded')",
                (city.strip(),),
            ).fetchall()
        if not rows:
            return None
        latest_ts = max(float(r["reviewed_at"] or r["created_at"] or 0) for r in rows)
        month = _dt.datetime.fromtimestamp(latest_ts, tz=_dt.timezone.utc).strftime("%B %Y") if latest_ts else time.strftime("%B %Y")
        return {"count": len(rows), "city": city.strip(), "month": month}
    except Exception:
        return None


# ------------------------------------------------------------------------------------------------ AI services
_ORIG_CLIENT: Dict[str, Any] = {}


class _OfflineModels:
    def generate_content(self, *a, **k):
        raise RuntimeError("AI offline mode is on (set by an administrator); using the offline reader")


class _OfflineClient:
    """Stands in for google.genai.Client while offline mode is on: every call fails at once, and the design code
    falls back to its offline (deterministic) path, exactly as it does when the network is down."""
    _archicraft_offline = True

    def __init__(self, *a, **k):
        self.models = _OfflineModels()


def apply_runtime_settings() -> None:
    """Called at server start: re-apply the AI profile and offline mode chosen in the console."""
    with connect() as con:
        rows = {r["key"]: json.loads(r["value"]) for r in
                con.execute("SELECT key, value FROM settings WHERE key IN ('_ai_profile','_ai_offline','_ai_provider')").fetchall()}
    if rows.get("_ai_profile") in ("standard", "free"):
        os.environ["ARCHAI_GEMINI_PROFILE"] = rows["_ai_profile"]
    from generation import ai_provider
    if rows.get("_ai_provider") in ai_provider.PROVIDERS:
        os.environ["ARCHAI_AI_PROVIDER"] = rows["_ai_provider"]
    ai_provider.install()                 # route genai.Client to Claude for Claude keys (before the offline switch)
    _set_offline(bool(rows.get("_ai_offline")))


def _set_offline(on: bool) -> None:
    os.environ["ARCHAI_AI_OFFLINE"] = "1" if on else "0"
    try:
        from google import genai
    except Exception:
        return
    if on:
        if "client" not in _ORIG_CLIENT and genai.Client is not _OfflineClient:
            _ORIG_CLIENT["client"] = genai.Client
        genai.Client = _OfflineClient
    elif "client" in _ORIG_CLIENT:
        genai.Client = _ORIG_CLIENT.pop("client")


def _is_offline() -> bool:
    with connect() as con:
        r = con.execute("SELECT value FROM settings WHERE key='_ai_offline'").fetchone()
    return bool(json.loads(r["value"])) if r else False


def _store_setting(key: str, value: Any, uid: int) -> None:
    with connect() as con:
        con.execute("INSERT INTO settings (key, value, updated_at, updated_by) VALUES (?,?,?,?) ON CONFLICT(key) DO UPDATE "
                    "SET value=excluded.value, updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                    (key, json.dumps(value), time.time(), uid))


def ai_get(user, query, payload, ip):
    A._need(user, *A.ADMIN_SCOPES)
    try:
        from generation import gemini_config as gc
        models = {"brief_reading": gc.get_requirement_models(), "design_script": gc.get_script_models()}
        profile = gc.get_active_profile()
        profile_name = os.environ.get("ARCHAI_GEMINI_PROFILE", "standard").strip().lower() or "standard"
    except Exception:
        models, profile_name = {}, os.environ.get("ARCHAI_GEMINI_PROFILE", "standard")
    now = time.time()
    rows = _telemetry(now - 7 * 86400, now)
    ok = [r for r in rows if r.get("outcome") == "ok"]
    bad = [r for r in rows if r.get("outcome") != "ok"]
    offline = _is_offline()
    from generation import ai_provider
    ai = ai_provider.status()
    configured = bool(ai_provider.active_key())
    return 200, {"provider": {"claude": "Anthropic Claude", "gemini": "Google Gemini"}.get(ai["active"], "None"),
                 "ai_provider": ai["provider_setting"], "ai_providers": list(ai_provider.PROVIDERS), "ai": ai,
                 "key_configured": configured, "profile": profile_name,
                 "profiles": ["standard", "free"], "models_by_task": models, "offline_mode": offline,
                 "daily_cap": None, "daily_cap_supported": False,
                 "last_ok_at": max((r["_t"] for r in ok), default=None),
                 "last_error": ({"at": max(r["_t"] for r in bad), "outcome": sorted(bad, key=lambda r: r["_t"])[-1].get("outcome"),
                                 "http_status": sorted(bad, key=lambda r: r["_t"])[-1].get("http_status")} if bad else None),
                 "stats_7d": {"calls": len(rows), "errors": len(bad),
                              "error_rate": round(len(bad) / len(rows), 3) if rows else None,
                              "avg_latency_ms": round(sum(float(r.get("latency_ms") or 0) for r in ok) / len(ok)) if ok else None},
                 "can_edit": A._has(user, "super_admin")}, JSON


def ai_settings(user, query, payload, ip):
    scope = A._need(user, "super_admin")
    reason = A._reason(payload)
    changed = {}
    if "daily_cap" in payload and payload["daily_cap"] is not None:
        raise A.ApiError(422, "A daily AI call cap is not enforced yet.", field_errors={"daily_cap": "not supported yet"})
    if payload.get("models_by_task"):
        raise A.ApiError(422, "Per-task model choice is not available yet; use the profile.",
                         field_errors={"models_by_task": "not supported yet"})
    if "profile" in payload and payload["profile"] is not None:
        p = str(payload["profile"]).lower()
        if p not in ("standard", "free"):
            raise A.ApiError(422, "Unknown profile.", field_errors={"profile": "standard or free"})
        os.environ["ARCHAI_GEMINI_PROFILE"] = p
        _store_setting("_ai_profile", p, user["id"])
        changed["profile"] = p
    if "offline_mode" in payload and payload["offline_mode"] is not None:
        on = bool(payload["offline_mode"])
        _set_offline(on)
        _store_setting("_ai_offline", on, user["id"])
        changed["offline_mode"] = on
    if "ai_provider" in payload and payload["ai_provider"] is not None:
        from generation import ai_provider
        prov = str(payload["ai_provider"]).lower()
        if prov not in ai_provider.PROVIDERS:
            raise A.ApiError(422, "Unknown AI provider.", field_errors={"ai_provider": "auto, gemini or claude"})
        key_for = {"gemini": ai_provider.gemini_key, "claude": ai_provider.claude_key}.get(prov)
        if key_for and not key_for():
            raise A.ApiError(409, f"No {prov} key is configured. Add the key first.", field_errors={"ai_provider": "no key"})
        os.environ["ARCHAI_AI_PROVIDER"] = prov
        _store_setting("_ai_provider", prov, user["id"])
        changed["ai_provider"] = prov
    if not changed:
        raise A.ApiError(422, "Nothing to change.", field_errors={"profile": "or offline_mode or ai_provider"})
    A.audit(user, "ai.settings", "ai", "gemini", reason, scope, details=changed, ip=ip)
    return 200, {"success": True, "applied": changed}, JSON


def _persist_key(new_key: str, var: str = "GEMINI_API_KEY") -> None:
    from store.security import valid_api_key
    if not valid_api_key(new_key) or var not in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY"):
        raise ValueError("invalid key format")
    env_file = ROOT / ".env"
    lines, found = [], False
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(var + "="):
                lines.append(f"{var}={new_key}")
                found = True
            else:
                lines.append(line)
    if not found:
        lines.append(f"{var}={new_key}")
    tmp = env_file.with_name(".env.tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, env_file)


TEST_CALL = None   # tests replace this


def _test_call(key: Optional[str] = None) -> Dict[str, Any]:
    from generation import ai_provider
    key = key or ai_provider.active_key()
    if not key:
        return {"ok": False, "error": "No key configured"}
    if os.environ.get("ARCHAI_AI_OFFLINE") == "1":
        return {"ok": False, "error": "Offline mode is on; turn it off to test the connection"}
    t0 = time.time()
    try:
        from google import genai
        from google.genai import types
        from generation import gemini_config as gc
        ai_provider.install()
        client = genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=20000))
        model = (ai_provider.fast_model() if ai_provider.is_claude_key(key)
                 else (gc.get_requirement_models() or ["gemini-3.1-flash-lite"])[0])
        client.models.generate_content(model=model, contents="Reply with OK.")
        return {"ok": True, "latency_ms": round((time.time() - t0) * 1000), "model": model}
    except Exception as e:
        msg = str(e).splitlines()[0][:200]
        msg = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "AIza…", msg)
        msg = re.sub(r"sk-ant-[0-9A-Za-z_\-]{6,}", "sk-ant-…", msg)
        msg = ai_provider.mask(msg)
        return {"ok": False, "latency_ms": round((time.time() - t0) * 1000), "error": f"{type(e).__name__}: {msg}"}


def ai_test(user, query, payload, ip):
    from generation import ai_provider
    scope = A._need(user, "super_admin")
    res = (TEST_CALL or _test_call)()
    if TEST_CALL is None and len(ai_provider.all_keys()) > 1:
        # every configured key on its own (masked), so a bad one is visible
        res["keys"] = [ai_provider.test_key(k) for k in ai_provider.all_keys()]
        res["ok"] = res.get("ok") or any(k["ok"] for k in res["keys"])
    A.audit(user, "ai.test", "ai", "gemini", "connection test", scope, result="success" if res.get("ok") else "failed",
            details={k: v for k, v in res.items() if k != "error"}, ip=ip)
    return 200, res, JSON


def ai_key(user, query, payload, ip):
    scope = A._need(user, "super_admin")
    reason = A._reason(payload)
    key = str(payload.get("key") or "").strip()
    if re.match(r"^sk-ant-[0-9A-Za-z_\-]{20,200}$", key):
        var, label = "ANTHROPIC_API_KEY", "claude"
    elif re.match(r"^(AIza[0-9A-Za-z_\-]{30,60}|AQ\.[0-9A-Za-z_\-.]{30,80})$", key):
        var, label = "GEMINI_API_KEY", "gemini"
    else:
        raise A.ApiError(422, "That does not look like a Google AI key (AIza… or AQ.…) or a Claude key (sk-ant-…).",
                         field_errors={"key": "invalid format"})
    old = os.environ.get(var, "")
    os.environ[var] = key
    res = ((TEST_CALL or _test_call)(key) if TEST_CALL is None else TEST_CALL()) if not _is_offline() else \
        {"ok": None, "note": "offline mode is on; not tested"}
    if res.get("ok") is False:
        os.environ[var] = old           # keep the working key
        A.audit(user, "ai.key_replace", "ai", "gemini", reason, scope, result="failed",
                details={"error": res.get("error")}, ip=ip)
        return 409, {"success": False, "ok": False, "error": "The new key did not work, so the old key is kept. "
                                                              + str(res.get("error") or "")}, JSON
    _persist_key(key, var)
    A.audit(user, "ai.key_replace", "ai", label, reason, scope, details={"tested": res.get("ok")}, ip=ip)
    return 200, {"ok": True, "tested_at": time.time() if res.get("ok") else None}, JSON


# ------------------------------------------------------------------------------------------------ registration
def _knowledge_apply(p: Dict[str, Any]) -> Dict[str, Any]:
    return {"published": knowledge.decide(list(p.get("version_ids") or []), True)}


def _knowledge_reject(p: Dict[str, Any]) -> Dict[str, Any]:
    return {"rejected": knowledge.decide(list(p.get("version_ids") or []), False)}


A._APPLY["knowledge.publish"] = _knowledge_apply
A._APPLY["template.delete"] = lambda p: _do_template_delete(p["id"])
A._REJECT["knowledge.publish"] = _knowledge_reject

A.ROUTES.update({
    ("GET", "analytics/overview"): analytics_overview,
    ("GET", "analytics/funnel"): analytics_funnel,
    ("GET", "analytics/quality"): analytics_quality,
    ("GET", "analytics/engagement"): analytics_engagement,
    ("GET", "analytics/ai"): analytics_ai,
    ("GET", "reports"): reports_list,
    ("POST", "reports/generate"): reports_generate,
    ("GET", "report/download"): report_download,
    ("GET", "templates"): templates_list,
    ("GET", "template"): template_get,
    ("POST", "template/save"): template_save,
    ("POST", "template/validate"): template_validate,
    ("POST", "template/publish"): _tpl_status("published", "publish"),
    ("POST", "template/unpublish"): _tpl_status("draft", "unpublish"),
    ("POST", "template/archive"): _tpl_status("archived", "archive"),
    ("POST", "template/delete"): template_delete,
    ("POST", "gallery/set"): gallery_set,
    ("GET", "datasets/sources"): datasets_sources,
    ("GET", "datasets/index"): datasets_index,
    ("POST", "datasets/index/rebuild"): datasets_rebuild,
    ("POST", "datasets/retrieval-test"): datasets_retrieval_test,
    ("GET", "datasets/verified-designs"): datasets_verified,
    ("POST", "datasets/verified-designs/add"): datasets_verified_add,
    ("POST", "datasets/verified-designs/remove"): datasets_verified_remove,
    ("POST", "datasets/source/upload"): datasets_not_yet,
    ("POST", "datasets/source/approve"): datasets_not_yet,
    ("POST", "datasets/source/exclude"): datasets_not_yet,
    ("GET", "regulations"): regulations_list,
    ("GET", "regulation"): regulation_get,
    ("GET", "regulation/impact"): regulation_impact,
    ("POST", "regulation/propose"): regulation_propose,
    ("GET", "costs/rates"): costs_rates,
    ("GET", "costs/factors"): costs_factors,
    ("GET", "costs/allowances"): costs_allowances,
    ("GET", "costs/cities"): costs_cities,
    ("GET", "cost"): cost_get,
    ("GET", "cost/impact"): cost_impact,
    ("POST", "cost/propose"): cost_propose,
    ("POST", "costs/bulk-upload"): costs_bulk_upload,
    ("GET", "costs/submissions"): costs_submissions,
    ("POST", "costs/submission/decide"): costs_submission_decide,
    ("POST", "costs/submission/withdraw"): costs_submission_withdraw,
    ("GET", "costs/market"): costs_market,
    ("POST", "costs/market/check"): costs_market_check,
    ("POST", "costs/market/save"): costs_market_save,
    ("GET", "costs/apply-preview"): costs_apply_preview,
    ("POST", "costs/apply-approved"): costs_apply_approved,
    ("GET", "ai"): ai_get,
    ("POST", "ai/settings"): ai_settings,
    ("POST", "ai/key"): ai_key,
    ("POST", "ai/test"): ai_test,
})
