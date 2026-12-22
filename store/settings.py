"""Runtime settings an administrator can change (System Settings). Stored in the `settings` table.

Only settings the server actually enforces are offered here. Each has a type, limits and a default; unknown keys
are refused. Values take effect immediately (read on every use, cached for a few seconds).
"""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from .db import connect


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


# key -> (section, type, default, constraints, label, help)
SPEC: Dict[str, Tuple[str, str, Any, Dict[str, Any], str, str]] = {
    "maintenance_mode": ("platform", "bool", False, {}, "Maintenance mode",
                         "New designs are paused for everyone except administrators. Login and viewing still work."),
    "maintenance_message": ("platform", "str", "ArchiCraft AI is being updated. New designs are paused for a short time.",
                            {"max_len": 300}, "Maintenance message", "Shown to users while maintenance mode is on."),
    "signups_open": ("platform", "bool", True, {}, "New signups open", "When off, nobody can create a new account."),
    "signup_roles": ("platform", "list", ["homeowner", "architect", "contractor"],
                     {"choices": ["homeowner", "architect", "contractor"], "min_items": 1},
                     "Roles allowed at signup", "Which account types people can choose when they sign up."),
    "daily_design_limit": ("platform", "int", None, {"min": 1, "max": 1000}, "Daily design limit per user",
                           "Designs one account may generate per day (administrators are not limited)."),
    "session_days": ("security", "int", 30, {"min": 1, "max": 90}, "Session lifetime (days)",
                     "How long a login stays valid. Applies to new logins."),
    "password_min_length": ("security", "int", 8, {"min": 8, "max": 64}, "Minimum password length",
                            "Applies to new accounts and password changes."),
    "feature_marketplace": ("features", "bool", True, {}, "Marketplace", "Show the professional marketplace."),
    "feature_messaging": ("features", "bool", True, {}, "Messaging", "Allow messages between users."),
    "feature_verification": ("features", "bool", True, {}, "Verification applications",
                             "Let architects and contractors apply for the Verified badge."),
    "feature_ai_interview": ("features", "bool", True, {}, "AI interview", "Offer the AI interview way to describe a house."),
    "feature_public_gallery": ("features", "bool", True, {}, "Public gallery", "Show the design gallery on the landing page."),
    "site_name": ("branding", "str", "ArchiCraft AI", {"min_len": 2, "max_len": 60}, "Site name", ""),
    "support_email": ("branding", "str", "", {"max_len": 120, "email": True}, "Support email",
                      "Shown on Help and Contact pages."),
    "announcement_text": ("branding", "str", "", {"max_len": 300}, "Announcement banner",
                          "Shown at the top of the site between the start and end dates. Empty = no banner."),
    "announcement_start": ("branding", "str", "", {"date": True}, "Banner start (YYYY-MM-DD)", ""),
    "announcement_end": ("branding", "str", "", {"date": True}, "Banner end (YYYY-MM-DD)", ""),
}

PUBLIC_KEYS = ("maintenance_mode", "maintenance_message", "signups_open", "signup_roles", "feature_marketplace",
               "feature_messaging", "feature_verification", "feature_ai_interview", "feature_public_gallery",
               "site_name", "support_email", "announcement_text", "announcement_start", "announcement_end")

_CACHE: Dict[str, Any] = {}
_CACHE_AT = 0.0
_LOCK = threading.Lock()
_TTL = 5.0


class SettingsError(ValueError):
    def __init__(self, field_errors: Dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in field_errors.items()))
        self.field_errors = field_errors


def _default(key: str) -> Any:
    if key == "daily_design_limit":
        return max(1, _env_int("ARCHAI_DAILY_DESIGN_LIMIT", 20))
    return SPEC[key][2]


def _load() -> Dict[str, Any]:
    global _CACHE, _CACHE_AT
    with _LOCK:
        if time.time() - _CACHE_AT < _TTL:
            return dict(_CACHE)
    stored: Dict[str, Any] = {}
    try:
        with connect() as con:
            for r in con.execute("SELECT key, value FROM settings").fetchall():
                try:
                    stored[r["key"]] = json.loads(r["value"])
                except Exception:
                    pass
    except Exception:
        stored = {}
    with _LOCK:
        _CACHE, _CACHE_AT = stored, time.time()
    return dict(stored)


