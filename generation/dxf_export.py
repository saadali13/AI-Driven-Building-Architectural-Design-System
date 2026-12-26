"""AutoCAD DXF export of a whole design, built from the same DrawingModel as the PNG/SVG/PDF sheets.

Model space holds, side by side and in feet ($INSUNITS = 2): every floor (ground, first, ..., roof), the front
elevation, the street elevation with gate and boundary wall, and the door / window schedule. Paper space holds one
ready-to-plot A2 sheet per drawing (A-101 ..., A-201 ...) with border, title block and a viewport at an architectural
scale. Dimensions are real DIMENSION objects. AIA-style layers:

  A-WALL        wall outlines            A-WALL-PATT   solid wall fill (hatch)
  A-DOOR        door leaves and swings   A-GLAZ        window jambs and glass lines
  A-FURN        furniture (block inserts, one block per furniture type and size)
  A-FURN-PLNT   trees and planting       A-FURN-CARS   cars in the porch
  A-STRS        stair treads, handrail, UP arrow and break line
  A-SITE        plot boundary, setback lines, gate     A-GRID   structural grid lines and bubbles
  A-ANNO-TEXT   room names and sizes     A-ANNO-DIMS   dimension strings
  A-ANNO-TTLB   floor titles and the title text
  A-ROOF        parapet lines on the roof plan, terrace edges
  A-ELEV-*      front elevation (see generation/dxf_elevation.py)

Furniture is written as named blocks (for example FURN_bed_queen_6x7) so an architect can select, move or
replace every bed at once in AutoCAD. Nothing here changes the design: it only reads layout_geometry.json.
"""
from __future__ import annotations

import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from generation.dxf_elevation import ELEV_LAYERS, draw_front_elevation, ft_in

LAYERS: List[Tuple[str, int, int, str]] = [
    # name, ACI colour, lineweight (1/100 mm), linetype
    ("A-WALL", 7, 50, "Continuous"),
    ("A-WALL-PATT", 8, 13, "Continuous"),
    ("A-DOOR", 1, 25, "Continuous"),
    ("A-GLAZ", 4, 25, "Continuous"),
    ("A-FURN", 8, 18, "Continuous"),
    ("A-FURN-PLNT", 3, 13, "Continuous"),
    ("A-FURN-CARS", 9, 18, "Continuous"),
    ("A-STRS", 6, 18, "Continuous"),
    ("A-SITE", 42, 35, "Continuous"),
    ("A-SITE-SETB", 30, 18, "DASHED"),
    ("A-GRID", 9, 13, "CENTER"),
    ("A-ANNO-TEXT", 7, 25, "Continuous"),
    ("A-ANNO-DIMS", 140, 18, "Continuous"),
    ("A-ANNO-TTLB", 7, 35, "Continuous"),
    ("A-ROOF", 30, 25, "Continuous"),
    ("A-SCHD", 7, 18, "Continuous"),
    ("A-SHBD", 7, 50, "Continuous"),
    ("A-VPRT", 9, 0, "Continuous"),
] + ELEV_LAYERS

FLOOR_GAP_FT = 30.0


def _xy(p, dx: float = 0.0, dy: float = 0.0) -> Tuple[float, float]:
    return (float(p[0]) + dx, float(p[1]) + dy)


def _safe_block_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]", "_", s)[:200]


