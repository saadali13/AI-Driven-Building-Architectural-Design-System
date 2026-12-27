"""
Architectural Drawing Model Renderer (Matplotlib CAD Sheet & Vector SVG).
========================================================================
Renders the Canonical DrawingModel into high-precision, professional 300 DPI
CAD blueprint sheets with:
1. Solid wall poche (9" exterior, 4.5" interior, party walls).
2. Clean door leaves with 90-degree swept arcs and tags.
3. 3-line architectural window fenestration with tags.
4. Scaled realistic furniture (Neufert / Graphic Standards standards).
5. 4-sided dimension chains with 45-degree architectural ticks.
6. Structural grid bubbles (A, B, C / 1, 2, 3) and dashed centerlines.
7. Text halos for labels (zero opaque white boxes covering drawings).
8. Area, door, window schedules and statutory compliance table.
9. Professional title block and graphic scale bar.
"""

from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams['svg.hashsalt'] = 'archicraft'
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Arc, Circle, Polygon as MplPolygon, Rectangle, PathPatch
from matplotlib.path import Path as MplPath
import matplotlib.patheffects as pe

from generation.drawing_model import DrawingModelGenerator, _format_feet_inches

RENDER_DPI = 300

# Architectural Color Palette
PAPER_WHITE = "#FFFFFF"
INK_POCHE = "#1E293B"       # Solid dark slate poche for cut walls
INK_PARTITION = "#334155"   # Dark partition poche
INK_CUT_LINE = "#0F172A"    # Heavy cut line
INK_FURNITURE = "#475569"   # Medium-light drafting ink for furniture
INK_FIXTURE = "#2563EB"     # Crisp blue-grey for sanitary & wet fixtures
INK_GLASS = "#0284C7"       # Subtle cyan for window glass centerlines
INK_DIMS = "#64748B"        # Architectural dimension chain grey
INK_GRID = "#94A3B8"        # Subtle dashed grid lines
INK_HATCH = "#CBD5E1"       # Light drafting hatch
INK_LAWN = "#15803D"        # Natural foliage / lawn stipple

# Standard CAD Print Scale Font Thresholds (1 pt = 1/72 in = 0.3528 mm)
MIN_ROOM_NAME_FONT_PT = 7.1  # ~2.5 mm printed height at 72 pt/inch
MIN_ROOM_DIMS_FONT_PT = 5.7  # ~2.0 mm printed height at 72 pt/inch


