"""
generation/layout_editor.py - change the current floor plan in place, or redesign, on the client's word.

Every edit is applied to the existing layout and then re-checked by the same engine as a new design
(analyse_layout: doors, windows, furniture, access, light, bylaws + the programme and site checks), so an
edited plan is held to exactly the same standard.  Nothing is applied unchecked.

Operations
  resize      "make bedroom 1 bigger" - always asks: take the space from a neighbour (each option named,
              with the new sizes) or redesign the whole plan.  Every option offered has been checked.
  merge       "remove the dirty kitchen, the kitchen takes its area" - the neighbour grows over the removed
              room when the two make a rectangle; otherwise asks (redesign without it).
  open        "open kitchen" - the kitchen-lounge/dining wall becomes a wide opening.
  swap        "swap bedroom 1 with the drawing room" - each keeps its size and place, the uses swap.
  redesign    "new design / change the complete layout" - a different valid layout (same brief).
Anything else is not an in-place edit; the caller treats it as a brief change (add a study, ...).
"""

from __future__ import annotations

import copy
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from generation.plan_geometry_engine import analyse_layout
from generation import program_solver as ps

EPS = 0.05
OPEN_CATS = {"outdoor", "lawn", "open", "void", "ots", "pool", "terrace", "garden", "porch"}
_KEEP_KEYS = ("id", "name", "type", "x_ft", "y_ft", "w_ft", "l_ft", "level", "door_from", "arch_to", "open_plan",
              "part_of", "gate", "cuts", "cars", "max_windows",
              "keep_clear", "door_clear_full", "extra_doors_from", "door_end", "door_out")
_LEVEL_WORDS = {"ground": 0, "first": 1, "upper": 1, "upstairs": 1, "second": 2, "third": 3, "roof": None}


# ----------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------
def _rect(r):
    x, y = float(r["x_ft"]), float(r["y_ft"])
    return x, y, x + float(r["w_ft"]), y + float(r["l_ft"])


def _area(r) -> float:
    return float(r["w_ft"]) * float(r["l_ft"])


def _ov(a0, a1, b0, b1) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def _enclosed(r) -> bool:
    return str(r.get("category", "")).lower() not in OPEN_CATS and "PASSAGE" not in str(r.get("name", "")).upper()


def _nice(r) -> str:
    return str(r.get("name", r.get("id"))).title().replace("Tv ", "TV ")


def _dims(r) -> str:
    return f"{float(r['w_ft']):g}x{float(r['l_ft']):g} ft"


def _floor_name(lv: int) -> str:
    return {0: "ground floor", 1: "first floor", 2: "second floor", 3: "third floor"}.get(lv, f"level {lv}")


def programme_of(layout: Dict[str, Any]) -> ps.Programme:
    d = dict(layout.get("program") or {})
    d["beds_per_level"] = {int(k): int(v) for k, v in (d.get("beds_per_level") or {}).items()}
    fields = ps.Programme.__dataclass_fields__
    return ps.Programme(**{k: v for k, v in d.items() if k in fields})


def reanalyse(layout: Dict[str, Any], prog: Optional[ps.Programme] = None) -> Dict[str, Any]:
    """`_reanalyse`; when an edit no longer works with the slanted corners, the same edit with straight ones."""
    lay = _reanalyse(layout, prog)
    if not lay["success"] and any(r.get("cuts") for f in layout["floors"] for r in f["rooms"]):
        plain = _reanalyse(straight(layout), prog)
        if plain["success"]:
            plain.setdefault("assumptions", []).append("The slanted corners were made straight, because this change does not fit with them.")
            return plain
    return lay


def straight(layout: Dict[str, Any]) -> Dict[str, Any]:
    """The same plan with every corner square."""
    out = copy.deepcopy(layout)
    out.pop("angles", None)
    out["assumptions"] = [a for a in out.get("assumptions") or [] if not str(a).startswith(("Slanted walls:", "Curved walls:"))]
    for f in out["floors"]:
        for r in f["rooms"]:
            for k in ("cuts", "adds", "poly"):
                r.pop(k, None)
    return out


def _reanalyse(layout: Dict[str, Any], prog: Optional[ps.Programme] = None) -> Dict[str, Any]:
    """Re-runs the full engine on an edited layout (rooms only - doors, windows and furniture are re-derived)."""
    prog = prog or programme_of(layout)
    W, L = float(layout["plot_width_ft"]), float(layout["plot_length_ft"])
    auth = str(layout.get("authority") or "LDA")
    brief = str(layout.get("brief") or "")
    site_req = layout.get("site_constraints")
    site = ps.make_site(W, L, auth, brief, prog.storeys, site_req=site_req)
    raw = {k: copy.deepcopy(v) for k, v in layout.items()
           if k in ("project_title", "plot_width_ft", "plot_length_ft", "storeys", "front_setback_ft",
                    "rear_setback_ft", "side_setback_ft", "authority", "style", "brief", "design_rationale",
                    "typology_id", "source")}
    raw["floors"] = []
    for f in layout["floors"]:
        rooms = []
        for r in f["rooms"]:
            rr = {k: copy.deepcopy(r[k]) for k in _KEEP_KEYS if k in r}
            if r.get("role") == "setback_strip":
                rr["role"] = "setback_strip"
            rooms.append(rr)
        raw["floors"].append({"level": f.get("level"), "label": f.get("label"), "rooms": rooms})
    try:     # the drawing room keeps (or gets) its door into the TV lounge / dining after an edit
        from generation import amenities as _amen
        _amen.default_doors(raw["floors"], brief)
    except Exception as e_door:
        print(f"[editor] drawing-room door skipped: {e_door}")
    n_baths = prog.beds_total + (1 if prog.powder else 0) + (1 if prog.servant and prog.servant_bath else 0)
    lay = analyse_layout(raw, plot_w=W, plot_l=L, front_sb=site.front_sb, rear_sb=site.rear_sb,
                         side_sb=0.0 if site.custom else site.side_sb, bedrooms=prog.beds_total,
                         bathrooms=n_baths, bylaw_context=site.ctx)
    ps._merge_requirements(lay, prog, site, site_req)
    lay["program"] = prog.__dict__
    lay["requirements_report"] = ps.requirement_report(lay, prog) + ps._site_report(lay, site, site_req)
    for k in ("site_constraints", "variant", "clarifications", "stair_kind", "authority_switched", "program_override", "front_variation", "angles", "concept", "brief_changed"):
        if k in layout:
            lay[k] = copy.deepcopy(layout[k])
    lay["site_plan"] = dict(layout.get("site_plan") or {}, measured=ps.measure_site(lay), bylaw=site.bylaw)
    for k in ("site_context",):
        if k in layout:
            lay[k] = copy.deepcopy(layout[k])
    try:
        from generation.rules_applied import report as _rules_report
        lay["rules_applied"] = _rules_report(lay)
    except Exception as e_ra:
        print(f"[editor] rules report skipped: {e_ra}")
    lay["success"] = lay["validation"]["status"] == "PASS"
    return lay


def _errors(lay: Dict[str, Any], n: int = 3) -> List[str]:
    return [e["message"] for e in lay["validation"]["errors"][:n]]


def _floor(layout, lv) -> Dict[str, Any]:
    return next(f for f in layout["floors"] if int(f.get("level", 0)) == lv)


def _room(layout, lv, rid) -> Dict[str, Any]:
    return next(r for r in _floor(layout, lv)["rooms"] if r["id"] == rid)


# ----------------------------------------------------------------------------------------------
# finding the rooms the client names
# ----------------------------------------------------------------------------------------------
_ALIASES = {"lounge": ["tv lounge", "lounge", "family lounge", "living", "living room", "tv room"],
            "drawing": ["drawing room", "drawing", "guest room", "sitting room"],
            "kitchen": ["main kitchen", "kitchen"], "dirty kitchen": ["dirty kitchen", "mess kitchen", "back kitchen"],
            "dining": ["dining room", "dining"], "study": ["study", "office"], "store": ["store"],
            "servant": ["servant quarter", "servant room"], "porch": ["car porch", "porch", "garage"]}


def find_rooms(layout: Dict[str, Any], text: str) -> List[Tuple[int, Dict[str, Any], int]]:
    """Rooms named in `text` in the order they are mentioned: [(level, room, position)]."""
    t = " " + re.sub(r"[^a-z0-9 ]", " ", text.lower()) + " "
    t = re.sub(r"\s+", " ", t)
    lv_hint = None
    for w, lv in _LEVEL_WORDS.items():
        if re.search(r"\b" + w + r"\b\s*(floor|storey|story)?", t) and lv is not None and \
                re.search(r"\b" + w + r"\b", t):
            lv_hint = lv
    cands: List[Tuple[int, int, int, Dict[str, Any]]] = []      # (start, -length, level, room)
    for f in layout["floors"]:
        lv = int(f.get("level", 0))
        for r in f["rooms"]:
            if not _enclosed(r) and str(r.get("category")) != "porch":
                continue
            nm = re.sub(r"[^a-z0-9 ]", " ", str(r["name"]).lower()).strip()
            pats = {nm}
            m = re.match(r"(bedroom|bath|dressing)\s*(\d+)$", nm)
            if m:
                pats |= {f"{m.group(1)} {m.group(2)}", f"{m.group(1)}{m.group(2)}", f"{m.group(1)} no {m.group(2)}"}
            if nm.startswith("master"):
                pats |= {"master bedroom", "master room", "master"}
            for key, al in _ALIASES.items():
                if key in nm or any(a == nm for a in al):
                    if key == "kitchen" and "dirty" in nm:
                        continue
                    pats |= set(al)
            for p in pats:
                # "kitchen" must not match inside "dirty kitchen" / "mess kitchen"
                guard = r"(?<!dirty )(?<!mess )(?<!back )" if p in ("kitchen", "main kitchen") else ""
                for mm in re.finditer(guard + r"\b" + re.escape(p) + r"\b", t):
                    cands.append((mm.start(), -len(p), lv, r))
    cands.sort(key=lambda c: (c[0], c[1]))
    out, taken = [], []
    for start, neg, lv, r in cands:
        end = start - neg
        if any(_ov(start, end, a, b) > 0 for a, b in taken):
            same = [o for o in out if o[2] == start]
            if same and lv_hint is not None and same[0][0] != lv_hint and lv == lv_hint:
                out = [o for o in out if o[2] != start] + [(lv, r, start)]
            continue
        taken.append((start, end))
        out.append((lv, r, start))
    # a generic word ("bedroom") matching several rooms is ambiguous - keep the floor hint if any
    return out


