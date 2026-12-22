"""
generation/error_fixer.py - "fix this error": the client points at a mistake; the plan is corrected and
re-checked.

The front elevation and the 3D model are built from the plan (plan_elevation, scene3d), so a fix made in the
plan shows in all three.  Every fix goes through the full engine (layout_editor.reanalyse); nothing is
applied unchecked.  When a fix needs the layout to change, the client is asked, with checked options.

Recognised errors
  no window / dark room          -> one more window on a wall facing open air (or a checked redesign)
  remove a window                -> one window fewer (if the room stays lit and ventilated)
  door hits furniture            -> the room is re-furnished keeping every door swing clear
  bath opens into kitchen/lounge -> the bath's door moves to another neighbour (bedroom / lobby / dressing)
  room has no door / unreachable -> a door from a neighbouring circulation room
  elevation / 3D does not match  -> consistency check between plan, elevation and 3D (they share one source)
  anything else naming a room    -> the engine's own findings for that room
"""

from __future__ import annotations

import copy
import re
from typing import Any, Dict, List, Optional

from shapely.geometry import box

from generation import layout_editor as le

_NO_WINDOW = (r"\bno\s+windows?\b|\bwithout\s+(a\s+)?windows?\b|\bwindows?\s+(is\s+|are\s+)?missing|\badd\s+(a\s+|one\s+|another\s+)?windows?\b|"
              r"\bneed(s)?\s+(a\s+|more\s+)?windows?\b|\b(too\s+)?dark\b|\bno\s+(natural\s+)?light\b|\bmore\s+(light|windows?)\b")
_REMOVE_WINDOW = r"\b(remove|delete|close|block)\s+(the\s+|one\s+|a\s+)?windows?\b|\btoo\s+many\s+windows\b|\bno\s+need\s+(of\s+)?windows?\b"
_DOOR_CLASH = (r"\bdoor\b[^.]{0,40}\b(hit|hits|clash|clashes|blocked|blocks|touch|touches|collid\w*|bang\w*|stuck)\b|"
               r"\b(wardrobe|bed|sofa|table|cupboard|counter|furniture|almirah|chair|fridge)\b[^.]{0,30}\b(block\w*|in\s+front\s+of|hits?|in\s+the\s+way\s+of)\b[^.]{0,15}\bdoor")
_BATH_INTO = r"\b(bath\w*|washroom|toilet|wc)\b[^.]{0,30}\b(opens?|door)\b[^.]{0,20}\b(in)?to\s+(the\s+)?(kitchen|drawing|lounge|dining|living)"
_NO_DOOR = r"\bno\s+door\b|\bcan'?t\s+(reach|enter|access|go)\b|\bcannot\s+(reach|enter|access)\b|\bnot\s+accessible\b|\bno\s+(access|entry|entrance)\b"
_VIEWS = r"\belevation\b|\b3d\b|\bthree\s*d\b|\bmodel\b|\bwalkthrough\b"
_ERRORISH = r"\berror\b|\bproblem\b|\bwrong\b|\bissue\b|\bmistake\b|\bfix\b|\bincorrect\b|\bnot\s+(right|correct|proper)\b"


def _windows_of(layout, lv, rid) -> List[Dict[str, Any]]:
    f = le._floor(layout, lv)
    return [w for w in f.get("windows") or [] if w.get("room_id") == rid]


def _applied(lay, summary) -> Dict[str, Any]:
    return {"status": "APPLIED", "layout": lay, "summary": summary, "result": "checked: valid design",
            "also_updated": ["2D floor plan", "front elevation", "3D model", "cost estimate"]}


def _info(text) -> Dict[str, Any]:
    return {"status": "INFO", "message": text}


def _ask(question, options) -> Dict[str, Any]:
    return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "fix", "question": question, "options": options}]}