def render_drawing_model_to_axis(
    ax,
    dm: Dict[str, Any],
    is_furnishing: bool = True,
    scale: float = 1.0,
):
    """Renders all primitives from a canonical DrawingModel into a Matplotlib axis."""
    meta = dm.get("metadata", {})
    plot_w = float(meta.get("plot_w", 35.0))
    plot_l = float(meta.get("plot_l", 65.0))

    lw_cut = 1.8 * scale
    lw_med = 1.0 * scale
    lw_light = 0.65 * scale
    lw_thin = 0.45 * scale
    fs = max(5.0, 7.5 * scale)

    # 1. Background and Plot Boundary (a triangle / tapered plot: its own outline, the rest greyed out)
    _ob = (dm.get("plot_envelope") or {}).get("outer_boundary") or []
    _shaped = len(_ob) >= 3 and not (len(_ob) == 4 and {(round(p[0], 2), round(p[1], 2)) for p in _ob} ==
                                     {(0.0, 0.0), (round(plot_w, 2), 0.0), (round(plot_w, 2), round(plot_l, 2)),
                                      (0.0, round(plot_l, 2))})
    if _shaped:
        ax.add_patch(Rectangle((0, 0), plot_w, plot_l, facecolor="#E5E7EB", edgecolor="#9CA3AF",
                               linewidth=lw_thin, linestyle="--", hatch="////", zorder=0.9))
        ax.add_patch(MplPolygon(_ob, closed=True, facecolor=PAPER_WHITE, edgecolor=INK_CUT_LINE,
                                linewidth=lw_cut * 1.2, zorder=1))
    else:
        ax.add_patch(Rectangle((0, 0), plot_w, plot_l, facecolor=PAPER_WHITE, edgecolor=INK_CUT_LINE,
                               linewidth=lw_cut * 1.2, zorder=1))

    # 2. Material Hatches
    for h in dm.get("hatches", []):
        pat = h.get("pattern")
        bbox = h.get("bbox", [0, 0, 0, 0])
        hx1, hy1, hx2, hy2 = bbox
        hw = hx2 - hx1
        hl = hy2 - hy1
        if hw <= 0 or hl <= 0:
            continue

        if pat == "patch":
            ax.add_patch(MplPolygon(h["poly"], closed=True, facecolor=h["fill"], edgecolor="none", zorder=2.3))
        elif pat == "stipple_grass":
            # Lawn: soft green wash + scattered grass tufts (three short strokes), like a landscape plan
            ax.add_patch(Rectangle((hx1, hy1), hw, hl, facecolor="#EEF5E6", edgecolor="none", zorder=2.0))
            step = 1.6 / max(0.5, h.get("density", 1.0))
            nx, ny = int(hw / step), int(hl / step)
            segs = []
            for ix in range(nx):
                for iy in range(ny):
                    # deterministic jitter so the pattern looks natural but every render is identical
                    jx = ((ix * 37 + iy * 17) % 11) / 11.0 - 0.5
                    jy = ((ix * 13 + iy * 29) % 7) / 7.0 - 0.5
                    px = hx1 + (ix + 0.5 + 0.6 * jx) * step
                    py = hy1 + (iy + 0.5 + 0.6 * jy) * step
                    if not (hx1 + 0.3 <= px <= hx2 - 0.3 and hy1 + 0.3 <= py <= hy2 - 0.3):
                        continue
                    for dx, dy in ((-0.22, 0.30), (0.0, 0.38), (0.22, 0.30)):
                        segs.append([(px, py), (px + dx, py + dy)])
            if segs:
                from matplotlib.collections import LineCollection
                ax.add_collection(LineCollection(segs, colors=INK_LAWN, linewidths=lw_thin * 0.55, alpha=0.55,
                                                 zorder=2.2, capstyle="round"))
        elif pat == "terrace_tiles":
            # Paved roof terrace / balcony: warm stone tiles on a 2 ft grid
            t_sz = h.get("tile_size_ft", 2.0)
            ax.add_patch(Rectangle((hx1, hy1), hw, hl, facecolor="#F4EFE6", edgecolor="none", zorder=2.0))
            for tx in range(1, int(hw / t_sz) + 1):
                if hx1 + tx * t_sz < hx2:
                    ax.plot([hx1 + tx * t_sz] * 2, [hy1, hy2], color="#DDD3C2", linewidth=lw_thin * 0.7, zorder=2.1)
            for ty in range(1, int(hl / t_sz) + 1):
                if hy1 + ty * t_sz < hy2:
                    ax.plot([hx1, hx2], [hy1 + ty * t_sz] * 2, color="#DDD3C2", linewidth=lw_thin * 0.7, zorder=2.1)
        elif pat == "open_below":
            # Open to below (not built at this level): plain, with a thin dashed outline
            ax.add_patch(Rectangle((hx1, hy1), hw, hl, facecolor="#FFFFFF", edgecolor=INK_HATCH,
                                   linewidth=lw_thin * 0.8, linestyle=(0, (4, 3)), zorder=2.0))
        elif pat == "cross_hatch_void":
            # OTS diagonal cross hatch
            ax.plot([hx1, hx2], [hy1, hy2], color=INK_HATCH, linewidth=lw_thin, zorder=2.1)
            ax.plot([hx1, hx2], [hy2, hy1], color=INK_HATCH, linewidth=lw_thin, zorder=2.1)
            ax.add_patch(Rectangle((hx1, hy1), hw, hl, facecolor="#F8FAFC", edgecolor=INK_HATCH,
                                   linewidth=lw_thin, zorder=2.0))
        elif pat == "ceramic_tile_12in":
            # Bathroom tile grid
            t_sz = h.get("tile_size_ft", 1.0)
            ax.add_patch(Rectangle((hx1, hy1), hw, hl, facecolor="#F1F5F9", edgecolor="none", zorder=2.0))
            for tx in range(1, int(hw / t_sz)):
                ax.plot([hx1 + tx * t_sz, hx1 + tx * t_sz], [hy1, hy2], color="#E2E8F0", linewidth=lw_thin * 0.7, zorder=2.1)
            for ty in range(1, int(hl / t_sz)):
                ax.plot([hx1, hx2], [hy1 + ty * t_sz, hy1 + ty * t_sz], color="#E2E8F0", linewidth=lw_thin * 0.7, zorder=2.1)
        elif pat == "water":
            # swimming pool: blue water with soft wave strokes and a coping line
            ax.add_patch(Rectangle((hx1, hy1), hw, hl, facecolor="#BFE3F2", edgecolor="#4A90B8",
                                   linewidth=lw_light * 1.4, zorder=2.05))
            yy = hy1 + 1.2
            while yy < hy2 - 0.8:
                xs = [hx1 + 0.8 + k * 0.5 for k in range(int((hw - 1.6) / 0.5) + 1)]
                ax.plot(xs, [yy + 0.18 * ((k % 4) in (1, 2)) for k in range(len(xs))], color="#5BA6CF",
                        linewidth=lw_thin * 0.7, alpha=0.8, zorder=2.1)
                yy += 1.6
        elif pat == "paving_joints":
            # Driveway joints
            ax.add_patch(Rectangle((hx1, hy1), hw, hl, facecolor="#F8FAFC", edgecolor="none", zorder=2.0))
            for px in range(1, int(hw / 3.0)):
                ax.plot([hx1 + px * 3.0, hx1 + px * 3.0], [hy1, hy2], color="#CBD5E1", linewidth=lw_thin, zorder=2.1)

    # 2b. Irregular plot: lawns / paving were laid out on the rectangle around the plot; everything outside the plot
    #     line is greyed out again on top of them and the plot line drawn over, so no lawn spills past the boundary
    if _shaped:
        try:
            from shapely.geometry import Polygon as _SPoly, box as _sbox
            _out = _sbox(0, 0, plot_w, plot_l).difference(_SPoly(_ob))
            for _g in getattr(_out, "geoms", [_out]):
                if _g.is_empty or _g.area < 0.05:
                    continue
                ax.add_patch(MplPolygon(list(_g.exterior.coords), closed=True, facecolor="#E5E7EB",
                                        edgecolor="none", hatch="////", zorder=2.5))
            ax.add_patch(MplPolygon(_ob, closed=True, facecolor="none", edgecolor=INK_CUT_LINE,
                                    linewidth=lw_cut * 1.2, zorder=2.55))
        except Exception:
            pass

    # 3. Solid Wall Poche Polygons (with holes and cutouts preserved)
    for w in dm.get("walls", []):
        ext = w.get("exterior") or w.get("polygon") or []
        ints = w.get("interiors") or []
        if len(ext) < 3:
            continue
        verts = list(ext)
        codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(ext) - 2) + [MplPath.CLOSEPOLY]
        for ring in ints:
            if len(ring) >= 3:
                verts.extend(ring)
                codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(ring) - 2) + [MplPath.CLOSEPOLY])
        path = MplPath(verts, codes)
        fill_col = w.get("fill", INK_POCHE)
        patch = PathPatch(path, facecolor=fill_col, edgecolor=INK_CUT_LINE,
                          linewidth=lw_cut * 0.5, zorder=6)
        ax.add_patch(patch)

    # 4. Doors: leaf drawn open at 90 degrees as a thin panel from its hinge, thin solid swing arc,
    #    threshold line across the opening; arches / open-plan openings as dashed head lines
    for d in dm.get("doors", []):
        leaves = d.get("leaves")
        op = d.get("opening")
        kind = d.get("kind", "door")
        if leaves is None:
            leaf = d.get("leaf_line", [])
            if len(leaf) == 2:
                ax.plot([leaf[0][0], leaf[1][0]], [leaf[0][1], leaf[1][1]], color=INK_CUT_LINE,
                        linewidth=lw_med * 1.3, zorder=7)
            ac = d.get("arc_center", [0, 0])
            ar = d.get("arc_radius", 3.0)
            ax.add_patch(Arc(ac, ar * 2, ar * 2, angle=0, theta1=d.get("arc_start_deg", 0),
                             theta2=d.get("arc_end_deg", 90), color=INK_DIMS, linewidth=lw_thin * 1.2,
                             linestyle="--", zorder=7))
        else:
            if op and kind in ("arch", "gate"):
                (ox1, oy1), (ox2, oy2) = op
                ln_ = math.hypot(ox2 - ox1, oy2 - oy1) or 1.0
                ux, uy = -(oy2 - oy1) / ln_, (ox2 - ox1) / ln_
                for off in (-0.25, 0.25):
                    ax.plot([ox1 + ux * off, ox2 + ux * off], [oy1 + uy * off, oy2 + uy * off], color=INK_DIMS,
                            linewidth=lw_thin, linestyle=(0, (4, 3)), zorder=7)
            elif op:
                (ox1, oy1), (ox2, oy2) = op
                ax.plot([ox1, ox2], [oy1, oy2], color=INK_DIMS, linewidth=lw_thin * 0.8, zorder=6.9)
            for lf in leaves:
                (hx, hy), (tx_, ty_) = lf["hinge"], lf["tip"]
                vx, vy = tx_ - hx, ty_ - hy
                ln = max(1e-6, math.hypot(vx, vy))
                nx_, ny_ = -vy / ln * 0.09, vx / ln * 0.09          # half thickness of a 2" door leaf
                ax.add_patch(MplPolygon([[hx - nx_, hy - ny_], [tx_ - nx_, ty_ - ny_], [tx_ + nx_, ty_ + ny_],
                                         [hx + nx_, hy + ny_]], closed=True, facecolor=PAPER_WHITE,
                                        edgecolor=INK_CUT_LINE, linewidth=lw_med * 0.9, zorder=7.2))
                ax.add_patch(Arc((hx, hy), lf["radius"] * 2, lf["radius"] * 2, angle=0, theta1=lf["theta1"],
                                 theta2=lf["theta2"], color=INK_FURNITURE, linewidth=lw_thin * 1.1, zorder=7.1))
                ax.add_patch(Circle((hx, hy), 0.12, facecolor=INK_CUT_LINE, edgecolor="none", zorder=7.3))
        tag = d.get("tag")
        leaf = d.get("leaf_line", [])
        if tag and len(leaf) == 2 and kind not in ("arch", "gate"):
            tx = (leaf[0][0] + leaf[1][0]) / 2.0
            ty = (leaf[0][1] + leaf[1][1]) / 2.0
            ax.text(tx, ty, tag, ha="center", va="center", fontsize=fs * 0.45, fontweight="bold",
                    color=INK_CUT_LINE, bbox=dict(boxstyle="circle,pad=0.15", facecolor=PAPER_WHITE,
                                                  edgecolor=INK_DIMS, linewidth=0.4), zorder=8)

    # 4b. Gates on the front boundary (driveway / path): posts, gate leaf with bars, label
    for g in dm.get("gates", []):
        gx0, gx1, gy = float(g["x0"]), float(g["x1"]), float(g["y"])
        post = 1.0
        for px in (gx0, gx1 - post):
            ax.add_patch(Rectangle((px, gy - 0.5), post, 1.0, facecolor=INK_CUT_LINE, edgecolor=INK_CUT_LINE,
                                   linewidth=lw_thin, zorder=7.5))
        lx0, lx1 = gx0 + post, gx1 - post
        if g.get("kind") == "sliding":
            # sliding gate: closed leaf on the boundary plus its parked position (dashed) along the lawn
            ax.add_patch(Rectangle((lx0, gy - 0.18), lx1 - lx0, 0.36, facecolor=PAPER_WHITE, edgecolor=INK_CUT_LINE,
                                   linewidth=lw_med * 0.8, zorder=7.4))
            n = max(2, int((lx1 - lx0) / 0.8))
            for k in range(1, n):
                xx = lx0 + k * (lx1 - lx0) / n
                ax.plot([xx, xx], [gy - 0.18, gy + 0.18], color=INK_CUT_LINE, linewidth=lw_thin * 0.8, zorder=7.45)
            ax.annotate("", xy=(lx0 + 0.3, gy + 0.85), xytext=(lx0 + min(4.0, (lx1 - lx0) / 2), gy + 0.85),
                        arrowprops=dict(arrowstyle="->", color=INK_DIMS, linewidth=lw_thin), zorder=7.4)
        else:
            # swing gate: two leaves opening inwards
            half = (lx1 - lx0) / 2.0
            for hx, sgn in ((lx0, 1), (lx1, -1)):
                ax.plot([hx, hx], [gy, gy + half], color=INK_CUT_LINE, linewidth=lw_med, zorder=7.4)
                ax.add_patch(Arc((hx, gy), half * 2, half * 2, angle=0, theta1=0 if sgn > 0 else 90,
                                 theta2=90 if sgn > 0 else 180, color=INK_FURNITURE, linewidth=lw_thin, zorder=7.3))
        # in the corner by the gate: in the middle it lay over the driveway's name on a 5 ft front
        ax.text(lx1 - 0.3, gy + 0.55, g.get("label", "GATE"), ha="right", va="bottom", fontsize=fs * 0.5,
                fontweight="bold", color=INK_CUT_LINE, zorder=8)

    # 5. Windows with 3-Line Glazing & Sills
    for w in dm.get("windows", []):
        for line in w.get("glazing_lines", []):
            if len(line) == 2:
                ax.plot([line[0][0], line[1][0]], [line[0][1], line[1][1]], color=INK_CUT_LINE,
                        linewidth=lw_thin * 1.1, zorder=7)
        # Center glass accent line
        gl = w.get("glazing_lines", [])
        if len(gl) >= 2:
            ax.plot([gl[1][0][0], gl[1][1][0]], [gl[1][0][1], gl[1][1][1]], color=INK_GLASS,
                    linewidth=lw_light, zorder=7.1)
        tag = w.get("tag")
        if tag and gl:
            mid = gl[1]
            tx = (mid[0][0] + mid[1][0]) / 2.0
            ty = (mid[0][1] + mid[1][1]) / 2.0
            ax.text(tx, ty, tag, ha="center", va="center", fontsize=fs * 0.45, fontweight="bold",
                    color="#0369A1", bbox=dict(boxstyle="square,pad=0.1", facecolor=PAPER_WHITE,
                                               edgecolor="#0284C7", linewidth=0.4), zorder=8)

    # 6. Scaled Furniture Instances
    if is_furnishing:
        for it in dm.get("furniture", []):
            fx = float(it.get("x_ft", 0))
            fy = float(it.get("y_ft", 0))
            fw = float(it.get("w_ft", 0))
            fl = float(it.get("l_ft", 0))
            cat = it.get("category", "")
            prims = it.get("primitives", {})
            if str(it.get("type", "")).startswith("car"):
                _draw_car(ax, it, lw_thin, lw_light)
                continue
            if it.get("type") == "motorbike":
                _draw_bike(ax, it, lw_thin, lw_light)
                continue
            if "tree" in str(it.get("type", "")) and _shaped:
                try:
                    from shapely.geometry import Point as _SPt, Polygon as _SPoly2
                    if not _SPoly2(_ob).buffer(-0.3).contains(_SPt(fx + fw / 2, fy + fl / 2)):
                        continue        # a garden tree outside the plot line is not drawn
                except Exception:
                    pass
            if "tree" in str(it.get("type", "")):
                _draw_tree(ax, fx + fw / 2.0, fy + fl / 2.0, min(fw, fl) / 2.0, lw_thin)
                continue

            # Draw outer silhouette
            ax.add_patch(Rectangle((fx, fy), fw, fl, facecolor="#F8FAFC", edgecolor=INK_FURNITURE,
                                   linewidth=lw_light, zorder=5.0))

            # Draw internal details (pillows, cushions, sinks, wheels, etc.)
            cx = fx + fw / 2.0
            cy = fy + fl / 2.0

            for r_box in prims.get("detail_rects", []):
                rx1, ry1, rx2, ry2 = r_box
                ax.add_patch(Rectangle((cx + rx1, cy + ry1), rx2 - rx1, ry2 - ry1,
                                       facecolor="#FFFFFF", edgecolor=INK_FURNITURE,
                                       linewidth=lw_thin, zorder=5.1))

            for ln in prims.get("detail_lines", []):
                if len(ln) == 2:
                    ax.plot([cx + ln[0][0], cx + ln[1][0]], [cy + ln[0][1], cy + ln[1][1]],
                            color=INK_FURNITURE, linewidth=lw_thin, zorder=5.1)

            for circ in prims.get("detail_circles", []):
                if len(circ) == 3:
                    ax.add_patch(Circle((cx + circ[0], cy + circ[1]), circ[2],
                                        facecolor="#FFFFFF", edgecolor=INK_FURNITURE,
                                        linewidth=lw_thin, zorder=5.1))

    # 7. Stairs
    for st in dm.get("stairs", []):
        for tr in st.get("treads", []):
            line = tr.get("line", [])
            if len(line) == 2:
                ax.plot([line[0][0], line[1][0]], [line[0][1], line[1][1]], color=INK_CUT_LINE,
                        linewidth=lw_light, zorder=6.5)
                # Step number
                num = tr.get("step_num")
                if num and num % 2 == 1:
                    ax.text(line[0][0] + 0.3, line[0][1], str(num), ha="left", va="bottom",
                            fontsize=fs * 0.45, color=INK_DIMS, zorder=6.6)
        # UP Arrow
        up = st.get("up_arrow", {})
        if up.get("path"):
            ax.plot([q[0] for q in up["path"]], [q[1] for q in up["path"]], color=INK_CUT_LINE, lw=lw_med, zorder=6.7)
        if "start" in up and "end" in up:
            ax.annotate("", xy=up["end"], xytext=(up["path"][-2] if up.get("path") else up["start"]),
                        arrowprops=dict(arrowstyle="->", color=INK_CUT_LINE, lw=lw_med), zorder=6.7)
            ax.text(up["start"][0] + 0.35, up["start"][1], "UP", ha="left", va="center",
                    fontsize=fs * 0.55, fontweight="bold", color=INK_CUT_LINE, zorder=6.7)

        # Architectural Stair Break Line
        bl = st.get("break_line")
        if bl and len(bl) == 2:
            ax.plot([bl[0][0], bl[1][0]], [bl[0][1], bl[1][1]], color=INK_CUT_LINE,
                    linewidth=lw_med * 1.1, linestyle="--", zorder=6.8)

    # 8. Room Labels (Text Halo effect, NO OPAQUE WHITE BOXES!)
    # Minimum printed height: room names ~2.5 mm (min 7.1 pt), sizes ~2.0 mm (min 5.7 pt) at sheet print scale
    MIN_ROOM_NAME_FONT_PT = 7.1  # ~2.5 mm at 72 pt/inch
    MIN_ROOM_DIMS_FONT_PT = 5.7  # ~2.0 mm at 72 pt/inch

    furn_boxes = []
    if is_furnishing:
        for it in dm.get("furniture", []):
            fx, fy = float(it.get("x_ft", 0)), float(it.get("y_ft", 0))
            furn_boxes.append((fx, fy, fx + float(it.get("w_ft", 0)), fy + float(it.get("l_ft", 0))))

    def _overlap(b):
        tot = 0.0
        for f in furn_boxes:
            ix = min(b[2], f[2]) - max(b[0], f[0])
            iy = min(b[3], f[3]) - max(b[1], f[1])
            if ix > 0 and iy > 0:
                tot += ix * iy
        return tot

    for lbl in dm.get("labels", []):
        pos = lbl.get("pos", [0, 0])
        name = lbl.get("name", "")
        dims = lbl.get("dimensions", "")
        rb = lbl.get("room_bbox")
        if furn_boxes and rb and not lbl.get("rotation"):
            # keep the room name off the furniture: try spots on a 0.5 ft grid inside the room, nearest first
            bw = max(len(name), len(dims or "")) * 0.42 * scale + 0.6
            bh = 2.3 * scale
            def blk(x, y):
                return (x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2)
            if _overlap(blk(*pos)) > 0 and (rb[2] - rb[0]) > bw + 0.6 and (rb[3] - rb[1]) > bh + 0.6:
                best, best_key = None, None
                nx = int(((rb[2] - rb[0]) - bw - 0.6) / 0.5) + 1
                ny = int(((rb[3] - rb[1]) - bh - 0.6) / 0.5) + 1
                for i in range(max(1, nx)):
                    for j in range(max(1, ny)):
                        x = rb[0] + 0.3 + bw / 2 + i * 0.5
                        y = rb[1] + 0.3 + bh / 2 + j * 0.5
                        key = (_overlap(blk(x, y)), (x - pos[0]) ** 2 + (y - pos[1]) ** 2)
                        if best_key is None or key < best_key:
                            best, best_key = (x, y), key
                if best is not None and best_key[0] < _overlap(blk(*pos)):
                    pos = [best[0], best[1]]
        name_fs = max(MIN_ROOM_NAME_FONT_PT, fs * 0.75)
        dims_fs = max(MIN_ROOM_DIMS_FONT_PT, fs * 0.60)

        dy = 0.55 * scale
        rot = lbl.get("rotation", 0)
        ax.text(pos[0] - (0.6 * scale if rot != 0 else 0), pos[1] + (0 if rot != 0 else dy), name, ha="center", va="center",
                rotation=rot,
                fontsize=name_fs, fontweight="bold", color=INK_CUT_LINE,
                path_effects=[pe.withStroke(linewidth=4.0 * scale, foreground="white")],
                zorder=9)
        if dims:
            ax.text(pos[0] + (0.6 * scale if rot != 0 else 0), pos[1] - (0 if rot != 0 else dy), dims, ha="center", va="center",
                    rotation=rot,
                    fontsize=dims_fs, fontweight="normal", color=INK_DIMS,
                    path_effects=[pe.withStroke(linewidth=3.5 * scale, foreground="white")],
                    zorder=9)

    # 9. 4-Sided Architectural Dimension Chains
    dims_dict = dm.get("dimensions", {})
    for side, chains in dims_dict.items():
        for ch in chains:
            p1, p2 = ch.get("start", [0, 0]), ch.get("end", [0, 0])
            txt = ch.get("text", "")
            # Dimension line
            ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=INK_DIMS, linewidth=lw_thin, zorder=4.0)
            # 45-degree architectural slash ticks at endpoints
            tick_sz = 0.35 * scale
            for pt in (p1, p2):
                ax.plot([pt[0] - tick_sz, pt[0] + tick_sz], [pt[1] - tick_sz, pt[1] + tick_sz],
                        color=INK_CUT_LINE, linewidth=lw_med * 1.1, zorder=4.1)
            # Dimension text
            mx = (p1[0] + p2[0]) / 2.0
            my = (p1[1] + p2[1]) / 2.0
            is_vert = abs(p1[0] - p2[0]) < 0.1
            ax.text(mx, my, txt, ha="center", va="center",
                    rotation=90 if is_vert else 0,
                    fontsize=fs * 0.55, fontweight="bold", color=INK_CUT_LINE,
                    path_effects=[pe.withStroke(linewidth=2.0 * scale, foreground="white")],
                    zorder=4.2)

    # 10. Structural Grid Lines & Bubbles
    for gb in dm.get("grids", []):
        line = gb.get("line", [])
        b_pos = gb.get("bubble_pos", [0, 0])
        label = gb.get("label", "")
        if len(line) == 2:
            ax.plot([line[0][0], line[1][0]], [line[0][1], line[1][1]], color=INK_GRID,
                    linewidth=lw_thin * 0.8, linestyle="dashdot", zorder=3.0)
        # Circular grid bubble
        ax.add_patch(Circle(b_pos, 0.85 * scale, facecolor=PAPER_WHITE, edgecolor=INK_CUT_LINE,
                            linewidth=lw_med, zorder=4.5))
        ax.text(b_pos[0], b_pos[1], label, ha="center", va="center",
                fontsize=fs * 0.65, fontweight="bold", color=INK_CUT_LINE, zorder=4.6)

    # 11. North Arrow (turned to the plot's facing when the brief gave one) and Graphic Scale Bar
    na_x, na_y = plot_w + 3.5, plot_l - 4.0
    _ctx = (dm.get("plot_envelope") or {}).get("site_context") or {}
    _na = _ctx.get("north_angle_deg")
    _ang = math.radians(float(_na)) if _na is not None else 0.0

    def _rot(px, py):
        ca, sa = math.cos(_ang), math.sin(_ang)
        return na_x + px * ca - py * sa, na_y + px * sa + py * ca
    ax.add_patch(Circle((na_x, na_y), 1.6 * scale, facecolor=PAPER_WHITE, edgecolor=INK_CUT_LINE,
                        linewidth=lw_med, zorder=10))
    # North arrow needle
    _l = [_rot(0, 1.4 * scale), _rot(-0.45 * scale, -1.2 * scale), _rot(0, 0)]
    _r = [_rot(0, 1.4 * scale), _rot(0.45 * scale, -1.2 * scale), _rot(0, 0)]
    ax.fill([p[0] for p in _l], [p[1] for p in _l], color=INK_CUT_LINE, zorder=10.1)
    ax.fill([p[0] for p in _r], [p[1] for p in _r], color=PAPER_WHITE, edgecolor=INK_CUT_LINE, linewidth=lw_thin,
            zorder=10.1)
    _tx, _ty = _rot(0, 2.25 * scale)
    ax.text(_tx, _ty, "N", ha="center", va="center", fontsize=fs * 0.8, fontweight="bold",
            color=INK_CUT_LINE, zorder=10.2)
    # roads: the main road along the front, the link road beside a corner plot
    _cmp = _ctx.get("compass") or {}
    for _rd in _ctx.get("roads") or []:
        _side = _rd.get("side")
        _name = ("MAIN ROAD" if _rd.get("kind") == "main" else "LINK ROAD") + \
            (f" ({str(_cmp.get(_side)).upper()})" if _cmp.get(_side) else "") + \
            (f" - {float(_rd.get('width_ft')):g} FT WIDE" if _rd.get("width_ft") else "")
        if _side == "front" and _ctx.get("facing"):
            ax.text(plot_w / 2.0, -7.4 * scale, _name, ha="center", va="center", fontsize=fs * 0.7,
                    fontweight="bold", color=INK_CUT_LINE, zorder=10.2)
        elif _side in ("left", "right"):
            ax.text(-2.6 * scale if _side == "left" else plot_w + 2.6 * scale, plot_l / 2.0, _name, ha="center",
                    va="center", rotation=90, fontsize=fs * 0.7, fontweight="bold", color=INK_CUT_LINE, zorder=10.2)

    # Graphic Scale Bar (10 ft, 20 ft)
    sb_x, sb_y = plot_w / 2.0 - 5.0, -5.5
    ax.plot([sb_x, sb_x + 10.0], [sb_y, sb_y], color=INK_CUT_LINE, linewidth=lw_med * 1.5, zorder=10)
    for sx, stxt in ((sb_x, "0'"), (sb_x + 5.0, "5'"), (sb_x + 10.0, "10'")):
        ax.plot([sx, sx], [sb_y - 0.3, sb_y + 0.3], color=INK_CUT_LINE, linewidth=lw_med, zorder=10.1)
        ax.text(sx, sb_y - 0.5, stxt, ha="center", va="top", fontsize=fs * 0.45, color=INK_CUT_LINE, zorder=10.2)
    ax.text(sb_x + 5.0, sb_y + 0.5, "GRAPHIC SCALE (1\" = 8'-0\")", ha="center", va="bottom",
            fontsize=fs * 0.5, fontweight="bold", color=INK_CUT_LINE, zorder=10.2)

    # 12. Title Block & Project Info
    tb = dm.get("title_block", {})
    mode_tag = "FURNISHED ARCHITECTURAL LAYOUT" if is_furnishing else "STRUCTURAL LAYOUT"
    level_label = str(meta.get("floor_name", "GROUND FLOOR")).upper()
    title_line = f"{level_label} — {mode_tag} | PLOT: {_format_feet_inches(plot_w)} × {_format_feet_inches(plot_l)} | SCALE: 1/8\"=1'-0\""
    comp_line = tb.get("compliance_footer", "")
    disc_line = tb.get("disclaimer", "")

    tb_text = f"{title_line}\n{comp_line}\n{disc_line}" if comp_line else f"{title_line}\n{disc_line}"
    ax.text(plot_w / 2.0, -8.2, tb_text, ha="center", va="top",
            fontsize=fs * 0.58, fontweight="bold", color=INK_CUT_LINE,
            linespacing=1.25, zorder=10)

    # Set viewport bounds cleanly
    ax.set_xlim(-6.5, plot_w + 6.5)
    ax.set_ylim(-10.5, plot_l + 7.0)
    ax.set_aspect("equal")
    ax.axis("off")


