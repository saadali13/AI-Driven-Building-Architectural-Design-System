"""Projects as a chain of versions. Each version keeps the complete design response (drawings, 3D scene, cost, report)
so a project reopens exactly as it was, on any device.

A project is identified by its root id (the first design's project_id). Every later design made from it (edit,
regenerate, alternative) gets its own design id / output folder and is recorded as the next version of the root.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .db import connect, instance_dir

_SAFE_ID = re.compile(r"^[A-Za-z0-9_\-]{1,120}$")
NOT_A_VERSION = ("NEEDS_USER_CHOICE", "NO_VALID_DESIGN", "INFO", "FAIL", "FAILED")


class AccessDenied(PermissionError):
    pass


def _safe(pid: Any) -> str:
    pid = str(pid or "").strip()
    if not _SAFE_ID.match(pid):
        raise ValueError(f"invalid project id: {pid!r}")
    return pid


def _designs_dir(root_id: str) -> Path:
    d = instance_dir() / "designs" / _safe(root_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def is_complete_design(design: Any) -> bool:
    if not isinstance(design, dict) or not design.get("project_id"):
        return False
    if str(design.get("status") or "").upper() in NOT_A_VERSION or design.get("success") is False:
        return False
    return bool(design.get("images") or design.get("scene3d_url") or design.get("floors_detail"))


def root_for(design_id: Any) -> Optional[str]:
    try:
        did = _safe(design_id)
    except ValueError:
        return None
    with connect() as con:
        row = con.execute("SELECT root_id FROM design_ids WHERE design_id=?", (did,)).fetchone()
    return row["root_id"] if row else None


def owner_of(root_id: str) -> Optional[int]:
    with connect() as con:
        row = con.execute("SELECT owner_id FROM projects WHERE root_id=?", (root_id,)).fetchone()
    return row["owner_id"] if row else None


def can_access(user: Optional[Dict[str, Any]], root_id: str, require_auth: bool, write: bool = False) -> bool:
    """Owner: read and write. Admin: read and write. Shared viewer/contractor: read-only (verified required for pros).
    Hired verified architect (access_role='hired_architect', closed_at IS NULL): read and write until job closes."""
    from .access import is_verified_professional
    with connect() as con:
        row = con.execute("SELECT owner_id, deleted FROM projects WHERE root_id=?", (root_id,)).fetchone()
        if not row or row["deleted"]:
            return False
        if user and user.get("role") == "admin":
            return True
        if row["owner_id"] is None:
            return not require_auth
        if bool(user) and user["id"] == row["owner_id"]:
            return True
        if not user:
            return False
        shared = con.execute(
            "SELECT access_role, closed_at FROM project_shares "
            "WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
            (root_id, user["id"]),
        ).fetchone()
        if not shared:
            return False
        role = user.get("role")
        if role in ("architect", "contractor") and not is_verified_professional(int(user["id"]), role, con=con):
            return False
        if write:
            try:
                access_role = shared["access_role"]
                closed_at = shared["closed_at"]
            except Exception:
                access_role, closed_at = "viewer", None
            return role == "architect" and access_role == "hired_architect" and closed_at is None
        return True


def is_unverified_share(user: Optional[Dict[str, Any]], root_id: str) -> bool:
    """True when ``user`` is an unverified architect/contractor who has a share row for ``root_id``."""
    if not user or user.get("role") not in ("architect", "contractor"):
        return False
    from .access import is_verified_professional
    with connect() as con:
        shared = con.execute(
            "SELECT 1 FROM project_shares WHERE root_id=? AND user_id=? AND revoked_at IS NULL",
            (root_id, user["id"]),
        ).fetchone()
        if not shared:
            return False
        return not is_verified_professional(int(user["id"]), user.get("role"), con=con)


def share_info(root_id: str, user_id: Optional[int]) -> Optional[Dict[str, Any]]:
    """Return homeowner & share note + existing conversation id when user_id has read-only share access."""
    if not user_id:
        return None
    with connect() as con:
        row = con.execute(
            "SELECT s.message, s.owner_id, u.name AS owner_name, u.role AS owner_role "
            "FROM project_shares s JOIN users u ON u.id=s.owner_id "
            "WHERE s.root_id=? AND s.user_id=? AND s.revoked_at IS NULL LIMIT 1",
            (root_id, user_id),
        ).fetchone()
        if not row:
            return None
        a, b = sorted((int(user_id), int(row["owner_id"])))
        conv = con.execute("SELECT id FROM conversations WHERE a_id=? AND b_id=?", (a, b)).fetchone()
    return {
        "owner": {"id": row["owner_id"], "name": row["owner_name"], "role": row["owner_role"]},
        "share_message": row["message"] or "",
        "conversation_id": conv["id"] if conv else None,
    }


def _atomic_write_json(path: Path, data: Any) -> None:
    tmp = path.with_suffix(path.suffix + f".tmp{os.getpid()}_{time.time_ns()}")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, default=lambda o: o.to_dict() if hasattr(o, "to_dict") else str(o))
    os.replace(tmp, path)


def record_design(design: Dict[str, Any], owner_id: Optional[int] = None, root_hint: Optional[str] = None,
                  source: str = "generate", summary: str = "", request: str = "") -> Optional[Dict[str, Any]]:
    """Keeps a complete design as the next version of its project. Mutates design with root_project_id / version.
    Returns {"root_id", "version"} or None when the design is not a complete design (questions, refusals)."""
    if not is_complete_design(design):
        return None
    design_id = _safe(design["project_id"])
    root = None
    if root_hint:
        root = root_for(root_hint) or (_safe(root_hint) if _project_exists(_safe(root_hint)) else None)
    root = root or root_for(design_id) or design_id
    now = time.time()
    with connect() as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            prow = con.execute("SELECT owner_id, latest_version, deleted FROM projects WHERE root_id=?",
                               (root,)).fetchone()
            if prow and prow["owner_id"] is not None and owner_id is not None and prow["owner_id"] != owner_id:
                raise AccessDenied("This project belongs to another account.")
            version = (int(prow["latest_version"]) if prow else 0) + 1
            title = str(design.get("project_title") or design.get("title") or "")[:200]
            brief = str(design.get("brief") or "")[:4000]
            design["root_project_id"] = root
            design["version"] = version
            if (request or "").strip():
                design["change_request"] = request.strip()[:2000]   # shown above the plans with the brief
            design["version_saved"] = True
            _atomic_write_json(_designs_dir(root) / f"v{version}.json", design)
            if prow:
                con.execute("UPDATE projects SET latest_version=?, updated_at=?, deleted=0, "
                            "owner_id=COALESCE(owner_id, ?) WHERE root_id=?", (version, now, owner_id, root))
            else:
                con.execute("INSERT INTO projects (root_id, owner_id, title, brief, latest_version, created_at, "
                            "updated_at) VALUES (?,?,?,?,?,?,?)", (root, owner_id, title, brief, version, now, now))
            # the full design goes into the database (Supabase in production); the JSON file is kept as a backup
            con.execute("INSERT INTO versions (root_id, version, design_id, status, source, summary, created_at, "
                        "request_text, design_json) VALUES (?,?,?,?,?,?,?,?,?)",
                        (root, version, design_id, str(design.get("status") or ""), source, (summary or "")[:500], now,
                         (request or "")[:2000], json.dumps(design, default=str)))
            con.execute("INSERT INTO design_ids (design_id, root_id) VALUES (?,?) "
                        "ON CONFLICT(design_id) DO UPDATE SET root_id=excluded.root_id", (design_id, root))
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
    return {"root_id": root, "version": version}


def _project_exists(root_id: str) -> bool:
    with connect() as con:
        return con.execute("SELECT 1 FROM projects WHERE root_id=?", (root_id,)).fetchone() is not None


def _design_file(rid: str, ver: int) -> Optional[Dict[str, Any]]:
    p = instance_dir() / "designs" / rid / f"v{ver}.json"
    if not p.exists():
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def load_version_design(root_id: Any, version: Any) -> Optional[Dict[str, Any]]:
    """The local JSON file first (instant); the database copy (Supabase) only when the file is missing, e.g. a design
    made on another machine. Reading never writes: copying large designs into the database on every read made the
    project list take minutes over a slow connection."""
    try:
        rid, ver = _safe(root_id), int(version)
    except (ValueError, TypeError):
        return None
    design = _design_file(rid, ver)
    if design is not None:
        return design
    with connect() as con:
        row = con.execute("SELECT design_json FROM versions WHERE root_id=? AND version=?", (rid, ver)).fetchone()
    if row and row["design_json"]:
        try:
            return json.loads(row["design_json"])
        except ValueError:
            return None
    return None


def backfill_design_json(limit: int = 0) -> Dict[str, int]:
    """Copy designs that exist only as local files into the database (one-time; `python tools/backfill_designs.py`).
    Returns counts. Versions whose file is missing are left alone."""
    with connect() as con:
        q = "SELECT root_id, version FROM versions WHERE design_json IS NULL ORDER BY created_at"
        rows = con.execute(q + (f" LIMIT {int(limit)}" if limit else "")).fetchall()
    copied = missing = 0
    for r in rows:
        d = _design_file(r["root_id"], int(r["version"]))
        if d is None:
            missing += 1
            continue
        with connect() as con:
            con.execute("UPDATE versions SET design_json=? WHERE root_id=? AND version=? AND design_json IS NULL",
                        (json.dumps(d, default=str), r["root_id"], r["version"]))
        copied += 1
    return {"checked": len(rows), "copied": copied, "no_local_file": missing}


def design_id_for(root_id: str, version: Optional[int] = None) -> Optional[str]:
    with connect() as con:
        if version:
            row = con.execute("SELECT design_id FROM versions WHERE root_id=? AND version=?",
                              (root_id, int(version))).fetchone()
            if row:
                return row["design_id"]
        row = con.execute("SELECT design_id FROM versions WHERE root_id=? ORDER BY version DESC LIMIT 1",
                          (root_id,)).fetchone()
    return row["design_id"] if row else None


def list_versions(root_id: str) -> List[Dict[str, Any]]:
    with connect() as con:
        rows = con.execute("SELECT version, design_id, status, source, summary, request_text, created_at FROM versions "
                           "WHERE root_id=? ORDER BY version", (root_id,)).fetchall()
    return [dict(r) for r in rows]


def _storeys_of(d: Dict[str, Any]) -> Optional[int]:
    """Storeys a person counts: the design's own "floors" also counts the roof level."""
    lay = d.get("layout_json") if isinstance(d.get("layout_json"), dict) else {}
    n = lay.get("storeys") or (d.get("reading") or {}).get("storeys") if isinstance(d.get("reading") or {}, dict) else lay.get("storeys")
    if n:
        return int(n)
    det = d.get("floors_detail") if isinstance(d.get("floors_detail"), list) else []
    lived = [f for f in det if isinstance(f, dict) and not f.get("roof") and "ROOF" not in str(f.get("label") or f.get("name") or "").upper()]
    return len(lived) or d.get("floors")