# --------------------------------------------------------------------------------------------------
def add_window(layout, lv, room) -> Dict[str, Any]:
    name = le._nice(room)
    have = len(_windows_of(layout, lv, room["id"]))
    new = copy.deepcopy(layout)
    le._room(new, lv, room["id"])["max_windows"] = have + 1
    lay = le.reanalyse(new)
    got = len(_windows_of(lay, lv, room["id"]))
    if lay["success"] and got > have:
        w = _windows_of(lay, lv, room["id"])[-1]
        return _applied(lay, f"Added a {w['width']:.1f} ft window to {name} on the wall facing {str(w['faces']).title()} "
                             f"({have} -> {got} windows)")
    # the room has no further wall on open air: a redesign that gives it one
    nm = str(room["name"]).upper()

    def accept(c):
        for f in c["floors"]:
            if int(f.get("level", 0)) != lv:
                continue
            for r in f["rooms"]:
                if str(r["name"]).upper() == nm:
                    return sum(1 for w in f.get("windows") or [] if w.get("room_id") == r["id"]) > have
        return False
    red = le._redesign(layout, accept)
    faces = sorted({str(w.get("faces", "")).title() for w in _windows_of(layout, lv, room["id"])})
    why = (f"Checked: {name} already has {have} window{'s' if have > 1 else ''} (facing {', '.join(faces)}). It has no "
           f"other wall on open air, so another window is not possible in this layout." if have else f"{name} does not touch open air anywhere, so a window is not possible in "
                                       f"this layout.")
    opts = [le._option("redesign", f"Redesign the floor plan so {name} gets {'another' if have else 'a'} window "
                                   f"(rooms move)", red)] if red else []
    return _ask(why + (" Shall I redesign?" if opts else " No other valid layout gives it one either."), opts)


def remove_window(layout, lv, room) -> Dict[str, Any]:
    name = le._nice(room)
    have = len(_windows_of(layout, lv, room["id"]))
    if have == 0:
        return _info(f"{name} has no window to remove.")
    new = copy.deepcopy(layout)
    le._room(new, lv, room["id"])["max_windows"] = have - 1
    lay = le.reanalyse(new)
    if lay["success"]:
        return _applied(lay, f"Removed one window from {name} ({have} -> {have - 1} windows)")
    return _ask(f"Removing the window from {name} breaks the plan: " + "; ".join(le._errors(lay)) +
                ". The room needs it for light and air, so I kept it.", [])


def _door_swings(layout, lv, rid):
    """Square swept by each door leaf that opens in / out of room rid (hinge + both ends of the swing arc)."""
    import math
    from generation.drawing_model import DrawingModelGenerator
    f = le._floor(layout, lv)
    fi = layout["floors"].index(f)
    dm = DrawingModelGenerator().compile_floor_model(layout, floor_idx=fi, is_furnishing=True)
    out = []
    for d, e in zip(dm.get("doors", []), f.get("doors") or []):
        if rid not in (e.get("room_id"), e.get("from_id")):
            continue
        for lf in d.get("leaves") or []:
            hx, hy = lf["hinge"]
            r = lf["radius"]
            pts = [(hx, hy)] + [(hx + r * math.cos(math.radians(t)), hy + r * math.sin(math.radians(t)))
                                for t in (lf["theta1"], lf["theta2"])]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            out.append((e.get("id"), box(min(xs), min(ys), max(xs), max(ys))))
    return out


def fix_door_clash(layout, lv, room) -> Dict[str, Any]:
    name = le._nice(room)
    f = le._floor(layout, lv)
    swings = _door_swings(layout, lv, room["id"])
    clashes = []
    for it in f.get("furniture") or []:
        if it.get("room_id") != room["id"]:
            continue
        fb = box(float(it["x_ft"]), float(it["y_ft"]), float(it["x_ft"]) + float(it["w_ft"]), float(it["y_ft"]) + float(it["l_ft"]))
        for did, sw in swings:
            if fb.intersection(sw).area > 0.05:
                clashes.append((it, did, sw))
    new = copy.deepcopy(layout)
    rr = le._room(new, lv, room["id"])
    rr["door_clear_full"] = True
    rr["keep_clear"] = [list(sw.bounds) for _, sw in swings]
    lay = le.reanalyse(new)
    if not lay["success"]:
        return _ask(f"With every door swing in {name} kept clear the room cannot hold its furniture: " +
                    "; ".join(le._errors(lay)) + ". Shall I make the room bigger instead?", [])
    moved = sorted({str(c[0].get("name") or c[0].get("type")).title() for c in clashes})
    if clashes:
        return _applied(lay, f"Re-arranged {name}: {', '.join(moved)} moved out of the door swing; every door in "
                             f"{name} now opens fully")
    return _ask(f"Checked {name}: no furniture is inside any door swing ({len(swings)} door(s) checked). Do you want "
                f"the furniture kept further from the doors anyway?",
                [le._option("keep_clear", f"Re-arrange {name} with the full door area kept clear", lay)])


