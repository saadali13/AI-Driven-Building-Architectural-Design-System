"""
generation/angled.py - slanted and round corners.

Rooms stay rectangles on the plan's grid (x_ft, y_ft, w_ft, l_ft). A corner of a room may be handed over to the space
next to it, along a 45 degree line or a quarter circle:

    room["cuts"] = [{"corner": "sw|se|nw|ne", "ft": 4.5, "to": <room id>, "kind": "angle|round", "door": bool}]

`sync(rooms)` turns this into outlines: room["poly"] on the room that gave the corner and on the one that took it. Every
drawing, the validator and the 3D model read the outline through `shape(room)`, so they cannot disagree. A cut that no
longer fits (the rooms were moved or resized) is dropped by `sync`, and the plan is straight there again.

A door or window in a slanted wall has orient "d": it runs from p0 to p1, and (nx, ny) points into the room it belongs to.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from shapely.geometry import Point, Polygon, box

EPS = 0.02
OPEN_AIR = {"porch", "outdoor", "ots", "pool"}
SIGN = {"sw": (1, 1), "se": (-1, 1), "nw": (1, -1), "ne": (-1, -1)}      # from the corner into the room
ARC_STEPS = 10
Pt = Tuple[float, float]


def rect(r: Dict[str, Any]) -> Tuple[float, float, float, float]:
    x, y = float(r["x_ft"]), float(r["y_ft"])
    return x, y, x + float(r["w_ft"]), y + float(r["l_ft"])


def is_open(r: Dict[str, Any]) -> bool:
    return str(r.get("category", "")).lower() in OPEN_AIR


def corner_point(r: Dict[str, Any], corner: str) -> Pt:
    x0, y0, x1, y1 = rect(r)
    return (x0 if corner[1] == "w" else x1, y0 if corner[0] == "s" else y1)


def ends(r: Dict[str, Any], cut: Dict[str, Any]) -> Tuple[Pt, Pt]:
    """Where the new wall starts and ends: (on the horizontal wall, on the vertical wall)."""
    px, py = corner_point(r, cut["corner"])
    sx, sy = SIGN[cut["corner"]]
    c = float(cut["ft"])
    return (px + sx * c, py), (px, py + sy * c)


def removed(r: Dict[str, Any], cut: Dict[str, Any]) -> Polygon:
    """The piece of the corner the room gives away."""
    p = corner_point(r, cut["corner"])
    a, b = ends(r, cut)
    if cut.get("kind") != "round":
        return Polygon([p, a, b])
    sx, sy = SIGN[cut["corner"]]
    c = float(cut["ft"])
    cx, cy = p[0] + sx * c, p[1] + sy * c
    arc = [(cx - sx * c * math.sin(t), cy - sy * c * math.cos(t))
           for t in (math.pi / 2 * i / ARC_STEPS for i in range(ARC_STEPS + 1))]
    return Polygon([p] + arc)


def shape(r: Dict[str, Any]) -> Polygon:
    """The room's true outline."""
    return Polygon(r["poly"]) if r.get("poly") else box(*rect(r))


def area(r: Dict[str, Any]) -> float:
    return shape(r).area if r.get("poly") else float(r["w_ft"]) * float(r["l_ft"])


def _touches(r: Dict[str, Any], a: Pt, b: Pt) -> bool:
    """The segment a-b lies on one side of the room's rectangle."""
    x0, y0, x1, y1 = rect(r)
    if abs(a[1] - b[1]) < EPS:
        return min(abs(a[1] - y0), abs(a[1] - y1)) < EPS and min(a[0], b[0]) >= x0 - EPS and max(a[0], b[0]) <= x1 + EPS
    return min(abs(a[0] - x0), abs(a[0] - x1)) < EPS and min(a[1], b[1]) >= y0 - EPS and max(a[1], b[1]) <= y1 + EPS