# ----------------------------------------------------------------------------------------------
# geometry operations
# ----------------------------------------------------------------------------------------------
def _wall_group(rooms, room, side) -> Optional[Tuple[List[Dict], List[Dict], str, float]]:
    """Rooms on both sides of the wall line on `side` of `room`, closed over the span they share, so the
    whole wall can move without leaving a gap.  Returns (grow, shrink, axis, coord) or None (exterior wall)."""
    x0, y0, x1, y1 = _rect(room)
    if side in ("E", "W"):
        c = x1 if side == "E" else x0
        lo, hi = y0, y1
        near = lambda r: abs((_rect(r)[2] if side == "E" else _rect(r)[0]) - c) < EPS      # same side as room
        far = lambda r: abs((_rect(r)[0] if side == "E" else _rect(r)[2]) - c) < EPS
        span = lambda r: (_rect(r)[1], _rect(r)[3])
        axis = "x"
    else:
        c = y1 if side == "S" else y0
        lo, hi = x0, x1
        near = lambda r: abs((_rect(r)[3] if side == "S" else _rect(r)[1]) - c) < EPS
        far = lambda r: abs((_rect(r)[1] if side == "S" else _rect(r)[3]) - c) < EPS
        span = lambda r: (_rect(r)[0], _rect(r)[2])
        axis = "y"
    for _ in range(8):
        A = [r for r in rooms if near(r) and _ov(*span(r), lo, hi) > EPS]
        B = [r for r in rooms if far(r) and _ov(*span(r), lo, hi) > EPS]
        nlo = min([lo] + [span(r)[0] for r in A + B])
        nhi = max([hi] + [span(r)[1] for r in A + B])
        if abs(nlo - lo) < EPS and abs(nhi - hi) < EPS:
            break
        lo, hi = nlo, nhi
    if not B or any(not _enclosed(r) for r in A + B):
        return None
    if any(str(r.get("category")) == "stair" for r in A + B):
        return None
    covA = sum(_ov(*span(r), lo, hi) for r in A)
    covB = sum(_ov(*span(r), lo, hi) for r in B)
    if abs(covA - (hi - lo)) > 0.1 or abs(covB - (hi - lo)) > 0.1:
        return None
    return A, B, axis, c


def _shift_wall(layout, lv, rid, side, d) -> Optional[Tuple[Dict[str, Any], List[Tuple[str, str, str]]]]:
    """Moves the `side` wall of room rid outwards by d ft (negative = inwards). Returns (new layout, changes)."""
    new = copy.deepcopy(layout)
    rooms = _floor(new, lv)["rooms"]
    room = next(r for r in rooms if r["id"] == rid)
    g = _wall_group(rooms, room, side)
    if g is None:
        return None
    A, B, axis, c = g
    sign = 1 if side in ("E", "S") else -1
    dd = sign * d
    before = {r["id"]: _dims(r) for r in A + B}
    for r in A:
        if axis == "x":
            if side == "E":
                r["w_ft"] = round(float(r["w_ft"]) + d, 3)
            else:
                r["x_ft"] = round(float(r["x_ft"]) - d, 3)
                r["w_ft"] = round(float(r["w_ft"]) + d, 3)
        else:
            if side == "S":
                r["l_ft"] = round(float(r["l_ft"]) + d, 3)
            else:
                r["y_ft"] = round(float(r["y_ft"]) - d, 3)
                r["l_ft"] = round(float(r["l_ft"]) + d, 3)
    for r in B:
        if axis == "x":
            if side == "E":
                r["x_ft"] = round(float(r["x_ft"]) + d, 3)
            r["w_ft"] = round(float(r["w_ft"]) - d, 3)
        else:
            if side == "S":
                r["y_ft"] = round(float(r["y_ft"]) + d, 3)
            r["l_ft"] = round(float(r["l_ft"]) - d, 3)
    if any(float(r["w_ft"]) < 3.0 or float(r["l_ft"]) < 3.0 for r in B):
        return None
    changes = [(_nice(r), before[r["id"]], _dims(r), "grow" if r in A else "shrink") for r in A + B]
    return new, changes


_DECK_CATS = ("terrace", "balcony", "outdoor")


def _is_deck(r) -> bool:
    nm = str(r.get("name", "")).upper()
    return str(r.get("category", "")).lower() in _DECK_CATS and nm != "OPEN" and "PASSAGE" not in nm \
        and "LAWN" not in nm


def _extend_into_deck(layout, lv, rid, side, d) -> Optional[Tuple[Dict[str, Any], List[Tuple[str, str, str]], str]]:
    """Upper floors: move the `side` wall of room rid d ft out over the open terrace / balcony beside it.
    Only where the new floor area stands on built rooms of the floor below (their walls and slab carry it);
    the terrace keeps the rest of its area. Returns (new layout, changes, deck name) or None."""
    if lv < 1:
        return None
    from shapely.geometry import box as _box
    from shapely.ops import unary_union as _uu
    new = copy.deepcopy(layout)
    rooms = _floor(new, lv)["rooms"]
    room = next(r for r in rooms if r["id"] == rid)
    x0, y0, x1, y1 = _rect(room)
    if side == "E":
        strip, touch = (x1, y0, x1 + d, y1), lambda q: abs(_rect(q)[0] - x1) < EPS and _rect(q)[1] <= y0 + EPS and _rect(q)[3] >= y1 - EPS
    elif side == "W":
        strip, touch = (x0 - d, y0, x0, y1), lambda q: abs(_rect(q)[2] - x0) < EPS and _rect(q)[1] <= y0 + EPS and _rect(q)[3] >= y1 - EPS
    elif side == "S":
        strip, touch = (x0, y1, x1, y1 + d), lambda q: abs(_rect(q)[1] - y1) < EPS and _rect(q)[0] <= x0 + EPS and _rect(q)[2] >= x1 - EPS
    else:
        strip, touch = (x0, y0 - d, x1, y0), lambda q: abs(_rect(q)[3] - y0) < EPS and _rect(q)[0] <= x0 + EPS and _rect(q)[2] >= x1 - EPS
    deck = next((q for q in rooms if q["id"] != rid and _is_deck(q) and touch(q)), None)
    if deck is None:
        return None
    dx0, dy0, dx1, dy1 = _rect(deck)
    depth = (dx1 - dx0) if side in ("E", "W") else (dy1 - dy0)
    if depth - d < 3.0 - 1e-6:                      # leave a usable terrace (or nothing at all)
        if abs(depth - d) > EPS:
            return None
    # support: the strip must stand on built (enclosed) rooms or the porch of the floor below
    below = [q for q in _floor(new, lv - 1)["rooms"] if _enclosed(q) or str(q.get("category")) == "porch"]
    if not below:
        return None
    sb = _box(*strip)
    if sb.difference(_uu([_box(*_rect(q)) for q in below])).area > 0.5:
        return None
    before_room, before_deck = _dims(room), _dims(deck)
    if side == "E":
        room["w_ft"] = round(float(room["w_ft"]) + d, 3)
    elif side == "W":
        room["x_ft"] = round(float(room["x_ft"]) - d, 3); room["w_ft"] = round(float(room["w_ft"]) + d, 3)
    elif side == "S":
        room["l_ft"] = round(float(room["l_ft"]) + d, 3)
    else:
        room["y_ft"] = round(float(room["y_ft"]) - d, 3); room["l_ft"] = round(float(room["l_ft"]) + d, 3)
    # the terrace minus the strip, as rectangles (pieces beside the strip keep the terrace's name)
    pieces = []
    if side in ("E", "W"):
        if dy0 < y0 - EPS:
            pieces.append((dx0, dy0, dx1, y0))
        if dy1 > y1 + EPS:
            pieces.append((dx0, y1, dx1, dy1))
        mid = (x1 + d, y0, dx1, y1) if side == "E" else (dx0, y0, x0 - d, y1)
    else:
        if dx0 < x0 - EPS:
            pieces.append((dx0, dy0, x0, dy1))
        if dx1 > x1 + EPS:
            pieces.append((x1, dy0, dx1, dy1))
        mid = (x0, y1 + d, x1, dy1) if side == "S" else (x0, dy0, x1, y0 - d)
    if (mid[2] - mid[0]) > EPS and (mid[3] - mid[1]) > EPS:
        pieces.append(mid)
    idx = rooms.index(deck)
    rooms.pop(idx)
    for k, pc in enumerate(pieces):
        q = copy.deepcopy(deck)
        q.update(id=deck["id"] if k == 0 else f"{deck['id']}_{k + 1}", x_ft=round(pc[0], 3), y_ft=round(pc[1], 3),
                 w_ft=round(pc[2] - pc[0], 3), l_ft=round(pc[3] - pc[1], 3))
        if k > 0:
            q.pop("door_from", None)
        rooms.insert(idx + k, q)
    # anything that opened from a removed piece opens from the room now
    ids = {q["id"] for q in rooms}
    for q in rooms:
        if q.get("door_from") and q["door_from"] not in ids and q["door_from"].startswith(deck["id"]):
            q["door_from"] = rid
    changes = [(_nice(room), before_room, _dims(room), "grow"), (_nice(deck), before_deck, "smaller", "shrink")]
    return new, changes, _nice(deck)


