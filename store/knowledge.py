"""Knowledge changes made in the admin console (building regulations, cost rates), kept as versions.

The source files under data/ (rules_table.jsonl, costs.jsonl) are never edited. An approved change is stored here
as a published version and laid over the source rows when the engine loads them (`overlay_rules`,
`overlay_costs`). Every change keeps its citation; a value without a source is labelled
"engineering_default_unverified" and is therefore never cited as a verified rule.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

from .db import connect

KINDS = ("rule", "cost", "builder")
UNVERIFIED = "engineering_default_unverified"
VERIFIED_RULE = "verified_quote"
SOURCED_COST = "sourced_admin_update"

_CACHE: Dict[str, Dict[str, Dict[str, Any]]] = {}
_CACHE_AT = 0.0
_STAMPS: Dict[str, float] = {}     # kind -> time of the newest published change
_LOCK = threading.Lock()
_TTL = 10.0


def invalidate() -> None:
    global _CACHE_AT
    with _LOCK:
        _CACHE_AT = 0.0


def _published() -> Dict[str, Dict[str, Dict[str, Any]]]:
    """{kind: {item_key: merged patch of all published versions in order}}"""
    global _CACHE, _CACHE_AT, _STAMPS
    with _LOCK:
        if time.time() - _CACHE_AT < _TTL:
            return _CACHE
    out: Dict[str, Dict[str, Dict[str, Any]]] = {k: {} for k in KINDS}
    stamps: Dict[str, float] = {}
    try:
        with connect() as con:
            rows = con.execute("SELECT kind, item_key, patch, published_at FROM knowledge_versions WHERE status='published' "
                               "ORDER BY published_at").fetchall()
        for r in rows:
            out.setdefault(r["kind"], {}).setdefault(r["item_key"], {}).update(json.loads(r["patch"]))
            stamps[r["kind"]] = max(stamps.get(r["kind"], 0.0), float(r["published_at"] or 0))
    except Exception:
        pass   # the knowledge layer must never break design generation
    with _LOCK:
        _CACHE, _CACHE_AT, _STAMPS = out, time.time(), stamps
    return out


def stamp(kind: str) -> float:
    """When the newest published change of this kind went live (0 when there is none)."""
    _published()
    return _STAMPS.get(kind, 0.0)


def _overlay(rows: List[Dict[str, Any]], kind: str, id_field: str) -> List[Dict[str, Any]]:
    patches = _published().get(kind) or {}
    if not patches:
        return rows
    out, seen = [], set()
    for r in rows:
        key = str(r.get(id_field))
        if key in patches:
            r = dict(r, **patches[key])
            seen.add(key)
        out.append(r)
    for key, patch in patches.items():       # new items added in the console
        if key not in seen and patch.get(id_field):
            out.append(dict(patch))
    return out


def overlay_rules(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return _overlay(rows, "rule", "rule_id")


def overlay_costs(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [r for r in _overlay(rows, "cost", "cost_id") if not r.get("withdrawn")]


def overlay_builders(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return _overlay(rows, "builder", "rate_id")


def create_version(kind: str, item_key: str, patch: Dict[str, Any], created_by: Optional[int], reason: str,
                   pending_change_id: Optional[str] = None) -> str:
    vid = "kv_" + uuid.uuid4().hex[:12]
    with connect() as con:
        con.execute("INSERT INTO knowledge_versions (id, kind, item_key, patch, status, created_by, created_at, "
                    "pending_change_id, reason) VALUES (?,?,?,?,?,?,?,?,?)",
                    (vid, kind, item_key, json.dumps(patch), "pending", created_by, time.time(), pending_change_id,
                     reason))
    return vid


def set_pending_change(version_ids: List[str], pending_change_id: str) -> None:
    with connect() as con:
        for v in version_ids:
            con.execute("UPDATE knowledge_versions SET pending_change_id=? WHERE id=?", (pending_change_id, v))


def decide(version_ids: List[str], publish: bool) -> int:
    n = 0
    with connect() as con:
        for v in version_ids:
            n += con.execute("UPDATE knowledge_versions SET status=?, published_at=? WHERE id=? AND status='pending'",
                             ("published" if publish else "rejected", time.time() if publish else None, v)).rowcount
    invalidate()
    return n


def history(kind: str, item_key: str) -> List[Dict[str, Any]]:
    with connect() as con:
        rows = con.execute("SELECT * FROM knowledge_versions WHERE kind=? AND item_key=? ORDER BY created_at DESC",
                           (kind, item_key)).fetchall()
    return [{"id": r["id"], "patch": json.loads(r["patch"]), "status": r["status"], "created_by": r["created_by"],
             "created_at": r["created_at"], "published_at": r["published_at"], "reason": r["reason"],
             "pending_change_id": r["pending_change_id"]} for r in rows]


def all_changes(kind: Optional[str] = None) -> List[Dict[str, Any]]:
    with connect() as con:
        if kind:
            rows = con.execute("SELECT * FROM knowledge_versions WHERE kind=? ORDER BY created_at DESC", (kind,)).fetchall()
        else:
            rows = con.execute("SELECT * FROM knowledge_versions ORDER BY created_at DESC").fetchall()
    return [{"id": r["id"], "kind": r["kind"], "item_key": r["item_key"], "patch": json.loads(r["patch"]),
             "status": r["status"], "created_at": r["created_at"], "published_at": r["published_at"],
             "reason": r["reason"]} for r in rows]