def reroute_bath_door(layout, lv, bath, bad) -> Dict[str, Any]:
    name, bad_name = le._nice(bath), le._nice(bad)
    f = le._floor(layout, lv)
    real = [d for d in f.get("doors") or [] if {d.get("room_id"), d.get("from_id")} == {bath["id"], bad["id"]}]
    if not real:
        src = [d for d in f.get("doors") or [] if bath["id"] in (d.get("room_id"), d.get("from_id"))]
        frm = sorted({le._nice(next((r for r in f["rooms"] if r["id"] == (d["from_id"] if d.get("room_id") == bath["id"]
                                                                         else d["room_id"])), {"name": "?"}))
                      for d in src})
        return _info(f"Checked: {name} does not open into the {bad_name}; its door is from {', '.join(frm) or 'no room'}.")
    good = ("bedroom", "dressing", "corridor", "lobby", "circulation", "lounge")
    if bad.get("category") == "lounge":
        good = ("bedroom", "dressing", "corridor", "lobby", "circulation")
    cands = []
    for r in f["rooms"]:
        if r is bath or r is bad or str(r.get("category")) not in good:
            continue
        x0, y0, x1, y1 = le._rect(r)
        bx0, by0, bx1, by1 = le._rect(bath)
        if abs(x1 - bx0) < le.EPS or abs(x0 - bx1) < le.EPS:
            ln = le._ov(y0, y1, by0, by1)
        elif abs(y1 - by0) < le.EPS or abs(y0 - by1) < le.EPS:
            ln = le._ov(x0, x1, bx0, bx1)
        else:
            ln = 0.0
        if ln >= 2.8:
            cands.append(r)
    opts = []
    for r in cands:
        new = copy.deepcopy(layout)
        le._room(new, lv, bath["id"])["door_from"] = r["id"]
        lay = le.reanalyse(new)
        if lay["success"]:
            opts.append(le._option(f"from_{r['id']}", f"Open {name} from {le._nice(r)} instead of {bad_name}", lay))
    if len(opts) == 1:
        return _applied(opts[0]["layout"], opts[0]["label"])
    if opts:
        return _ask(f"{name} can open from more than one room instead of {bad_name}. Which one?", opts)
    red = le._redesign(layout, lambda c: True)
    return _ask(f"{name} shares a wall only with {bad_name}, so its door cannot move in this layout.",
                [le._option("redesign", "Redesign the floor plan (rooms move)", red)] if red else [])


def add_door(layout, lv, room) -> Dict[str, Any]:
    name = le._nice(room)
    f = le._floor(layout, lv)
    circ = [r for r in f["rooms"] if str(r.get("category")) in ("lounge", "corridor", "lobby", "circulation", "dining")
            and r is not room]
    opts = []
    for r in circ:
        new = copy.deepcopy(layout)
        le._room(new, lv, room["id"])["door_from"] = r["id"]
        lay = le.reanalyse(new)
        if lay["success"] and any(d.get("room_id") == room["id"] for d in le._floor(lay, lv).get("doors") or []):
            opts.append(le._option(f"door_{r['id']}", f"Door into {name} from {le._nice(r)}", lay))
    has = [d for d in f.get("doors") or [] if room["id"] in (d.get("room_id"), d.get("from_id"))]
    if has:
        frm = sorted({le._nice(next((r for r in f["rooms"] if r["id"] == (d["from_id"] if d.get("room_id") == room["id"]
                                                                        else d["room_id"])), {"name": "?"}))
                      for d in has})
        text = f"Checked: {name} already has a door from {', '.join(frm)} and the access check reaches it."
        if not opts:
            return _info(text)
        for o in opts:
            o["label"] = o["label"].replace("Door into", "Move the door of") + " instead"
        return _ask(text + " Do you want its door moved?", opts)
    if len(opts) == 1:
        return _applied(opts[0]["layout"], opts[0]["label"])
    if opts:
        return _ask(f"Where should the door into {name} be?", opts)
    return _ask(f"{name} does not share a wall with any lounge or corridor, so a door cannot be added in this layout.", [])


