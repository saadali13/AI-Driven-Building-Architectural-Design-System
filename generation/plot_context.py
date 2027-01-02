"""
generation/plot_context.py - which way the plot faces, corner plots, and plots that are not rectangles.

Plan coordinates (every engine module): the plot's front edge, on the main road, is y = 0; y grows into the plot;
x grows to the right as seen from the main road. This module reads from the brief:

* facing  - the compass side of the main road ("north facing", "road on the east"). It turns the plan's axes
            into compass sides, so drawings can rotate the north arrow and the 3D view can place the roads.
* corner  - a corner plot has a second (link) road along one side. The house keeps that side open (a side
            strip at least as wide as the side setback, 5 ft when the rule data has none) and the 3D view
            draws both roads.
* shape   - triangle, trapezoid or an explicit list of corner points. The engine designs rectangular houses,
            so the house is planned in the largest rectangle that fits inside the plot after the setbacks;
            the corners left over become lawn. That rectangle is handed to the site planner as the client's
            own setbacks, so every later check (bylaws, requirement report) treats it the usual way.

Nothing here invents bylaw numbers: corner-side widths that the rule table does not hold are stated as
assumptions in the requirement report.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

COMPASS = {"north": 0, "north-east": 45, "east": 90, "south-east": 135, "south": 180, "south-west": 225,
           "west": 270, "north-west": 315}
_ABBR = {"n": "north", "s": "south", "e": "east", "w": "west", "ne": "north-east", "nw": "north-west",
         "se": "south-east", "sw": "south-west"}
CORNER_SIDE_MIN_FT = 5.0
MIN_HOUSE_W = 18.0
MIN_HOUSE_D = 24.0
MAX_HOUSE_D = 54.5          # deepest house the programme solver builds (site_planner.MAX_HOUSE_DEPTH)

_DIR = r"(north[\s\-]?east|north[\s\-]?west|south[\s\-]?east|south[\s\-]?west|north|south|east|west)"
_NUM = r"(\d+(?:\.\d+)?)"


def _dir_name(tok: str) -> str:
    t = re.sub(r"[\s\-]+", "-", tok.strip().lower())
    return _ABBR.get(t, t)


def _compass_of(angle: float) -> str:
    a = round((angle % 360) / 45.0) * 45 % 360
    return {v: k for k, v in COMPASS.items()}[a]


def plan_axes(facing: Optional[str]) -> Dict[str, str]:
    """Compass side of each plan side. front = the main road (y < 0)."""
    if not facing or facing not in COMPASS:
        return {}
    f = COMPASS[facing]
    return {"front": _compass_of(f), "rear": _compass_of(f + 180), "right": _compass_of(f - 90),
            "left": _compass_of(f + 90)}


def north_angle_deg(facing: Optional[str]) -> Optional[float]:
    """Direction of north in plan coordinates, degrees counter-clockwise from +y (the plan's 'up', into the plot).
    A north-facing plot has north at -y (180); a south-facing plot has north at +y (0)."""
    if not facing or facing not in COMPASS:
        return None
    return float((COMPASS[facing] + 180) % 360)


_EDGE = {"front": r"(?:front|road|street)", "rear": r"(?:back|rear)", "left": r"left", "right": r"right"}


def four_sides(brief: str) -> Optional[Dict[str, float]]:
    """The four edge lengths of an uneven plot when all are given ("front 30 ft, back 42, left side 65, right side 66")."""
    t = (brief or "").lower()
    if not re.search(r"irregular|uneven|odd|not\s+(?:a\s+)?(?:square|rectang)|four\s+sides|tapered|trapez|tedha|\bsides?\b|"
                     r"\bplot\b(?![^.;]*(?:set\s?back|open\s*space|leave|chhor))[^.;]{0,24}\bfront\b[^.;]{0,90}\bright\b", t):
        return None
    out: Dict[str, float] = {}
    # "setback front 15 ft" in the same brief is not a side of the plot
    t = re.sub(r"(?:setback\s*(?:in\s+)?(?:the\s+)?(?:front|back|rear|left|right|sides?)|(?:front|back|rear|left|right|sides?)\s*setback)\s*(?:is|of|=|:)?\s*\d+(?:\.\d+)?\s*(?:ft|feet|foot|')?", " ", t)
    for k, w in _EDGE.items():
        m = re.search(r"\b" + w + r"\b\s*(?:side|edge|width|length|wall|boundary)?\s*(?:is|of|=|:)?\s*" + _NUM + r"\s*(ft|feet|foot|'|,|;|\band\b|$|(?=\s*(?:front|road|street|back|rear|left|right|diagonal|\d+)\b))", t) or \
            re.search(_NUM + r"\s*(?:ft|feet|foot|')?\s*(?:on|at|along)?\s*(?:the\s*)?" + w + r"\b(?!\s*setback)", t)
        if m and "setback" not in t[max(0, m.start() - 12): m.end() + 10]:
            out[k] = float(m.group(1))
    if len(out) != 4 or min(out.values()) < 12:
        return None
    d = re.search(r"diagonal\s*(?:is|of|=|:)?\s*" + _NUM, t)
    if d:
        out["diagonal"] = float(d.group(1))
    return out


def quad_from_sides(s: Dict[str, float]) -> Optional[Dict[str, Any]]:
    """Corner points from the four sides. Four lengths alone do not fix the shape: with the diagonal (front-left to
    rear-right corner) they do; without it the left side is taken square to the road, and that is said."""
    import math
    f, b, l, r = s["front"], s["rear"], s["left"], s["right"]
    A, B = (0.0, 0.0), (f, 0.0)

    def meet(p, rp, q, rq, up=True):
        d = math.dist(p, q)
        if d < 1e-6 or d > rp + rq or d < abs(rp - rq):
            return None
        a = (rp * rp - rq * rq + d * d) / (2 * d)
        h = math.sqrt(max(0.0, rp * rp - a * a))
        mx, my = p[0] + a * (q[0] - p[0]) / d, p[1] + a * (q[1] - p[1]) / d
        c1 = (mx - h * (q[1] - p[1]) / d, my + h * (q[0] - p[0]) / d)
        c2 = (mx + h * (q[1] - p[1]) / d, my - h * (q[0] - p[0]) / d)
        return c1, c2
    if s.get("diagonal"):
        c = meet(A, s["diagonal"], B, r)
        C = max(c, key=lambda p: p[1]) if c else None
        q = meet(A, l, C, b) if C else None
        D = min(q, key=lambda p: p[0]) if q else None
        note = "drawn from its four sides and the diagonal"
    else:
        D = (0.0, l)
        q = meet(D, b, B, r)
        C = max(q, key=lambda p: p[0]) if q else None
        note = "drawn from its four sides with the left side square to the road; give the diagonal for the exact shape"
    if not C or not D or C[1] < 12 or D[1] < 12 or C[0] <= D[0] + 5:
        return None
    dx = min(0.0, D[0])
    poly = [(round(x - dx, 2), round(y, 2)) for x, y in (A, B, C, D)]
    return {"kind": "four-sided", "polygon": poly,
            "note": f"irregular plot: {f:g} ft front, {b:g} ft back, {l:g} ft left, {r:g} ft right, {note}"}


def triangle_from_sides(brief: str) -> Optional[Dict[str, Any]]:
    """A triangular plot from its road side and its two other sides ("triangular plot front 50, left 70, right 80 ft")."""
    t = re.sub(r"\bfeet\b|\bfoot\b|\bft\.?\b|'", " ft ", (brief or "").lower())
    if not re.search(r"\btriang(?:le|ular)\b|\btikon", t):
        return None
    got: Dict[str, float] = {}
    for k in ("front", "left", "right"):
        m = re.search(r"\b" + _EDGE[k] + r"\b\s*(?:side|edge)?\s*(?:is|of|=|:)?\s*" + _NUM, t) or \
            re.search(_NUM + r"\s*(?:ft)?\s*(?:on|at|along)?\s*(?:the\s*)?" + _EDGE[k] + r"\b(?!\s*setback)", t)
        if m:
            got[k] = float(m.group(1))
    if len(got) != 3:
        m = re.search(r"\bsides?\s*(?:are|of|is|=|:)?\s*" + _NUM + r"\s*(?:ft)?\s*(?:,|x|and|by)\s*" + _NUM + r"\s*(?:ft)?\s*(?:,|x|and|by|, and)\s*(?:and\s*)?" + _NUM, t)
        if not m:
            return None
        got = {"front": float(m.group(1)), "left": float(m.group(2)), "right": float(m.group(3))}
    f, l, r = got["front"], got["left"], got["right"]
    if min(f, l, r) < 12 or f >= l + r or l >= f + r or r >= f + l:
        return None                                      # three such sides do not close
    x = (l * l - r * r + f * f) / (2 * f)
    y = max(0.0, l * l - x * x) ** 0.5
    dx = min(0.0, x)
    poly = [(round(a - dx, 2), round(b, 2)) for a, b in ((0.0, 0.0), (f, 0.0), (x, y))]
    return {"kind": "triangle", "polygon": poly, "note": f"triangle plot: {f:g} ft on the road, {l:g} ft left side, {r:g} ft right side"}


def l_shape(t: str, W: float, L: float) -> Optional[Dict[str, Any]]:
    """An L-shaped plot: the whole rectangle and the piece missing from one corner ("50x90 with 20x30 cut at back right")."""
    if W <= 0 or L <= 0 or not re.search(r"\bl[\s\-]?shaped?\s*(?:plot|land|site|corner)|\b(?:cut|missing|notch|removed|taken\s+out)\b", t):
        return None
    dims = _NUM + r"\s*(?:ft)?\s*(?:x|by|\*)\s*" + _NUM + r"\s*(?:ft)?"
    m = re.search(dims + r"[^.;\d]{0,25}\b(?:cut|missing|notch|removed|taken|not\s+(?:mine|ours|included))", t) or \
        re.search(r"\b(?:cut|missing|notch|removed|minus|without)\b[^.;\d]{0,30}" + dims, t)
    if not m:
        return None
    a, b = float(m.group(1)), float(m.group(2))
    near = t[max(0, m.start() - 40): m.end() + 45]
    front = bool(re.search(r"\bfront\b", near)) and not re.search(r"\b(?:back|rear)\b", near)
    left = bool(re.search(r"\bleft\b", near)) and not re.search(r"\bright\b", near)
    if a >= W - 5 or b >= L - 5 or a < 2 or b < 2:
        return None
    pts = [(0.0, 0.0), (W, 0.0), (W, L - b), (W - a, L - b), (W - a, L), (0.0, L)]      # cut at the back right
    if front:
        pts = [(0.0, 0.0), (W - a, 0.0), (W - a, b), (W, b), (W, L), (0.0, L)]
    if left:
        pts = [(W - x, y) for x, y in reversed(pts)]
    k = min(range(len(pts)), key=lambda i: (pts[i][1], pts[i][0]))       # the road edge first, as for every other shape
    pts = pts[k:] + pts[:k]
    return {"kind": "L-shaped", "polygon": pts,
            "note": f"L-shaped plot: {W:g} x {L:g} ft with {a:g} x {b:g} ft missing at the {'front' if front else 'back'} {'left' if left else 'right'}"}


def plot_size_from_shape(brief: str) -> Optional[Tuple[float, float]]:
    """Width x depth of the rectangle around a shaped plot when the brief gives only its edges, e.g. "tapered plot
    30 ft on the road, 40 ft at the back, 60 ft deep" -> (40, 60), or corner points -> their bounding box."""
    t = (brief or "").lower()
    _q = quad_from_sides(four_sides(brief) or {"front": 0.0, "rear": 0.0, "left": 0.0, "right": 0.0}) if four_sides(brief) else None
    _q = _q or triangle_from_sides(brief)
    if _q:
        # up to the next 1/8 ft, the planner's own step: the rectangle around the plot, not the plot itself
        return (math.ceil(max(x for x, _ in _q["polygon"]) * 8 - 1e-6) / 8, math.ceil(max(y for _, y in _q["polygon"]) * 8 - 1e-6) / 8)
    pts = re.findall(r"\(\s*" + _NUM + r"\s*,\s*" + _NUM + r"\s*\)", t)
    if len(pts) >= 3:
        xs, ys = [float(a) for a, _ in pts], [float(b) for _, b in pts]
        if max(xs) - min(xs) > 0 and max(ys) - min(ys) > 0:
            return round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2)
    depth = re.search(_NUM + r"\s*(?:ft|feet|')?\s*(?:deep|depth|long|in depth)", t) or \
        re.search(r"(?:depth|deep|length)\s*(?:is|of|=|:)?\s*" + _NUM, t)
    front = re.search(_NUM + r"\s*(?:ft|feet|')?\s*(?:on|at|along|facing)\s*the\s*(?:road|street|front)", t) or \
        re.search(r"(?:front|road side|road)\s*(?:side|width|edge)?\s*(?:is|of|=|:)?\s*" + _NUM, t)
    rear = re.search(_NUM + r"\s*(?:ft|feet|')?\s*(?:at|on|along)\s*the\s*(?:back|rear)", t) or \
        re.search(r"(?:back|rear)\s*(?:side|width|edge)?\s*(?:is|of|=|:)?\s*" + _NUM, t)
    if depth and (front or rear):
        w = max(float(front.group(1)) if front else 0.0, float(rear.group(1)) if rear else 0.0)
        if w > 0:
            return w, float(depth.group(1))
    return None