def _rounded_rect(x0, y0, x1, y1, r, n=5):
    """Polygon points of a rounded rectangle (local coordinates)."""
    r = max(0.0, min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0))
    pts = []
    for cx, cy, a0 in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _blob(cx, cy, r, seed, lobes=11, rough=0.13, n=72):
    """Irregular canopy outline: a circle whose radius wobbles in lobes (deterministic per seed)."""
    pts = []
    ph = (seed * 0.731) % (2 * math.pi)
    ph2 = (seed * 1.37) % (2 * math.pi)
    for k in range(n):
        a = 2 * math.pi * k / n
        rr = r * (1 - rough + rough * (0.6 * math.cos(lobes * a + ph) + 0.4 * math.cos((lobes + 5) * a + ph2)))
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def _draw_tree(ax, cx, cy, r, lw_thin, kind=None):
    """Plan-view tree in landscape-architect style: soft offset shadow, irregular dark canopy, leaf clusters
    lit from the upper left, highlight, trunk.  kind: broadleaf (default) / palm / shrub, else chosen from
    the position so a row of trees is not identical."""
    seed = int(abs(cx * 7.3 + cy * 3.1) * 10) % 997
    if kind is None:
        kind = ("broadleaf", "broadleaf", "palm", "broadleaf", "shrub")[seed % 5] if r >= 2.0 else "shrub"
    ax.add_patch(MplPolygon(_blob(cx + r * 0.22, cy - r * 0.22, r * 0.98, seed + 3), closed=True,
                            facecolor="#0F172A", edgecolor="none", alpha=0.13, zorder=5.0))
    if kind == "palm":
        n = 11
        for i in range(n):
            a = 2 * math.pi * i / n + seed * 0.1
            tip = (cx + r * math.cos(a), cy + r * math.sin(a))
            side = 0.22 * r
            pa = (cx + 0.5 * r * math.cos(a) - side * math.sin(a), cy + 0.5 * r * math.sin(a) + side * math.cos(a))
            pb = (cx + 0.5 * r * math.cos(a) + side * math.sin(a), cy + 0.5 * r * math.sin(a) - side * math.cos(a))
            lit = math.cos(a - 2.36) > 0
            ax.add_patch(MplPolygon([(cx, cy), pa, tip, pb], closed=True,
                                    facecolor="#7FAE4E" if lit else "#4F7F33", edgecolor="#2E5121",
                                    linewidth=lw_thin * 0.5, zorder=5.2))
            ax.plot([cx, tip[0]], [cy, tip[1]], color="#2E5121", linewidth=lw_thin * 0.4, zorder=5.25)
        ax.add_patch(Circle((cx, cy), 0.12 * r, facecolor="#7A5A3A", edgecolor="#3F2F22", linewidth=lw_thin * 0.4,
                            zorder=5.4))
        return
    dark, mid, light, hi = ("#3E6B2C", "#5E8F3E", "#86B85A", "#B3D77F") if kind == "broadleaf" else \
        ("#4A7A34", "#6A9C47", "#95C266", "#BFE08C")
    ax.add_patch(MplPolygon(_blob(cx, cy, r, seed, lobes=9 if kind == "shrub" else 12), closed=True,
                            facecolor=dark, edgecolor="#28451D", linewidth=lw_thin * 0.7, zorder=5.1))
    k = 9 if kind == "broadleaf" else 6
    for i in range(k):
        a = 2 * math.pi * i / k + seed * 0.21
        d = 0.42 * r
        px, py = cx + d * math.cos(a), cy + d * math.sin(a)
        lit = math.cos(a - 2.36)                      # light from the upper left
        col = light if lit > 0.35 else mid if lit > -0.4 else dark
        ax.add_patch(MplPolygon(_blob(px, py, 0.40 * r, seed + i * 17, lobes=7, rough=0.18, n=40), closed=True,
                                facecolor=col, edgecolor="#2E5121", linewidth=lw_thin * 0.35, zorder=5.2))
    ax.add_patch(MplPolygon(_blob(cx - 0.18 * r, cy + 0.18 * r, 0.36 * r, seed + 99, lobes=6, rough=0.2, n=36),
                            closed=True, facecolor=hi, edgecolor="none", alpha=0.85, zorder=5.3))
    # leaf ticks: tiny strokes give the canopy texture
    for i in range(int(14 * min(2.0, r / 2.0))):
        a = (seed * 0.37 + i * 2.39996) % (2 * math.pi)
        d = r * (0.25 + 0.6 * ((i * 0.618) % 1.0))
        x0, y0 = cx + d * math.cos(a), cy + d * math.sin(a)
        ax.plot([x0, x0 + 0.12 * r * math.cos(a + 1.2)], [y0, y0 + 0.12 * r * math.sin(a + 1.2)],
                color="#28451D", linewidth=lw_thin * 0.35, alpha=0.6, zorder=5.35)
    if kind == "broadleaf":
        ax.add_patch(Circle((cx, cy), 0.07 * r, facecolor="#6B4F36", edgecolor="none", zorder=5.4))