def _furniture_block(doc, item: Dict[str, Any]) -> Optional[str]:
    """Block for one furniture item, drawn about the item centre from its (already rotated) primitives."""
    prims = item.get("primitives") or {}
    w = float(item.get("w_ft") or 0.0)
    l = float(item.get("l_ft") or 0.0)
    if w <= 0 or l <= 0:
        return None
    typ = str(item.get("type") or item.get("symbol_id") or "item")
    rot = int(item.get("rotation_deg") or 0)
    name = _safe_block_name(f"FURN_{typ}_{w:.2f}x{l:.2f}_r{rot}".replace(".", "p"))
    if name in doc.blocks:
        return name
    blk = doc.blocks.new(name=name)
    att = {"layer": "0"}   # entities on layer 0 take the layer of the INSERT
    hw, hl = w / 2.0, l / 2.0
    if "tree" in typ or "plant" in typ or "shrub" in typ:
        r = min(hw, hl)
        blk.add_circle((0, 0), r, dxfattribs=att)
        blk.add_circle((0, 0), r * 0.15, dxfattribs=att)
        for k in range(8):   # canopy outline as a soft scalloped ring + branches
            a = 2 * math.pi * k / 8
            blk.add_arc((r * 0.78 * math.cos(a), r * 0.78 * math.sin(a)), r * 0.32,
                        math.degrees(a) - 70, math.degrees(a) + 70, dxfattribs=att)
            blk.add_line((0, 0), (r * 0.6 * math.cos(a), r * 0.6 * math.sin(a)), dxfattribs=att)
        return name
    ob = prims.get("outer_box") or [-hw, -hl, hw, hl]
    blk.add_lwpolyline([(ob[0], ob[1]), (ob[2], ob[1]), (ob[2], ob[3]), (ob[0], ob[3])], close=True, dxfattribs=att)
    for r in prims.get("detail_rects", []) or []:
        if len(r) == 4:
            blk.add_lwpolyline([(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])], close=True, dxfattribs=att)
    for ln in prims.get("detail_lines", []) or []:
        if len(ln) == 2:
            blk.add_line(_xy(ln[0]), _xy(ln[1]), dxfattribs=att)
    for c in prims.get("detail_circles", []) or []:
        if len(c) == 3 and float(c[2]) > 0:
            blk.add_circle((float(c[0]), float(c[1])), float(c[2]), dxfattribs=att)
    for a in prims.get("detail_arcs", []) or []:
        try:   # [cx, cy, r, start_deg, end_deg]
            if len(a) >= 5 and float(a[2]) > 0:
                blk.add_arc((float(a[0]), float(a[1])), float(a[2]), float(a[3]), float(a[4]), dxfattribs=att)
        except (TypeError, ValueError):
            pass
    return name


def _setup(doc) -> None:
    for lt in ("DASHED", "CENTER"):
        if lt not in doc.linetypes:
            try:
                doc.linetypes.add(lt, pattern=[0.5, 0.3, -0.2] if lt == "DASHED" else [1.0, 0.6, -0.15, 0.1, -0.15],
                                  description=lt)
            except Exception:
                pass
    for name, col, lw, lt in LAYERS:
        if name not in doc.layers:
            lay = doc.layers.add(name, color=col)
            lay.dxf.lineweight = lw
            if lt in doc.linetypes:
                lay.dxf.linetype = lt
    if "ARCH" not in doc.styles:
        try:
            doc.styles.add("ARCH", font="arial.ttf")
        except Exception:
            pass
    doc.layers.get("A-VPRT").dxf.plot = 0      # viewport frames do not print
    if "ARCH-FT" not in doc.dimstyles:
        ds = doc.dimstyles.add("ARCH-FT")
        ds.dxf.dimtxsty = "ARCH"
        ds.dxf.dimtxt, ds.dxf.dimtsz, ds.dxf.dimexe, ds.dxf.dimexo, ds.dxf.dimgap = 0.45, 0.28, 0.35, 0.35, 0.15
        ds.dxf.dimtad, ds.dxf.dimtih, ds.dxf.dimtoh, ds.dxf.dimtix, ds.dxf.dimtofl = 1, 0, 0, 1, 1
        ds.dxf.dimlfac, ds.dxf.dimlunit, ds.dxf.dimzin = 12.0, 4, 3          # drawn in feet, read in feet and inches
        ds.dxf.dimclrd = ds.dxf.dimclre = ds.dxf.dimclrt = 256
    doc.header["$DIMSTYLE"] = "ARCH-FT"
    doc.header["$INSUNITS"] = 2        # feet
    doc.header["$MEASUREMENT"] = 0     # imperial
    doc.header["$LTSCALE"] = 2.0
    doc.header["$LWDISPLAY"] = 1


def _text(msp, txt: str, pos, height: float, layer: str, align: str = "MIDDLE_CENTER") -> None:
    from ezdxf.enums import TextEntityAlignment
    if not txt:
        return
    t = msp.add_text(str(txt), dxfattribs={"layer": layer, "height": height, "style": "ARCH"})
    t.set_placement(pos, align=getattr(TextEntityAlignment, align))


def _dim(msp, p1, p2, base, vertical: bool, layer: str = "A-ANNO-DIMS") -> None:
    """A real linear dimension that reads in feet and inches."""
    v = abs(p2[1] - p1[1]) if vertical else abs(p2[0] - p1[0])
    d = msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=90 if vertical else 0, text=ft_in(v), dimstyle="ARCH-FT",
                           dxfattribs={"layer": layer})
    d.render()