def _shape_from_text(t: str, plot_w: float, plot_l: float) -> Optional[Dict[str, Any]]:
    W, L = float(plot_w or 0), float(plot_l or 0)
    # explicit corner points: "corners (0,0) (40,0) (46,70) (0,70)"
    pts = re.findall(r"\(\s*" + _NUM + r"\s*,\s*" + _NUM + r"\s*\)", t)
    if len(pts) >= 3 and re.search(r"\b(corners?|points?|vertices|coordinates|shape)\b", t):
        poly = [(float(a), float(b)) for a, b in pts]
        return {"kind": "polygon", "polygon": poly, "note": f"plot drawn from the {len(poly)} corner points given"}
    sides = four_sides(t)
    quad = quad_from_sides(sides) if sides else None
    if quad:
        return quad
    tri = triangle_from_sides(t)
    if tri:
        return tri
    if W <= 0 or L <= 0:
        return None
    cut = l_shape(t, W, L)
    if cut:
        return cut
    if re.search(r"\btriang(le|ular)\b", t):
        if re.search(r"right[\s\-]?angled?|right\s*triangle", t):
            side = "right" if re.search(r"(?:square|straight|90)[^.;,]{0,20}\bright\b", t) else "left"
            poly = [(0.0, 0.0), (W, 0.0), (0.0, L)] if side == "left" else [(0.0, 0.0), (W, 0.0), (W, L)]
            return {"kind": "triangle", "polygon": poly,
                    "note": f"right-angled triangle plot: {W:g} ft on the road, {L:g} ft deep along the {side} side"}
        return {"kind": "triangle", "polygon": [(0.0, 0.0), (W, 0.0), (W / 2.0, L)],
                "note": f"triangle plot: {W:g} ft on the road, narrowing to a point {L:g} ft back"}
    if re.search(r"\btrapez(ium|oid)\b|\btapered\b|\bwider\s+at\s+the\s+(back|rear|front)\b|\bnarrow(er)?\s+at\b", t):
        rear = re.search(r"(?:back|rear)\s*(?:side|width|edge)?\s*(?:is|of|=|:)?\s*" + _NUM, t) or \
            re.search(_NUM + r"\s*(?:ft|feet|')?\s*(?:at|on|along)\s*the\s*(?:back|rear)", t)
        front = re.search(r"front\s*(?:side|width|edge)?\s*(?:is|of|=|:)?\s*" + _NUM, t) or \
            re.search(_NUM + r"\s*(?:ft|feet|')?\s*(?:at|on|along|facing)\s*the\s*(?:front|road|street)", t)
        wf = float(front.group(1)) if front else W
        wr = float(rear.group(1)) if rear else (W * 0.7 if re.search(r"narrow(er)?\s+at\s+the\s+(back|rear)", t) else W)
        if abs(wf - wr) < 0.5:
            return None
        bw = max(wf, wr)
        poly = [((bw - wf) / 2, 0.0), ((bw + wf) / 2, 0.0), ((bw + wr) / 2, L), ((bw - wr) / 2, L)]
        return {"kind": "trapezoid", "polygon": poly,
                "note": f"tapered plot: {wf:g} ft on the road, {wr:g} ft at the back, {L:g} ft deep"}
    if re.search(r"\b(l[\s\-]?shaped?(?!\s*(?:house|home|plan|layout|design|kitchen|stair|sofa|lounge))|irregular|odd[\s\-]?shaped?|pentagon|five[\s\-]sided)\b", t):
        return {"kind": "unknown", "polygon": None,
                "note": "irregular plot without corner points: give them like (0,0) (40,0) (46,70) (0,70)"}
    return None