def _draw_bike(ax, it, lw_thin, lw_light):
    """Plan symbol of a parked motorbike: wheels, tank, seat and handlebar."""
    from matplotlib.patches import FancyBboxPatch
    from matplotlib.transforms import Affine2D
    w, l = float(it["w_ft"]), float(it["l_ft"])
    cx, cy, L = float(it["x_ft"]) + w / 2.0, float(it["y_ft"]) + l / 2.0, max(w, l)
    tr = Affine2D().rotate_deg_around(0, 0, float(it.get("rotation_deg", 0)) % 360).translate(cx, cy) + ax.transData
    ink = "#27313D"
    for y0, h, ww, fc in ((-L / 2, 1.9, 0.36, "#3A4554"), (L / 2 - 1.9, 1.9, 0.36, "#3A4554"), (-1.55, 2.3, 0.72, "#C3CAD3"),
                          (0.45, 1.4, 0.95, "#E3E7EC")):
        ax.add_patch(FancyBboxPatch((-ww / 2, y0), ww, h, boxstyle="round,pad=0,rounding_size=0.15", facecolor=fc, edgecolor=ink,
                                    linewidth=lw_light, zorder=5.3, transform=tr))
    ax.plot([-1.2, -0.3, 0.3, 1.2], [1.55, 1.95, 1.95, 1.55], color=ink, linewidth=lw_light * 1.4, zorder=5.5, transform=tr)


