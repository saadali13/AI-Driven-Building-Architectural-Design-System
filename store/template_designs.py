"""Templates as finished designs.

A template is shown as a design that is already built (plans, front elevation, 3D model, cost), not as a prompt.
The design is built once, with the AI switched off, by `python scripts/build_templates.py` or by the administrator's
Validate button (store.admin_api_b2). "Use this design" copies it into the user's own projects as version 1, so
the user opens it in the workspace and changes it there (refine, new variation, another front) like any design.

Nothing here calls Gemini: using a template is a file copy.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .db import instance_dir

_SAFE = re.compile(r"^[A-Za-z0-9_\-]{1,120}$")
_LOCK = threading.Lock()
_PUBLIC: Dict[str, Any] = {"at": 0.0, "ids": set()}

# the pictures a template card shows, best first (keys of design["images"])
PREVIEW_KEYS = ("elevation", "elevation_side", "view3d_front_right", "view3d_front_left", "ground", "groundFloor", "first", "firstFloor",
                "all", "multiFloor")


class TemplateError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def output_root() -> Path:
    """output/web_generated (ARCHAI_OUTPUT_DIR in tests), the folder every design's drawings live in."""
    out = os.environ.get("ARCHAI_OUTPUT_DIR")
    if not out:
        out = str(Path(__file__).resolve().parent.parent / "output" / "web_generated")
    return Path(out)


def _dir() -> Path:
    d = instance_dir() / "templates"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _safe(tid: Any) -> str:
    tid = str(tid or "").strip()
    if not _SAFE.match(tid):
        raise TemplateError("Unknown template.", 404)
    return tid


def save_design(template_id: str, design: Dict[str, Any]) -> None:
    """Keeps the finished design of a template (called after a passing build)."""
    tid = _safe(template_id)
    if not isinstance(design, dict) or not design.get("project_id"):
        raise TemplateError("The template build did not return a design.", 422)
    path = _dir() / f"{tid}.json"
    tmp = path.with_suffix(f".tmp{os.getpid()}_{time.time_ns()}")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(design, f, default=str)
    os.replace(tmp, path)
    _PUBLIC["at"] = 0.0


def load_design(template_id: Any) -> Optional[Dict[str, Any]]:
    try:
        path = _dir() / f"{_safe(template_id)}.json"
    except TemplateError:
        return None
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _design_ok(design: Dict[str, Any]) -> bool:
    pid = str(design.get("project_id") or "")
    return bool(_SAFE.match(pid)) and (output_root() / pid / "layout_geometry.json").exists()


def built_info(template_id: Any) -> Optional[Dict[str, Any]]:
    """What a template card needs from its built design: pictures, size, rooms, cost. None when not built yet."""
    d = load_design(template_id)
    if not d or not _design_ok(d):
        return None
    imgs = d.get("images") or {}
    previews = []
    for k in PREVIEW_KEYS:
        v = imgs.get(k)
        if isinstance(v, str) and v.startswith("/output/") and v not in [p["url"] for p in previews]:
            previews.append({"key": k, "url": v})
    storeys, beds = None, None
    try:
        with open(output_root() / d["project_id"] / "layout_geometry.json", "r", encoding="utf-8") as f:
            lay = json.load(f)
        storeys = int(lay.get("storeys") or 0) or None
        beds = sum(1 for fl in lay.get("floors", []) for r in fl.get("rooms", [])
                   if r.get("category") == "bedroom" and "SERVANT" not in str(r.get("name", "")).upper()) or None
    except (OSError, ValueError, TypeError):
        pass
    cost = d.get("design_cost") if isinstance(d.get("design_cost"), dict) else {}
    summ = cost.get("summary") if isinstance(cost.get("summary"), dict) else {}
    return {"design_id": d["project_id"], "previews": previews[:6],
            "total_cost_pkr": summ.get("grand_total_pkr") or d.get("total_cost_pkr"),
            "covered_sqft": summ.get("covered_sqft"), "status": d.get("status"),
            "storeys": storeys, "bedrooms": beds, "note": d.get("template_note"),
            "style": (d.get("front") or {}).get("style") or d.get("style") or ((d.get("front_elevation") or {}).get("style_name")
                                         if isinstance(d.get("front_elevation"), dict) else None)}


def public_design_ids() -> Set[str]:
    """Design ids of built templates: their drawings may be shown to anyone (they are catalogue pictures)."""
    if time.time() - _PUBLIC["at"] < 30:
        return _PUBLIC["ids"]
    ids: Set[str] = set()
    try:
        for p in _dir().glob("*.json"):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    pid = str(json.load(f).get("project_id") or "")
                if _SAFE.match(pid):
                    ids.add(pid)
            except (OSError, ValueError):
                continue
    except OSError:
        pass
    _PUBLIC.update(at=time.time(), ids=ids)
    return ids


def use_template(template_id: Any, user: Optional[Dict[str, Any]], title: Optional[str] = None) -> Dict[str, Any]:
    """Copies the template's finished design into the user's projects (version 1) and returns its ids."""
    if not user or not user.get("id"):
        raise TemplateError("Log in to use a template.", 401)
    tid = _safe(template_id)
    src = load_design(tid)
    if not src or not _design_ok(src):
        raise TemplateError("This template has not been built yet. Ask the administrator to build it.", 409)
    old = str(src["project_id"])
    new = f"{old[:60]}_u{int(user['id'])}_{uuid.uuid4().hex[:6]}"
    root = output_root()
    with _LOCK:
        dst_dir = root / new
        shutil.copytree(root / old, dst_dir)
        for p in sorted(dst_dir.rglob("*"), key=lambda x: len(str(x)), reverse=True):
            if old in p.name:                      # file names carry the design id
                p.rename(p.with_name(p.name.replace(old, new)))
        for p in dst_dir.rglob("*.json"):          # and so do the scene / layout files
            try:
                txt = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if old in txt:
                p.write_text(txt.replace(old, new), encoding="utf-8")
    design = json.loads(json.dumps(src, default=str).replace(old, new))
    for k in ("root_project_id", "version", "version_saved", "change_request"):
        design.pop(k, None)
    design["project_id"] = new
    design["template_id"] = tid
    if title:
        design["project_title"] = str(title)[:200]
    from .projects import record_design
    rec = record_design(design, owner_id=int(user["id"]), source="template",
                        summary=f"Started from the template {title or tid}")
    if not rec:      # the copied folder is left in place (nothing under output/ is ever deleted)
        raise TemplateError("The template design could not be copied.", 500)
    return {"success": True, "project_id": new, "root_id": rec["root_id"], "version": rec["version"]}


def built_ids() -> List[str]:
    return sorted(p.stem for p in _dir().glob("*.json"))