def parse_plot_context(brief: str, plot_w: float = 0.0, plot_l: float = 0.0) -> Dict[str, Any]:
    """Facing, corner and shape read from the client's words. Empty values mean 'not said'."""
    t = " " + (brief or "").lower().replace("’", "'") + " "
    t = re.sub(r"\bfeet\b|\bfoot\b|\bft\.?\b|'", " ft ", t)
    out: Dict[str, Any] = {"facing": None, "corner": False, "corner_road": None, "roads": [], "shape": None,
                           "understood": [], "assumptions": []}
    m = re.search(_DIR + r"[\s\-]*(?:facing|face|faced|open|opening)\b", t) or \
        re.search(r"\bfac(?:ing|es|e)\s*(?:the\s*)?" + _DIR, t) or \
        re.search(r"\b(?:main\s*)?road\s*(?:is\s*)?(?:on|at|to(?:wards)?)\s*(?:the\s*)?" + _DIR, t) or \
        re.search(_DIR + r"\s*(?:side\s*)?(?:main\s*)?road\b", t)
    if m:
        out["facing"] = _dir_name(m.group(1))
        out["understood"].append(f"{out['facing']}-facing plot (main road on the {out['facing']})")
    if re.search(r"(?:^|[,;.\n]|\band)\s*(?:it\s*is\s*|its\s*)?(?:a\s*)?corner\s*(?=$|[,;.\n])|\bcorner\s*(plot|house|property|lot|side)\b|\bon\s*a\s*corner\b|\btwo\s*roads\b|\b2\s*roads\b|\bdouble\s*road\b", t):
        out["corner"] = True
        dirs = [_dir_name(d) for d in re.findall(_DIR, t)]
        other = next((d for d in dirs if d != out["facing"] and out["facing"] and
                      d in plan_axes(out["facing"]).values() and d not in (plan_axes(out["facing"])["rear"],)), None)
        side = None
        if other:
            ax = plan_axes(out["facing"])
            side = "left" if ax["left"] == other else ("right" if ax["right"] == other else None)
        if side is None:
            mm = re.search(r"\b(left|right)\s*(?:hand\s*)?(?:side\s*)?(?:link\s*|side\s*|service\s*|second\s*)?(?:road|street|lane|gali)\b|"
                           r"\b(?:road|street|lane|gali|corner)\s*(?:is\s*|comes\s*)?(?:on|at|to|from)?\s*(?:the\s*|its\s*|my\s*)?(left|right)\b|"
                           r"\b(left|right)\s*(?:hand\s*)?(?:side\s*)?corner\b", t)
            side = next((g for g in mm.groups() if g), None) if mm else None
        if side is None:
            side = "right"
            out["assumptions"].append("corner plot: the side road was not named, so it was put on the right "
                                      "(as seen from the main road)")
        out["corner_road"] = side
        ax = plan_axes(out["facing"])
        out["understood"].append(f"corner plot: link road on the {side}" + (f" ({ax[side]})" if ax else ""))
    rw = re.search(r"\b" + _NUM + r"\s*ft\s*(?:wide\s*)?(?:main\s*)?road", t)
    lw = re.search(r"\b" + _NUM + r"\s*ft\s*(?:wide\s*)?(?:link|side|service)\s*(?:road|street|lane)", t)
    out["roads"] = [{"side": "front", "kind": "main", "width_ft": float(rw.group(1)) if rw else 40.0}]
    if out["corner"]:
        out["roads"].append({"side": out["corner_road"], "kind": "link", "width_ft": float(lw.group(1)) if lw else 30.0})
    shape = _shape_from_text(t, plot_w, plot_l)
    if shape:
        out["shape"] = shape
        if shape.get("polygon"):
            out["understood"].append(shape["note"])
        else:
            out["assumptions"].append(shape["note"])
    ax = plan_axes(out["facing"])
    out["compass"] = ax
    out["north_angle_deg"] = north_angle_deg(out["facing"])
    return out