# ----------------------------------------------------------------------------------------------
# operations -> options
# ----------------------------------------------------------------------------------------------
def _option(oid, label, lay, result=None) -> Dict[str, Any]:
    return {"id": oid, "label": label, "verified": True, "result": result or "checked: valid design",
            "layout": lay}


def resize_options(layout, lv, room, grow_ft: Optional[float] = None, target_area: Optional[float] = None,
                   shrink: bool = False, max_options: int = 3) -> Dict[str, Any]:
    name = _nice(room)
    old_a = _area(room)
    opts: List[Dict[str, Any]] = []
    steps = [grow_ft] if grow_ft else [2.0, 1.5, 3.0, 1.0]
    tried = set()
    for d in steps:
        for side in ("E", "W", "S", "N"):
            dd = -d if shrink else d
            r = _shift_wall(layout, lv, room["id"], side, dd)
            if r is None:
                continue
            new, changes = r
            nr = _room(new, lv, room["id"])
            if target_area and not shrink and _area(nr) + 1e-6 < target_area:
                continue
            others = [c for c in changes if c[0] != name]
            key = tuple(sorted(c[0] + c[3] for c in others))
            if key in tried:
                continue
            lay = reanalyse(new)
            if not lay["success"]:
                continue
            tried.add(key)
            # the neighbours across the moved wall give (or get) the space; rooms beside this one move with it
            across = [c for c in others if c[3] == ("grow" if shrink else "shrink")]
            along = [c for c in others if c[3] != ("grow" if shrink else "shrink")]
            verb = "Give" if shrink else "Take"
            prep = "to" if shrink else "from"
            detail = f"{name} {_dims(room)} -> {_dims(nr)}; " + ", ".join(f"{n} {a} -> {b}" for n, a, b, _ in across)
            if along:
                detail += "; moves with it: " + ", ".join(f"{n} {a} -> {b}" for n, a, b, _ in along)
            whom = " and ".join(sorted(set(c[0] for c in across)))
            lead = f"{verb} {abs(dd):g} ft {prep} {whom}" if whom else f"Move one wall by {abs(dd):g} ft"
            opts.append(_option(f"neighbour_{len(opts) + 1}", f"{lead} - same layout ({detail.replace('; ;', ';')})", lay,
                                f"checked: valid design, {name} {_area(nr):.0f} sq ft (was {old_a:.0f})"))
            if len(opts) >= max_options:
                break
        if len(opts) >= max_options:
            break
    # upper floors: grow over the open terrace beside the room where there are rooms below to carry it
    if not shrink and len(opts) < max_options:
        for d in steps:
            for side in ("E", "W", "S", "N"):
                r = _extend_into_deck(layout, lv, room["id"], side, d)
                if r is None:
                    continue
                new, changes, deck_name = r
                nr = _room(new, lv, room["id"])
                if target_area and _area(nr) + 1e-6 < target_area:
                    continue
                if ("deck", deck_name) in tried:
                    continue
                lay = reanalyse(new)
                if not lay["success"]:
                    continue
                tried.add(("deck", deck_name))
                opts.append(_option(f"terrace_{len(opts) + 1}",
                                    f"Extend {name} {d:g} ft onto the {deck_name} - same layout ({name} {_dims(room)} -> "
                                    f"{_dims(nr)}; there are rooms below to carry it, the {deck_name} keeps the rest)",
                                    lay, f"checked: valid design, {name} {_area(nr):.0f} sq ft (was {old_a:.0f})"))
                break
            if len(opts) >= max_options or any(o["id"].startswith("terrace_") for o in opts):
                break
    # redesign option: another valid layout where this room is bigger (other rooms move)
    want = target_area or (old_a * (0.92 if shrink else 1.08))
    nm = str(room["name"]).upper()

    def accept(cand):
        for f in cand["floors"]:
            if int(f.get("level", 0)) != lv:
                continue
            for r in f["rooms"]:
                if str(r["name"]).upper() == nm:
                    return (_area(r) <= want + 1e-6) if shrink else (_area(r) >= want - 1e-6)
        return False
    try:
        red = _redesign(layout, accept)
    except Exception:
        red = None
    note = ""
    if red is None:
        note = (f" No other valid layout of this brief has a {'smaller' if shrink else 'bigger'} {name}, so a full "
                f"redesign would not help.")
    if red is not None:
        nr = next((r for f in red["floors"] if int(f.get("level", 0)) == lv for r in f["rooms"]
                   if str(r["name"]).upper() == nm), None)
        if nr is not None:
            opts.append(_option("redesign", f"Redesign the whole floor plan with a {'smaller' if shrink else 'bigger'} "
                                            f"{name} ({_dims(nr)}, {_area(nr):.0f} sq ft) - rooms move", red,
                                f"checked: valid new layout, {name} {_area(nr):.0f} sq ft"))
    q = {"id": "resize", "question": f"To make {name} ({_dims(room)}, {_floor_name(lv)}) "
                                     f"{'smaller' if shrink else 'bigger'}, how should I do it?",
         "options": opts}
    if opts and note:
        q["question"] += note
    if not opts:
        q["question"] = (f"I could not make {name} {'smaller' if shrink else 'bigger'}: no neighbouring room "
                         f"{'can take' if shrink else 'or terrace with rooms below can give'} the space and no other "
                         f"valid layout does it. You can ask for a new layout of the brief instead.")
    return {"status": "NEEDS_USER_CHOICE", "questions": [q]}


