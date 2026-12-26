"""
generation/roof_extras.py - what stands on the roofs, worked out once from the plan and used by every drawing
(front elevation, 3D pictures, walkthrough):

* covers  - a light roof over a rear / side terrace that a room door opens onto, so no door opens into the rain
* spiral  - the steel spiral stair from the roof terrace to the top of the stair mumty (tank access)
* tank    - the overhead water tank: on the mumty, towards the back, clear of the spiral stair

Sizes here are drawing defaults (engineering default, unverified): a 1,000 litre class tank, a 4'-6" stair.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from shapely.geometry import box
from shapely.ops import unary_union

Rect = Tuple[float, float, float, float]

OPEN_CATS = {"outdoor", "lawn", "open", "void", "ots", "pool", "terrace", "garden", "balcony", "porch", "deck"}
DECK_CATS = {"outdoor", "terrace", "balcony", "deck"}
NOT_A_DECK = ("OPEN", "PASSAGE", "LAWN", "GARDEN", "VOID", "SETBACK", "AIRWELL", "OTS")
SPIRAL_R_FT = 2.25
TANK_R_FT = 1.9
TANK_H_FT = 4.0
COVER_CLEAR_FT = 8.4        # underside of a terrace roof above the terrace floor
MAX_COVER_DEPTH_FT = 16.0
PLATFORM_FT = 5.0            # steel tank platform beside a tiled mumty; the spiral stair climbs to it


def _rect(r: Dict[str, Any]) -> Rect:
    x, y = float(r["x_ft"]), float(r["y_ft"])
    return x, y, x + float(r["w_ft"]), y + float(r["l_ft"])


def _cat(r) -> str:
    return str(r.get("category", "")).lower()


def _name(r) -> str:
    return str(r.get("name", "")).upper()


def enclosed(r: Dict[str, Any]) -> bool:
    return _cat(r) not in OPEN_CATS and "PASSAGE" not in _name(r)


def is_roof_level(f: Dict[str, Any]) -> bool:
    return bool(f.get("roof")) or str(f.get("label") or "").strip().upper() in ("ROOF", "ROOF LEVEL", "ROOFTOP", "ROOF TOP")


def terrace_covers(layout: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Terraces behind (or beside) the upper rooms that a door opens onto, each with its posts.
    The street-side terrace stays open: it is the balcony of the front elevation."""
    W, L = float(layout.get("plot_width_ft", 35.0)), float(layout.get("plot_length_ft", 65.0))
    storeys = [f for f in layout.get("floors", []) if not is_roof_level(f)]
    out: List[Dict[str, Any]] = []
    for i, fl in enumerate(storeys):
        if i == 0:
            continue
        rooms = fl.get("rooms", [])
        encl = [_rect(r) for r in rooms if enclosed(r)]
        if not encl:
            continue
        below = [box(*_rect(o)) for o in storeys[i - 1].get("rooms", []) if enclosed(o) or _cat(o) == "porch"]
        carried = unary_union(below) if below else None
        by_id = {r.get("id"): r for r in rooms}
        for r in rooms:
            if _cat(r) not in DECK_CATS or any(k in _name(r) for k in NOT_A_DECK):
                continue
            x0, y0, x1, y1 = _rect(r)
            if x1 - x0 < 3.0 or y1 - y0 < 3.0 or min(x1 - x0, y1 - y0) > MAX_COVER_DEPTH_FT:
                continue
            me = box(x0, y0, x1, y1)
            if carried is None or carried.intersection(me).area < 0.5 * me.area:
                continue                                    # drawn as air by the massing: nothing to cover
            in_front = any(b[3] <= y0 + 0.3 and min(x1, b[2]) - max(x0, b[0]) > 1.0 for b in encl)
            if not in_front:
                continue                                    # street side
            has_door = False
            for d in fl.get("doors", []):
                a, b = by_id.get(d.get("room_id")), by_id.get(d.get("from_id"))
                if a is None or b is None or r not in (a, b):
                    continue
                if enclosed(b if a is r else a):
                    has_door = True
            if not has_door:
                continue
            posts = []
            for px, py in ((x0 + 0.35, y0 + 0.35), (x1 - 0.35, y0 + 0.35), (x0 + 0.35, y1 - 0.35), (x1 - 0.35, y1 - 0.35)):
                near_wall = any(b[0] - 0.6 <= px <= b[2] + 0.6 and b[1] - 0.6 <= py <= b[3] + 0.6 for b in encl)
                if not near_wall:
                    posts.append((round(px, 3), round(py, 3)))
            out.append({"level": i, "x0": max(0.0, x0), "y0": max(0.0, y0), "x1": min(W, x1), "y1": min(L, y1),
                        "posts": posts, "name": r.get("name")})
    return out