def _x_interval(poly, y: float) -> Optional[Tuple[float, float]]:
    from shapely.geometry import LineString
    minx, _, maxx, _ = poly.bounds
    seg = poly.intersection(LineString([(minx - 1, y), (maxx + 1, y)]))
    if seg.is_empty:
        return None
    xs = []
    for g in getattr(seg, "geoms", [seg]):
        if hasattr(g, "coords"):
            xs += [c[0] for c in g.coords]
    return (min(xs), max(xs)) if xs else None


def largest_rect(polygon: List[Tuple[float, float]], front_sb: float, rear_sb: float, side_sb: float,
                 step: float = 0.5) -> Optional[Dict[str, float]]:
    """Prefers a house at least 26 ft wide (a workable 5 Marla width) and at most 54 ft deep; falls back to the
    narrowest the engine can plan (22 ft)."""
    best = None
    for min_w in (26.9, MIN_HOUSE_W + 0.9):          # what is left after rounding the walls to half feet
        r = _largest_rect(polygon, front_sb, rear_sb, side_sb, step, min_w)
        if r and r["y1"] - r["y0"] >= 38.0:
            return r
        if r and (best is None or r["y1"] - r["y0"] > best["y1"] - best["y0"] + 4.0):
            best = r                  # shallow: a narrower but deeper piece is easier to plan
    return best