def _redesign(layout, accept: Optional[Callable] = None, prog: Optional[ps.Programme] = None,
              exclude_current: bool = True, like: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """Another valid plan of the brief; with `like`, the one that stays closest to that plan."""
    prog = prog or programme_of(layout)
    sig = (layout.get("variant") or {}).get("signature")
    r = ps.solve(str(layout.get("brief") or ""), float(layout["plot_width_ft"]), float(layout["plot_length_ft"]),
                 prog.storeys, str(layout.get("authority") or "LDA"), style=str(layout.get("style") or "modern"),
                 max_evals=60, prog_override=prog, budget_s=14.0 if like else None, explore_alternatives=False,
                 site_req=layout.get("site_constraints"), verify_options=False,
                 exclude_signatures=[sig] if (sig and exclude_current) else None, accept=accept,
                 **({"keep_pool": True} if like else {}))
    if not r.get("success"):
        return None
    if like:
        from generation.variety import likeness
        pool = [lay for _, lay in (r.pop("_pool", None) or []) if lay.get("floors")]
        best = max(pool, key=lambda q: likeness(like, q), default=None)
        if best is not None and likeness(like, best) > likeness(like, r) + 0.05:
            r = dict({k: v for k, v in r.items() if k not in best}, **best)
    for k in ("authority_switched", "stair_kind"):
        if layout.get(k):
            r[k] = layout[k]
    return r


_PROG_FLAG = {"dirty_kitchen": "dirty_kitchen", "drawing": "drawing", "study": "study", "dining": "dining",
              "laundry": "laundry", "prayer": "prayer", "gym": "gym", "store": "store", "powder": "powder"}


def _prog_without(prog: ps.Programme, room) -> ps.Programme:
    import dataclasses
    t = str(room.get("type", "")).lower()
    nm = str(room.get("name", "")).upper()
    for key, flag in _PROG_FLAG.items():
        if key in t or key.replace("_", " ").upper() in nm:
            return dataclasses.replace(prog, **{flag: False})
    return prog


def merge_room(layout, lv, room, into: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Remove `room`; a neighbour that forms a rectangle with it takes its area (same layout)."""
    name = _nice(room)
    f = _floor(layout, lv)
    rx0, ry0, rx1, ry1 = _rect(room)
    cands = []
    for k in f["rooms"]:
        if k is room or not _enclosed(k) or str(k.get("category")) == "stair":
            continue
        kx0, ky0, kx1, ky1 = _rect(k)
        same_x = abs(kx0 - rx0) < EPS and abs(kx1 - rx1) < EPS and (abs(ky1 - ry0) < EPS or abs(ky0 - ry1) < EPS)
        same_y = abs(ky0 - ry0) < EPS and abs(ky1 - ry1) < EPS and (abs(kx1 - rx0) < EPS or abs(kx0 - rx1) < EPS)
        if same_x or same_y:
            cands.append(k)
    if into is not None:
        cands = [k for k in cands if k["id"] == into["id"]] + [k for k in cands if k["id"] != into["id"]]
    prog2 = _prog_without(programme_of(layout), room)
    opts, why = [], []
    for k in cands:
        new = copy.deepcopy(layout)
        nf = _floor(new, lv)
        kk = next(r for r in nf["rooms"] if r["id"] == k["id"])
        x0, y0 = min(_rect(kk)[0], rx0), min(_rect(kk)[1], ry0)
        x1, y1 = max(_rect(kk)[2], rx1), max(_rect(kk)[3], ry1)
        before = _dims(kk)
        kk.update(x_ft=round(x0, 3), y_ft=round(y0, 3), w_ft=round(x1 - x0, 3), l_ft=round(y1 - y0, 3))
        nf["rooms"] = [r for r in nf["rooms"] if r["id"] != room["id"]]
        for r in nf["rooms"]:
            if r.get("door_from") == room["id"]:
                r["door_from"] = room.get("door_from") if r["id"] == kk["id"] else kk["id"]
            if room["id"] in (r.get("arch_to") or []):
                r["arch_to"] = [a for a in r["arch_to"] if a != room["id"]]
        lay = reanalyse(new, prog2)
        if lay["success"]:
            opts.append(_option(f"merge_{k['id']}", f"Remove {name}; {_nice(k)} takes its area ({before} -> "
                                                    f"{_dims(kk)}) - same layout", lay,
                                f"checked: valid design, {_nice(k)} {_area(kk):.0f} sq ft"))
        else:
            why.append(f"{_nice(k)} taking the area: " + "; ".join(_errors(lay, 2)))
    if opts and (into is None or opts[0]["id"] == f"merge_{into['id']}"):
        return {"status": "APPLIED", "layout": opts[0]["layout"], "summary": opts[0]["label"],
                "result": opts[0]["result"]}
    red = _redesign(layout, prog=prog2, exclude_current=False)
    if red is not None:
        opts.append(_option("redesign", f"Redesign the floor plan without the {name} (rooms move)", red))
    reason = ("no neighbouring room forms a clean rectangle with it" if not cands else "; ".join(why[:2]))
    return {"status": "NEEDS_USER_CHOICE",
            "questions": [{"id": "merge", "question": f"I cannot remove the {name} in the same layout: {reason}. "
                                                      f"What should I do?", "options": opts}]}


def open_kitchen(layout, lv, kitchen) -> Dict[str, Any]:
    f = _floor(layout, lv)
    best, blen = None, 0.0
    kx0, ky0, kx1, ky1 = _rect(kitchen)
    for r in f["rooms"]:
        if r is kitchen or str(r.get("category")) not in ("lounge", "dining", "drawing"):
            continue
        x0, y0, x1, y1 = _rect(r)
        if abs(x1 - kx0) < EPS or abs(x0 - kx1) < EPS:
            ln = _ov(y0, y1, ky0, ky1)
        elif abs(y1 - ky0) < EPS or abs(y0 - ky1) < EPS:
            ln = _ov(x0, x1, kx0, kx1)
        else:
            ln = 0.0
        if ln > blen:
            best, blen = r, ln
    if best is None or blen < 4.0:
        return {"status": "NEEDS_USER_CHOICE", "questions": [{
            "id": "open_kitchen", "question": f"The kitchen does not share a wall of at least 4 ft with the lounge or "
                                              f"dining on the {_floor_name(lv)}, so it cannot be opened in this layout.",
            "options": []}]}
    lay = None
    # widest opening first; narrower ones keep more wall for the counters
    for width in sorted({round(blen - 1.5, 1), 8.0, 6.0, 5.0}, reverse=True):
        if width > blen - 1.5 + 1e-6 or width < 4.0:
            continue
        new = copy.deepcopy(layout)
        k = _room(new, lv, kitchen["id"])
        k["open_plan"] = float(width)
        k["arch_to"] = list(set((k.get("arch_to") or []) + [best["id"]]))
        if k.get("door_from") == best["id"]:
            k["door_from"] = None
        k["name"] = "OPEN KITCHEN" if "DIRTY" not in str(k["name"]).upper() else k["name"]
        lay = reanalyse(new)
        if lay["success"]:
            return {"status": "APPLIED", "layout": lay,
                    "summary": f"Kitchen opened to the {_nice(best)} with a {width:g} ft wide opening - same layout",
                    "result": "checked: valid design"}
    opts = []
    for dk in [r for r in f["rooms"] if "DIRTY" in str(r.get("name", "")).upper()]:
        m = merge_room(layout, lv, dk, into=kitchen)
        if m["status"] == "APPLIED":
            bigger = m["layout"]
            kk = next((r for r in _floor(bigger, lv)["rooms"] if r["id"] == kitchen["id"]), None)
            if kk is not None:
                r2 = open_kitchen(bigger, lv, kk)
                if r2["status"] == "APPLIED":
                    opts.append(_option("merge_and_open", f"Remove the {_nice(dk)} so the kitchen is bigger, then open "
                                                          f"it to the {_nice(best)} - same layout", r2["layout"]))
    return {"status": "NEEDS_USER_CHOICE", "questions": [{
        "id": "open_kitchen", "question": "The kitchen is too small to open in this layout: " +
                                          "; ".join(_errors(lay) if lay else []) + ".", "options": opts}]}


def swap_rooms(layout, lv_a, a, lv_b, b) -> Dict[str, Any]:
    if lv_a != lv_b:
        return {"status": "NEEDS_USER_CHOICE", "questions": [{
            "id": "swap", "question": f"{_nice(a)} and {_nice(b)} are on different floors; I can only swap rooms on the "
                                      f"same floor in place.", "options": []}]}
    new = copy.deepcopy(layout)
    ra, rb = _room(new, lv_a, a["id"]), _room(new, lv_b, b["id"])
    for key in ("name", "type"):
        ra[key], rb[key] = rb[key], ra[key]
    lay = reanalyse(new)
    label = (f"Swap {_nice(a)} ({_dims(a)}) and {_nice(b)} ({_dims(b)}): each keeps its size and place, "
             f"the uses swap")
    if lay["success"]:
        return {"status": "APPLIED", "layout": lay, "summary": label, "result": "checked: valid design"}
    # explain, and offer a redesign that puts them the other way round
    ax, ay = (_rect(a)[0] + _rect(a)[2]) / 2, (_rect(a)[1] + _rect(a)[3]) / 2
    bx, by = (_rect(b)[0] + _rect(b)[2]) / 2, (_rect(b)[1] + _rect(b)[3]) / 2
    na, nb = str(a["name"]).upper(), str(b["name"]).upper()
    ta, tb = str(a.get("category")), str(b.get("category"))

    def near(cand, cat, cx, cy):
        for f in cand["floors"]:
            if int(f.get("level", 0)) != lv_a:
                continue
            for r in f["rooms"]:
                if str(r.get("category")) == cat:
                    x0, y0, x1, y1 = _rect(r)
                    if x0 - 2 <= cx <= x1 + 2 and y0 - 2 <= cy <= y1 + 2:
                        return True
        return False
    red = None
    try:
        red = _redesign(layout, lambda c: near(c, ta, bx, by))
    except Exception:
        red = None
    opts = []
    if red is not None:
        opts.append(_option("redesign", f"Redesign the floor plan with the {_nice(a)} where the {_nice(b)} is now "
                                        f"(sizes change, rooms move)", red))
    tail = ". What should I do?" if opts else (f". No other valid layout of this brief puts the {_nice(a)} where the "
                                                f"{_nice(b)} is, so I have kept the current plan.")
    return {"status": "NEEDS_USER_CHOICE", "questions": [{
        "id": "swap", "question": "Swapping in place does not give a valid plan: " + "; ".join(_errors(lay)) + tail,
        "options": opts}]}


def redesign(layout, variant_index: int = 0) -> Dict[str, Any]:
    red = _redesign(layout)
    if red is None:
        return {"status": "NEEDS_USER_CHOICE", "questions": [{
            "id": "redesign", "question": "There is no other valid layout for this brief on this plot.", "options": []}]}
    return {"status": "APPLIED", "layout": red, "summary": "Completely new layout for the same brief",
            "result": "checked: valid design"}


# ----------------------------------------------------------------------------------------------
# society / authority switch: "same layout but apply CDA setbacks"
# ----------------------------------------------------------------------------------------------
_AUTH_WORD = (r"\b(dha|bahria|lda|cda|rda|sbca|pda|qda|ict|lahore|islamabad|rawalpindi|karachi|peshawar|quetta|"
              r"society|societies|authority)\b")
_AUTH_VERB = (r"\b(appl(?:y|ied|ying)|use|change|switch|follow|convert|move|shift|as per|according to|set ?backs?|rules?|"
              r"bylaws?|byelaws?|regulations?|instead|for)\b")
_AUTH_NAMES = {"DHA_LAHORE": "DHA Lahore", "DHA_ISB_RWP": "DHA Islamabad / Rawalpindi", "DHA_KARACHI": "DHA Karachi",
               "DHA_PESHAWAR": "DHA Peshawar", "DHA_MULTAN": "DHA Multan", "DHA_GUJRANWALA": "DHA Gujranwala",
               "DHA_QUETTA": "DHA Quetta", "FDA": "FDA (Faisalabad)", "BAHRIA_RWP_ISB": "Bahria Town (Rawalpindi / Islamabad)",
               "LDA": "LDA (Lahore)", "CDA": "CDA (Islamabad)", "RDA": "RDA (Rawalpindi)", "SBCA": "SBCA (Karachi)",
               "PDA": "PDA (Peshawar)", "QDA": "QDA (Quetta)"}


def authority_request(message: str) -> Optional[str]:
    """The authority code a change request asks for ("apply CDA setbacks", "same layout for DHA Lahore"), or None."""
    m = (message or "").lower()
    if not re.search(_AUTH_WORD, m) or not re.search(_AUTH_VERB, m):
        return None
    if re.search(r"\b(society|societies|authority)\b", m) and not re.search(
            r"\b(dha|bahria|lda|cda|rda|sbca|pda|qda|ict|lahore|islamabad|rawalpindi|karachi|peshawar|quetta)\b", m):
        return None
    from generation.rag.hybrid_rag import resolve_authority_and_city
    # "switch from LDA to CDA", "CDA instead of LDA": the society he leaves is not the one he wants
    places = r"(?:dha|bahria|lda|cda|rda|sbca|pda|qda|ict|lahore|islamabad|rawalpindi|karachi|peshawar|quetta)"
    left = re.sub(r"\b(?:from|instead\s+of|not|rather\s+than|replace)\s+(?:the\s+)?" + places + r"(?:\s+(?:town\s+)?(?:lahore|islamabad|rawalpindi|karachi|peshawar))?\b", " ", m)
    if re.search(r"\b" + places + r"\b", left):
        m = left
    code, _city = resolve_authority_and_city(m)
    return code


def society_unnamed(message: str) -> bool:
    """"Apply another society's rules" without saying which."""
    m = (message or "").lower()
    return bool(re.search(r"\b(?:another|other|different|new|change|switch|dusri|doosri)\b[^.]{0,25}\b(?:society|societies|authority)\b"
                          r"|\b(?:society|authority)\b[^.]{0,12}\b(?:change|switch|badal\w*)\b", m)) and authority_request(message) is None


def _auth_name(code: str) -> str:
    return _AUTH_NAMES.get(str(code), str(code))


def _sb_text(b: Dict[str, Any]) -> str:
    side = f"side {b['side']:g} ft" + (" (one side)" if b.get("one_side") and b["side"] > 0 else "")
    if b["side"] <= 0:
        side = "no side setback"
    return f"front {b['front']:g} ft, rear {b['rear']:g} ft, {side}"


_PLACE_WORDS = (r"(?:in|at|of|for|under|from|by)?\s*\b(?:dha\s*(?:phase\s*[-\w]*)?\s*(?:lahore|islamabad|rawalpindi|isb|rwp|pindi|peshawar|karachi|multan|gujranwala|quetta)?|"
                r"bahria\s*(?:town)?\s*(?:lahore|islamabad|rawalpindi|pindi|karachi)?|lda\s*(?:lahore)?|cda\s*(?:islamabad)?|rda\s*(?:rawalpindi)?|pda\s*(?:peshawar)?|qda\s*(?:quetta)?|"
                r"defence\s*lahore|lahore|islamabad|rawalpindi|pindi|peshawar|quetta|karachi|faisalabad|sbca|kda|fda)\b(?:\s*(?:rules?|bylaws?|society))?")
_AUTH_PLACE = {"LDA": "LDA Lahore", "CDA": "CDA Islamabad", "RDA": "RDA Rawalpindi", "DHA_LAHORE": "DHA Lahore",
               "DHA_ISB_RWP": "DHA Islamabad", "BAHRIA_RWP_ISB": "Bahria Town Rawalpindi",
               "PDA": "PDA Peshawar", "DHA_PESHAWAR": "DHA Peshawar", "QDA": "QDA Quetta",
               "SBCA": "KDA Karachi", "DHA_KARACHI": "DHA Karachi", "FDA": "FDA Faisalabad", "DHA_MULTAN": "DHA Multan",
               "DHA_GUJRANWALA": "DHA Gujranwala", "DHA_QUETTA": "DHA Quetta"}


def brief_for(brief: str, auth: str) -> str:
    """The brief with its society replaced: the old name in it would otherwise pick the old society's rules again."""
    t = re.sub(_PLACE_WORDS, " ", brief or "", flags=re.I)
    t = re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", t)).strip(" ,.;")
    return f"{t}, {_AUTH_PLACE.get(str(auth).upper(), _auth_name(auth))}"


def _rule_text(b: Dict[str, Any], site) -> str:
    out = _sb_text(b) + f", at most {site.coverage_pct:g} % ground coverage"
    return out + (f", {int(site.max_storeys)} storeys" if site.max_storeys else "")


def _broken_by(layout: Dict[str, Any], b: Dict[str, Any]) -> List[str]:
    """The rooms and strips of this plan that stand in the new society's setbacks, in plain words."""
    W, L = float(layout["plot_width_ft"]), float(layout["plot_length_ft"])
    m = ps.measure_site(layout)
    out: List[str] = []
    if not m:
        return out
    gf = _floor(layout, 0)["rooms"]
    built = [r for r in gf if _enclosed(r) or "PORCH" in str(r.get("name", "")).upper()]

    def names(test):
        return ", ".join(sorted({_nice(r) for r in built if test(_rect(r))})[:4])
    if m["front"] + 0.3 < b["front"]:
        out.append(f"the front needs {b['front']:g} ft and has {m['front']:g} ft ({names(lambda q: q[1] < b['front'] - 0.05)} would stand in it)")
    if m["rear"] + 0.3 < b["rear"]:
        out.append(f"the back needs {b['rear']:g} ft and has {m['rear']:g} ft ({names(lambda q: q[3] > L - b['rear'] + 0.05)} would stand in it)")
    if b["side"] > 0.1:
        if b.get("one_side"):
            if max(m["left"], m["right"]) + 0.3 < b["side"]:
                out.append(f"one side needs {b['side']:g} ft and the wider one has {max(m['left'], m['right']):g} ft")
        else:
            for k, t in (("left", lambda q: q[0] < b["side"] - 0.05), ("right", lambda q: q[2] > W - b["side"] + 0.05)):
                if m[k] + 0.3 < b["side"]:
                    out.append(f"the {k} side needs {b['side']:g} ft and has {m[k]:g} ft ({names(t)} would stand in it)")
    return out


def change_authority(layout: Dict[str, Any], new_auth: str) -> Dict[str, Any]:
    """Keep the plan and check it against another society's rules. Same rules: said so. Plan still legal: kept.
    Otherwise the client is told what breaks and chooses; nothing moves without an answer."""
    old_auth = str(layout.get("authority") or "LDA")
    W, L = float(layout["plot_width_ft"]), float(layout["plot_length_ft"])
    prog = programme_of(layout)
    brief = str(layout.get("brief") or "")
    site_req = layout.get("site_constraints")
    b_old, b_new = brief_for(brief, old_auth), brief_for(brief, new_auth)
    so = ps.make_site(W, L, old_auth, b_old, prog.storeys)
    sn = ps.make_site(W, L, new_auth, b_new, prog.storeys)
    bo, bn = so.bylaw, sn.bylaw
    o_name, n_name = _auth_name(old_auth), _auth_name(new_auth)
    if str(new_auth).upper() == old_auth.upper():
        return {"status": "NEEDS_USER_CHOICE", "questions": [{
            "id": "same_authority", "question": f"This design already follows {n_name} ({_rule_text(bn, sn)}). "
            "Which society should it follow instead?", "options": []}]}
    same = all(abs(float(bo[k]) - float(bn[k])) < 0.05 for k in ("front", "rear", "side")) and \
        bool(bo.get("one_side")) == bool(bn.get("one_side"))
    cand = copy.deepcopy(layout)
    cand.update(authority=new_auth, brief=b_new, authority_switched=new_auth,
                front_setback_ft=bn["front"], rear_setback_ft=bn["rear"], side_setback_ft=bn["side"])
    checked = reanalyse(cand, prog)
    checked["authority_switched"] = new_auth
    plot = f"{W:g} x {L:g} ft"
    broken = _broken_by(layout, bn)
    if not broken and not checked.get("success"):
        # the new society asks for less than this house already leaves open (one side strip instead of two, a smaller front):
        # the house stays where it stands, its real distances are the client's own setbacks now
        m = ps.measure_site(layout)
        keep = copy.deepcopy(cand)
        sc = copy.deepcopy(site_req or {})
        sc["setbacks"] = {k: max(float(m.get(k) or 0.0), 0.0) for k in ("front", "rear", "left", "right")}
        keep["site_constraints"] = sc
        keep["side_setback_ft"] = 0.0                    # a client's own site is measured, never re-fitted to the strip width
        again = reanalyse(keep, prog)
        again["authority_switched"] = new_auth
        if again.get("success"):
            checked = again
    if checked.get("success") and not broken:
        more = []
        if abs(so.coverage_pct - sn.coverage_pct) >= 0.05:
            more.append(f"{sn.coverage_pct:g} % ground coverage ({o_name} {so.coverage_pct:g} %)")
        if sn.max_storeys and so.max_storeys != sn.max_storeys:
            more.append(f"{int(sn.max_storeys)} storeys" + (f" ({o_name} {int(so.max_storeys)})" if so.max_storeys else ""))
        diff = f" One thing differs: {n_name} allows {' and '.join(more)}; this design is inside that." if more else ""
        if same:
            summary = (f"{o_name} and {n_name} have the same setbacks for a {plot} plot ({_sb_text(bn)}), "
                       f"so the layout stays the same; it is now checked against {n_name}." + diff)
        else:
            summary = (f"Same layout kept: it already meets {n_name} setbacks ({_sb_text(bn)}; "
                       f"{o_name} was {_sb_text(bo)})." + diff)
        return {"status": "APPLIED", "layout": checked, "summary": summary,
                "result": f"checked against {n_name}: valid design", "same_setbacks": same}
    why = broken or _errors(checked)
    opts: List[Dict[str, Any]] = []
    # the client's own larger setbacks stay; only the old society's figures go
    red = _redesign(cand, prog=prog, exclude_current=False, like=layout)
    if red is not None:
        red.update(authority_switched=new_auth)
        opts.append(_option("move_rooms", f"Move the rooms to fit {n_name}: {_plan_change(layout, red)}", red))
    if prog.beds_total > 1 and red is None:
        import dataclasses
        less = dataclasses.replace(prog, beds_total=prog.beds_total - 1, beds_pinned=False, beds_per_level={})
        r2 = _redesign(cand, prog=less, exclude_current=False, like=layout)
        if r2 is not None:
            r2.update(authority_switched=new_auth)
            opts.append(_option("one_bed_less", f"Fit {n_name} with {less.beds_total} bedrooms instead of {prog.beds_total}", r2))
    if not opts:
        # nothing one bedroom away fits: the smallest changes that do (no porch, another storey, no drawing room)
        for i, a in enumerate(ps._feasible_alternatives(b_new, W, L, new_auth, prog, str(layout.get("style") or "modern"), site_req)[:2]):
            try:
                pa = ps.Programme(**a["program"])
            except TypeError:
                continue
            ra = _redesign(dict(cand, site_constraints=a.get("site_constraints") or site_req), prog=pa, exclude_current=False, like=layout)
            if ra is not None:
                ra.update(authority_switched=new_auth)
                opts.append(_option(f"alt_{i + 1}", f"Fit {n_name}: {a['change'][:1].lower()}{a['change'][1:]}", ra))
    if opts:
        opts.append(_option("keep_old", f"Keep this layout and stay with {o_name}", copy.deepcopy(layout), "nothing changes"))
    text = (f"{n_name} rules for a {plot} plot are {_rule_text(bn, sn)}; {o_name} was {_sb_text(bo)}. "
            f"This layout breaks them: {'; '.join(why[:3])}. ")
    if not opts:
        return {"status": "NEEDS_USER_CHOICE", "questions": [{
            "id": "authority_no_fit", "question": text + f"The brief does not fit {n_name} on this plot as it is, so the design "
            f"stays with {o_name}. You can remove a room or add a storey and ask again.", "options": []}]}
    return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "authority_breaks_layout", "question": text + "What should I do?",
                                                          "options": opts}]}