def stored_value(key: str, default: Any = None) -> Any:
    """A raw stored row (such as the internal `_gallery` key), read from the same short cache as the settings."""
    return _load().get(key, default)


def invalidate() -> None:
    global _CACHE_AT
    with _LOCK:
        _CACHE_AT = 0.0


def get(key: str) -> Any:
    if key not in SPEC:
        raise KeyError(key)
    stored = _load()
    return stored[key] if key in stored else _default(key)


def all_values() -> Dict[str, Any]:
    stored = _load()
    return {k: (stored[k] if k in stored else _default(k)) for k in SPEC}


def public_values() -> Dict[str, Any]:
    v = all_values()
    return {k: v[k] for k in PUBLIC_KEYS}


def describe() -> Dict[str, List[Dict[str, Any]]]:
    """Grouped by section, with type, constraints and current value, for the System Settings page."""
    vals = all_values()
    out: Dict[str, List[Dict[str, Any]]] = {}
    for k, (section, typ, _d, cons, label, help_) in SPEC.items():
        out.setdefault(section, []).append({"key": k, "label": label, "help": help_, "type": typ,
                                            "constraints": cons, "value": vals[k], "default": _default(k),
                                            "takes_effect": "immediately"})
    return out


def _validate(key: str, value: Any) -> Tuple[Any, Optional[str]]:
    import re
    _s, typ, _d, cons, _l, _h = SPEC[key]
    if typ == "bool":
        if not isinstance(value, bool):
            return None, "must be true or false"
        return value, None
    if typ == "int":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
            return None, "must be a whole number"
        v = int(value)
        if v < cons.get("min", v) or v > cons.get("max", v):
            return None, f"must be between {cons['min']} and {cons['max']}"
        return v, None
    if typ == "str":
        if not isinstance(value, str):
            return None, "must be text"
        v = value.strip()
        if len(v) > cons.get("max_len", 10_000):
            return None, f"at most {cons['max_len']} characters"
        if v and len(v) < cons.get("min_len", 0):
            return None, f"at least {cons['min_len']} characters"
        if v and cons.get("email") and not re.match(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$", v):
            return None, "must be an email address"
        if v and cons.get("date") and not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
            return None, "must be a date YYYY-MM-DD"
        return v, None
    if typ == "list":
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            return None, "must be a list"
        bad = [x for x in value if x not in cons.get("choices", value)]
        if bad:
            return None, f"unknown: {', '.join(bad)}"
        if len(value) < cons.get("min_items", 0):
            return None, f"choose at least {cons['min_items']}"
        return list(dict.fromkeys(value)), None
    return None, "unsupported"


def update(changes: Dict[str, Any], actor_id: Optional[int]) -> List[Dict[str, Any]]:
    """Validates every change first (all or nothing). Returns [{key, old, new}] for the changes that differ."""
    if not isinstance(changes, dict) or not changes:
        raise SettingsError({"changes": "nothing to change"})
    errors: Dict[str, str] = {}
    clean: Dict[str, Any] = {}
    for k, v in changes.items():
        if k not in SPEC:
            errors[k] = "unknown setting"
            continue
        val, err = _validate(k, v)
        if err:
            errors[k] = err
        else:
            clean[k] = val
    if errors:
        raise SettingsError(errors)
    current = all_values()
    diff = [{"key": k, "old": current[k], "new": v} for k, v in clean.items() if current[k] != v]
    if diff:
        now = time.time()
        with connect() as con:
            for d in diff:
                con.execute("INSERT INTO settings (key, value, updated_at, updated_by) VALUES (?,?,?,?) "
                            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at, "
                            "updated_by=excluded.updated_by", (d["key"], json.dumps(d["new"]), now, actor_id))
        invalidate()
    return diff