def _draw_car(ax, it, lw_thin, lw_light):
    """Top view of a car, drawn like an architect's vehicle block: soft ground shadow, superellipse body
    (straight sides, rounded bumpers, slightly narrower nose), tinted glass with a reflection, roof panel,
    pillars, mirrors, lamps and tyres just showing.  Local frame: nose towards +y, then rotated/placed."""
    from matplotlib.transforms import Affine2D
    x, y = float(it.get("x_ft", 0)), float(it.get("y_ft", 0))
    w, l = float(it.get("w_ft", 6)), float(it.get("l_ft", 15))
    rot = float(it.get("rotation_deg", 0)) % 360
    cx, cy = x + w / 2.0, y + l / 2.0
    W, L = min(w, l), max(w, l)
    kind = str(it.get("type", "car"))
    suv = "suv" in kind
    compact = "compact" in kind or "hatch" in kind
    tr = Affine2D().rotate_deg_around(0, 0, rot).translate(cx, cy) + ax.transData
    ink, body_c, roof_c = "#27313D", "#E3E7EC", "#F2F4F7"
    glass, glass_hi = "#3A4554", "#6B7A8E"
    hw, hl = W / 2.0 - 0.12, L / 2.0 - 0.1

    def poly(pts, fc, ec=ink, lw=lw_light, z=5.3, alpha=1.0):
        ax.add_patch(MplPolygon(pts, closed=True, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=z,
                                alpha=alpha, transform=tr))

    def line(xs, ys, lw=lw_thin * 0.8, z=5.5, color=ink):
        ax.plot(xs, ys, color=color, linewidth=lw, zorder=z, transform=tr, solid_capstyle="round")

    # body outline: superellipse |x/a|^n + |y/b|^m = 1, nose a little narrower than the tail
    n_s, m_s = (5.0, 7.0) if suv else (4.2, 6.0)
    body = []
    for k in range(120):
        a = 2 * math.pi * k / 120
        ca, sa = math.cos(a), math.sin(a)
        px = hw * math.copysign(abs(ca) ** (2.0 / n_s), ca)
        py = hl * math.copysign(abs(sa) ** (2.0 / m_s), sa)
        if py > 0:
            px *= 1.0 - 0.07 * (py / hl) ** 2
        body.append((px, py))

    # soft ground shadow
    poly([(px * 1.03 + 0.22, py * 1.02 - 0.22) for px, py in body], "#0F172A", ec="none", z=5.05, alpha=0.13)
    # tyres just showing at the sides
    tw, tl = 0.42, 1.95
    for sx in (-1, 1):
        for ty in (hl * 0.60, -hl * 0.62):
            poly(_rounded_rect(sx * hw - tw / 2.0 - sx * 0.04, ty - tl / 2.0, sx * hw + tw / 2.0 - sx * 0.04,
                               ty + tl / 2.0, 0.18), "#1E2530", ec="#111827", lw=lw_thin, z=5.1)
    poly(body, body_c, lw=lw_light * 1.5, z=5.2)

    # glasshouse positions (fractions of half length; nose = +1)
    ws_base = 0.22 if compact else 0.30          # windscreen bottom
    ws_top = 0.02 if compact else 0.06
    roof_end = -0.70 if suv else (-0.38 if compact else -0.46)
    rw_end = -0.86 if suv else (-0.58 if compact else -0.64)
    side = 0.88                                  # outer edge of side glass (fraction of half width)
    rin = 0.70                                   # roof width (fraction)

    def bow(y0, y1, x0, x1, bend, n=10):
        # edge from (-x, y0) to (x, y0) bowed by `bend` towards +y, used for curved glass edges
        return [(-x0 + 2 * x0 * i / n, y0 + bend * math.sin(math.pi * i / n)) for i in range(n + 1)]

    # windscreen (curved lower edge), with a reflection streak
    ws = bow(hl * ws_base, 0, hw * 0.84, 0, 0.18) + [(hw * rin, hl * ws_top), (-hw * rin, hl * ws_top)]
    poly(ws, glass, lw=lw_thin, z=5.4)
    poly([(-hw * 0.38, hl * (ws_base - 0.03)), (-hw * 0.18, hl * (ws_base - 0.03)),
          (-hw * 0.34, hl * (ws_top + 0.03)), (-hw * 0.52, hl * (ws_top + 0.03))], glass_hi, ec="none", z=5.45,
         alpha=0.8)
    # rear window
    rw = [(-hw * rin, hl * roof_end), (hw * rin, hl * roof_end)] + \
         list(reversed(bow(hl * rw_end, 0, hw * 0.80, 0, -0.12)))
    poly(rw, glass, lw=lw_thin, z=5.4)
    # side glass with B (and C) pillars
    for sx in (-1, 1):
        sg = [(sx * hw * rin, hl * ws_top), (sx * hw * side, hl * (ws_base - 0.06)),
              (sx * hw * side, hl * (rw_end + 0.06)), (sx * hw * rin, hl * roof_end)]
        poly(sg, glass, lw=lw_thin * 0.8, z=5.35)
        for py in ((ws_top + roof_end) / 2.0,) + ((roof_end + 0.10,) if suv else ()):
            line([sx * hw * (rin - 0.02), sx * hw * (side + 0.02)], [hl * py, hl * py], lw=lw_thin * 2.4,
                 color=body_c, z=5.42)
        # door shut lines on the body side
        for py in (ws_base - 0.10, (ws_top + roof_end) / 2.0, roof_end + 0.02):
            line([sx * hw * (side + 0.02), sx * hw * 0.99], [hl * py, hl * py], lw=lw_thin * 0.6)
        # mirrors
        my = hl * (ws_base - 0.04)
        poly([(sx * hw * 0.97, my), (sx * (hw + 0.42), my - 0.10), (sx * (hw + 0.40), my - 0.42),
              (sx * hw * 0.97, my - 0.36)], body_c, lw=lw_thin, z=5.25)
        # head lamps (swept) and tail lamps
        poly([(sx * hw * 0.42, hl * 0.95), (sx * hw * 0.80, hl * 0.88), (sx * hw * 0.84, hl * 0.82),
              (sx * hw * 0.46, hl * 0.90)], "#FFF4CC", lw=lw_thin * 0.7, z=5.45)
        poly([(sx * hw * 0.48, -hl * 0.955), (sx * hw * 0.76, -hl * 0.915), (sx * hw * 0.74, -hl * 0.875),
              (sx * hw * 0.50, -hl * 0.92)], "#E5484D", lw=lw_thin * 0.7, z=5.45)
    # roof panel and bonnet / boot lines
    poly(_rounded_rect(-hw * rin, hl * roof_end, hw * rin, hl * ws_top, 0.4), roof_c, lw=lw_thin, z=5.44)
    if suv:
        for sx in (-1, 1):  # roof rails
            line([sx * hw * (rin - 0.10)] * 2, [hl * (ws_top - 0.06), hl * (roof_end + 0.06)], lw=lw_thin * 1.2)
    for sx in (-1, 1):
        line([sx * hw * 0.30, sx * hw * 0.22], [hl * (ws_base + 0.06), hl * 0.84], lw=lw_thin * 0.6)
    if not suv:
        line([-hw * 0.70, hw * 0.70], [hl * (rw_end - 0.05), hl * (rw_end - 0.05)], lw=lw_thin * 0.6)