def _plan_change(old: Dict[str, Any], new: Dict[str, Any]) -> str:
    a, b = ps.measure_site(old), ps.measure_site(new)
    from generation.variety import likeness
    k = likeness(old, new)
    how = "almost the same plan" if k > 0.75 else "a similar plan" if k > 0.45 else "a new arrangement of the same rooms"
    return (f"{how}, house {b['house_w']:g} x {b['house_d']:g} ft (now {a['house_w']:g} x {a['house_d']:g} ft)"
            if a and b else how)


# ----------------------------------------------------------------------------------------------
# changes to what the house contains: "add a study", "one more bedroom", "front setback 15 ft", "2 bikes", "round stairs"
# ----------------------------------------------------------------------------------------------
_ADD = r"\b(add|include|need|want|also|give|put|make|provide|chahiye|chahie|lagao|daal)\b"
_ADDABLE = [("study", r"\bstudy|home office"), ("prayer", r"prayer|namaz"), ("laundry", r"laundry"), ("gym", r"\bgym\b"),
            ("store", r"\bstore\b(?!y)|storage"), ("powder", r"powder|guest (?:bath|toilet|washroom)"), ("dining", r"\bdining"),
            ("dirty_kitchen", r"dirty kitchen|mess kitchen"), ("servant", r"servant"), ("drawing", r"drawing room|baithak")]
