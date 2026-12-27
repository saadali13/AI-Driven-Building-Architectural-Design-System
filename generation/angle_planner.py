"""
generation/angle_planner.py - turns a checked straight-walled plan into one with slanted or round corners.

The solver still finds the plan. This module then looks for corners that can be slanted, one group at a time:

    entrance   the wall between the porch and the room behind it turns 45 degrees and holds the main door
    outside    corners of the front and back rooms, on every floor above each other, each with its own window
    inside     corners of the lounge, with the door of the next room in the slanted wall where it fits

Each step runs the whole engine again (doors, windows, furniture, access, light, setbacks, programme). A step that breaks
anything is undone, so the result is never worse than the straight plan. No language model is involved.
"""
from __future__ import annotations

import copy
import re
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple

from generation import angled

Cut = Tuple[int, str, Dict[str, Any]]                     # level, room id, cut
_YES = (r"\bslant|\bangled|\bangular|diagonal|chamfer|octagon|hexagon|45[\s-]*deg|cut corner|corner cut|bay window|tirch|tedh|"
        r"not (?:a )?(?:simple |plain )?(?:box|square) (?:house|rooms?|design|shape)")
_ROUND = r"(?:round|curved?|circular|gol)\s+(?:corner|wall|front|room|balcony|verand|elevation|deewar|kon)|curv(?:ed|y)\b(?!\s+(?:metal\s+|spiral\s+)?stair)"
_NO = (r"(?:no|without|avoid|not|don'?t want|nahi)\s+(?:any\s+)?(?:slant\w*|angled|angular|diagonal|curved?|round)|"
       r"straight walls?|only straight|seedh[ie] deewar|square rooms? only")


def wish(brief: str) -> Optional[str]:
    """"straight", "angle" or "round" when the client said so, else None."""
    t = str(brief or "").lower()
    if re.search(_NO, t):
        return "straight"
    if re.search(_ROUND, t):
        return "round"
    return "angle" if re.search(_YES, t) else None


def has_cuts(layout: Dict[str, Any]) -> bool:
    return any(r.get("cuts") for f in layout.get("floors", []) for r in f.get("rooms", []))


# ------------------------------------------------------------------------------------------------ looking at a floor
def _rooms(layout: Dict[str, Any], level: int) -> List[Dict[str, Any]]:
    return next((f["rooms"] for f in layout["floors"] if int(f.get("level", 0)) == level), [])


def _levels(layout: Dict[str, Any]) -> List[int]:
    return sorted(int(f.get("level", 0)) for f in layout["floors"] if int(f.get("level", 0)) >= 0)


def _deck(r: Dict[str, Any]) -> bool:
    n = str(r.get("name", "")).upper()
    return angled.is_open(r) and any(k in n for k in ("TERRACE", "BALCONY"))


def _at_corner(rooms: Iterable[Dict[str, Any]], p) -> List[Dict[str, Any]]:
    out = []
    for r in rooms:
        x0, y0, x1, y1 = angled.rect(r)
        if x0 - 0.02 <= p[0] <= x1 + 0.02 and y0 - 0.02 <= p[1] <= y1 + 0.02:
            out.append(r)
    return out


def _beside(rooms, r, corner: str, c: float) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """(the space along the whole horizontal leg, the one along the whole vertical leg) of a corner."""
    p = angled.corner_point(r, corner)
    a, b = angled.ends(r, {"corner": corner, "ft": c})
    pick = [None, None]
    for o in rooms:
        if o is r:
            continue
        for i, q in enumerate((a, b)):
            if pick[i] is None and angled._touches(o, p, q):
                pick[i] = o
    return pick[0], pick[1]


def _outside_corner(rooms, r, corner: str) -> bool:
    return all(o is r or angled.is_open(o) for o in _at_corner(rooms, angled.corner_point(r, corner)))


# ------------------------------------------------------------------------------------------------ what can be slanted
def _entrance(layout, c: float) -> List[List[Cut]]:
    f = next((f for f in layout["floors"] if int(f.get("level", 0)) == 0), None)
    if f is None:
        return []
    rooms, by_id = f["rooms"], {r["id"]: r for r in f["rooms"]}
    out = []
    for d in f.get("doors") or []:
        a, b = by_id.get(d.get("room_id")), by_id.get(d.get("from_id"))
        if a is None or b is None or d.get("orient") == "d":
            continue
        porch, room = (a, b) if a.get("category") == "porch" else (b, a)
        if porch.get("category") != "porch" or room.get("category") not in ("lounge", "circulation", "drawing"):
            continue
        for corner in ("nw", "ne"):                      # the back corners of the porch, never its open front
            legs = _beside(rooms, porch, corner, c)
            if room in legs and all(o is not None and not angled.is_open(o) and o.get("category") != "stair" for o in legs):
                out.append((0 if str(d.get("kind", "")).startswith("main") or room.get("category") == "lounge" else 1,
                            [(0, porch["id"], {"corner": corner, "ft": c, "to": room["id"], "kind": "angle", "door": True})]))
    return [x for _k, x in sorted(out, key=lambda t: t[0])]


