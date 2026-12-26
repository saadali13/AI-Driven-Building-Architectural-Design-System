"""
generation/stairs.py - the kinds of indoor stair, worked out inside the plan's own stair room.

  dog_leg  two flights and a half landing (the default)
  winder   two flights that turn on wedge steps instead of a flat landing (steps start lower, gentler run)
  round    a curved stair round an open centre; needs an 8.5 ft room so the walking width stays 3'-6"

The same numbers draw the 2D plan, the DXF and the 3D. The finish (glass, iron, stone balusters, timber) follows the
style of the house. Every kind starts and arrives on the same strip, so doors on both floors stay where they are.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

ROUND_ROOM_FT = 8.5
LANDING_FT = 3.5
KINDS = {"dog_leg": "Two flights with a half landing", "winder": "Two flights with turning wedge steps",
         "round": "Curved round stair"}


def wanted(brief: str) -> Optional[str]:
    t = (brief or "").lower()
    if re.search(r"(spiral|circular|round|curved|helical)\s*(shape[d]?\s*)?stair|stairs?\s*(case)?\s*(should be\s*)?(spiral|circular|round|curved)", t) \
            and not re.search(r"(roof|mumty|metal|steel|outside|external)[^.,;]{0,25}(spiral|circular|round)|(spiral|circular|round)[^.,;]{0,25}(roof|mumty|outside|external)", t):
        return "round"
    if re.search(r"winder|turning steps|wedge steps|triangular steps", t):
        return "winder"
    if re.search(r"dog[\s-]?leg|half landing|u[\s-]?shaped?\s*stair", t):
        return "dog_leg"
    return None


def kind_for(layout: Dict[str, Any], w: float, l: float) -> str:
    k = str(layout.get("stair_kind") or wanted(str(layout.get("brief") or "")) or "dog_leg")
    if k == "round" and min(w, l) < ROUND_ROOM_FT - 0.01:
        return "winder"
    return k if k in KINDS else "dog_leg"


def finish_for(style: str) -> str:
    s = str(style or "").lower()
    if any(k in s for k in ("spanish", "mediterr", "hacienda", "mission", "andalus")):
        return "iron"
    if any(k in s for k in ("classic", "colonial", "georgian", "palladian")):
        return "baluster"
    if any(k in s for k in ("tradition", "brick", "haveli", "mughal", "jaali", "kashi", "tropical")):
        return "timber"
    return "glass"


def build(x0: float, y0: float, x1: float, y1: float, z0: float, rise: float, kind: str) -> Dict[str, Any]:
    """{"kind", "steps": [[x0, y0, x1, y1, z]], "wedges": [{"poly", "z"}], "landing": [...] | None, "rail": [[x, y, z]]}
    for a stair room; plan feet, z of each tread top. The long side of the room is the direction of travel."""
    long_y = (y1 - y0) >= (x1 - x0)
    W, L = ((x1 - x0), (y1 - y0)) if long_y else ((y1 - y0), (x1 - x0))

    def P(u: float, v: float) -> List[float]:           # u across, v along the room
        return [round(x0 + u, 3), round(y0 + v, 3)] if long_y else [round(x0 + v, 3), round(y0 + u, 3)]

    n = max(14, int(round(rise / 0.583)))
    r = rise / n
    steps: List[List[float]] = []
    wedges: List[Dict[str, Any]] = []
    rail: List[List[float]] = []
    landing = None
    cl = 0.45                                           # the stair stands inside the room's walls

    def step(u0, v0, u1, v1, z):
        a, b = P(u0, v0), P(u1, v1)
        steps.append([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), round(z, 3)])

    if kind == "round":
        R = W / 2 - cl
        hub = max(0.35, R - LANDING_FT)
        cu, cv = W / 2, min(L - cl - R, 3.0 + R)
        sweep = min(300.0, n * 22.0)
        for k in range(n):                              # climbs round to arrive at the strip it started from
            a0 = -90.0 - 25.0 - sweep + k * sweep / n + 25.0
            a1 = a0 + sweep / n + 0.6
            pts = [(hub, a0), (R, a0), (R, (a0 + a1) / 2), (R, a1), (hub, a1)]
            wedges.append({"poly": [P(cu + q * math.cos(math.radians(a)), cv + q * math.sin(math.radians(a))) for q, a in pts],
                           "z": round(z0 + (k + 1) * r, 3)})
            am = math.radians((a0 + a1) / 2)
            rail.append(P(cu + (hub + 0.1) * math.cos(am), cv + (hub + 0.1) * math.sin(am)) + [round(z0 + (k + 1) * r, 3)])
        return {"kind": kind, "steps": steps, "wedges": wedges, "landing": None, "rail": rail, "centre": P(cu, cv), "hub": round(hub, 3)}

    if kind == "winder":
        nw = 6                                          # six wedges turn the stair through 180 degrees
        n1 = (n - nw) // 2
        n2 = n - nw - n1
        run = max(0.84, min(1.0, (L - LANDING_FT - 1.0) / max(n1, n2)))
        vt = 1.0 + run * max(n1, n2)
        for k in range(n1):
            step(cl, vt - (n1 - k) * run, W / 2, vt - (n1 - k - 1) * run, z0 + (k + 1) * r)
        R = min(W / 2 - cl, L - cl - vt)
        for k in range(nw):
            a0, a1 = 180.0 - k * 180.0 / nw, 180.0 - (k + 1) * 180.0 / nw
            cu = W / 2
            pts = [P(cu, vt)] + [P(cu + R * math.cos(math.radians(a)), vt + R * math.sin(math.radians(a))) for a in (a0, (a0 + a1) / 2, a1)]
            wedges.append({"poly": pts, "z": round(z0 + (n1 + k + 1) * r, 3)})
        for k in range(n2):
            step(W / 2, vt - (k + 1) * run, W - cl, vt - k * run, z0 + (n1 + nw + k + 1) * r)
        return {"kind": kind, "steps": steps, "wedges": wedges, "landing": None, "rail": rail}

    n1 = n // 2
    run_len = L - LANDING_FT
    t1, t2 = max(0.75, run_len / max(1, n1)), max(0.75, run_len / max(1, n - n1))
    for k in range(n1):
        step(0, k * t1, W / 2, (k + 1) * t1, z0 + (k + 1) * r)
    for k in range(n - n1):
        step(W / 2, L - LANDING_FT - (k + 1) * t2, W, L - LANDING_FT - k * t2, z0 + (n1 + k + 1) * r)
    a, b = P(0, L - LANDING_FT), P(W, L)
    landing = [a[0], a[1], b[0], b[1], round(z0 + n1 * r, 3)]
    return {"kind": "dog_leg", "steps": steps, "wedges": [], "landing": landing, "rail": []}


def plan_lines(x0: float, y0: float, x1: float, y1: float, kind: str) -> Optional[Dict[str, Any]]:
    """Tread lines and the walking arrow of a winder / round stair for the 2D plan and the DXF."""
    if kind not in ("winder", "round"):
        return None
    g = build(x0, y0, x1, y1, 0.0, 10.0, kind)
    lines: List[Tuple[List[float], List[float]]] = []
    path: List[List[float]] = []
    seq = [("w", w["poly"], w["z"]) for w in g["wedges"]] + [("s", s, s[4]) for s in g["steps"]]
    for typ, s, _z in sorted(seq, key=lambda q: q[2]):
        if typ == "w":
            lines.append((s[0], s[1]))
            outer = s[1:4] if kind == "round" else s[1:]
            lines += list(zip(outer, outer[1:]))
            if kind == "round":
                lines.append((s[4], s[0]))
            path.append([sum(p[0] for p in s) / len(s), sum(p[1] for p in s) / len(s)])
        else:
            along_y = (y1 - y0) >= (x1 - x0)
            lines.append(([s[0], s[1]], [s[2], s[1]]) if along_y else ([s[0], s[1]], [s[0], s[3]]))
            path.append([(s[0] + s[2]) / 2, (s[1] + s[3]) / 2])
    return {"lines": [[list(a), list(b)] for a, b in lines], "path": [[round(p[0], 3), round(p[1], 3)] for p in path]}