def _largest_rect(polygon, front_sb, rear_sb, side_sb, step, min_w) -> Optional[Dict[str, float]]:
    """Largest axis-aligned rectangle inside the plot that keeps the setbacks: front from y = 0, rear from the
    back of the plot, and side_sb from every other edge (slanted edges included)."""
    from shapely.geometry import Polygon
    poly = Polygon(polygon)
    if not poly.is_valid or poly.area <= 0:
        return None
    inner = poly.buffer(-max(side_sb, 0.01), join_style=2)
    if inner.is_empty:
        return None
    if inner.geom_type == "MultiPolygon":
        inner = max(inner.geoms, key=lambda g: g.area)
    ymax = poly.bounds[3]
    y0 = max(front_sb, inner.bounds[1])
    best = None
    y1 = min(ymax - rear_sb, y0 + MAX_HOUSE_D)
    while y1 > y0 + MIN_HOUSE_D - 1e-6:
        lo, hi = -1e9, 1e9
        ok = True
        y = y0
        while y <= y1 + 1e-6:
            iv = _x_interval(inner, y)
            if not iv:
                ok = False
                break
            lo, hi = max(lo, iv[0]), min(hi, iv[1])
            y += 1.0
        iv = _x_interval(inner, y1)
        if ok and iv:
            lo, hi = max(lo, iv[0]), min(hi, iv[1])
            if hi - lo >= min_w:
                area = (hi - lo) * (y1 - y0)
                # a wide, shallow piece cannot hold porch + lounge + bedrooms one behind the other: a deeper one is
                # worth more than its area (an L-shaped plot is built along its long arm)
                area *= min(1.0, ((y1 - y0) / 40.0) ** 2)
                if best is None or area > best["area"]:
                    best = {"x0": round(lo, 2), "x1": round(hi, 2), "y0": round(y0, 2), "y1": round(y1, 2),
                            "area": round(area, 1)}
        y1 -= step
    return best