def mumty_rect(layout: Dict[str, Any]) -> Optional[Rect]:
    roof = next((f for f in layout.get("floors", []) if is_roof_level(f)), None)
    storeys = [f for f in layout.get("floors", []) if not is_roof_level(f)]
    if roof:
        for r in roof.get("rooms", []):
            if _cat(r) == "stair" or any(k in _name(r) for k in ("STAIR", "MUMTY")):
                return _rect(r)
    for f in reversed(storeys):
        for r in f.get("rooms", []):
            if _cat(r) == "stair" or "STAIR" in _name(r):
                return _rect(r)
    return None


def roof_blocks(layout: Dict[str, Any]) -> List[Rect]:
    """Rooms built on the roof other than the mumty."""
    roof = next((f for f in layout.get("floors", []) if is_roof_level(f)), None)
    if not roof:
        return []
    return [_rect(r) for r in roof.get("rooms", []) if enclosed(r) and _cat(r) not in ("stair", "open", "lawn")
            and not any(k in _name(r) for k in ("STAIR", "MUMTY", "OPEN", "TERRACE", "VOID", "OTS"))]


def _slab(layout: Dict[str, Any]):
    """The roof a person can walk on: the top of the last storey, without the rooms built on it."""
    storeys = [f for f in layout.get("floors", []) if not is_roof_level(f)]
    rs = [box(*_rect(r)) for r in (storeys[-1].get("rooms", []) if storeys else []) if enclosed(r)]
    slab = unary_union(rs) if rs else box(0, 0, 0, 0)
    bl = roof_blocks(layout)
    return slab.difference(unary_union([box(*b) for b in bl])) if bl else slab