def render_drawing_model_to_cad_sheet(
    dm: Dict[str, Any],
    out_path: str,
    is_furnishing: bool = True,
) -> str:
    """Renders the DrawingModel into a high-resolution 300 DPI PNG CAD sheet."""
    meta = dm.get("metadata", {})
    plot_w = float(meta.get("plot_w", 35.0))
    plot_l = float(meta.get("plot_l", 65.0))

    fig_w = max(11.0, min(17.0, (plot_w + 14.0) * 0.26))
    fig_h = max(13.0, min(20.0, (plot_l + 18.0) * 0.26))

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=RENDER_DPI)
    fig.patch.set_facecolor(PAPER_WHITE)
    ax.set_facecolor(PAPER_WHITE)

    render_drawing_model_to_axis(ax, dm, is_furnishing=is_furnishing)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    plt.tight_layout(pad=0.3)
    plt.savefig(out_path, dpi=RENDER_DPI, bbox_inches="tight", facecolor=PAPER_WHITE)
    plt.close(fig)
    return out_path


def export_drawing_model_to_svg(
    dm: Dict[str, Any],
    out_path: str,
    is_furnishing: bool = True,
) -> str:
    """Exports the DrawingModel to a clean vector SVG sheet."""
    meta = dm.get("metadata", {})
    plot_w = float(meta.get("plot_w", 35.0))
    plot_l = float(meta.get("plot_l", 65.0))

    fig_w = max(11.0, min(17.0, (plot_w + 14.0) * 0.26))
    fig_h = max(13.0, min(20.0, (plot_l + 18.0) * 0.26))

    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    fig.patch.set_facecolor(PAPER_WHITE)
    ax.set_facecolor(PAPER_WHITE)

    render_drawing_model_to_axis(ax, dm, is_furnishing=is_furnishing)

    d_dir = os.path.dirname(out_path)
    if d_dir:
        os.makedirs(d_dir, exist_ok=True)
    plt.tight_layout(pad=0.3)
    plt.savefig(out_path, format="svg", bbox_inches="tight", facecolor=PAPER_WHITE, metadata={"Date": None})
    plt.close(fig)
    return out_path