def site_setbacks(ctx: Dict[str, Any], plot_w: float, plot_l: float, bylaw: Optional[Dict[str, Any]] = None,
                  asked: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """Setbacks (in the site planner's terms) that put the house inside the shaped plot / off the link road.
    Returns {"setbacks": {...}, "notes": [...], "rect": {...} | None}."""
    b = bylaw or {}
    asked = dict(asked or {})
    f_sb = max(float(b.get("front") or 0.0), float(asked.get("front") or 0.0))
    r_sb = max(float(b.get("rear") or 0.0), float(asked.get("rear") or 0.0))
    s_sb = float(b.get("side") or 0.0)
    out: Dict[str, Any] = {"setbacks": {}, "notes": [], "rect": None}
    shape = (ctx or {}).get("shape") or {}
    if shape.get("polygon"):
        # a one-side rule (LDA "5 ft on one side") is shared between the two slanted sides; 2.5 ft stays open
        # along every edge so the walls can be built and maintained
        side_clear = max(s_sb / 2.0 if b.get("one_side") else s_sb, 2.5)
        rect = largest_rect(shape["polygon"], f_sb, r_sb, side_clear)
        if rect:
            # the planner works in half feet: round inwards, or a wall could end up over the slanted line
            rect = dict(rect, x0=math.ceil(rect["x0"] * 2 - 1e-6) / 2, x1=math.floor(rect["x1"] * 2 + 1e-6) / 2)
            out["rect"] = rect
            out["setbacks"] = {"front": rect["y0"], "rear": round(plot_l - rect["y1"], 2),
                               "left": rect["x0"], "right": round(plot_w - rect["x1"], 2)}
            if b.get("one_side") and max(out["setbacks"]["left"], out["setbacks"]["right"]) < s_sb:
                # straight sides (an L-shaped plot): the one open side strip keeps its full width
                if shape.get("kind") == "L-shaped":
                    out["setbacks"]["left"], out["setbacks"]["right"] = 0.0, max(s_sb, round(out["setbacks"]["left"] + out["setbacks"]["right"], 2))
                else:
                    out["setbacks"]["right"] = s_sb            # slanted sides: the house only gets narrower, never crosses the line
            out["notes"].append(f"{shape['kind']} plot: the house is planned in the largest rectangle that fits "
                                f"inside the setbacks ({rect['x1'] - rect['x0']:.1f} x {rect['y1'] - rect['y0']:.1f} ft); "
                                "the leftover corners are lawn")
        else:
            out["notes"].append(f"{shape['kind']} plot: no rectangle of at least {MIN_HOUSE_W:g} x {MIN_HOUSE_D:g} ft "
                                "fits inside the setbacks")
    if (ctx or {}).get("corner"):
        side = ctx.get("corner_road") or "right"
        need = max(s_sb, CORNER_SIDE_MIN_FT)
        cur = float(out["setbacks"].get(side) or asked.get(side) or 0.0)
        if cur < need:
            out["setbacks"][side] = need
        other = "left" if side == "right" else "right"
        if s_sb > 0 and not b.get("one_side"):
            # the rule asks for an open strip on BOTH sides: the inner side keeps it too (otherwise the site
            # planner asks the client about a setback the engine itself chose)
            cur_o = float(out["setbacks"].get(other) or asked.get(other) or 0.0)
            if cur_o < s_sb:
                out["setbacks"][other] = s_sb
        out["notes"].append(f"corner plot: {need:g} ft kept open along the {side}-side link road"
                            + ("" if s_sb >= CORNER_SIDE_MIN_FT else
                               " (the rule data has no corner-side figure for this society: please confirm)"))
    return out