_OUT_OK = {"drawing", "lounge", "dining", "bedroom", "study", "kitchen", "circulation"}


def _outside(layout, c: float, front: bool, kind: str, skip_top: bool) -> List[List[Cut]]:
    """One group per corner of the house: the same corner on every floor that has one there."""
    ground = _rooms(layout, 0)
    W = float(layout["plot_width_ft"])
    storeys = int(layout.get("storeys") or 1)
    found = []
    for r in ground:
        if angled.is_open(r) or r.get("category") not in _OUT_OK:
            continue
        for corner in (("sw", "se") if front else ("nw", "ne")):
            if not _outside_corner(ground, r, corner):
                continue
            p = angled.corner_point(r, corner)
            group: List[Cut] = []
            ok = True
            for lv in _levels(layout):
                rooms = _rooms(layout, lv)
                for o in _at_corner(rooms, p):
                    q = next((k for k in angled.SIGN if angled.corner_point(o, k) == p), None)
                    if q != corner or (angled.is_open(o) and not _deck(o)):
                        continue
                    if lv >= storeys and not _deck(o) and not angled.is_open(o):
                        ok = False                       # a stair tower or roof room stands on this corner
                    if not angled.is_open(o) and (o.get("category") not in _OUT_OK or not _outside_corner(rooms, o, q)):
                        ok = False
                    if skip_top and not angled.is_open(o) and lv == storeys - 1:
                        ok = False                       # a tiled eave runs along the top floor
                    to = next((t for t in _beside(rooms, o, q, c) if t is not None and angled.is_open(t) and not _deck(t)), None) or \
                        next((t for t in _beside(rooms, o, q, c) if t is not None and angled.is_open(t)), None)
                    if to is None:
                        ok = ok and _deck(o)
                        continue
                    group.append((lv, o["id"], {"corner": q, "ft": c, "to": to["id"], "kind": kind}))
            if ok and any(lv == 0 for lv, _r, _c in group):
                found.append((p[1] if front else -p[1], min(p[0], W - p[0]), group))
    found.sort(key=lambda t: t[:2])
    return [g for _y, _x, g in found]


_TAKER = {"dressing": 0, "circulation": 1, "bedroom": 2, "dining": 2, "drawing": 2, "kitchen": 3, "study": 3, "room": 3, "lounge": 4}


def _inside(layout, level: int, c: float) -> List[List[Cut]]:
    f = next(f for f in layout["floors"] if int(f.get("level", 0)) == level)
    rooms, doors = f["rooms"], f.get("doors") or []
    out = []
    for r in rooms:
        if r.get("category") not in ("lounge", "circulation") or min(float(r["w_ft"]), float(r["l_ft"])) < 3.0 * c:
            continue
        for corner in angled.SIGN:
            legs = _beside(rooms, r, corner, c)
            if any(o is None or angled.is_open(o) or o.get("category") == "stair" for o in legs):
                continue
            for o in legs:
                if o is None or str(o.get("category")) not in _TAKER:
                    continue
                door = any({d.get("room_id"), d.get("from_id")} == {r["id"], o["id"]} and d.get("kind") == "door" for d in doors)
                out.append(((0 if door else 1, _TAKER[str(o["category"])]),
                            [(level, r["id"], {"corner": corner, "ft": c, "to": o["id"], "kind": "angle", "door": door})]))
    return [x for _k, x in sorted(out, key=lambda t: t[0])]


# ------------------------------------------------------------------------------------------------ trying them
def _with(layout: Dict[str, Any], cuts: List[Cut]) -> Dict[str, Any]:
    out = dict(layout, floors=[dict(f, rooms=copy.deepcopy(f["rooms"])) for f in layout["floors"]])
    for lv, rid, cut in cuts:
        for r in _rooms(out, lv):
            if r["id"] == rid:
                r["cuts"] = [c for c in r.get("cuts") or [] if c["corner"] != cut["corner"]] + [dict(cut)]
    return out


def _unmet(lay: Dict[str, Any]) -> int:
    return sum(1 for q in lay.get("requirements_report") or [] if isinstance(q, dict) and q.get("met") is False)