def _style_of(d: Dict[str, Any]) -> Optional[str]:
    """The style of the front that was drawn, which can be more exact than the word in the brief."""
    front = d.get("front") if isinstance(d.get("front"), dict) else {}
    return front.get("style") or d.get("style")


def _summary_from(p, d: Dict[str, Any]) -> Dict[str, Any]:
    from generation.design_cost import reprice
    d = reprice(d)
    root_id = p["root_id"]
    plot = d.get("plot") if isinstance(d.get("plot"), dict) else {}
    return {
        "id": root_id,
        "project_id": root_id,
        "design_id": d.get("project_id"),
        "title": p["title"] or d.get("project_title") or root_id,
        "prompt": p["brief"] or d.get("brief", ""),
        "status": d.get("status", "PASS"),
        "version": p["latest_version"],
        "versions_count": p["latest_version"],
        "plot": plot,
        "floors": _storeys_of(d),
        "storeys": _storeys_of(d),
        "style": _style_of(d),
        "images": d.get("images"),
        "front_elevation": d.get("front_elevation"),
        "scene3d_url": d.get("scene3d_url"),
        "design_cost": d.get("design_cost"),
        "total_cost_pkr": d.get("total_cost_pkr"),
        "covered_area_sqft": d.get("covered_area_sqft"),
        "created_at": p["created_at"],
        "updated_at": p["updated_at"],
        "server_saved": True,
    }