def export_drawing_model_to_pdf(
    dm: Dict[str, Any],
    out_path: str,
    is_furnishing: bool = True,
) -> str:
    """Exports the DrawingModel to an architect's presentation vector PDF."""
    meta = dm.get("metadata", {})
    plot_w = float(meta.get("plot_w", 35.0))
    plot_l = float(meta.get("plot_l", 65.0))

    fig_w = max(11.0, min(17.0, (plot_w + 14.0) * 0.26))
    fig_h = max(13.0, min(20.0, (plot_l + 18.0) * 0.26))

    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    fig.patch.set_facecolor(PAPER_WHITE)
    ax.set_facecolor(PAPER_WHITE)

    render_drawing_model_to_axis(ax, dm, is_furnishing=is_furnishing)

    d_dir = os.path.dirname(out_path)
    if d_dir:
        os.makedirs(d_dir, exist_ok=True)
    plt.tight_layout(pad=0.3)
    plt.savefig(out_path, format="pdf", bbox_inches="tight", facecolor=PAPER_WHITE, metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    return out_path


def export_drawing_model_to_dxf(dm: Dict[str, Any], out_path: str) -> str:
    """Exports the canonical DrawingModel to a layered AutoCAD DXF file (R2010)."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment

    ezdxf.options.write_fixed_meta_data_for_testing = True
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    # Standard AIA CAD Layers
    layers_def = [
        ("A-WALL", 7, 50),     # White/Black, 0.50mm
        ("A-DOOR", 1, 25),     # Red, 0.25mm
        ("A-GLAZ", 4, 25),     # Cyan, 0.25mm
        ("A-FURN", 8, 18),     # Dark Grey, 0.18mm
        ("A-DIMS", 2, 18),     # Yellow, 0.18mm
        ("A-GRID", 9, 13),     # Light Grey, 0.13mm
        ("A-TEXT", 7, 25),     # White/Black, 0.25mm
        ("A-HATCH", 8, 13),    # Dark Grey, 0.13mm
    ]
    for l_name, l_col, l_lw in layers_def:
        if l_name not in doc.layers:
            layer = doc.layers.new(name=l_name)
            layer.color = l_col
            layer.lineweight = l_lw

    # 1. Plot boundary & Walls
    meta = dm.get("metadata", {})
    plot_w = float(meta.get("plot_w", 35.0))
    plot_l = float(meta.get("plot_l", 65.0))
    msp.add_lwpolyline([(0, 0), (plot_w, 0), (plot_w, plot_l), (0, plot_l)], close=True, dxfattribs={"layer": "A-WALL"})

    for w in dm.get("walls", []):
        ext = w.get("exterior") or w.get("polygon") or []
        ints = w.get("interiors") or []
        if len(ext) >= 3:
            try:
                hatch = msp.add_hatch(color=7, dxfattribs={"layer": "A-WALL"})
                hatch.paths.add_polyline_path(ext, is_closed=True)
                for ring in ints:
                    if len(ring) >= 3:
                        hatch.paths.add_polyline_path(ring, is_closed=True)
            except Exception:
                pass
            msp.add_lwpolyline(ext, close=True, dxfattribs={"layer": "A-WALL"})
            for ring in ints:
                if len(ring) >= 3:
                    msp.add_lwpolyline(ring, close=True, dxfattribs={"layer": "A-WALL"})

    # 2. Doors
    for d in dm.get("doors", []):
        leaf = d.get("leaf_line", [])
        if len(leaf) == 2:
            msp.add_line(leaf[0], leaf[1], dxfattribs={"layer": "A-DOOR"})
        ac = d.get("arc_center", [0, 0])
        ar = d.get("arc_radius", 3.0)
        s_deg = d.get("arc_start_deg", 0)
        e_deg = d.get("arc_end_deg", 90)
        msp.add_arc(ac, radius=ar, start_angle=s_deg, end_angle=e_deg, dxfattribs={"layer": "A-DOOR"})

    # 3. Windows
    for w in dm.get("windows", []):
        for gl in w.get("glazing_lines", []):
            if len(gl) == 2:
                msp.add_line(gl[0], gl[1], dxfattribs={"layer": "A-GLAZ"})

    # 4. Furniture
    for f in dm.get("furniture", []):
        fx = float(f.get("x_ft", 0))
        fy = float(f.get("y_ft", 0))
        fw = float(f.get("w_ft", 0))
        fl = float(f.get("l_ft", 0))
        msp.add_lwpolyline([(fx, fy), (fx + fw, fy), (fx + fw, fy + fl), (fx, fy + fl)], close=True, dxfattribs={"layer": "A-FURN"})

    # 5. Grids
    for gb in dm.get("grids", []):
        ln = gb.get("line", [])
        if len(ln) == 2:
            msp.add_line(ln[0], ln[1], dxfattribs={"layer": "A-GRID"})
        bp = gb.get("bubble_pos", [0, 0])
        lbl = gb.get("label", "")
        msp.add_circle(bp, radius=0.85, dxfattribs={"layer": "A-GRID"})
        msp.add_text(lbl, dxfattribs={"layer": "A-GRID", "height": 0.6}).set_placement(bp, align=TextEntityAlignment.MIDDLE_CENTER)

    # 6. Labels
    for lbl in dm.get("labels", []):
        pos = lbl.get("pos", [0, 0])
        name = lbl.get("name", "")
        dims = lbl.get("dimensions", "")
        txt = f"{name}\\P{dims}"
        msp.add_mtext(txt, dxfattribs={"layer": "A-TEXT", "char_height": 0.5, "insert": (pos[0], pos[1])})

    # 7. Dimensions
    for side, chains in dm.get("dimensions", {}).items():
        for ch in chains:
            p1, p2 = ch.get("start", [0, 0]), ch.get("end", [0, 0])
            txt = ch.get("text", "")
            msp.add_line(p1, p2, dxfattribs={"layer": "A-DIMS"})
            mx = (p1[0] + p2[0]) / 2.0
            my = (p1[1] + p2[1]) / 2.0
            msp.add_text(txt, dxfattribs={"layer": "A-DIMS", "height": 0.4}).set_placement((mx, my), align=TextEntityAlignment.MIDDLE_CENTER)

    d_dir = os.path.dirname(out_path)
    if d_dir:
        os.makedirs(d_dir, exist_ok=True)
    doc.saveas(out_path)
    return out_path