def _kept(lay: Dict[str, Any], cuts: List[Cut]) -> bool:
    for lv, rid, cut in cuts:
        r = next((r for r in _rooms(lay, lv) if r["id"] == rid), None)
        if r is None or not any(c["corner"] == cut["corner"] and abs(float(c["ft"]) - float(cut["ft"])) < 1e-6 for c in r.get("cuts") or []):
            return False
        if cut.get("door"):
            f = next(f for f in lay["floors"] if int(f.get("level", 0)) == lv)
            if not any(d.get("orient") == "d" and {d.get("room_id"), d.get("from_id")} == {rid, cut["to"]} for d in f["doors"]):
                return False
    return True


def corner_house(layout: Dict[str, Any]) -> Optional[str]:
    """'left' / 'right' when a link road runs along that side of the plot."""
    from generation.plan_elevation import corner_link_side
    return corner_link_side(layout)


def apply(layout: Dict[str, Any], mode: str = "angle", budget_s: float = 6.0, most_inside: int = 3) -> Dict[str, Any]:
    """The same plan with slanted (or round) corners, or the plan itself when none can be made. On a corner plot the corner of
    the house at the road junction comes first: it looks at both roads."""
    if not layout.get("success", True) or mode == "straight" or has_cuts(layout):
        return layout
    from generation.layout_editor import reanalyse
    t0 = time.monotonic()
    base = reanalyse(layout)
    if not base.get("success"):
        return layout                                    # this plan is not judged by the same rules here
    best, limit, warn = base, _unmet(base), len(base["validation"]["warnings"]) + 2
    n = {"entrance": 0, "outside": 0, "inside": 0}
    style = (str(layout.get("style") or "") + " " + str(layout.get("brief") or "")).lower()
    tiled = any(k in style for k in ("spanish", "mediterranean", "tropical", "tile"))

    def attempt(cuts: List[Cut], what: str) -> bool:
        nonlocal best
        if time.monotonic() - t0 > budget_s:
            return False
        taken = {(lv, rid, c["corner"]) for lv in _levels(best) for r in _rooms(best, lv) for rid in [r["id"]] for c in r.get("cuts") or []}
        if any((lv, rid, c["corner"]) in taken for lv, rid, c in cuts):
            return False
        lay = reanalyse(_with(best, cuts))
        if lay.get("success") and _unmet(lay) <= limit and len(lay["validation"]["warnings"]) <= warn and _kept(lay, cuts):
            best = lay
            n[what] += 1
            return True
        return False

    big = float(layout["plot_width_ft"]) >= 30
    if any(attempt(g, "entrance") for c in ((6.0, 5.0, 4.5) if big else (4.5, 4.0)) for g in _entrance(best, c)):
        pass
    kind = "round" if mode == "round" else "angle"
    wide = float(layout["plot_width_ft"]) >= 45
    link = corner_house(layout)
    if link:
        for c in ((6.5, 5.0, 4.0) if big else (4.0, 3.5)):
            at_road = [g for g in _outside(best, c, True, kind, tiled) if (g[0][2]["corner"] == "sw") == (link == "left")]
            # a balcony too shallow for the same cut stays square and shades the slanted window below it
            rooms_only = [[t for t in g if not _deck(next(r for r in _rooms(best, t[0]) if r["id"] == t[1]))] for g in at_road[:1]]
            if any(g and attempt(g, "outside") for g in at_road[:1] + rooms_only):
                break
    for front, sizes, most in ((True, (6.5, 5.0, 4.0) if wide else (5.0, 4.0, 3.5) if big else (4.0, 3.5), 2), (False, (4.5, 3.5) if big else (3.5,), 2)):
        got = 0
        for c in sizes:
            for g in _outside(best, c, front, kind, tiled):
                if got < most and attempt(g, "outside"):
                    got += 1
            if got:
                break
    for lv in [x for x in _levels(best) if x < int(layout.get("storeys") or 1)]:
        got = 0
        for c in (4.5, 4.0, 3.5):
            for g in _inside(best, lv, c):
                if got < most_inside and attempt(g, "inside"):
                    got += 1
            if got >= 2:
                break
    if best is base:
        return layout
    out = dict(layout, floors=best["floors"], validation=best["validation"], requirements_report=layout.get("requirements_report") or best.get("requirements_report"))
    said = angled.text(out)
    out["angles"] = {"mode": kind, **n, "text": said}
    out["assumptions"] = list(layout.get("assumptions") or []) + ([said] if said else [])
    return out