def summary(root_id: str) -> Optional[Dict[str, Any]]:
    """The saved-project card, in the same shape as the legacy saved_projects.json entries (plus extra fields)."""
    with connect() as con:
        p = con.execute("SELECT * FROM projects WHERE root_id=?", (root_id,)).fetchone()
    if not p or p["deleted"]:
        return None
    return _summary_from(p, load_version_design(root_id, p["latest_version"]) or {})


def summaries(rows) -> List[Dict[str, Any]]:
    """Cards for many projects: designs come from local files; the database is asked once, only for the designs
    that have no local file."""
    rows = [p for p in rows if not p["deleted"]]
    designs: Dict[str, Dict[str, Any]] = {}
    missing = []
    for p in rows:
        try:
            d = _design_file(_safe(p["root_id"]), int(p["latest_version"]))
        except (ValueError, TypeError):
            d = None
        if d is None:
            missing.append(p)
        else:
            designs[p["root_id"]] = d
    for i in range(0, len(missing), 100):
        part = missing[i:i + 100]
        cond = " OR ".join("(root_id=? AND version=?)" for _ in part)
        args: list = []
        for p in part:
            args += [p["root_id"], int(p["latest_version"] or 0)]
        with connect() as con:
            for r in con.execute(f"SELECT root_id, design_json FROM versions WHERE design_json IS NOT NULL AND ({cond})",
                                 tuple(args)).fetchall():
                try:
                    designs[r["root_id"]] = json.loads(r["design_json"])
                except ValueError:
                    pass
    return [_summary_from(p, designs.get(p["root_id"]) or {}) for p in rows]