_ADD_NAME = {"study": "a study", "prayer": "a prayer room", "laundry": "a laundry", "gym": "a gym", "store": "a store",
             "powder": "a powder room", "dining": "a dining area", "dirty_kitchen": "a dirty kitchen",
             "servant": "a servant quarter", "drawing": "a drawing room"}


def programme_change(layout: Dict[str, Any], message: str) -> Optional[Dict[str, Any]]:
    """The room list / parking / stair / setbacks after the message, or None when it asks for none of these."""
    import dataclasses
    from generation.feasibility_engine import requested_bikes
    from generation.site_planner import merge_constraints, parse_site_constraints
    from generation.stairs import KINDS, wanted as stair_wanted
    m = " " + (message or "").lower() + " "
    prog = programme_of(layout)
    ch: Dict[str, Any] = {}
    said: List[str] = []
    site_req, stair = None, None
    drop = re.search(_REMOVE, m)
    add = re.search(_ADD, m) and not drop
    if add:
        for flag, pat in _ADDABLE:
            if re.search(pat, m) and not getattr(prog, flag):
                ch[flag] = True
                if flag == "servant":
                    ch["servant_bath"] = True
                said.append(f"{_ADD_NAME[flag]} added")
    W2 = {"one": 1, "a": 1, "an": 1, "another": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
    num = r"(\d{1,2}|one|two|three|four|five|six|a|an|another)"
    mb = re.search(r"\b" + num + r"\s+(?:more|extra|additional)\s+bed\s*rooms?|(?:add|extra)\s+" + num + r"?\s*(?:more\s+)?bed\s*rooms?", m)
    if mb and not drop:
        w = mb.group(1) or mb.group(2) or "one"
        k = int(w) if w.isdigit() else W2[w]
        ch.update(beds_total=prog.beds_total + k, beds_pinned=False, beds_per_level={})
        said.append(f"{prog.beds_total + k} bedrooms instead of {prog.beds_total}")
    else:
        mt = re.search(r"\b(\d{1,2}|one|two|three|four|five|six)\s*bed\s*rooms?\s*(?:instead|only|total|in total)?|bed\s*rooms?\s*(?:to|=)\s*(\d)", m)
        if mt and re.search(r"\b(make|change|only|instead|reduce|total|want|need|to)\b", m):
            w = mt.group(1) or mt.group(2)
            k = int(w) if w.isdigit() else W2[w]
            if k != prog.beds_total and k >= 1:
                ch.update(beds_total=k, beds_pinned=False, beds_per_level={})
                said.append(f"{k} bedrooms instead of {prog.beds_total}")
    mc = re.search(r"\b(no|without|\d|one|single|two|double|three|triple|do|teen)\s*[- ]?(?:cars?|gaa?ri|gaa?riyon)\b", m)
    if mc:
        k = {"no": 0, "without": 0, "one": 1, "single": 1, "two": 2, "double": 2, "do": 2, "three": 3, "triple": 3, "teen": 3}.get(mc.group(1))
        k = int(mc.group(1)) if k is None else k
        if k != prog.cars:
            ch["cars"] = k
            said.append(f"porch for {k} car{'s' if k != 1 else ''}" if k else "no car porch")
    if re.search(r"bikes?\b|motor\s*cycles?", m):
        k = 0 if drop or re.search(r"\bno\s+(motor)?", m) and not requested_bikes(m) else requested_bikes(m)
        if k != prog.bikes:
            ch["bikes"] = k
            said.append(f"parking for {k} motorbike{'s' if k != 1 else ''}" if k else "no motorbike parking")
    if re.search(r"stair", m):
        stair = stair_wanted(m)
        if stair:
            ch["round_stair"] = stair == "round"
            said.append(KINDS[stair].lower())
    if re.search(r"set\s*-?back|lawn|open space", m):
        c = parse_site_constraints(message, float(layout["plot_width_ft"]), float(layout["plot_length_ft"]))
        patch = {k: c[k] for k in ("front_lawn_ft", "rear_lawn_ft") if c.get(k)}
        if c["setbacks"]:
            patch["setbacks"] = c["setbacks"]
        if patch:
            site_req = merge_constraints(layout.get("site_constraints") or {}, patch)
            said += [u for u in c["understood"] if "setback" in u or "lawn" in u]
    if not said:
        return None
    return {"prog": dataclasses.replace(prog, **ch), "site_req": site_req, "stair": stair, "said": said}


def style_request(message: str, layout: Dict[str, Any]) -> Optional[str]:
    """The house style a message asks for ("make it spanish"), when it asks for nothing else."""
    from generation.brief_parser import _STYLES
    m = (message or "").lower()
    if not re.search(r"\b(style|look|front|elevation|facade|make it|change (it )?to|convert|bana)", m) or programme_change(layout, message):
        return None
    if re.search(r"\b(kitchen|bed\s*room|bath|lounge|drawing|porch|setback)\b", m):
        return None
    from generation.front_compose import style_named
    return style_named(m) or next((label for pat, label in _STYLES if re.search(pat, m)), None)


def apply_programme(layout: Dict[str, Any], message: str) -> Optional[Dict[str, Any]]:
    c = programme_change(layout, message)
    if c is None:
        return None
    cand = copy.deepcopy(layout)
    if c["site_req"] is not None:
        cand["site_constraints"] = c["site_req"]
        s = ps.make_site(float(layout["plot_width_ft"]), float(layout["plot_length_ft"]), str(layout.get("authority") or "LDA"),
                         str(layout.get("brief") or ""), c["prog"].storeys, site_req=c["site_req"])
        if s.questions:
            q = s.questions[0]
            return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": q["id"], "question": q["question"], "options": []}]}
    if c["stair"]:
        cand["stair_kind"] = c["stair"]
    what = "; ".join(c["said"])
    what = what[:1].upper() + what[1:]
    if c["stair"] and c["stair"] != "round" and len(c["said"]) == 1 and not programme_of(layout).round_stair:
        lay = reanalyse(cand, c["prog"])            # the stair turns differently inside its own room: nothing else moves
        lay["stair_kind"] = c["stair"]
        return {"status": "APPLIED", "layout": lay, "summary": what + " - same layout", "result": "checked: valid design"}
    red = _redesign(cand, prog=c["prog"], exclude_current=False, like=layout)
    if red is None:
        return {"status": "NEEDS_USER_CHOICE", "questions": [{
            "id": "change_no_fit", "question": f"{what}: this does not fit this plot with everything else you asked for, so nothing was "
            "changed. Tell me which room can go, or if a storey can be added.", "options": []}]}
    if c["stair"]:
        red["stair_kind"] = c["stair"]
    red["program_override"] = c["prog"].__dict__
    return {"status": "APPLIED", "layout": red, "summary": f"{what}: {_plan_change(layout, red)}", "result": "checked: valid design"}


# ----------------------------------------------------------------------------------------------
# chat message -> operation
# ----------------------------------------------------------------------------------------------
_GROW = r"\b(increase|enlarge|bigger|larger|expand|extend|widen|grow|more space|more room)\b"
_SHRINK = r"\b(decrease|reduce|smaller|shrink|less space|cut down|narrower)\b"
_REMOVE = r"\b(delete|remove|drop|eliminate|get rid of|no need of|don'?t need|do not need)\b"
_SWAP = r"\b(swap|exchange|interchange|switch)\b"
_OPEN = r"\bopen\s*(plan\s*)?kitchen\b|\bkitchen\b[^.]{0,25}\bopen\b|\bopen\s*(up\s*)?the\s*kitchen\b"
_NEW = (r"\b(new|different|another|fresh)\s+(design|layout|floor\s*plan|plan)\b|\bredesign\b|"
        r"\bchange\s+(the\s+)?(complete|whole|entire)\b|\bcompletely\s+(new|different)\b|\bstart\s+(over|again)\b")


_ROOM_WORDS = {"dirty kitchen": "DIRTY", "drawing room": "DRAWING", "dining": "DINING", "study": "STUDY",
               "servant": "SERVANT", "store": "STORE", "laundry": "LAUNDRY", "prayer": "PRAYER", "gym": "GYM",
               "powder": "POWDER", "guest room": "GUEST", "dressing": "DRESSING"}


def interpret(message: str, layout: Dict[str, Any]) -> Dict[str, Any]:
    m = (message or "").lower()
    rooms = find_rooms(layout, m)
    all_names = " | ".join(str(r["name"]).upper() for f in layout["floors"] for r in f["rooms"])
    edit_verb = re.search(_GROW, m) or re.search(_SHRINK, m) or re.search(_REMOVE, m) or re.search(_SWAP, m)
    if edit_verb:
        for word, key in _ROOM_WORDS.items():
            if re.search(r"\b" + word + r"\b", m) and key not in all_names:
                return {"op": "ask_room", "question": f"This plan has no {word}. Which room do you mean? The plan has: "
                        + ", ".join(sorted({_nice(r) for f in layout["floors"] for r in f["rooms"] if _enclosed(r)}))}
    if re.search(_NEW, m) and not rooms:
        return {"op": "redesign"}
    if re.search(_OPEN, m):
        ks = [(lv, r) for lv, r, _ in rooms if "KITCHEN" in str(r["name"]).upper() and "DIRTY" not in str(r["name"]).upper()]
        if not ks:
            ks = [(int(f.get("level", 0)), r) for f in layout["floors"] for r in f["rooms"]
                  if "KITCHEN" in str(r["name"]).upper() and "DIRTY" not in str(r["name"]).upper()]
        if ks:
            return {"op": "open", "level": ks[0][0], "room": ks[0][1]}
    if re.search(_SWAP, m) and len(rooms) >= 2:
        return {"op": "swap", "a": rooms[0], "b": rooms[1]}
    if re.search(_REMOVE, m) and rooms:
        into = rooms[1][1] if len(rooms) > 1 else None
        return {"op": "merge", "level": rooms[0][0], "room": rooms[0][1], "into": into}
    sized = re.search(r"\b(?:make|set|change|should be|want|need)\b[^.]*?(\d+(?:\.\d+)?)\s*(?:ft|')?\s*(?:x|by|\*)\s*(\d+(?:\.\d+)?)", m)
    if sized and rooms and not re.search(_GROW + "|" + _SHRINK, m):
        a_ = float(sized.group(1)) * float(sized.group(2))
        return {"op": "resize", "level": rooms[0][0], "room": rooms[0][1], "grow_ft": None, "target_area": a_,
                "shrink": a_ < _area(rooms[0][1])}
    grow, shrink = re.search(_GROW, m), re.search(_SHRINK, m)
    if (grow or shrink) and rooms:
        d = re.search(r"\bby\s*(\d+(?:\.\d+)?)\s*(?:ft|feet|foot|')", m)
        to = re.search(r"\bto\s*(\d+(?:\.\d+)?)\s*(?:ft|')?\s*(?:x|by|\*)\s*(\d+(?:\.\d+)?)", m)
        area = float(to.group(1)) * float(to.group(2)) if to else None
        shrink_ = bool(shrink) and not (grow and grow.start() < shrink.start())
        return {"op": "resize", "level": rooms[0][0], "room": rooms[0][1],
                "grow_ft": float(d.group(1)) if d else None, "target_area": area, "shrink": shrink_}
    if (grow or shrink or re.search(_REMOVE, m) or re.search(_SWAP, m)) and not rooms:
        names = sorted({_nice(r) for f in layout["floors"] for r in f["rooms"] if _enclosed(r)})
        return {"op": "ask_room", "question": "Which room do you mean? The plan has: " + ", ".join(names)}
    return {"op": None}


def corners_request(layout: Dict[str, Any], message: str) -> Optional[Dict[str, Any]]:
    """"make the corners slanted", "round front corner", "straight walls only"."""
    from generation import angle_planner
    want = angle_planner.wish(message)
    if want is None or re.search(r"\bstairs?\b", message.lower()):
        return None
    if want == "straight":
        if not angle_planner.has_cuts(layout):
            return {"status": "APPLIED", "layout": copy.deepcopy(layout), "summary": "This plan already has straight walls only", "result": "same plan"}
        lay = dict(copy.deepcopy(layout), **{k: v for k, v in _reanalyse(straight(layout)).items() if k in ("floors", "validation", "requirements_report")})
        lay["floors"], lay["angles"] = lay["floors"], None
        lay["assumptions"] = straight(layout)["assumptions"]
        return {"status": "APPLIED", "layout": lay, "summary": "All walls are straight now; the rooms keep their places", "result": "straight walls"}
    lay = angle_planner.apply(dict(straight(layout), success=True), want)
    if not angle_planner.has_cuts(lay):
        return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "corners", "options": [], "question":
                "No corner of this plan can be slanted without losing a door, a window or furniture. Ask for a new layout with slanted walls, or make a room larger first."}]}
    return {"status": "APPLIED", "layout": lay, "summary": (lay["angles"]["text"] or "Corners changed").rstrip("."), "result": "slanted corners"}


