"""What each paid plan unlocks - one table, used by the design quota, the exports, the marketplace and the
billing page, so a plan bought on the billing page really changes what the user can do.

Plans come from store.payments (pay_subscriptions, activated only by a verified payment).
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, Iterable, Optional, Set

from .db import connect

PAID_DESIGN_FACTOR = 5          # paid plans: 5 x the admin's daily design limit ...
PAID_DESIGN_MIN = 100           # ... and at least 100 designs a day

FREE_DXF_EXPORTS = 1           # the free plan may export one AutoCAD (DXF) file, once per account


def billing_enabled() -> bool:
    """ARCHAI_BILLING_ENABLED=1 turns plans, payments and their limits on. Off (default): every account gets the
    'open' plan (all exports, the higher daily design limit) and the payment routes answer 404. Nothing is deleted:
    the tables, old subscriptions and code stay, ready for the day the site sells plans again."""
    return (os.environ.get("ARCHAI_BILLING_ENABLED") or "0").strip().lower() in ("1", "true", "yes", "on")


PLAN_FEATURES: Dict[str, Dict[str, Any]] = {
    "open": {"name": "Full access", "paid_limit": True, "dxf": True, "clean_pdf": True, "pro_badge": False,
             "other_exports": True},
    "free": {"name": "Free", "paid_limit": False, "dxf": False, "clean_pdf": False, "pro_badge": False,
             "other_exports": False},
    "plot_pass": {"name": "Plot Pass", "paid_limit": True, "dxf": True, "clean_pdf": True, "pro_badge": False,
                  "other_exports": True},
    "homeowner_pro": {"name": "Homeowner Pro", "paid_limit": True, "dxf": True, "clean_pdf": True, "pro_badge": False,
                      "other_exports": True},
    "professional": {"name": "Professional", "paid_limit": True, "dxf": True, "clean_pdf": True, "pro_badge": True,
                     "other_exports": True},
    "studio": {"name": "Studio", "paid_limit": True, "dxf": True, "clean_pdf": True, "pro_badge": True,
               "other_exports": True},
}

FEATURE_TEXT = {
    "dxf": "The free plan includes one AutoCAD (DXF) export, and you have used it. Unlimited DXF export is part of "
           "Plot Pass, Homeowner Pro, Professional and Studio.",
    "clean_pdf": "PDF drawings without the free-plan watermark are part of every paid plan.",
    "other_exports": "The free plan exports PDF drawings (and one AutoCAD file). PNG, SVG and 3D (OBJ / Blender) "
                     "exports are part of every paid plan.",
}

_USE_SCHEMA = ("CREATE TABLE IF NOT EXISTS plan_feature_use (user_id INTEGER NOT NULL, feature TEXT NOT NULL, "
               "used INTEGER NOT NULL DEFAULT 0, updated_at REAL NOT NULL DEFAULT 0, PRIMARY KEY (user_id, feature))")


def _use_table(c: Any) -> None:
    from . import db as _db
    sql = _USE_SCHEMA
    if _db.backend() == "postgres":
        sql = sql.replace(" REAL ", " DOUBLE PRECISION ")
    c.execute(sql)
    if _db.backend() == "postgres":
        c.execute("ALTER TABLE plan_feature_use ENABLE ROW LEVEL SECURITY")


def feature_used(user_id: int, feature: str) -> int:
    with connect() as c:
        _use_table(c)
        row = c.execute("SELECT used FROM plan_feature_use WHERE user_id=? AND feature=?",
                        (int(user_id), feature)).fetchone()
    return int(row["used"]) if row else 0


def record_feature_use(user_id: int, feature: str) -> int:
    with connect() as c:
        _use_table(c)
        c.execute("INSERT INTO plan_feature_use (user_id, feature, used, updated_at) VALUES (?, ?, 1, ?) "
                  "ON CONFLICT (user_id, feature) DO UPDATE SET used = plan_feature_use.used + 1, "
                  "updated_at = excluded.updated_at", (int(user_id), feature, time.time()))
    return feature_used(user_id, feature)


def free_dxf_left(user: Optional[Dict[str, Any]]) -> int:
    if not user or not user.get("id"):
        return 0
    return max(0, FREE_DXF_EXPORTS - feature_used(int(user["id"]), "dxf_free"))


def dxf_access(user: Optional[Dict[str, Any]]) -> str:
    """'plan' (unlimited by plan), 'free_once' (the free plan's one DXF is still unused) or '' (not allowed)."""
    if allows(user, "dxf"):
        return "plan"
    return "free_once" if free_dxf_left(user) > 0 else ""


def _tables() -> None:
    from .payments import init_payment_tables
    init_payment_tables()


def plan_code_of(user_id: int) -> str:
    """The user's active paid plan, or 'free'. Expired subscriptions count as free. Billing off: 'open'."""
    if not billing_enabled():
        return "open"
    _tables()
    with connect() as c:
        row = c.execute("SELECT plan_code, current_period_end FROM pay_subscriptions WHERE user_id=? AND status='active' "
                        "ORDER BY updated_at DESC LIMIT 1", (int(user_id),)).fetchone()
    if not row or float(row["current_period_end"] or 0) < time.time():
        return "free"
    return str(row["plan_code"]) if row["plan_code"] in PLAN_FEATURES else "free"


def base_daily_limit() -> int:
    from .accounts import daily_limit
    return daily_limit()


def daily_limit_for(user: Optional[Dict[str, Any]]) -> int:
    base = base_daily_limit()
    if not user or not user.get("id"):
        return base
    if PLAN_FEATURES[plan_code_of(int(user["id"]))]["paid_limit"]:
        return max(PAID_DESIGN_MIN, base * PAID_DESIGN_FACTOR)
    return base


def entitlements(user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """{plan_code, plan_name, daily_limit, features{dxf, clean_pdf, pro_badge}} for the signed-in user."""
    if user and user.get("role") == "admin":
        return {"plan_code": "admin", "plan_name": "Administrator", "daily_limit": None,
                "features": {"dxf": True, "clean_pdf": True, "pro_badge": False, "other_exports": True,
                             "dxf_free_left": 0}}
    code = plan_code_of(int(user["id"])) if user and user.get("id") else "free"
    f = PLAN_FEATURES[code]
    left = 0
    if not f["dxf"] and user and user.get("id"):
        try:
            left = max(0, FREE_DXF_EXPORTS - feature_used(int(user["id"]), "dxf_free"))
        except Exception:
            left = 0
    return {"plan_code": code, "plan_name": f["name"], "daily_limit": daily_limit_for(user),
            "features": {"dxf": f["dxf"], "clean_pdf": f["clean_pdf"], "pro_badge": f["pro_badge"],
                         "other_exports": f["other_exports"], "dxf_free_left": left}}


def allows(user: Optional[Dict[str, Any]], feature: str) -> bool:
    return bool(entitlements(user)["features"].get(feature))


def pro_plan_users(con: Any, user_ids: Iterable[Any]) -> Set[Any]:
    """Of these users, the ones with an active Professional or Studio plan (Pro badge, listed first)."""
    ids = [i for i in user_ids if i is not None]
    if not ids or not billing_enabled():
        return set()
    _tables()
    now = time.time()
    out: Set[Any] = set()
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        marks = ",".join("?" for _ in part)
        for r in con.execute(f"SELECT user_id FROM pay_subscriptions WHERE status='active' AND current_period_end > ? "
                             f"AND plan_code IN ('professional','studio') AND user_id IN ({marks})",
                             (now, *part)).fetchall():
            out.add(r["user_id"])
    return out