def list_projects(owner_id: Optional[int] = None, include_anonymous: bool = False) -> List[Dict[str, Any]]:
    q = "SELECT * FROM projects WHERE deleted=0 AND ("
    args: list = []
    if owner_id is not None:
        q += "owner_id=?"
        args.append(owner_id)
    else:
        q += "0"
    if include_anonymous:
        q += " OR owner_id IS NULL"
    q += ") ORDER BY updated_at DESC LIMIT 500"
    with connect() as con:
        rows = con.execute(q, args).fetchall()
    return summaries(rows)


def roots_for(design_ids) -> Dict[str, str]:
    """root_for for many design ids in one query per 500."""
    ids = []
    for d in design_ids:
        try:
            ids.append(_safe(d))
        except ValueError:
            pass
    out: Dict[str, str] = {}
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        with connect() as con:
            for r in con.execute(f"SELECT design_id, root_id FROM design_ids WHERE design_id IN ({','.join('?' * len(part))})",
                                 tuple(part)).fetchall():
                out[r["design_id"]] = r["root_id"]
    return out


def rename(root_id: str, title: str) -> None:
    with connect() as con:
        con.execute("UPDATE projects SET title=?, updated_at=? WHERE root_id=?", (str(title)[:200], time.time(), root_id))


def soft_delete(root_id: str) -> None:
    """Hidden from the user; version files are kept (nothing under instance/ or output/ is removed)."""
    with connect() as con:
        con.execute("UPDATE projects SET deleted=1, updated_at=? WHERE root_id=?", (time.time(), root_id))


def save_front_choice(root_id: str, choice: Dict[str, Any]) -> None:
    """The street front the user picked ("I want this type"), kept with the project."""
    _atomic_write_json(_designs_dir(root_id) / "front.json", choice)


def load_front_choice(root_id: str) -> Optional[Dict[str, Any]]:
    try:
        p = instance_dir() / "designs" / _safe(root_id) / "front.json"
    except ValueError:
        return None
    if not p.exists():
        return None
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)