def fits(r: Dict[str, Any], cut: Dict[str, Any], by_id: Dict[str, Dict[str, Any]]) -> bool:
    if cut.get("corner") not in SIGN or not 1.5 <= float(cut.get("ft") or 0) <= 12.0:
        return False
    c, w, l_ = float(cut["ft"]), float(r["w_ft"]), float(r["l_ft"])
    if c > 0.6 * w or c > 0.6 * l_:
        return False
    to = by_id.get(str(cut.get("to")))
    if to is None or to is r:
        return False
    p, (a, b) = corner_point(r, cut["corner"]), ends(r, cut)
    # the taker has the whole leg beside it; both rooms must be on opposite sides of it
    return (_touches(to, p, a) or _touches(to, p, b)) and shape_free(to).intersection(removed(r, cut)).area < 0.01


def shape_free(r: Dict[str, Any]) -> Polygon:
    return box(*rect(r))


def sync(rooms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Works out every outline of a floor from the cuts, in place. Cuts that do not fit are dropped."""
    if not any(r.get("cuts") or r.get("poly") for r in rooms):
        return rooms
    by_id = {str(r.get("id")): r for r in rooms}
    for r in rooms:
        r.pop("poly", None)
        r.pop("adds", None)
    out: Dict[str, Polygon] = {}
    for r in rooms:
        good: List[Dict[str, Any]] = []
        for cut in r.get("cuts") or []:
            # two cuts of one side must leave a straight piece of wall between them
            clash = any(_same_side(cut["corner"], g["corner"]) and float(cut["ft"]) + float(g["ft"]) >
                        (float(r["w_ft"]) if cut["corner"][0] == g["corner"][0] else float(r["l_ft"])) - 2.0 for g in good)
            if not clash and cut["corner"] not in {g["corner"] for g in good} and fits(r, cut, by_id):
                good.append(cut)
        if good:
            r["cuts"] = good
        else:
            r.pop("cuts", None)
        for cut in good:
            piece = removed(r, cut)
            me, to = str(r["id"]), str(cut["to"])
            out[me] = out.get(me, shape_free(r)).difference(piece)
            taker = by_id[to]
            out[to] = out.get(to, shape_free(taker)).union(piece.buffer(0.001, join_style=2)).buffer(-0.0005, join_style=2)
            a, b = ends(r, cut)
            taker.setdefault("adds", []).append({"from": me, "kind": cut.get("kind", "angle"),
                                                 "poly": [[round(x, 3), round(y, 3)] for x, y in list(piece.exterior.coords)[:-1]],
                                                 "a": list(a), "b": list(b)})
    for rid, pg in out.items():
        pg = pg.simplify(0.004)
        if pg.geom_type == "Polygon":
            by_id[rid]["poly"] = [[round(x, 2), round(y, 2)] for x, y in list(pg.exterior.coords)[:-1]]
    return rooms


def _same_side(a: str, b: str) -> bool:
    return a != b and (a[0] == b[0] or a[1] == b[1])


def trim(r: Dict[str, Any], orient: str, coord: float, lo: float, hi: float) -> Tuple[float, float]:
    """The straight part left of a wall of this room between lo and hi, after its cut corners."""
    for cut in r.get("cuts") or []:
        p, (a, b) = corner_point(r, cut["corner"]), ends(r, cut)
        q = a if orient == "h" else b
        fixed, along, stop = (p[1], p[0], q[0]) if orient == "h" else (p[0], p[1], q[1])
        if abs(fixed - coord) > EPS:
            continue
        if stop > along and lo < stop - EPS and along <= lo + EPS:
            lo = stop
        elif stop < along and hi > stop + EPS and along >= hi - EPS:
            hi = stop
    return lo, hi


def cut_between(a: Dict[str, Any], b: Dict[str, Any]) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """(giver, cut) of a slanted wall between two rooms that is meant to hold their door."""
    for giver, taker in ((a, b), (b, a)):
        for cut in giver.get("cuts") or []:
            if cut.get("door") and cut.get("kind") != "round" and str(cut["to"]) == str(taker["id"]):
                return giver, cut
    return None


def face(giver: Dict[str, Any], cut: Dict[str, Any], into_giver: bool) -> Dict[str, Any]:
    """The slanted wall line with its normal pointing into the wanted room: {"p", "t", "n", "len"}."""
    a, b = ends(giver, cut)
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    t = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
    n = (-t[1], t[0])
    p = corner_point(giver, cut["corner"])
    to_corner = (p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] > 0
    if to_corner == into_giver:                          # the normal is always the left hand side of the direction
        a, t = b, (-t[0], -t[1])
        n = (-n[0], -n[1])
    return {"p": a, "t": t, "n": n, "len": ln}


def opening(giver: Dict[str, Any], cut: Dict[str, Any], into_giver: bool, width: float, thickness: Tuple[float, float],
            **fields: Any) -> Dict[str, Any]:
    """A door or window in the middle of a slanted wall. `thickness` is the wall across the line, along the normal."""
    f = face(giver, cut, into_giver)
    s = (f["len"] - width) / 2.0
    px, py = f["p"][0] + f["t"][0] * s, f["p"][1] + f["t"][1] * s
    return {"orient": "d", "p0": [round(px, 3), round(py, 3)],
            "p1": [round(px + f["t"][0] * width, 3), round(py + f["t"][1] * width, 3)],
            "nx": round(f["n"][0], 6), "ny": round(f["n"][1], 6), "s": 0.0, "e": round(width, 3), "coord": 0.0,
            "width": round(width, 3), "into": 1, "band": (round(thickness[0], 3), round(thickness[1], 3)), **fields}


def at(op: Dict[str, Any], along: float, across: float) -> Pt:
    """A point of an opening in plan: along its wall, and across it (positive = into its room for a slanted wall)."""
    if op["orient"] == "h":
        return along, across
    if op["orient"] == "v":
        return across, along
    (x, y), nx, ny = op["p0"], op["nx"], op["ny"]
    return x + ny * along + nx * across, y - nx * along + ny * across


def middle(op: Dict[str, Any]) -> Pt:
    return at(op, (float(op["s"]) + float(op["e"])) / 2.0, float(op["coord"]))


def front_rects(r: Dict[str, Any]) -> List[Tuple[float, float, float, float]]:
    """The room as seen from the street: a cut front corner stands back by its own depth."""
    x0, y0, x1, y1 = rect(r)
    left = max([float(c["ft"]) for c in r.get("cuts") or [] if c["corner"] == "sw"], default=0.0)
    right = max([float(c["ft"]) for c in r.get("cuts") or [] if c["corner"] == "se"], default=0.0)
    out = [(x0 + left, y0, x1 - right, y1)]
    if left:
        out.append((x0, y0 + left, x0 + left, y1))
    if right:
        out.append((x1 - right, y0 + right, x1, y1))
    return out


def outside_cuts(rooms: List[Dict[str, Any]], built=None) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """Cuts of built rooms that leave the corner to the open air."""
    by_id = {str(r.get("id")): r for r in rooms}
    return [(r, c) for r in rooms if not is_open(r) for c in r.get("cuts") or [] if is_open(by_id.get(str(c["to"]), {"category": "outdoor"}))]


def text(layout: Dict[str, Any]) -> Optional[str]:
    """One plain sentence about the slanted and round walls of a design, or None."""
    n = {"door": 0, "out": 0, "in": 0, "round": 0}
    for f in layout.get("floors", []):
        by_id = {str(r.get("id")): r for r in f.get("rooms", [])}
        for r in f.get("rooms", []):
            if "TERRACE" in str(r.get("name", "")).upper():
                continue
            for c in r.get("cuts") or []:
                to = by_id.get(str(c["to"]), {})
                if c.get("kind") == "round":
                    n["round"] += 1
                elif is_open(r):
                    n["door"] += 1
                elif is_open(to):
                    n["out"] += 1
                else:
                    n["in"] += 1
    said = [w for w, k in ((f"{n['door']} angled entrance", "door"),
                           (f"{n['out']} slanted outside corner{'s' if n['out'] != 1 else ''} with a window", "out"),
                           (f"{n['in']} slanted inside corner{'s' if n['in'] != 1 else ''}", "in"),
                           (f"{n['round']} round corner{'s' if n['round'] != 1 else ''}", "round")) if n[k]]
    return ("Curved walls: " if n["round"] and not (n["door"] or n["out"] or n["in"]) else "Slanted walls: ") + ", ".join(said) + "." if said else None


def inside(r: Dict[str, Any], x: float, y: float) -> bool:
    return shape(r).buffer(EPS).contains(Point(x, y))