def edit(layout: Dict[str, Any], message: str) -> Dict[str, Any]:
    """`_edit`; a house with slanted corners keeps that character when a change makes a new plan of it."""
    res = _edit(layout, message)
    new = res.get("layout")
    if res.get("status") == "APPLIED" and layout.get("angles") and isinstance(new, dict) and "angles" not in new:
        from generation import angle_planner
        if not angle_planner.has_cuts(new):
            res["layout"] = angle_planner.apply(new, layout["angles"].get("mode") or "angle")
    return res


def _edit(layout: Dict[str, Any], message: str) -> Dict[str, Any]:
    """Main entry. Returns {status: APPLIED, layout, summary} | {status: NEEDS_USER_CHOICE, questions}
    | {status: NOT_AN_EDIT}."""
    from generation import brief_sense
    no = brief_sense.change_refusal(message)
    if no:
        return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "cannot", "question": no, "options": []}]}
    message = brief_sense.plain_change(message)
    low = message.lower()
    if re.search(r"\b(?:mirror|flip)\b|\bstairs?(?:case|well)?\b[^.,;]{0,20}\b(?:side|left|right)\b", low):
        to = re.search(r"\b(left|right)\b", low)
        return mirror_plan(layout, ("The stair is on the " + (to.group(1) if to else "other") + " side now") if "stair" in low else "The plan was mirrored: left and right changed places")
    if re.search(r"\b(?:more|extra|another|add|additional)\b[^.,;]{0,12}\bwindows?\b", low):
        return more_windows(layout, message)
    up = change_storeys(layout, message)
    if up is not None:
        return up
    new_auth = authority_request(message)
    if new_auth:
        return change_authority(layout, new_auth)
    if society_unnamed(message):
        now = _auth_name(str(layout.get("authority") or "LDA"))
        return {"status": "NEEDS_USER_CHOICE", "questions": [{
            "id": "which_society", "question": f"This design follows {now}. Which society's rules should I check it against? Write for example "
            "\"apply CDA rules\", \"apply DHA Lahore rules\", \"apply Bahria Town Rawalpindi rules\" or \"apply RDA rules\".", "options": []}]}
    corners = corners_request(layout, message)
    if corners is not None:
        return corners
    st = style_request(message, layout)
    if st:
        lay = copy.deepcopy(layout)
        from generation.front_compose import STYLE_RECIPES, brief_with_style
        if st in STYLE_RECIPES:
            lay["brief"], lay["brief_changed"] = brief_with_style(str(layout.get("brief") or ""), st), True
            st = STYLE_RECIPES[st].name
        lay["style"] = st
        lay.pop("front_variation", None)
        return {"status": "APPLIED", "layout": lay, "style": st, "summary": f"Front changed to {st}; the floor plan stays the same",
                "result": "same plan"}
    if not re.search(_GROW + "|" + _SHRINK, (message or "").lower()) or re.search(r"set\s*-?back|lawn", (message or "").lower()):
        done = apply_programme(layout, message)
        if done is not None:
            return done
    it = interpret(message, layout)
    op = it.get("op")
    if op is None:
        return {"status": "NOT_AN_EDIT"}
    if op == "ask_room":
        return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "which_room", "question": it["question"],
                                                              "options": []}]}
    if op == "redesign":
        return redesign(layout)
    if op == "open":
        return open_kitchen(layout, it["level"], it["room"])
    if op == "swap":
        (la, a, _), (lb, b, _) = it["a"], it["b"]
        return swap_rooms(layout, la, a, lb, b)
    if op == "merge":
        return merge_room(layout, it["level"], it["room"], it.get("into"))
    if op == "resize":
        return resize_options(layout, it["level"], it["room"], it.get("grow_ft"), it.get("target_area"),
                              it.get("shrink", False))
    return {"status": "NOT_AN_EDIT"}