def _roof_lines(msp, layout: Dict[str, Any], level: int, dx: float) -> None:
    """Edges the room walls do not show: the parapet round the roof (roof plan) and terrace / balcony edges."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    floors = {int(f.get("level", i)): f for i, f in enumerate(layout.get("floors") or [])}
    storeys = int(layout.get("storeys") or max(1, len(floors) - 1))
    open_c = {"outdoor", "ots", "pool", "lawn", "open", "void", "terrace", "balcony", "garden", "passage"}

    def rc(r):
        return box(float(r["x_ft"]), float(r["y_ft"]), float(r["x_ft"]) + float(r["w_ft"]),
                   float(r["y_ft"]) + float(r["l_ft"]))

    def double(g, t):
        for p in getattr(g, "geoms", [g]):
            if p.is_empty or p.area < 4:
                continue
            for q in (p, p.buffer(-t, join_style=2)):
                for ring in ([q.exterior] if q.geom_type == "Polygon" else []):
                    msp.add_lwpolyline([(x + dx, y) for x, y in ring.coords[:-1]], close=True,
                                       dxfattribs={"layer": "A-ROOF"})

    here = floors.get(level) or {}
    if level >= storeys:
        below = floors.get(storeys - 1) or {}
        rooms = [rc(r) for r in below.get("rooms") or [] if str(r.get("category", "")).lower() not in open_c]
        if rooms:
            double(unary_union(rooms).buffer(0.02, join_style=2), 0.5)
    elif level > 0:
        for r in here.get("rooms") or []:
            nm = str(r.get("name", "")).upper()
            if any(k in nm for k in ("TERRACE", "BALCONY")):
                double(rc(r), 0.3)


def _draw_floor(doc, msp, dm: Dict[str, Any], dx: float, floor_title: str) -> None:
    meta = dm.get("metadata") or {}
    env = dm.get("plot_envelope") or {}
    plot_w = float(meta.get("plot_w") or 0) or max((p[0] for p in env.get("outer_boundary") or [[35, 0]]), default=35.0)
    plot_l = float(meta.get("plot_l") or 0) or max((p[1] for p in env.get("outer_boundary") or [[0, 65]]), default=65.0)

    # site: plot boundary, setbacks, gate
    boundary = env.get("outer_boundary") or [[0, 0], [plot_w, 0], [plot_w, plot_l], [0, plot_l]]
    msp.add_lwpolyline([_xy(p, dx) for p in boundary], close=True, dxfattribs={"layer": "A-SITE"})
    sb = env.get("setbacks") or {}
    f_sb, r_sb, s_sb = float(sb.get("front_ft") or 0), float(sb.get("rear_ft") or 0), float(sb.get("side_ft") or 0)
    if f_sb > 0 or r_sb > 0 or s_sb > 0:
        msp.add_lwpolyline([(dx + s_sb, f_sb), (dx + plot_w - s_sb, f_sb), (dx + plot_w - s_sb, plot_l - r_sb),
                            (dx + s_sb, plot_l - r_sb)], close=True, dxfattribs={"layer": "A-SITE-SETB"})
    for g in dm.get("gates") or []:
        try:
            x0, x1, y = float(g["x0"]), float(g["x1"]), float(g.get("y", 0))
            msp.add_line((dx + x0, y - 0.25), (dx + x1, y - 0.25), dxfattribs={"layer": "A-SITE"})
            msp.add_line((dx + x0, y + 0.25), (dx + x1, y + 0.25), dxfattribs={"layer": "A-SITE"})
            _text(msp, str(g.get("label") or "GATE"), (dx + (x0 + x1) / 2, y - 1.2), 0.6, "A-ANNO-TEXT")
        except (KeyError, TypeError, ValueError):
            pass

    # walls: outline + solid fill
    for w in dm.get("walls") or []:
        ext = w.get("exterior") or w.get("polygon") or []
        if len(ext) < 3:
            continue
        rings = [r for r in (w.get("interiors") or []) if len(r) >= 3]
        try:
            h = msp.add_hatch(color=8, dxfattribs={"layer": "A-WALL-PATT"})
            h.paths.add_polyline_path([_xy(p, dx) for p in ext], is_closed=True)
            for ring in rings:
                h.paths.add_polyline_path([_xy(p, dx) for p in ring], is_closed=True)
        except Exception:
            pass
        msp.add_lwpolyline([_xy(p, dx) for p in ext], close=True, dxfattribs={"layer": "A-WALL"})
        for ring in rings:
            msp.add_lwpolyline([_xy(p, dx) for p in ring], close=True, dxfattribs={"layer": "A-WALL"})

    # doors: every leaf with its swing
    for d in dm.get("doors") or []:
        leaves = d.get("leaves") or []
        if not leaves and d.get("leaf_line"):
            leaves = [{"hinge": d["leaf_line"][0], "tip": d["leaf_line"][1], "radius": d.get("arc_radius", 3.0),
                       "theta1": d.get("arc_start_deg", 0.0), "theta2": d.get("arc_end_deg", 90.0)}]
        for lf in leaves:
            try:
                hx, hy = _xy(lf["hinge"], dx)
                tx, ty = _xy(lf["tip"], dx)
                msp.add_line((hx, hy), (tx, ty), dxfattribs={"layer": "A-DOOR"})
                msp.add_arc((hx, hy), float(lf.get("radius") or math.hypot(tx - hx, ty - hy)),
                            float(lf.get("theta1", 0.0)), float(lf.get("theta2", 90.0)), dxfattribs={"layer": "A-DOOR"})
            except (KeyError, TypeError, ValueError):
                continue
        op = d.get("opening") or []
        if len(op) == 2:   # threshold line
            msp.add_line(_xy(op[0], dx), _xy(op[1], dx), dxfattribs={"layer": "A-DOOR"})
        if d.get("tag") and len(op) == 2:
            mx = (op[0][0] + op[1][0]) / 2 + dx
            my = (op[0][1] + op[1][1]) / 2
            _text(msp, d["tag"], (mx, my), 0.35, "A-DOOR")

    # windows: jambs + glass lines
    for wn in dm.get("windows") or []:
        gls = [gl for gl in (wn.get("glazing_lines") or []) if len(gl) == 2]
        for gl in gls:
            msp.add_line(_xy(gl[0], dx), _xy(gl[1], dx), dxfattribs={"layer": "A-GLAZ"})
        if len(gls) >= 2:
            a, b = gls[0], gls[-1]
            msp.add_line(_xy(a[0], dx), _xy(b[0], dx), dxfattribs={"layer": "A-GLAZ"})
            msp.add_line(_xy(a[1], dx), _xy(b[1], dx), dxfattribs={"layer": "A-GLAZ"})

    # stairs
    for st in dm.get("stairs") or []:
        for tr in st.get("treads") or []:
            ln = tr.get("line") or []
            if len(ln) == 2:
                msp.add_line(_xy(ln[0], dx), _xy(ln[1], dx), dxfattribs={"layer": "A-STRS"})
        hr = st.get("handrail_line") or []
        if len(hr) == 2:
            msp.add_line(_xy(hr[0], dx), _xy(hr[1], dx), dxfattribs={"layer": "A-STRS"})
        br = st.get("break_line") or []
        if len(br) == 2:
            msp.add_line(_xy(br[0], dx), _xy(br[1], dx), dxfattribs={"layer": "A-STRS"})
        ua = st.get("up_arrow") or {}
        if ua.get("start") and ua.get("end"):
            s, e = _xy(ua["start"], dx), _xy(ua["end"], dx)
            if ua.get("path"):
                pts_ = [_xy(q, dx) for q in ua["path"]]
                msp.add_lwpolyline(pts_, dxfattribs={"layer": "A-STRS"})
                s = pts_[-2]
            else:
                msp.add_line(s, e, dxfattribs={"layer": "A-STRS"})
            ang = math.atan2(e[1] - s[1], e[0] - s[0])
            for da in (2.6, -2.6):
                msp.add_line(e, (e[0] + 0.6 * math.cos(ang + da), e[1] + 0.6 * math.sin(ang + da)),
                             dxfattribs={"layer": "A-STRS"})
            _text(msp, ua.get("label") or "UP", (s[0], s[1] - 0.6), 0.4, "A-STRS")

    # furniture as block inserts
    for it in dm.get("furniture") or []:
        name = _furniture_block(doc, it)
        if not name:
            continue
        typ = str(it.get("type") or "")
        layer = "A-FURN-CARS" if typ.startswith("car") or typ == "motorbike" else ("A-FURN-PLNT" if any(
            k in typ for k in ("tree", "plant", "shrub")) else "A-FURN")
        cx = float(it.get("x_ft", 0)) + float(it.get("w_ft", 0)) / 2.0 + dx
        cy = float(it.get("y_ft", 0)) + float(it.get("l_ft", 0)) / 2.0
        msp.add_blockref(name, (cx, cy), dxfattribs={"layer": layer})

    # grids
    for gb in dm.get("grids") or []:
        ln = gb.get("line") or []
        if len(ln) == 2:
            msp.add_line(_xy(ln[0], dx), _xy(ln[1], dx), dxfattribs={"layer": "A-GRID"})
        if gb.get("bubble_pos"):
            bp = _xy(gb["bubble_pos"], dx)
            msp.add_circle(bp, 0.85, dxfattribs={"layer": "A-GRID"})
            _text(msp, gb.get("label", ""), bp, 0.6, "A-GRID")

    # room names and sizes: turned to run along a narrow room, on a masked background so furniture does not cross them
    taken: List[Tuple[float, float, float, float]] = []
    for lbl in dm.get("labels") or []:
        pos = lbl.get("pos") or [0, 0]
        name, size = str(lbl.get("name") or ""), str(lbl.get("dimensions") or "")
        if not name:
            continue
        bb = lbl.get("room_bbox")
        rw, rl = (bb[2] - bb[0], bb[3] - bb[1]) if bb else (99.0, 99.0)
        h = 0.55
        need = max(len(name), len(size)) * h * 0.72
        rot = 0
        if need > rw - 0.6 and rl > rw:
            rot = 90
        room = rl if rot else rw
        if need > room - 0.4:
            h = max(0.32, h * (room - 0.4) / need)
        m = msp.add_mtext(f"{name}\\P{size}" if size else name,
                          dxfattribs={"layer": "A-ANNO-TEXT", "char_height": h, "style": "ARCH", "rotation": rot})
        m.set_location(_xy(pos, dx), attachment_point=5)   # middle centre
        m.dxf.bg_fill, m.dxf.box_fill_scale = 3, 1.15       # mask with the drawing background
        hw_, hh_ = (h * 1.4, need / 2) if rot else (need / 2, h * 1.4)
        taken.append((pos[0] - hw_, pos[1] - hh_, pos[0] + hw_, pos[1] + hh_))
    for lm in dm.get("level_marks") or []:
        if lm.get("pos"):
            lx_, ly_ = float(lm["pos"][0]), float(lm["pos"][1])
            half = len(str(lm.get("label", ""))) * 0.4 * 0.36
            for _ in range(8):       # step clear of a room name under it
                if not any(a < lx_ + half and c > lx_ - half and b < ly_ + 0.3 and d_ > ly_ - 0.3 for a, b, c, d_ in taken):
                    break
                ly_ -= 0.7
            _text(msp, lm.get("label", ""), (lx_ + dx, ly_), 0.4, "A-ANNO-TEXT")

    # dimensions: grid line to grid line, then overall, on the bottom and the left
    gx = sorted({round(float(g["coord_ft"]), 3) for g in dm.get("grids") or [] if g.get("axis") == "X"})
    gy = sorted({round(float(g["coord_ft"]), 3) for g in dm.get("grids") or [] if g.get("axis") == "Y"})
    for a, b in zip(gx, gx[1:]):
        if len(gx) > 2 and b - a > 0.4:
            _dim(msp, (dx + a, 0), (dx + b, 0), (dx + a, -3.4), False)
    for a, b in zip(gy, gy[1:]):
        if len(gy) > 2 and b - a > 0.4:
            _dim(msp, (dx + plot_w, a), (dx + plot_w, b), (dx + plot_w + 2.6, a), True)
    _dim(msp, (dx, 0), (dx + plot_w, 0), (dx, -5.2), False)
    _dim(msp, (dx + plot_w, 0), (dx + plot_w, plot_l), (dx + plot_w + 4.4, 0), True)

    _text(msp, floor_title, (dx + plot_w / 2.0, -7.6), 1.4, "A-ANNO-TTLB")
    tb = dm.get("title_block") or {}
    sub = "  |  ".join(str(x) for x in (tb.get("plot_size"), tb.get("authority"), "Units: feet") if x)
    _text(msp, sub, (dx + plot_w / 2.0, -9.4), 0.7, "A-ANNO-TTLB")


def _schedule(msp, rows: List[Tuple[str, ...]], x: float) -> Tuple[float, float, float, float]:
    """Door and window schedule as a ruled table. Returns its extents."""
    head = ("TAG", "FLOOR", "ROOM", "TYPE", "WIDTH", "HEIGHT", "SILL")
    wid = (4.0, 8.0, 14.0, 12.0, 6.0, 6.0, 6.0)
    rh, top = 1.3, 40.0
    total = sum(wid)
    _text(msp, "DOOR AND WINDOW SCHEDULE", (x + total / 2, top + 1.6), 1.0, "A-ANNO-TTLB")
    n = len(rows) + 1
    for r in range(n + 1):
        msp.add_line((x, top - r * rh), (x + total, top - r * rh), dxfattribs={"layer": "A-SCHD"})
    cx = x
    for w in (0.0,) + wid:
        cx += w
        msp.add_line((cx, top), (cx, top - n * rh), dxfattribs={"layer": "A-SCHD"})
    for r, row in enumerate((head,) + tuple(rows)):
        cx = x
        for v, w in zip(row, wid):
            _text(msp, v, (cx + 0.3, top - (r + 0.5) * rh), 0.5 if r == 0 else 0.45, "A-SCHD", "MIDDLE_LEFT")
            cx += w
    _text(msp, "Widths are from the floor plans. Heights and sills are the design defaults used in the elevation; confirm "
               "before ordering.", (x, top - n * rh - 1.0), 0.42, "A-SCHD", "MIDDLE_LEFT")
    return (x - 2.0, top - n * rh - 2.5, x + total + 2.0, top + 3.5)


# paper: ISO A2 landscape, millimetres. Scales are the usual architectural ones (name, 1:n)
_SCALES = (('3/8" = 1\'-0"', 32), ('1/4" = 1\'-0"', 48), ('3/16" = 1\'-0"', 64), ('1/8" = 1\'-0"', 96),
           ('3/32" = 1\'-0"', 128), ('1/16" = 1\'-0"', 192), ('1/32" = 1\'-0"', 384))
_PW, _PH, _MARGIN, _STRIP = 594.0, 420.0, 10.0, 92.0


def _sheet(doc, name: str, no: str, title: str, ext, layout: Dict[str, Any], north: bool, first: bool) -> None:
    """One plot-ready sheet: border, title strip on the right, viewport on the drawing at the largest scale that fits."""
    lay_name = f"{no} {title}"[:60]
    if first and "Layout1" in doc.layouts:
        doc.layouts.rename("Layout1", lay_name)
        psp = doc.layout(lay_name)
    else:
        psp = doc.layouts.new(lay_name)
    psp.page_setup(size=(_PW, _PH), margins=(0, 0, 0, 0), units="mm")
    aw, ah = _PW - 2 * _MARGIN - _STRIP - 8, _PH - 2 * _MARGIN - 8
    w_ft, h_ft = ext[2] - ext[0], ext[3] - ext[1]
    label, n = next(((lb, k) for lb, k in _SCALES if w_ft * 304.8 / k <= aw and h_ft * 304.8 / k <= ah), _SCALES[-1])
    vx, vy = _MARGIN + 4 + aw / 2, _PH / 2
    vw, vh = w_ft * 304.8 / n, h_ft * 304.8 / n      # the frame is cut to this drawing: its neighbours stay out
    vp = psp.add_viewport(center=(vx, vy), size=(vw, vh), view_center_point=((ext[0] + ext[2]) / 2, (ext[1] + ext[3]) / 2),
                          view_height=h_ft)
    vp.dxf.layer = "A-VPRT"
    bd = {"layer": "A-SHBD"}

    def rect(x0, y0, x1, y1, lw=50):
        psp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs=dict(bd, lineweight=lw))

    rect(_MARGIN, _MARGIN, _PW - _MARGIN, _PH - _MARGIN, 70)
    x0, x1 = _PW - _MARGIN - _STRIP, _PW - _MARGIN
    psp.add_line((x0, _MARGIN), (x0, _PH - _MARGIN), dxfattribs=dict(bd, lineweight=50))

    def row(y, cap, val, h=3.6):
        psp.add_line((x0, y), (x1, y), dxfattribs=dict(bd, lineweight=18))
        _text(psp, cap, (x0 + 4, y - 5), 2.0, "A-ANNO-TTLB", "MIDDLE_LEFT")
        vals = val if isinstance(val, (list, tuple)) else [val]
        for i, v in enumerate(vals):
            _text(psp, v, (x0 + 4, y - 9.7 - h / 2 - i * (h + 2.4)), h, "A-ANNO-TTLB", "MIDDLE_LEFT")

    def wrap(t, k):
        out, cur = [], ""
        for w in str(t).split():
            if len(cur) + len(w) + 1 > k and cur:
                out.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}".strip()
        return out + [cur] if cur else out

    import datetime
    pw, pl = float(layout.get("plot_width_ft") or 0), float(layout.get("plot_length_ft") or 0)
    top = _PH - _MARGIN
    _text(psp, "ArchiCraft AI Studio", (x0 + 4, top - 10), 5.0, "A-ANNO-TTLB", "MIDDLE_LEFT")
    _text(psp, "Architectural design drawings", (x0 + 4, top - 17), 2.5, "A-ANNO-TTLB", "MIDDLE_LEFT")
    row(top - 24, "PROJECT", wrap(layout.get("project_title") or "House design", 30)[:3])
    row(top - 56, "PLOT", f"{ft_in(pw)} x {ft_in(pl)}")
    row(top - 76, "AUTHORITY", str(layout.get("authority") or "-").replace("_", " ")[:34])
    row(top - 96, "NOTES", ["Do not scale: use written dimensions.", "Check all sizes on site.",
                            "Issued for architect's check: to be", "completed and stamped by a PCATP",
                            "architect and a PEC engineer before", "submission or construction."], 2.3)
    row(150, "DRAWN BY", "ArchiCraft AI (automatic)", 3.0)
    row(132, "CHECKED BY (ARCHITECT)", "")
    row(112, "DATE", datetime.date.today().strftime("%d %b %Y"), 3.2)
    row(94, "SCALE (A2)", label, 3.4)
    row(76, "DRAWING", wrap(title, 24)[:2], 4.2)
    row(46, "SHEET", no, 11.0)
    if north:
        cx, cy = x1 - 16, 176
        psp.add_circle((cx, cy), 9, dxfattribs=dict(bd, lineweight=25))
        psp.add_lwpolyline([(cx, cy + 9), (cx - 3, cy - 6), (cx, cy - 3), (cx + 3, cy - 6)], close=True, dxfattribs=bd)
        _text(psp, "N", (cx, cy + 13), 4, "A-ANNO-TTLB")


def export_layout_dxf(layout: Dict[str, Any], out_path: str, front_spec: Optional[Dict[str, Any]] = None) -> str:
    """Write every floor of a design (layout_geometry.json) into one layered DXF. Returns out_path.
    front_spec: the street front chosen for this design (generation.front_compose); composed from the style if None."""
    if front_spec and front_spec.get("recipe_key"):
        layout = dict(layout, front_spec=front_spec)
    import ezdxf
    from generation.drawing_model import DrawingModelGenerator

    doc = ezdxf.new("R2010", setup=True)
    _setup(doc)
    msp = doc.modelspace()
    floors = sorted(layout.get("floors") or [], key=lambda f: int(f.get("level", 0)))
    if not floors:
        raise ValueError("This design has no floors to export.")
    plot_w = float(layout.get("plot_width_ft") or 35.0)
    plot_l = float(layout.get("plot_length_ft") or 65.0)
    dx = 0.0
    sheets: List[Tuple[str, Any, bool]] = []
    tags: Dict[str, str] = {}
    rows: List[Tuple[str, ...]] = []
    for fi, fl in enumerate(floors):
        dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx=int(fl.get("level", fi)), is_furnishing=True)
        title = str(fl.get("label") or (dm.get("title_block") or {}).get("drawing_title") or f"LEVEL {fi}").upper()
        if "PLAN" not in title:
            title += " PLAN"
        lv = int(fl.get("level", fi))
        _roof_lines(msp, layout, lv, dx)
        _draw_floor(doc, msp, dm, dx, title)
        sheets.append((title, (dx - 6.2, -10.3, dx + plot_w + 6.2, plot_l + 5.9), True))
        short = {0: "Ground", 1: "First", 2: "Second", 3: "Third"}.get(lv, f"Level {lv}")
        if lv >= int(layout.get("storeys") or 99):
            short = "Roof"
        names = {str(r.get("id")): str(r.get("name", "")).title() for r in fl.get("rooms") or []}
        for src, key in ((fl.get("windows") or [], "windows"), (fl.get("doors") or [], "doors")):
            for o in src:
                try:
                    s_, e_, c_ = float(o["s"]), float(o["e"]), float(o["coord"])
                except (KeyError, TypeError, ValueError):
                    continue
                mid = ((s_ + e_) / 2, c_) if o.get("orient") == "h" else (c_, (s_ + e_) / 2)
                for t in dm.get(key) or []:
                    seg = (t.get("glazing_lines") or [None, None])[len(t.get("glazing_lines") or [0, 0]) // 2] \
                        if key == "windows" else t.get("opening")
                    if not seg or len(seg) != 2 or \
                            math.hypot((seg[0][0] + seg[1][0]) / 2 - mid[0], (seg[0][1] + seg[1][1]) / 2 - mid[1]) > 0.6:
                        continue
                    tag = str(t.get("tag") or "")
                    tags[str(o.get("id"))] = tag
                    vent = o.get("kind") == "ventilator"
                    if key == "windows":
                        rows.append((tag, short, names.get(str(o.get("room_id")), "")[:20],
                                     "Ventilator" if vent else "Window", ft_in(e_ - s_), "1'-6\"" if vent else "4'-0\"",
                                     "6'-0\"" if vent else "3'-0\""))
                    else:
                        kind = "Main door" if str(o.get("kind", "")).startswith("main") else \
                            ("Opening" if o.get("kind") == "arch" else "Door")
                        rows.append((tag, short, names.get(str(o.get("room_id")), "")[:20], kind, ft_in(e_ - s_),
                                     "7'-6\"", "-"))
                    break
        dx += plot_w + FLOOR_GAP_FT
    for street in (False, True):
        try:
            el = draw_front_elevation(doc, msp, layout, dx + 6.0, street, tags,
                                      text=lambda *a: _text(msp, *a), dim=lambda *a: _dim(msp, *a))
            sheets.append((el["title"], el["extents"], False))
            dx = el["extents"][2] + 14.0
        except Exception as e:
            print(f"[DXF] {'street' if street else 'front'} elevation skipped: {type(e).__name__}: {e}")
    if rows:
        order = {"Ground": 0, "First": 1, "Second": 2, "Third": 3, "Roof": 9}
        rows.sort(key=lambda r: (order.get(r[1], 5), r[0][:1], int(re.sub(r"\D", "", r[0]) or 0)))
        sheets.append(("DOOR AND WINDOW SCHEDULE", _schedule(msp, rows, dx), False))
    plans = elevs = 0
    for i, (title, ext, is_plan) in enumerate(sheets):
        if is_plan:
            plans += 1
            no = f"A-{100 + plans}"
        elif "ELEVATION" in title:
            elevs += 1
            no = f"A-{200 + elevs}"
        else:
            no = "A-601"
        _sheet(doc, title, no, title, ext, layout, is_plan, i == 0)
    project = str(layout.get("project_title") or "ArchiCraft AI design")
    _text(msp, project, (0.0, -13.0), 1.0, "A-ANNO-TTLB", align="LEFT")
    _text(msp, "Generated by ArchiCraft AI. Check with a licensed architect before construction.", (0.0, -14.8),
          0.5, "A-ANNO-TTLB", align="LEFT")
    # rules applied, with their sources (cross-check in the admin console or the official document)
    try:
        from generation.rules_applied import report as _rules_report
        rep = layout.get("rules_applied") or _rules_report(layout)
        y = -17.0
        _text(msp, f"RULES APPLIED - {rep.get('authority', '')}", (0.0, y), 0.7, "A-ANNO-TTLB", align="LEFT")
        for it in rep.get("items") or []:
            y -= 1.1
            req = it.get("required")
            req = f"{req:g} ft" if isinstance(req, (int, float)) else str(req)
            des = it.get("design")
            des = f"{des:g} ft" if isinstance(des, (int, float)) else str(des)
            src = f"{it.get('rule_id')} {it.get('document', '')[:70]} cl.{it.get('clause', '')} p.{it.get('page', '')}" \
                if it.get("rule_id") else "engineering default"
            _text(msp, f"{it.get('label')}: required {req}, design {des}, {'met' if it.get('met') else 'NOT met'} - "
                       f"{src} [{it.get('status_label', '')}]", (0.0, y), 0.45, "A-ANNO-TEXT", align="LEFT")
    except Exception as e:
        print(f"[DXF] rules block skipped: {e}")
    d = os.path.dirname(out_path)
    if d:
        os.makedirs(d, exist_ok=True)
    doc.saveas(out_path)
    return out_path