def mumty_door(layout: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The mumty's door: {"face", "a0", "a1"}. Always on a wall with roof to step onto - the plan's own door when it
    has one there, else the middle of the wall with the most roof in front of it."""
    mr = mumty_rect(layout)
    if mr is None:
        return None
    slab = _slab(layout)
    if slab.is_empty:
        return None
    x0, y0, x1, y1 = mr
    D = 3.0

    def strip(face, a0, a1):
        return {"front": box(a0, y0 - D, a1, y0), "back": box(a0, y1, a1, y1 + D),
                "left": box(x0 - D, a0, x0, a1), "right": box(x1, a0, x1 + D, a1)}[face]

    def ok(face, a0, a1):
        s_ = strip(face, a0, a1)
        return slab.intersection(s_).area >= 0.9 * s_.area

    roof = next((f for f in layout.get("floors", []) if is_roof_level(f)), None)
    for d in (roof or {}).get("doors", []) or []:
        try:
            a0, a1 = sorted((float(d["s"]), float(d["e"])))
            band = d.get("band") or (float(d["coord"]),) * 2
            c = (float(min(band)) + float(max(band))) / 2.0
        except (KeyError, TypeError, ValueError):
            continue
        if d.get("orient") == "h":
            face = "front" if abs(c - y0) < 0.6 else "back" if abs(c - y1) < 0.6 else None
            inside = x0 - 0.1 <= a0 and a1 <= x1 + 0.1
        else:
            face = "left" if abs(c - x0) < 0.6 else "right" if abs(c - x1) < 0.6 else None
            inside = y0 - 0.1 <= a0 and a1 <= y1 + 0.1
        if face and inside and ok(face, a0, a1):
            return {"face": face, "a0": a0, "a1": a1}
    best = None
    for rank, face in enumerate(("front", "right", "left", "back")):
        lo, hi = (x0, x1) if face in ("front", "back") else (y0, y1)
        w = min(3.0, hi - lo - 1.0)
        if w < 2.2:
            continue
        a = lo + 0.5
        spots = [(lo + hi - w) / 2.0]
        while a + w <= hi - 0.5 + 1e-6:
            spots.append(a)
            a += 0.5
        for a0 in spots:
            if ok(face, a0, a0 + w):
                if best is None:
                    best = {"face": face, "a0": round(a0, 3), "a1": round(a0 + w, 3)}
                break
    return best


def _roof_doors(layout: Dict[str, Any]) -> List[Tuple[float, float]]:
    mr, d = mumty_rect(layout), mumty_door(layout)
    if mr is None or d is None:
        return []
    m = (d["a0"] + d["a1"]) / 2.0
    return [{"front": (m, mr[1]), "back": (m, mr[3]), "left": (mr[0], m), "right": (mr[2], m)}[d["face"]]]


def spiral_stair(layout: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Centre and radius of the spiral stair on the roof terrace, against one wall of the mumty: inside the roof
    slab and its parapet, clear of roof rooms and of every roof door. None when no side has the room."""
    mr = mumty_rect(layout)
    storeys = [f for f in layout.get("floors", []) if not is_roof_level(f)]
    if mr is None or not storeys:
        return None
    slab = unary_union([box(*_rect(r)) for r in storeys[-1].get("rooms", []) if enclosed(r)])
    if slab.is_empty:
        return None
    blocks = roof_blocks(layout)
    if blocks:
        slab = slab.difference(unary_union([box(*b) for b in blocks]).buffer(0.2))
    x0, y0, x1, y1 = mr
    doors = _roof_doors(layout)
    W = float(layout.get("plot_width_ft", 35.0))
    for r in (SPIRAL_R_FT, 2.0):
        room = slab.buffer(-0.45)                          # the parapet stands on the edge of the slab
        gap = r + 0.3
        cands = []
        # the side of the mumty that faces the open roof comes first, then the back, then the other side, the front
        sides = [("right", x1 + gap), ("left", x0 - gap)]
        if x0 > W - x1:
            sides.reverse()
        n = max(1, int((y1 - y0 - 2 * r) // 0.5))
        ys = [y1 - r - k * 0.5 for k in range(n + 1)] if y1 - y0 > 2 * r else [(y0 + y1) / 2.0]
        cands += [(sides[0][0], sides[0][1], y) for y in ys]
        cands += [("back", x, y1 + gap) for x in ((x0 + x1) / 2.0, x1 - r, x0 + r)]
        cands += [(sides[1][0], sides[1][1], y) for y in ys]
        cands += [("front", x, y0 - gap) for x in (x1 - r, x0 + r)]
        for side, cx, cy in cands:
            if any(math.hypot(cx - dx, cy - dy) < r + 2.6 for dx, dy in doors):
                continue
            if room.contains(box(cx - r, cy - r, cx + r, cy + r)):
                return {"x": round(cx, 3), "y": round(cy, 3), "r": r, "side": side}
    return None


def tank_place(layout: Dict[str, Any], tiled: bool, top: float, mumty_h: float) -> Optional[Dict[str, Any]]:
    """The water tank. On a flat mumty: on two concrete blocks at the back, on the side away from the spiral stair.
    Beside a tiled mumty (nobody walks on tiles): on a steel platform on the roof, next to its spiral stair."""
    mr = mumty_rect(layout)
    if mr is None:
        return None
    x0, y0, x1, y1 = mr
    tr = min(TANK_R_FT, (x1 - x0) / 2.0 - 0.7, (y1 - y0) / 2.0 - 0.7)
    if tr < 1.0:
        return None
    sp = spiral_stair(layout)

    def spot(cx, cy, z, stand):
        return {"x0": cx - tr, "y0": cy - tr, "x1": cx + tr, "y1": cy + tr, "z0": z, "z1": z + TANK_H_FT, "stand": stand, "base": z}

    if not tiled:
        cx = (x0 + x1) / 2.0
        if sp and sp["side"] == "right":
            cx = x0 + 0.7 + tr
        elif sp and sp["side"] == "left":
            cx = x1 - 0.7 - tr
        return spot(cx, y1 - 0.7 - tr, top + mumty_h + 1.0, False)
    storeys = [f for f in layout.get("floors", []) if not is_roof_level(f)]
    slab = unary_union([box(*_rect(r)) for r in storeys[-1].get("rooms", []) if enclosed(r)])
    taken = [box(*b).buffer(0.6) for b in roof_blocks(layout)] + [box(x0 - 0.9, y0 - 0.9, x1 + 0.9, y1 + 0.9)]
    if sp:
        taken.append(box(sp["x"] - sp["r"], sp["y"] - sp["r"], sp["x"] + sp["r"], sp["y"] + sp["r"]).buffer(0.3))
    free = slab.buffer(-0.6).difference(unary_union(taken))
    W = float(layout.get("plot_width_ft", 35.0))
    best = None
    minx, miny, maxx, maxy = slab.bounds
    y = maxy - 0.6 - tr
    while y > max(miny, y0 - 12.0) + tr:
        x = minx + 0.6 + tr
        while x < maxx - 0.6 - tr + 1e-6:
            if free.contains(box(x - tr, y - tr, x + tr, y + tr)) and \
                    all(math.hypot(x - dx, y - dy) > tr + 2.6 for dx, dy in _roof_doors(layout)):
                hidden = x - tr >= x0 - 0.5 and x + tr <= x1 + 0.5 and y > y1      # behind the mumty
                reach = abs(math.hypot(x - sp["x"], y - sp["y"]) - (sp["r"] + tr + 0.5)) if sp else 0.0
                score = (round(max(0.0, reach - 5.0), 1), 0 if hidden else 1, -y, abs(x - (x0 + x1) / 2.0), abs(x - W / 2.0))
                if best is None or score < best[0]:
                    best = (score, x, y)
            x += 0.75
        y -= 0.75
    if best is None:
        return None
    return dict(spot(best[1], best[2], top + PLATFORM_FT, True), base=top, spiral=sp)
