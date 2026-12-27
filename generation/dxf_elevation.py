"""Front elevation for the DXF export: a drafted elevation, not a wireframe.

The geometry is the one the PNG elevation uses (plan_elevation.build_front_view + front_compose), so the drawing always
belongs to the floor plans. What this module does is draft it:

* hidden lines are removed: every element is an outline with a depth, and nearer outlines cut the farther ones
* walls, parapets with coping, slabs, sunshades, tiled eaves, columns, plinth, railings, tank
* windows with frame, mullions and sill; panelled doors; arched heads where the style has them; plan tags (W4, D1)
* brick / stone / timber hatches at true size, ground hatch, line weights by importance
* real DIMENSION objects for heights and widths, level marks, numbered keynotes with a finishes list
* a second version with the boundary wall, gates and pillars (as seen from the street)

Units are feet: x across the plot, z up (drawn as y).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from shapely.geometry import LineString, Polygon, box
from shapely.ops import linemerge, unary_union

ELEV_LAYERS: List[Tuple[str, int, int, str]] = [
    # name, ACI colour, lineweight (1/100 mm), linetype
    ("A-ELEV-WALL", 7, 35, "Continuous"),
    ("A-ELEV-ROOF", 30, 35, "Continuous"),
    ("A-ELEV-GLAZ", 140, 18, "Continuous"),
    ("A-ELEV-DOOR", 32, 25, "Continuous"),
    ("A-ELEV-RAIL", 9, 18, "Continuous"),
    ("A-ELEV-TRIM", 8, 18, "Continuous"),
    ("A-ELEV-PATT", 8, 9, "Continuous"),
    ("A-ELEV-GRND", 7, 70, "Continuous"),
    ("A-ELEV-SITE", 7, 30, "Continuous"),
    ("A-ELEV-LEVL", 8, 13, "DASHED"),
    ("A-ELEV-DIMS", 140, 18, "Continuous"),
    ("A-ELEV-TEXT", 7, 25, "Continuous"),
]

WALL, ROOF, GLAZ, DOOR, RAIL, TRIM = ("A-ELEV-WALL", "A-ELEV-ROOF", "A-ELEV-GLAZ", "A-ELEV-DOOR", "A-ELEV-RAIL",
                                      "A-ELEV-TRIM")


def ft_in(v: float) -> str:
    n = int(round(abs(v) * 12))
    return f"{'-' if v < -0.04 else ''}{n // 12}'-{n % 12}\""


class _Item:
    """One element: what it hides (opaque), its lines and its hatches, at depth y."""

    def __init__(self, y: float, opaque: Optional[Polygon] = None):
        self.y, self.opaque = y, opaque
        self.lines: List[Tuple[str, LineString, Optional[int]]] = []
        self.hatch: List[Tuple[str, Polygon]] = []
        self.key: Optional[str] = None            # keynote text

    def ring(self, layer, poly: Polygon, lw=None):
        self.lines.append((layer, LineString(poly.exterior.coords), lw))
        return self

    def line(self, layer, *pts, lw=None):
        self.lines.append((layer, LineString(pts), lw))
        return self


def _arc(cx, cz, r, a0, a1, n=20):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def _rect_item(y, x0, z0, x1, z1, layer, lw=None) -> _Item:
    p = box(x0, z0, x1, z1)
    return _Item(y, p).ring(layer, p, lw)


def _opening(o: Dict[str, Any], rec) -> _Item:
    x0, x1, z0, z1, y = o["x0"], o["x1"], o["z0"], o["z1"], o["y"] - 0.02
    w = x1 - x0
    is_door = o["kind"] in ("main_door", "balcony_door")
    arched = rec.opening_shape in ("arched", "cusped") and o["kind"] != "ventilator" and w >= 2.0
    spring = z1 - 0.3 * w if arched else z1
    lay = DOOR if is_door else GLAZ
    if arched:
        head = _arc((x0 + x1) / 2, spring, w / 2, 0, 180)
        outer = Polygon([(x0, z0), (x1, z0)] + head)
    else:
        outer = box(x0, z0, x1, z1)
    it = _Item(y, outer.buffer(0.01, join_style=2)).ring(lay, outer, 25)
    f = 0.2
    inner = outer.buffer(-f, join_style=2)
    if inner.is_empty:
        return it
    it.ring(lay, inner)

    def cut(*pts):
        g = LineString(pts).intersection(inner)
        for s in getattr(g, "geoms", [g]):
            if s.geom_type == "LineString" and s.length > 0.05:
                it.lines.append((lay, s, None))

    if o["kind"] == "main_door":
        n = 2 if w > 4.2 else 1
        for i in range(1, n):
            cut((x0 + i * w / n, z0), (x0 + i * w / n, z1 + w))
        for i in range(n):
            a, b = x0 + i * w / n + 0.45, x0 + (i + 1) * w / n - 0.45
            h = (spring - z0 - 0.9) / 3
            for k in range(3):
                q = z0 + 0.45 + k * (h + 0.1)
                it.ring(lay, box(a, q, b, q + h - 0.1))
            hx = b + 0.2 if i == 0 else a - 0.2
            it.lines.append((lay, LineString(_arc(hx, z0 + 3.4, 0.09, 0, 360, 10)), None))
    else:
        nv, nh = 1, 1
        pat = rec.window_frame.mullion_pattern
        if o["kind"] == "ventilator":
            nv = 2 if w > 2.5 else 1
        elif o["kind"] == "balcony_door":
            nv = 2 if w > 3.6 else 1
        elif pat == "single_cross":
            nv, nh = 2, 2
        elif pat == "georgian_multipanel":
            nv, nh = max(2, int(round(w / 1.4))), 3
        elif pat == "industrial_grid":
            nv, nh = max(3, int(round(w / 1.1))), 4
        else:
            nv = max(1, int(round(w / 2.4)))
        for i in range(1, nv):
            xx = x0 + i * w / nv
            cut((xx - 0.05, z0), (xx - 0.05, z1 + w))
            cut((xx + 0.05, z0), (xx + 0.05, z1 + w))
        for j in range(1, nh):
            cut((x0, z0 + j * (spring - z0) / nh), (x1, z0 + j * (spring - z0) / nh))
        if arched:
            cut((x0, spring), (x1, spring))
        for k in range(nv):                        # glass marks
            a = x0 + (k + 0.32) * w / nv
            for d in (0.0, 0.22):
                cut((a + d, z0 + (spring - z0) * 0.42), (a + d + 0.5, z0 + (spring - z0) * 0.42 + 0.9))
    if o["kind"] == "window":
        sill = box(x0 - 0.3, z0 - 0.3, x1 + 0.3, z0)
        it.opaque = it.opaque.union(sill)
        it.ring(TRIM, sill, 25)
    if arched:                                     # stone surround
        ring = Polygon([(x0 - 0.4, spring)] + [(x0 - 0.4, spring)] + _arc((x0 + x1) / 2, spring, w / 2 + 0.4, 180, 0) +
                       [(x1 + 0.4, spring)] + _arc((x0 + x1) / 2, spring, w / 2, 0, 180))
        if ring.is_valid:
            it.opaque = it.opaque.union(ring)
            it.ring(TRIM, ring)
    return it


def _tiles(y, x0, x1, zb, h=1.6, ov=1.0) -> _Item:
    p = Polygon([(x0 - ov, zb), (x1 + ov, zb), (x1 + ov - 0.9, zb + h), (x0 - ov + 0.9, zb + h)])
    it = _Item(y, p).ring(ROOF, p)
    x = x0 - ov + 0.7
    while x < x1 + ov - 0.1:
        g = LineString([(x, zb), (x, zb + h)]).intersection(p)
        if g.geom_type == "LineString" and g.length > 0.1:
            it.lines.append((ROOF, g, 13))
        x += 0.7
    for t in (0.33, 0.66):
        it.line(ROOF, (x0 - ov + 0.9 * t, zb + h * t), (x1 + ov - 0.9 * t, zb + h * t), lw=13)
    it.key = "Clay tile eave on RCC / timber support, tiles to approved sample"
    return it


def _railing(y, x0, x1, z0, z1, rec) -> List[_Item]:
    t = rec.railings.type
    up = z0 + 0.9
    out = [_rect_item(y, x0, z0, x1, up, WALL)]
    r = _Item(y - 0.01, box(x0, z1 - 0.18, x1, z1)).ring(RAIL, box(x0, z1 - 0.18, x1, z1))
    if t == "glass":
        n = max(1, int(round((x1 - x0) / 4.0)))
        for i in range(1, n):
            r.line(RAIL, (x0 + i * (x1 - x0) / n, up), (x0 + i * (x1 - x0) / n, z1 - 0.18))
        for i in range(n):
            a = x0 + (i + 0.4) * (x1 - x0) / n
            r.line(RAIL, (a, up + 0.5), (a + 0.6, up + 1.4), lw=9)
        r.key = "Toughened glass railing with metal handrail"
    elif t == "timber":
        z = up + 0.3
        while z < z1 - 0.3:
            r.ring(RAIL, box(x0, z, x1, z + 0.18))
            z += 0.45
        r.key = "Horizontal timber railing"
    elif t in ("balustrade", "jaali"):
        x = x0 + 0.35
        while x < x1 - 0.3:
            m = (up + z1) / 2
            for pts in ([(x, up), (x + 0.09, m), (x, z1 - 0.18)], [(x + 0.32, up), (x + 0.23, m), (x + 0.32, z1 - 0.18)]):
                r.line(RAIL, *pts)
            x += 0.7
        r.key = "Precast concrete balustrade" if t == "balustrade" else "Jaali (perforated) railing"
    else:
        x = x0 + 0.3
        while x < x1 - 0.1:
            r.line(RAIL, (x, up), (x, z1 - 0.18))
            x += 0.45
        r.key = "MS / wrought iron railing, painted"
    out.append(r)
    return out


def _gate_items(g: Dict[str, Any]) -> List[_Item]:
    x0, x1, h, t, y = g["x0"], g["x1"], g["h"], g["type"], 0.05
    solid = t in ("solid_panel", "perforated", "timber_panel", "timber_arched")
    it = _Item(y, box(x0, 0.2, x1, h) if solid else None).ring("A-ELEV-SITE", box(x0, 0.2, x1, h), 30)
    if t == "horizontal_slat":
        z = 0.45
        while z < h - 0.3:
            it.ring(RAIL, box(x0 + 0.1, z, x1 - 0.1, z + 0.28))
            z += 0.42
    elif solid:
        n = max(1, int(round((x1 - x0) / 2.2)))
        for i in range(n):
            a, b = x0 + 0.2 + i * (x1 - x0 - 0.4) / n, x0 + 0.2 + (i + 1) * (x1 - x0 - 0.4) / n
            for q0, q1 in ((0.5, h * 0.5), (h * 0.5 + 0.15, h - 0.3)):
                it.ring(RAIL, box(a + 0.12, q0, b - 0.12, q1))
    else:
        x = x0 + 0.35
        while x < x1 - 0.2:
            it.line(RAIL, (x, 0.2), (x, h))
            x += 0.4
        for z in (0.55, h - 0.4):
            it.line(RAIL, (x0, z), (x1, z), lw=25)
    if g["kind"] == "car" and x1 - x0 > 6.0:
        m = (x0 + x1) / 2
        it.line("A-ELEV-SITE", (m, 0.2), (m, h), lw=30)
    it.key = "Main gate: MS frame, painted" if g["kind"] == "car" else "Wicket gate"
    return [it]


def _collect(layout: Dict[str, Any], street: bool):
    from generation.front_compose import compose
    from generation.plan_elevation import _tank_from_massing, build_front_view
    from generation.style_recipes import STYLE_RECIPES
    spec = layout.get("front_spec") if isinstance(layout.get("front_spec"), dict) and layout["front_spec"].get("boxes") \
        else compose(layout, style=layout.get("style"))
    rec = STYLE_RECIPES[spec["recipe_key"]]
    m = build_front_view(layout)
    H = m["heights"]
    items: List[_Item] = []
    facade = next((c.material for c in rec.cladding_zones if c.location == "all_facade"), "plaster")
    tiled = rec.parapet_roof.type in ("tiled_canopy", "sloped_tile")
    for f in m["faces"]:
        it = _rect_item(f["y"], f["x0"], f["z0"], f["x1"], f["z1"], WALL)
        if facade in ("brick", "stone", "travertine"):
            it.hatch.append((facade, it.opaque))
            it.key = "Fair-faced brickwork, 9 x 3 in, flush pointed" if facade == "brick" else "Stone facing"
        elif f["level"] == 0:
            it.key = "Cement plaster, weather-shield paint (ground floor)"
        elif not f["roof_block"]:
            it.key = "Cement plaster, weather-shield paint (upper floor)"
        items.append(it)
        if f["level"] == 0 and H["plinth"] > 0.1:
            p = _rect_item(f["y"] - 0.05, f["x0"], 0.0, f["x1"], H["plinth"], WALL)
            p.hatch.append(("stone", p.opaque))
            p.key = f"Plinth {ft_in(H['plinth'])} high, stone / split-face finish"
            items.append(p)
        if f["roof_block"]:
            items.append(_tiles(f["y"] - 0.02, f["x0"], f["x1"], f["z1"], 1.8, 0.8) if tiled else
                         _rect_item(f["y"] - 0.02, f["x0"] - 0.3, f["z1"], f["x1"] + 0.3, f["z1"] + 0.6, ROOF))
    for p in m["porches"]:
        items.append(_rect_item(p["y"] + 0.3, p["x0"], 0.0, p["x1"], H["plinth"] * 0.5, TRIM))
        if rec.projections.has_canopy_tiles:
            items.append(_tiles(p["y"] - 0.3, p["x0"], p["x1"], p["z1"] + 0.25, 1.3, 0.8))
    for o in m["openings"]:
        it = _opening(o, rec)
        items.append(it)
        if rec.projections.has_sunshades and o["kind"] in ("window", "balcony_door") and rec.opening_shape == "rect":
            top = o["z1"] + 0.35
            s = _rect_item(o["y"] - 0.03, o["x0"] - 0.6, top, o["x1"] + 0.6, top + 0.4, TRIM, 25)
            s.key = "RCC sunshade (chajja) with drip"
            items.append(s)
    for s in m["slabs"]:
        th = H["slab"] + 0.25
        ext = 0.6 if s.get("porch") else 0.4
        items.append(_rect_item(s["y"] - 0.04, s["x0"] - ext, s["z"] - th, s["x1"] + ext, s["z"], WALL))
    for c in m["columns"]:
        rnd = rec.columns.type in ("round", "tuscan")
        if rnd:
            items.append(_rect_item(c["y"] - 0.05, c["x0"] + 0.1, c["z0"], c["x1"] - 0.1, c["z1"], WALL))
            items.append(_rect_item(c["y"] - 0.06, c["x0"] - 0.15, c["z0"], c["x1"] + 0.15, c["z0"] + 0.6, WALL))
            items.append(_rect_item(c["y"] - 0.06, c["x0"] - 0.25, c["z1"] - 0.8, c["x1"] + 0.25, c["z1"], WALL))
        else:
            items.append(_rect_item(c["y"] - 0.05, c["x0"], 0.0, c["x1"], c["z1"], WALL))
    for p in m["parapets"]:
        if p["kind"] == "terrace":
            items += _railing(p["y"] - 0.02, p["x0"], p["x1"], p["z0"], p["z1"], rec)
            continue
        it = _rect_item(p["y"], p["x0"], p["z0"], p["x1"], p["z1"], WALL)
        if facade == "brick":
            it.hatch.append(("brick", it.opaque))
        items.append(it)
        if tiled:
            items.append(_tiles(p["y"] - 0.05, p["x0"], p["x1"], p["z1"] - 0.3))
        else:
            c = _rect_item(p["y"] - 0.02, p["x0"] - 0.25, p["z1"] - 0.3, p["x1"] + 0.25, p["z1"], ROOF)
            c.key = f"Parapet {ft_in(p['z1'] - p['z0'])} high with coping"
            items.append(c)
    names = {"frame": "Projecting box frame, plaster finish, dark tone", "soffit": "Timber-look soffit band",
             "fin": "Vertical fins", "glass_slot": "Full-height fixed glazing", "jaali": "Jaali screen",
             "pilaster": "Pilaster"}
    for b in (q for q in spec.get("boxes", []) if not q.get("side")):
        k = b["kind"]
        if k in ("roof_tiles", "boundary_panel", "light"):
            continue
        it = _rect_item(b["y0"] - 0.03, b["x0"], b["z0"], b["x1"], b["z1"], GLAZ if k == "glass_slot" else TRIM, 25)
        mat = str(b.get("material") or "")
        if mat in ("stone", "marble", "travertine", "brick", "wood"):
            it.hatch.append(("stone" if mat in ("marble", "travertine") else mat, it.opaque))
        if k == "jaali":
            it.hatch.append(("jaali", it.opaque))
        it.key = f"{mat.capitalize()} cladding" if k == "cladding" else names.get(k)
        items.append(it)
    tank = _tank_from_massing(layout, spec)
    if tank:
        zr = H["plinth"] + m["storeys"] * H["ftf"]
        x0, x1, z0, z1 = tank["x0"], tank["x1"], zr + tank["dz0"], zr + tank["dz1"]
        it = _rect_item(tank["y"], x0, z0, x1, z1, TRIM)
        for q in (0.25, 0.5, 0.75):
            it.line(TRIM, (x0, z0 + (z1 - z0) * q), (x1, z0 + (z1 - z0) * q), lw=13)
        it.key = "Overhead water tank"
        items.append(it)
        items.append(_rect_item(tank["y"], (x0 + x1) / 2 - 0.6, z1, (x0 + x1) / 2 + 0.6, z1 + 0.35, TRIM))
        if tank.get("stand"):
            for lx in (x0 + 0.1, x1 - 0.25):
                items.append(_rect_item(tank["y"], lx, z0 - (tank.get("leg") or 3.0), lx + 0.15, z0, TRIM))
    # steel spiral stair to the mumty roof / tank platform, as in the 3D model
    try:
        from generation.massing_render import build_massing
        from generation.render3d import spiral_steps
        sp = next((s_ for s_ in build_massing(layout, style=layout.get("style"), front=spec)["solids"]
                   if s_["role"] == "spiral"), None)
    except Exception:
        sp = None
    if sp:
        cx, cy, r = (sp["x0"] + sp["x1"]) / 2, (sp["y0"] + sp["y1"]) / 2, (sp["x1"] - sp["x0"]) / 2
        pole = _rect_item(cy, cx - 0.12, sp["z0"], cx + 0.12, sp["z1"] + 3.0, TRIM)
        pole.key = "MS spiral stair, 4'-6\" dia, painted"
        prev = None
        for a0, a1, z in spiral_steps(sp):
            xs = [cx + r * math.cos(a0), cx + r * math.cos(a1), cx]
            am = (a0 + a1) / 2
            bx = cx + r * math.cos(am)
            pole.line(TRIM, (min(xs), z), (max(xs), z), lw=13)
            pole.line(TRIM, (bx, z), (bx, z + 3.0), lw=9)
            if prev:
                pole.line(TRIM, prev, (bx, z + 3.0), lw=18)
            prev = (bx, z + 3.0)
        items.append(pole)
    if street:
        bd = spec["boundary"]
        for a, b in bd["segments"]:
            w = _rect_item(0.1, a, 0.0, b, bd["h"], "A-ELEV-SITE")
            w.key = f"Boundary wall {ft_in(bd['h'])} high, plastered"
            items.append(w)
            items.append(_rect_item(0.08, a - 0.1, bd["h"], b + 0.1, bd["h"] + 0.3, "A-ELEV-SITE"))
        for p in bd["pillars"]:
            items.append(_rect_item(0.02, p["x0"], 0.0, p["x1"], p["h"], "A-ELEV-SITE", 35))
            items.append(_rect_item(0.01, p["x0"] - 0.15, p["h"], p["x1"] + 0.15, p["h"] + 0.3, "A-ELEV-SITE"))
        for g in bd["gates"]:
            items += _gate_items(g)
    return items, m, spec, rec


def _hatch(msp, kind: str, poly, ex: float):
    # the AR-* patterns are defined in inches: 1/12 gives true size in a drawing in feet
    for g in getattr(poly, "geoms", [poly]):
        if g.geom_type != "Polygon" or g.area < 0.6:
            continue
        h = msp.add_hatch(color=256, dxfattribs={"layer": "A-ELEV-PATT"})
        if kind == "jaali":
            h.set_pattern_fill("ANSI37", scale=4.0, color=256)
        elif kind == "brick":
            h.set_pattern_fill("AR-BRSTD", scale=1.0 / 12.0, color=256)
        elif kind == "wood":
            h.set_pattern_fill("LINE", scale=2.0, angle=90, color=256)
        else:
            h.set_pattern_fill("AR-B816", scale=1.0 / 12.0, color=256)
        h.paths.add_polyline_path([(ex + x, z) for x, z in g.exterior.coords[:-1]], is_closed=True)
        for r in g.interiors:
            h.paths.add_polyline_path([(ex + x, z) for x, z in r.coords[:-1]], is_closed=True)


def draw_front_elevation(doc, msp, layout: Dict[str, Any], ex: float, street: bool = False,
                         tags: Optional[Dict[str, str]] = None, text=None, dim=None) -> Dict[str, Any]:
    """Draws one elevation with its left plot corner at x = ex. `text(txt, pos, h, layer, align)` and
    `dim(p1, p2, base, vertical)` are the exporter's helpers. Returns the drawing's extents and level data."""
    items, m, spec, rec = _collect(layout, street)
    W = float(m["plot_width"])
    H = m["heights"]
    mask = None
    seen: Dict[str, Tuple[float, float]] = {}
    hatches = []
    for it in sorted(items, key=lambda i: i.y):                # near to far
        for layer, ln, lw in it.lines:
            g = ln if mask is None else ln.difference(mask)
            if g.is_empty:
                continue
            if g.geom_type == "MultiLineString":
                g = linemerge(g)
            for s in getattr(g, "geoms", [g]):
                if s.geom_type != "LineString" or s.length < 0.04:
                    continue
                pts = [(ex + x, z) for x, z in s.simplify(0.002).coords]
                att = {"layer": layer}
                if lw:
                    att["lineweight"] = lw
                closed = len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6
                msp.add_lwpolyline(pts[:-1] if closed else pts, close=closed, dxfattribs=att)
        vis = None
        if it.opaque is not None:
            vis = it.opaque if mask is None else it.opaque.difference(mask)
            mask = it.opaque if mask is None else unary_union([mask, it.opaque])
        for kind, poly in it.hatch:
            hatches.append((kind, vis if vis is not None else poly))
        if it.key and it.key not in seen:
            area = vis if vis is not None and not vis.is_empty else None
            if area is None and it.lines and not (mask is not None and it.opaque is not None):
                area = it.lines[0][1].envelope
            if area is not None and area.area > 0.15:
                big = max(getattr(area, "geoms", [area]), key=lambda a: a.area)
                rp = big.representative_point()
                seen[it.key] = (rp.x, rp.y)
    for kind, poly in hatches:
        _hatch(msp, kind, poly, ex)

    # ground line with earth hatch
    g0, g1 = -4.0, W + 4.0
    msp.add_lwpolyline([(ex + g0, 0), (ex + g1, 0)], dxfattribs={"layer": "A-ELEV-GRND", "lineweight": 70})
    h = msp.add_hatch(color=256, dxfattribs={"layer": "A-ELEV-PATT"})
    h.set_pattern_fill("ANSI31", scale=3.0, color=256)
    h.paths.add_polyline_path([(ex + g0, 0), (ex + g1, 0), (ex + g1, -0.7), (ex + g0, -0.7)], is_closed=True)

    # levels
    st = m["storeys"]
    names = ["GROUND FLOOR", "FIRST FLOOR", "SECOND FLOOR", "THIRD FLOOR", "FOURTH FLOOR"]
    roof_z = H["plinth"] + st * H["ftf"]
    levels = [(0.0, "ROAD LEVEL")]
    levels += [(H["plinth"] + i * H["ftf"], f"{names[i] if i < len(names) else f'LEVEL {i}'} FFL") for i in range(st)]
    levels += [(roof_z, "ROOF SLAB"), (roof_z + H["parapet"], "PARAPET TOP")]
    rb = [f for f in m["faces"] if f["roof_block"]]
    if rb:
        levels.append((max(f["z1"] for f in rb), "MUMTY TOP"))
    prev = -9.0
    lx = ex + W + 5.0
    for z, nm in levels:
        ty = max(z, prev + 1.75)
        prev = ty
        msp.add_line((ex - 1.0, z), (lx + 0.6, z), dxfattribs={"layer": "A-ELEV-LEVL"})
        if ty - z > 0.05:
            msp.add_line((lx + 0.6, z), (lx + 1.2, ty), dxfattribs={"layer": "A-ELEV-TEXT", "lineweight": 13})
        msp.add_line((lx + 1.2, ty), (lx + 13.0, ty), dxfattribs={"layer": "A-ELEV-TEXT", "lineweight": 13})
        tri = [(lx + 1.9, ty), (lx + 1.45, ty + 0.55), (lx + 2.35, ty + 0.55)]
        msp.add_lwpolyline(tri, close=True, dxfattribs={"layer": "A-ELEV-TEXT", "lineweight": 13})
        half = msp.add_hatch(color=256, dxfattribs={"layer": "A-ELEV-TEXT"})
        half.paths.add_polyline_path([tri[0], ((tri[1][0] + tri[2][0]) / 2, ty + 0.55), tri[2]], is_closed=True)
        text(f"{'%%p' if z < 0.01 else '+'}{ft_in(z)}  {nm}", (lx + 2.7, ty + 0.18), 0.55, "A-ELEV-TEXT", "BOTTOM_LEFT")

    # dimensions: heights on the left (chain + overall), widths below
    zs = [z for z, _ in levels]
    for a, b in zip(zs, zs[1:]):
        if b - a > 0.2:
            dim((ex, a), (ex, b), (ex - 4.5, a), True, "A-ELEV-DIMS")
    dim((ex, 0.0), (ex, zs[-1]), (ex - 7.5, 0.0), True, "A-ELEV-DIMS")
    if street:
        bd = spec["boundary"]
        cuts = sorted({0.0, W, *[round(v, 3) for g in bd["gates"] for v in (g["x0"], g["x1"])]})
    else:
        cuts = sorted({0.0, W, round(m["build_x0"], 3), round(m["build_x1"], 3),
                       *[round(v, 3) for p in m["porches"] for v in (p["x0"], p["x1"])]})
    cuts = [c for i, c in enumerate(cuts) if i == 0 or c - cuts[i - 1] > 0.4]
    for a, b in zip(cuts, cuts[1:]):
        dim((ex + a, -0.7), (ex + b, -0.7), (ex + a, -2.4), False, "A-ELEV-DIMS")
    dim((ex, -0.7), (ex + W, -0.7), (ex, -4.2), False, "A-ELEV-DIMS")

    # door / window tags of the plan
    if not street:
        for o in m["openings"]:
            t = (tags or {}).get(str(o.get("id")))
            if not t or o["kind"] == "ventilator":
                continue
            cx, cz = (o["x0"] + o["x1"]) / 2, (o["z0"] + 0.75)
            if mask is not None and any(i.y < o["y"] - 0.1 and i.opaque is not None and i.opaque.contains(box(cx - .1, cz - .1, cx + .1, cz + .1))
                                        for i in items):
                continue
            msp.add_circle((ex + cx, cz), 0.62, dxfattribs={"layer": "A-ELEV-TEXT", "lineweight": 13})
            text(t, (ex + cx, cz), 0.42, "A-ELEV-TEXT", "MIDDLE_CENTER")

    # keynotes and finishes list
    top_z = max([z for z, _ in levels] + [i.opaque.bounds[3] for i in items if i.opaque is not None])
    y = -9.6
    keep = list(seen.items())[:12]
    text("FINISHES AND KEYNOTES", (ex - 6.0, y), 0.7, "A-ELEV-TEXT", "MIDDLE_LEFT")
    y -= 1.5
    half_n = (len(keep) + 1) // 2
    for i, (label, (kx, kz)) in enumerate(keep):
        n = str(i + 1)
        col, row = divmod(i, half_n)
        px, py = ex - 5.4 + col * max(28.0, (W + 24.0) / 2), y - row * 1.35
        for c in ((ex + kx, kz), (px, py)):
            msp.add_lwpolyline([(c[0] + 0.58 * math.cos(math.radians(60 * q)), c[1] + 0.58 * math.sin(math.radians(60 * q)))
                                for q in range(6)], close=True, dxfattribs={"layer": "A-ELEV-TEXT", "lineweight": 13})
            text(n, c, 0.45, "A-ELEV-TEXT", "MIDDLE_CENTER")
        text(label, (px + 1.0, py), 0.5, "A-ELEV-TEXT", "MIDDLE_LEFT")
    y -= half_n * 1.35 + 0.3
    text(f"Style: {rec.name}. Openings, levels and widths are taken from the floor plans.", (ex - 6.0, y), 0.45,
         "A-ELEV-TEXT", "MIDDLE_LEFT")
    title = "FRONT ELEVATION" if not street else "STREET ELEVATION WITH BOUNDARY WALL AND GATE"
    text(title, (ex + W / 2, -6.6), 1.2, "A-ANNO-TTLB", "MIDDLE_CENTER")
    hw = len(title) * 0.5
    msp.add_line((ex + W / 2 - hw, -7.5), (ex + W / 2 + hw, -7.5), dxfattribs={"layer": "A-ANNO-TTLB"})
    return {"extents": (ex - 10.0, y - 1.0, ex + W + 19.5, top_z + 2.0), "title": title.split(" WITH")[0], "model": m}
