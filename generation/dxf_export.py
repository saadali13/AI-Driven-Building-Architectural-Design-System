"""AutoCAD DXF export of a whole design, built from the same DrawingModel as the PNG/SVG/PDF sheets.

One DXF file holds every floor side by side (ground, first, ..., roof) and the front elevation, in feet ($INSUNITS = 2), with
AIA-style layers:

  A-WALL        wall outlines            A-WALL-PATT   solid wall fill (hatch)
  A-DOOR        door leaves and swings   A-GLAZ        window jambs and glass lines
  A-FURN        furniture (block inserts, one block per furniture type and size)
  A-FURN-PLNT   trees and planting       A-FURN-CARS   cars in the porch
  A-STRS        stair treads, handrail, UP arrow and break line
  A-SITE        plot boundary, setback lines, gate     A-GRID   structural grid lines and bubbles
  A-ANNO-TEXT   room names and sizes     A-ANNO-DIMS   dimension strings
  A-ANNO-TTLB   floor titles and the title text

Furniture is written as named blocks (for example FURN_bed_queen_6x7) so an architect can select, move or
replace every bed at once in AutoCAD. Nothing here changes the design: it only reads layout_geometry.json.
"""
from __future__ import annotations

import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple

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
    ("A-SITE", 2, 35, "Continuous"),
    ("A-SITE-SETB", 2, 18, "DASHED"),
    ("A-GRID", 9, 13, "CENTER"),
    ("A-ANNO-TEXT", 7, 25, "Continuous"),
    ("A-ANNO-DIMS", 2, 18, "Continuous"),
    ("A-ANNO-TTLB", 7, 35, "Continuous"),
    ("A-ELEV-WALL", 7, 35, "Continuous"),
    ("A-ELEV-ROOF", 6, 35, "Continuous"),
    ("A-ELEV-GLAZ", 4, 25, "Continuous"),
    ("A-ELEV-DIMS", 2, 18, "Continuous"),
]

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
        layer = "A-FURN-CARS" if typ.startswith("car") else ("A-FURN-PLNT" if any(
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

    # room names and sizes
    for lbl in dm.get("labels") or []:
        pos = lbl.get("pos") or [0, 0]
        txt = str(lbl.get("name") or "")
        if lbl.get("dimensions"):
            txt += "\\P" + str(lbl["dimensions"])
        if txt:
            m = msp.add_mtext(txt, dxfattribs={"layer": "A-ANNO-TEXT", "char_height": 0.55, "style": "ARCH"})
            m.set_location(_xy(pos, dx), attachment_point=5)   # middle centre
    for lm in dm.get("level_marks") or []:
        if lm.get("pos"):
            _text(msp, lm.get("label", ""), _xy(lm["pos"], dx), 0.4, "A-ANNO-TEXT")

    # dimension strings
    for _side, chains in (dm.get("dimensions") or {}).items():
        for ch in chains or []:
            p1, p2 = ch.get("start"), ch.get("end")
            if not p1 or not p2:
                continue
            a, b = _xy(p1, dx), _xy(p2, dx)
            msp.add_line(a, b, dxfattribs={"layer": "A-ANNO-DIMS"})
            horiz = abs(b[1] - a[1]) < abs(b[0] - a[0])
            for p in (a, b):   # tick marks
                msp.add_line((p[0] - 0.3, p[1] - 0.3), (p[0] + 0.3, p[1] + 0.3), dxfattribs={"layer": "A-ANNO-DIMS"})
                if horiz:
                    msp.add_line((p[0], p[1] - 0.5), (p[0], p[1] + 0.5), dxfattribs={"layer": "A-ANNO-DIMS"})
                else:
                    msp.add_line((p[0] - 0.5, p[1]), (p[0] + 0.5, p[1]), dxfattribs={"layer": "A-ANNO-DIMS"})
            from ezdxf.enums import TextEntityAlignment
            t = msp.add_text(str(ch.get("text") or ""), dxfattribs={"layer": "A-ANNO-DIMS", "height": 0.45,
                                                                   "style": "ARCH",
                                                                   "rotation": 0.0 if horiz else 90.0})
            t.set_placement(((a[0] + b[0]) / 2 + (0 if horiz else -0.35), (a[1] + b[1]) / 2 + (0.35 if horiz else 0)),
                            align=TextEntityAlignment.BOTTOM_CENTER)

    _text(msp, floor_title, (dx + plot_w / 2.0, -7.5), 1.4, "A-ANNO-TTLB")
    tb = dm.get("title_block") or {}
    sub = "  |  ".join(str(x) for x in (tb.get("plot_size"), tb.get("authority"), "Units: feet") if x)
    _text(msp, sub, (dx + plot_w / 2.0, -9.6), 0.7, "A-ANNO-TTLB")


def _draw_front_elevation(msp, layout: Dict[str, Any], ex: float) -> bool:
    """Front elevation from the same massing model as the PNG elevation and the 3D views: every storey,
    parapets and mumty, and the street-side doors and windows at their plan positions. y in the DXF = height."""
    try:
        from generation import massing_render as _mr
        m = _mr.build_massing(layout)
        sol = sorted(_mr._merge_front([q for q in m["solids"] if q["z1"] > 0.4]), key=lambda q: (-q["y0"], q["z0"]))
    except Exception as e:
        print(f"[DXF] front elevation skipped: {e}")
        return False
    pw = float(layout.get("plot_width_ft") or 35.0)
    msp.add_line((ex - 5.0, 0), (ex + pw + 5.0, 0), dxfattribs={"layer": "A-ELEV-WALL", "lineweight": 50})
    for q in sol:
        lay = "A-ELEV-ROOF" if q.get("role") in ("parapet", "mumty", "cap") else "A-ELEV-WALL"
        msp.add_lwpolyline([(ex + q["x0"], q["z0"]), (ex + q["x1"], q["z0"]), (ex + q["x1"], q["z1"]),
                            (ex + q["x0"], q["z1"])], close=True, dxfattribs={"layer": lay})
        for o in q.get("open") or []:
            if o.get("face") != "front":
                continue
            a0, a1, z0, z1 = ex + o["a0"], ex + o["a1"], o["z0"], o["z1"]
            msp.add_lwpolyline([(a0, z0), (a1, z0), (a1, z1), (a0, z1)], close=True, dxfattribs={"layer": "A-ELEV-GLAZ"})
            msp.add_line(((a0 + a1) / 2, z0), ((a0 + a1) / 2, z1), dxfattribs={"layer": "A-ELEV-GLAZ"})
    levels = [(0.0, "ROAD LEVEL")] + [(z, "PLINTH / GROUND FFL" if i == 0 else f"LEVEL {i} FFL")
                                      for i, z in enumerate(m.get("base") or [])]
    if m.get("top") is not None:
        levels += [(m["top"], "ROOF SLAB"), (m["top"] + getattr(_mr, "PARAPET_H", 3.0), "PARAPET TOP")]
    for z, name in levels:
        msp.add_line((ex + pw + 0.5, z), (ex + pw + 1.3, z), dxfattribs={"layer": "A-ELEV-DIMS"})
        _text(msp, f"{name} (+{z:.1f} ft)", (ex + pw + 1.6, z), 0.45, "A-ELEV-DIMS", align="MIDDLE_LEFT")
    _text(msp, "FRONT ELEVATION", (ex + pw / 2.0, -7.5), 1.4, "A-ANNO-TTLB")
    return True


def export_layout_dxf(layout: Dict[str, Any], out_path: str) -> str:
    """Write every floor of a design (layout_geometry.json) into one layered DXF. Returns out_path."""
    import ezdxf
    from generation.drawing_model import DrawingModelGenerator

    doc = ezdxf.new("R2010", setup=True)
    _setup(doc)
    msp = doc.modelspace()
    floors = sorted(layout.get("floors") or [], key=lambda f: int(f.get("level", 0)))
    if not floors:
        raise ValueError("This design has no floors to export.")
    plot_w = float(layout.get("plot_width_ft") or 35.0)
    dx = 0.0
    for fi, fl in enumerate(floors):
        dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx=int(fl.get("level", fi)), is_furnishing=True)
        title = str(fl.get("label") or (dm.get("title_block") or {}).get("drawing_title") or f"LEVEL {fi}").upper()
        if "PLAN" not in title:
            title += " PLAN"
        _draw_floor(doc, msp, dm, dx, title)
        dx += plot_w + FLOOR_GAP_FT
    _draw_front_elevation(msp, layout, dx)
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