def mirror_plan(layout: Dict[str, Any], what: str = "The plan was mirrored: left and right changed places") -> Dict[str, Any]:
    """The same house turned left to right ("move the stairs to the other side"). Every room keeps its size."""
    if (layout.get("site_context") or {}).get("corner") or ((layout.get("site_context") or {}).get("shape") or {}).get("polygon"):
        return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "mirror", "options": [], "question":
                "The stair stands where it does because of the side road or the shape of your plot, so this plan cannot be turned left to right. "
                "Ask for a new layout instead. Nothing was changed."}]}
    side = re.search(r"\b(left|right)\b", what)
    stair = next((r for f in layout["floors"] for r in f["rooms"] if r.get("category") == "stair"), None)
    if side and stair:
        at = "left" if float(stair["x_ft"]) + float(stair["w_ft"]) / 2 < float(layout["plot_width_ft"]) / 2 else "right"
        if "stair" in what and at == side.group(1):
            return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "mirror", "options": [], "question":
                    f"The stair is already on the {at} side, as seen from the road. Nothing was changed."}]}
    W, flip = float(layout["plot_width_ft"]), {"left": "right", "right": "left", "west": "east", "east": "west", "start": "end", "end": "start"}
    new = straight(layout)
    for f in new["floors"]:
        for r in f["rooms"]:
            r["x_ft"] = round(W - float(r["x_ft"]) - float(r["w_ft"]), 3)
            e = r.get("door_end")
            if isinstance(e, dict):
                r["door_end"] = {k: flip.get(v, v) if isinstance(v, str) else v for k, v in e.items()}
            elif isinstance(e, str):
                r["door_end"] = flip.get(e, e)
    lay = reanalyse(new)
    if not lay["success"]:
        return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "mirror", "options": [], "question":
                "Turned left to right, this plan breaks a check (" + "; ".join(_errors(lay, 1)) + "). Ask for a new layout instead. Nothing was changed."}]}
    return {"status": "APPLIED", "layout": lay, "summary": what + "; every room keeps its size", "result": "checked: valid design"}


def more_windows(layout: Dict[str, Any], message: str) -> Dict[str, Any]:
    """"more windows in bedrooms": one more window in each room named, where it has an outside wall for it."""
    want = [(lv, r) for lv, r, _ in find_rooms(layout, message.lower())] if re.search(r"\d|kitchen|lounge|drawing", message.lower()) else []
    want = want or [(int(f.get("level", 0)), r) for f in layout["floors"] for r in f["rooms"] if r.get("category") == "bedroom"]

    def count(lay, lv, rid):
        return sum(1 for w in _floor(lay, lv).get("windows") or [] if w.get("room_id") == rid)
    now, got = copy.deepcopy(layout), []
    for lv, r in want:
        have = count(now, lv, r["id"])
        new = copy.deepcopy(now)
        _room(new, lv, r["id"])["max_windows"] = have + 1
        lay = reanalyse(new)
        if lay["success"] and count(lay, lv, r["id"]) > have:
            now = lay
            got.append(_nice(r))
    if not got:
        return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "windows", "options": [], "question":
                "No room named here has a free outside wall for another window; the other walls stand against rooms or the plot line. Nothing was changed."}]}
    return {"status": "APPLIED", "layout": now, "summary": "One more window in " + ", ".join(got) + " - same layout", "result": "checked: valid design"}


def change_storeys(layout: Dict[str, Any], message: str) -> Optional[Dict[str, Any]]:
    """"make it 3 storey" / "add another floor" / "single storey": the same brief, planned again with that many storeys.
    The society's limit is checked by the solver; when it does not fit, nothing changes and the reason is given."""
    from generation import brief_sense
    m, now = " " + (message or "").lower() + " ", int(layout.get("storeys") or 2)
    said = brief_sense.storeys_named(m)
    n = said[0] if said and not re.search(r"\b(?:1st|2nd|3rd|first|second|third|ground)\s+(?:floor|storey)", m) else None
    if n is None and re.search(r"\b(?:add|one|another|extra|aik|ek)\s+(?:more\s+|another\s+|extra\s+|aur\s+)?(?:floor|storey|story|manzil)\b", m):
        n = now + 1
    if n is None or n < 1 or n == now:
        if n == now and said:
            return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "storeys", "options": [], "question":
                    f"The house already has {now} storey{'s' if now > 1 else ''}. Nothing was changed."}]}
        return None
    brief = str(layout.get("brief") or "")
    word = f"{n} storey"
    new_brief, k = re.subn(r"\b(?:\d{1,2}|single|double|triple|one|two|three|four)[\s-]*(?:storeys?|stor(?:y|ies)|manzil[ae]?)\b", word, brief, flags=re.I)
    if not k:
        new_brief = brief.rstrip(" .") + f", {word}"
    W, L = float(layout["plot_width_ft"]), float(layout["plot_length_ft"])
    r: Dict[str, Any] = {}
    if n <= 20:
        r = ps.solve(new_brief, W, L, storeys=n, authority=str(layout.get("authority") or "LDA"), style=str(layout.get("style") or "modern"),
                     site_req=layout.get("site_constraints") or None, explore_alternatives=False, verify_options=False)
    if not r.get("success"):
        why = "; ".join(str(x) for x in (r.get("problems") or [])[:2]) or "a house cannot have that many storeys"
        return {"status": "NEEDS_USER_CHOICE", "questions": [{"id": "storeys", "options": [], "question":
                f"{n} storey{'s' if n > 1 else ''} cannot be designed here: {why}. Nothing was changed."}]}
    r["brief_changed"] = True
    return {"status": "APPLIED", "layout": r, "result": "checked: valid design",
            "summary": f"{n} storey{'s' if n > 1 else ''} instead of {now}: {_plan_change(layout, r)}"}


def changes_requirements(layout: Dict[str, Any], brief: str, message: str, floors: int) -> bool:
    """Does the message add or remove anything the brief reader knows? (the last way a change can be carried out)"""
    import dataclasses
    from generation.brief_parser import apply_message_to_requirements, parse_brief
    W, L = float(layout["plot_width_ft"]), float(layout["plot_length_ft"])
    was = parse_brief(brief, plot_w=W, plot_l=L, floors=floors)
    now = apply_message_to_requirements(copy.deepcopy(was), message, int(was.get("bedrooms") or 0), int(was.get("bathrooms") or 0), floors)
    a, b = (dataclasses.asdict(ps.build_programme(brief, W, L, floors, req=r)) for r in (was, now))
    return a != b


def public(res: Dict[str, Any]) -> Dict[str, Any]:
    """The edit result without the option layouts (for the API response; layouts stay server-side)."""
    out = {k: v for k, v in res.items() if k != "layout"}
    if "questions" in out:
        out["questions"] = [dict(q, options=[{k: v for k, v in o.items() if k != "layout"} for o in q["options"]])
                            for q in out["questions"]]
    return out