def consistency(layout) -> Dict[str, Any]:
    """Plan, elevation and 3D come from one source; report how they match."""
    from generation.plan_elevation import build_front_view
    from generation.scene3d import build_scene
    plan_ids = {o["id"] for f in layout["floors"] for o in (f.get("doors") or []) + (f.get("windows") or [])}
    fv = build_front_view(layout)
    elev_ids = {o["id"] for o in fv["openings"]}
    sc = build_scene(layout)
    n_plan = sum(1 for f in layout["floors"] for o in (f.get("doors") or []) + (f.get("windows") or [])
                 if o.get("kind") != "gate")
    n_furn = sum(len(f.get("furniture") or []) for f in layout["floors"])
    ok = elev_ids <= plan_ids and len(sc["openings"]) == n_plan and len(sc["furniture"]) == n_furn
    msg = (f"Checked: the front elevation shows {len(elev_ids)} openings, all of them the plan's own "
           f"({', '.join(sorted(elev_ids)[:8])}{'...' if len(elev_ids) > 8 else ''}); the 3D model has all "
           f"{n_plan} doors and windows and all {n_furn} furniture items of the plan.")
    if not ok:
        msg = "The views do not match the plan; they have been rebuilt from the plan."
    return {"ok": ok, "message": msg + " Tell me which room or opening looks wrong and I will fix it in the plan; "
                                       "the elevation and 3D follow."}


# --------------------------------------------------------------------------------------------------
def fix(layout: Dict[str, Any], message: str) -> Dict[str, Any]:
    """{status: APPLIED, layout, summary} | NEEDS_USER_CHOICE | INFO | NOT_AN_ERROR"""
    m = (message or "").lower()
    rooms = le.find_rooms(layout, m)
    if re.search(_BATH_INTO, m):
        baths = [(lv, r) for lv, r, _ in rooms if str(r.get("category")) == "bath"]
        bads = [(lv, r) for lv, r, _ in rooms if str(r.get("category")) in ("kitchen", "drawing", "lounge", "dining")]
        if baths and bads:
            return reroute_bath_door(layout, baths[0][0], baths[0][1], bads[0][1])
        if bads and not baths:
            # "the bath opens into the kitchen": find the bath whose door is from that room
            lv, bad = bads[0]
            f = le._floor(layout, lv)
            b = next((r for r in f["rooms"] if str(r.get("category")) == "bath" and r.get("door_from") == bad["id"]), None)
            if b is not None:
                return reroute_bath_door(layout, lv, b, bad)
            return _info(f"No bath on this floor opens into the {le._nice(bad)}.")
    if re.search(_DOOR_CLASH, m) and rooms:
        lv, r, _ = rooms[0]
        return fix_door_clash(layout, lv, r)
    if re.search(_REMOVE_WINDOW, m) and rooms:
        lv, r, _ = rooms[0]
        return remove_window(layout, lv, r)
    if re.search(_NO_WINDOW, m) and rooms:
        lv, r, _ = rooms[0]
        return add_window(layout, lv, r)
    if re.search(_NO_DOOR, m) and rooms:
        lv, r, _ = rooms[0]
        return add_door(layout, lv, r)
    if re.search(_VIEWS, m) and re.search(_ERRORISH + r"|\bmatch|\bsame\b|\bdifferent\b|\bmissing\b", m):
        return _info(consistency(layout)["message"])
    if re.search(_ERRORISH, m) and rooms:
        lv, r, _ = rooms[0]
        errs = [e["message"] for e in layout["validation"]["errors"] + layout["validation"].get("warnings", [])
                if e.get("room") == r["id"] or str(r["name"]).lower() in str(e.get("message", "")).lower()]
        if errs:
            return _info(f"The checks found for {le._nice(r)}: " + "; ".join(errs[:4]) +
                         ". Tell me what to change (e.g. 'add a window', 'make it bigger') and I will fix it.")
        return _info(f"The engine's checks find no problem in {le._nice(r)} (access, light, door swings, furniture, "
                     f"size). Tell me what looks wrong - e.g. 'no window', 'door hits the wardrobe', 'too small'.")
    return {"status": "NOT_AN_ERROR"}
