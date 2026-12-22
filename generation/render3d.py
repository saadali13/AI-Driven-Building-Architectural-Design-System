"""
generation/render3d.py - photographic-style 3D views of the designed house with a real depth buffer.

The geometry is the same massing the elevation and the walkthrough use (generation.massing_render.build_massing,
with the street front of generation.front_compose), so the views can never disagree with the drawings. What this
module adds is the rendering:

* z-buffer rasterisation (every pixel shows the nearest surface: no painter's-order overlaps)
* perspective camera from the front-left / front-right street corner
* sunlight with cast shadows (shadow map) + sky / ambient light
* see-through glass (railings, windows, glass slot) blended over what is behind it
* window and door frames, mullions, handrails; trees as trunks with rounded canopies
* clean outline edges where faces fold or one object passes in front of another
* street, footpath, side and rear boundary walls for context
numpy + Pillow only.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SUN = np.array([-0.55, -0.65, 0.78])
SUN = SUN / np.linalg.norm(SUN)

# role -> (albedo, material) for solids that carry no explicit colour
_DEFAULT = {"wall": "#EDEAE3", "mumty": "#E4E1DA", "parapet": "#E4E1DA", "cap": "#9AA0A6", "slab": "#D9D6CF",
            "plinth": "#9CA3AF", "paving": "#C9C5BD", "lawn": "#8DB86B", "column": "#E2E2E2", "rail": "#BFE3F5",
            "boundary_wall": "#E8E3D8", "gate": "#1F2937", "pier": "#374151", "coping": "#374151", "roof": "#D6D2CA",
            "hedge": "#4A7C3A", "water": "#7DD3FC", "terrace_floor": "#C9B79C", "tank": "#2F3337",
            "mumty_rail": "#2B2F36"}
_GLASS_ROLES = {"rail", "glass_slot"}
_METAL_ROLES = {"gate", "frame", "fin", "pier", "coping", "pergola_post"}


def _hex(c: str) -> np.ndarray:
    c = (c or "#CCCCCC").lstrip("#")
    if len(c) != 6:
        c = "CCCCCC"
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


class _Mesh:
    def __init__(self):
        self.tris: List[np.ndarray] = []      # (3,3) world vertices
        self.col: List[np.ndarray] = []
        self.face: List[int] = []             # face group id (quads share one): edges only between groups
        self.alpha: List[float] = []
        self.spec: List[float] = []
        self._fid = 0

    def quad(self, a, b, c, d, color, alpha=1.0, spec=0.0):
        col = _hex(color) if isinstance(color, str) else np.asarray(color, dtype=np.float32)
        a, b, c, d = (np.asarray(p, dtype=np.float64) for p in (a, b, c, d))
        for t in ((a, b, c), (a, c, d)):
            self.tris.append(np.stack(t))
            self.col.append(col)
            self.face.append(self._fid)
            self.alpha.append(alpha)
            self.spec.append(spec)
        self._fid += 1

    def tri(self, a, b, c, color, alpha=1.0, group=None):
        self.tris.append(np.stack([np.asarray(p, dtype=np.float64) for p in (a, b, c)]))
        self.col.append(_hex(color) if isinstance(color, str) else np.asarray(color, dtype=np.float32))
        self.face.append(self._fid if group is None else group)
        self.alpha.append(alpha)
        self.spec.append(0.0)
        if group is None:
            self._fid += 1

    def new_group(self):
        self._fid += 1
        return self._fid - 1

    def box(self, x0, y0, x1, y1, z0, z1, color, top=None, alpha=1.0, spec=0.0, bottom=False):
        top = top or color
        P = lambda x, y, z: (x, y, z)  # noqa: E731
        self.quad(P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1), top, alpha, spec)          # top
        self.quad(P(x0, y0, z0), P(x0, y0, z1), P(x1, y0, z1), P(x1, y0, z0), color, alpha, spec)          # front (-y)
        self.quad(P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1), P(x0, y1, z0), color, alpha, spec)          # back (+y)
        self.quad(P(x0, y1, z0), P(x0, y1, z1), P(x0, y0, z1), P(x0, y0, z0), color, alpha, spec)          # left (-x)
        self.quad(P(x1, y0, z0), P(x1, y0, z1), P(x1, y1, z1), P(x1, y1, z0), color, alpha, spec)          # right (+x)
        if bottom:
            self.quad(P(x0, y1, z0), P(x1, y1, z0), P(x1, y0, z0), P(x0, y0, z0), color, alpha, spec)

    def sphere(self, cx, cy, cz, r, color, rz=None, seg=14, rings=9):
        rz = rz or r
        g = self.new_group()
        pts = [[(cx + r * math.sin(math.pi * i / rings) * math.cos(2 * math.pi * j / seg),
                 cy + r * math.sin(math.pi * i / rings) * math.sin(2 * math.pi * j / seg),
                 cz + rz * math.cos(math.pi * i / rings)) for j in range(seg)] for i in range(rings + 1)]
        base = _hex(color)
        for i in range(rings):
            for j in range(seg):
                a, b = pts[i][j], pts[i][(j + 1) % seg]
                c, d = pts[i + 1][(j + 1) % seg], pts[i + 1][j]
                jitter = base * (0.92 + 0.16 * ((i * 7 + j * 13) % 5) / 4.0)    # leafy variation
                self.tri(a, d, c, jitter, group=g)
                self.tri(a, c, b, jitter, group=g)

    def hip(self, x0, y0, x1, y1, z0, h, color, ridge_dark=None):
        """Clay-tile hip roof over a rectangle: four sloped faces, ridge along the long side; course lines."""
        g = self.new_group()
        w, d = x1 - x0, y1 - y0
        if w >= d:
            rx0, rx1, ry0, ry1 = x0 + d / 2, x1 - d / 2, y0 + d / 2, y0 + d / 2
        else:
            rx0, rx1, ry0, ry1 = x0 + w / 2, x0 + w / 2, y0 + w / 2, y1 - w / 2
        zt = z0 + h
        A, B, C, D = (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)
        R0, R1 = (rx0, ry0, zt), (rx1, ry1, zt)
        c = _hex(color)
        dark = c * 0.86
        if w >= d:
            self.tri(A, B, R1, c, group=g); self.tri(A, R1, R0, c, group=g)          # front slope
            self.tri(D, R0, R1, dark, group=g); self.tri(D, R1, C, dark, group=g)    # back slope
            self.tri(A, R0, D, c * 0.93, group=g)                                     # left hip
            self.tri(B, C, R1, c * 0.93, group=g)                                     # right hip
        else:
            self.tri(A, B, R0, c, group=g)
            self.tri(D, R1, C, dark, group=g)
            self.tri(A, R0, R1, c * 0.93, group=g); self.tri(A, R1, D, c * 0.93, group=g)
            self.tri(B, C, R1, c * 0.93, group=g); self.tri(B, R1, R0, c * 0.93, group=g)
        # tile courses on the front slope
        n = max(3, int(h / 0.35))
        for k in range(1, n):
            t = k / n
            zz = z0 + h * t
            ya = y0 + (min(w, d) / 2) * t
            xa, xb = x0 + (min(w, d) / 2) * t, x1 - (min(w, d) / 2) * t
            self.quad((xa, ya - 0.02, zz + 0.02), (xb, ya - 0.02, zz + 0.02), (xb, ya + 0.06, zz + 0.04),
                      (xa, ya + 0.06, zz + 0.04), c * 0.72)

    def cylinder(self, cx, cy, z0, z1, r, color, seg=10):
        g = self.new_group()
        for j in range(seg):
            a0 = 2 * math.pi * j / seg
            a1 = 2 * math.pi * (j + 1) / seg
            p = lambda a, z: (cx + r * math.cos(a), cy + r * math.sin(a), z)  # noqa: E731
            self.tri(p(a0, z0), p(a1, z0), p(a1, z1), color, group=g)
            self.tri(p(a0, z0), p(a1, z1), p(a0, z1), color, group=g)


# ------------------------------------------------------------------------------------------------- scene building
_ARCH = {"on": False}


def _openings(mesh: _Mesh, s: Dict[str, Any], frame_c: str):
    for o in s.get("open", []):
        f = o["face"]
        a0, a1, z0, z1 = o["a0"], o["a1"], o["z0"], o["z1"]
        kind = o.get("kind", "window")
        is_door = kind in ("door", "main")
        fill = "#7A4B2A" if kind == "main" else ("#8A5A36" if is_door else "#9CC9E4")
        off, fo = 0.04, 0.07
        if f in ("front", "back"):
            y = s["y0"] - off if f == "front" else s["y1"] + off
            yf = s["y0"] - fo if f == "front" else s["y1"] + fo
            q = lambda u0, u1, w0, w1, yy: ((u0, yy, w0), (u1, yy, w0), (u1, yy, w1), (u0, yy, w1))  # noqa: E731
            if f == "back":
                q = lambda u0, u1, w0, w1, yy: ((u1, yy, w0), (u0, yy, w0), (u0, yy, w1), (u1, yy, w1))  # noqa: E731
        else:
            x = s["x0"] - off if f == "left" else s["x1"] + off
            xf = s["x0"] - fo if f == "left" else s["x1"] + fo
            q = lambda u0, u1, w0, w1, xx: ((xx, u1, w0), (xx, u0, w0), (xx, u0, w1), (xx, u1, w1))  # noqa: E731
            if f == "right":
                q = lambda u0, u1, w0, w1, xx: ((xx, u0, w0), (xx, u1, w0), (xx, u1, w1), (xx, u0, w1))  # noqa: E731
            y, yf = x, xf
        mesh.quad(*q(a0, a1, z0, z1, y), fill, 1.0, 0.0 if is_door else 0.55)
        t = 0.22
        for (u0, u1, w0, w1) in ((a0 - t, a1 + t, z1, z1 + t), (a0 - t, a0, z0, z1), (a1, a1 + t, z0, z1)) + \
                (((a0 - t, a1 + t, z0 - t, z0),) if not is_door else ()):
            mesh.quad(*q(u0, u1, w0, w1, yf), frame_c)
        if not is_door and a1 - a0 > 2.4:
            m = (a0 + a1) / 2.0
            mesh.quad(*q(m - 0.06, m + 0.06, z0, z1, yf), frame_c)
        if _ARCH["on"] and kind in ("window", "main") and a1 - a0 >= 2.0:
            # Spanish / classical arch over the opening: glass fan + stone surround
            rr = (a1 - a0) / 2.0
            m = (a0 + a1) / 2.0
            segs = 10
            for k in range(segs):
                t0, t1 = math.pi * k / segs, math.pi * (k + 1) / segs
                u0, w0 = m + rr * math.cos(t0), z1 + rr * 0.8 * math.sin(t0)
                u1, w1 = m + rr * math.cos(t1), z1 + rr * 0.8 * math.sin(t1)
                p = lambda u, w, yy: ((u, yy, w) if f in ("front", "back") else (yy, u, w))  # noqa: E731
                mesh.tri(p(m, z1, y), p(u0, w0, y), p(u1, w1, y), _hex(fill), group=None)
                ro = rr + 0.35
                v0, x0_ = m + ro * math.cos(t0), z1 + ro * 0.8 * math.sin(t0)
                v1, x1_ = m + ro * math.cos(t1), z1 + ro * 0.8 * math.sin(t1)
                mesh.quad(p(u0, w0, yf), p(v0, x0_, yf), p(v1, x1_, yf), p(u1, w1, yf), "#D9CBB2")


def _link_side(layout: Dict[str, Any]) -> Optional[str]:
    """'left' / 'right' when the plot is a corner plot with a link road on that side, else None."""
    sc = layout.get("site_context") or {}
    if not sc.get("corner"):
        return None
    for rd in sc.get("roads") or []:
        if rd.get("kind") == "link" and rd.get("side") in ("left", "right"):
            return rd["side"]
    side = sc.get("corner_road")
    return side if side in ("left", "right") else None


def _site_context(mesh: "_Mesh", layout: Dict[str, Any], W: float, L: float, front: Optional[Dict[str, Any]]):
    """Corner plot: the link road and footpath along that side, and a street-style boundary wall (as the front:
    plastered wall, coping in the accent colour, pillars) instead of the plain neighbour wall."""
    side = _link_side(layout)
    if side is None:
        return
    sc = layout.get("site_context") or {}
    rw = next((float(r.get("width_ft") or 30.0) for r in sc.get("roads") or [] if r.get("kind") == "link"), 30.0)
    rw = max(16.0, min(40.0, rw * 0.4))       # drawn carriageway (context only, as the front street)
    col = (front or {}).get("colours", {})
    wall_c = col.get("ground", "#E8E3D8")
    acc = col.get("accent", "#374151")
    if side == "right":
        fp0, fp1, rd0, rd1 = W, W + 4.0, W + 4.0, W + 4.0 + rw
        wx0, wx1 = W + 0.02, W + 0.77
    else:
        fp0, fp1, rd0, rd1 = -4.0, 0.0, -4.0 - rw, -4.0
        wx0, wx1 = -0.77, -0.02
    mesh.quad((rd0, -16, -0.008), (rd1, -16, -0.008), (rd1, L + 40, -0.008), (rd0, L + 40, -0.008), "#5B5F66")
    mesh.quad((fp0, -4, 0.004), (fp1, -4, 0.004), (fp1, L + 40, 0.004), (fp0, L + 40, 0.004), "#C8C4BC")
    xm = (rd0 + rd1) / 2.0
    yy = 2.0
    while yy < L + 36:                          # lane marking along the link road
        mesh.quad((xm - 0.2, yy, -0.004), (xm + 0.2, yy, -0.004), (xm + 0.2, yy + 3.0, -0.004),
                  (xm - 0.2, yy + 3.0, -0.004), "#E5E2D8")
        yy += 6.0
    mesh.box(wx0, 0.0, wx1, L + 0.75, 0.0, 4.5, wall_c, top=wall_c)
    mesh.box(wx0 - 0.1, -0.05, wx1 + 0.1, L + 0.8, 4.5, 4.8, acc)
    py_ = 0.0
    while py_ <= L + 0.1:                       # pillars every 10 ft, as on the street front
        mesh.box(wx0 - 0.2, py_ - 0.5, wx1 + 0.2, py_ + 0.5, 0.0, 5.5, acc, spec=0.3)
        py_ += 10.0



def _plot_poly(layout: Dict[str, Any], W: float, L: float):
    """The plot polygon of a triangle / tapered / drawn plot, or None for a plain rectangle."""
    sc = layout.get("site_context") or {}
    poly = ((sc.get("shape") or {}).get("polygon")) or None
    if not poly or len(poly) < 3:
        return None
    pts = [(float(a), float(b)) for a, b in poly]
    rect = {(0.0, 0.0), (round(W, 2), 0.0), (round(W, 2), round(L, 2)), (0.0, round(L, 2))}
    if len(pts) == 4 and {(round(x, 2), round(y, 2)) for x, y in pts} == rect:
        return None
    try:
        from shapely.geometry import Polygon
        pg = Polygon(pts)
        return pg if pg.is_valid and pg.area > 1.0 else None
    except Exception:
        return None


def _poly_top(mesh: "_Mesh", geom, z: float, color: str) -> None:
    """A flat (possibly non-convex) shape drawn as triangles at height z."""
    try:
        from shapely.ops import triangulate
    except Exception:
        return
    geoms = getattr(geom, "geoms", [geom])
    for g in geoms:
        if g.is_empty or g.area < 0.05:
            continue
        for t in triangulate(g):
            if not g.contains(t.representative_point()):
                continue
            (ax, ay), (bx, by), (cx, cy) = list(t.exterior.coords)[:3]
            mesh.tri((ax, ay, z), (bx, by, z), (cx, cy, z), color)


def _seg_wall(mesh: "_Mesh", a, b, t: float, h: float, color: str, top: str = "#B9B4AA") -> None:
    """A boundary wall of thickness t along the segment a-b (any angle)."""
    ax, ay = a
    bx, by = b
    ln = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
    if ln < 0.2:
        return
    nx, ny = -(by - ay) / ln * t / 2, (bx - ax) / ln * t / 2
    p1, p2, p3, p4 = (ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)
    for (u, v) in ((p1, p2), (p2, p3), (p3, p4), (p4, p1)):
        mesh.quad((u[0], u[1], 0), (v[0], v[1], 0), (v[0], v[1], h), (u[0], u[1], h), color)
    mesh.quad((p1[0], p1[1], h), (p2[0], p2[1], h), (p3[0], p3[1], h), (p4[0], p4[1], h), top)


def build_scene_mesh(layout: Dict[str, Any], front: Optional[Dict[str, Any]] = None,
                     style: Optional[str] = None) -> Tuple[_Mesh, Dict[str, Any]]:
    from generation.massing_render import build_massing
    m = build_massing(layout, style=style, front=front)
    W, L = m["W"], m["L"]
    mesh = _Mesh()
    frame_c = "#2B2F36"
    # ground: surroundings, street, footpath, plot
    mesh.quad((-60, -40, -0.02), (W + 60, -40, -0.02), (W + 60, L + 40, -0.02), (-60, L + 40, -0.02), "#C3C7B6")
    mesh.quad((-60, -16, -0.01), (W + 60, -16, -0.01), (W + 60, -4, -0.01), (-60, -4, -0.01), "#5B5F66")
    mesh.quad((-60, -4, 0.0), (W + 60, -4, 0.0), (W + 60, 0, 0.0), (-60, 0, 0.0), "#C8C4BC")
    _poly = _plot_poly(layout, W, L)
    if _poly is None:
        mesh.quad((0, 0, 0.01), (W, 0, 0.01), (W, L, 0.01), (0, L, 0.01), "#D3CFC7")
    else:
        _poly_top(mesh, _poly, 0.01, "#D3CFC7")      # only the plot itself; the rest is the neighbours' ground
    for k in range(int(W // 2.5) + 1):     # lane marking
        x = -55 + k * 6.0
        if x < W + 55:
            mesh.quad((x, -10.2, -0.005), (x + 3, -10.2, -0.005), (x + 3, -9.8, -0.005), (x, -9.8, -0.005), "#E5E2D8")
    # side + rear boundary walls (the front one comes from the street-front spec / massing)
    bw_col = (front or {}).get("colours", {}).get("ground", "#E8E3D8")
    bw_col = "#" + "".join(f"{int(min(255, v * 255 * 1.04)):02x}" for v in _hex(bw_col))
    # just outside the plot line, as on site: never coplanar with a house wall built to the plot edge
    _link = _link_side(layout)
    if _poly is not None:
        # irregular plot: the side and rear walls run along the plot's own edges (the front edge keeps the
        # street wall from the massing, cut to the plot's width at the road)
        _c = list(_poly.exterior.coords)[:-1]
        for i_ in range(len(_c)):
            a_, b_ = _c[i_], _c[(i_ + 1) % len(_c)]
            if abs(a_[1]) < 0.6 and abs(b_[1]) < 0.6:
                continue
            _seg_wall(mesh, a_, b_, 0.75, 6.0, bw_col)
    for (x0, y0, x1, y1) in () if _poly is not None else tuple(b_ for b_, sd in (((-0.75, 0.0, -0.02, L + 0.75), "left"),
                                                     ((W + 0.02, 0.0, W + 0.75, L + 0.75), "right"),
                                                     ((-0.02, L + 0.02, W + 0.02, L + 0.75), "back"))
                                  if sd != _link):
        mesh.box(x0, y0, x1, y1, 0, 6.0, bw_col, top="#B9B4AA")
        along_y = (y1 - y0) > (x1 - x0)
        n_ = int(((y1 - y0) if along_y else (x1 - x0)) // 10.0)
        for k in range(1, n_ + 1):
            if along_y:
                py_ = y0 + k * 10.0
                mesh.box(x0 - 0.25, py_ - 0.6, x1 + 0.25, py_ + 0.6, 0, 6.6, bw_col, top="#B9B4AA")
            else:
                px_ = x0 + k * 10.0
                mesh.box(px_ - 0.6, y0 - 0.25, px_ + 0.6, y1 + 0.25, 0, 6.6, bw_col, top="#B9B4AA")
    _sty = (str(style or layout.get("style") or "") + " " + str((front or {}).get("recipe_key", ""))).lower()
    spanish = any(k in _sty for k in ("spanish", "mediterranean", "classic", "colonial"))
    # arches and tiled roofs follow the elevation's style recipe (the same flags the massing carries)
    _ARCH["on"] = bool(m.get("arched", spanish))
    tiled = bool(m.get("tiled_roof", spanish))
    tile_c = m.get("tile_color") or (front or {}).get("colours", {}).get("tile") or "#B5532A"
    _site_context(mesh, layout, W, L, front)
    lamp_c = "#FFE3A3"
    trees = list((front or {}).get("trees") or [])
    # terrace / roof parapets are built in the same plaster as the walls
    wall_c = next((s_.get("color") for s_ in m["solids"] if s_["role"] == "wall" and s_.get("color")), None)
    # street trees on the verge beside the plot (context, as on a real society street)
    for sx_, sd_ in ((-9.0, "left"), (W + 9.0, "right")):
        if sd_ != _link:            # no street tree in the middle of the link road
            trees.append({"x": sx_, "y": -2.0, "r": 3.4, "trunk_h": 7.0})
    mesh.quad((-60, -4, 0.005), (-1.0, -4, 0.005), (-1.0, 0, 0.005), (-60, 0, 0.005), "#9DB07E")
    mesh.quad((W + 1.0, -4, 0.005), (W + 60, -4, 0.005), (W + 60, 0, 0.005), (W + 1.0, 0, 0.005), "#9DB07E")
    from generation.massing_render import style_palette
    pal = style_palette(style or layout.get("style")) if front is None else {}
    if _poly is not None:
        from shapely.geometry import Point as _Pt, box as _box
        _front_xs = [x for x, y in list(_poly.exterior.coords) if abs(y) < 0.6]
        _fx0, _fx1 = (min(_front_xs), max(_front_xs)) if len(_front_xs) >= 2 else (0.0, W)
    for s in m["solids"]:
        r = s["role"]
        x0, y0, x1, y1, z0, z1 = s["x0"], s["y0"], s["x1"], s["y1"], s["z0"], s["z1"]
        if _poly is not None and r in ("lawn", "paving", "water") and z1 < 1.0:
            # lawns / paving cut to the plot: nothing green outside the boundary
            _g = _poly.intersection(_box(x0, y0, x1, y1))
            if _g.is_empty or _g.area < 0.1:
                continue
            if _g.area < (x1 - x0) * (y1 - y0) - 0.05:
                col_ = s.get("color") or (pal[r][1] if r in pal else None) or _DEFAULT.get(r, "#E5E2DB")
                _poly_top(mesh, _g, z1, col_)
                continue
        if _poly is not None and r in ("boundary_wall", "pier", "coping") and y0 < 1.0:
            # the street wall only along the plot's road edge
            if x1 <= _fx0 + 0.05 or x0 >= _fx1 - 0.05:
                continue
            x0, x1 = max(x0, _fx0), min(x1, _fx1)
            s = dict(s, x0=x0, x1=x1)
        if _poly is not None and r not in ("tree", "tree_trunk") and \
                not _poly.buffer(0.8).contains(_Pt((x0 + x1) / 2, (y0 + y1) / 2)):
            continue              # hedges / planters / paving laid out on the rectangle but outside the plot
        if r in ("tree", "tree_trunk"):
            if not front and r == "tree" and z0 > 3:
                trees.append({"x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "r": (x1 - x0) / 2, "trunk_h": z0})
            continue
        col = s.get("color") or (pal[r][1] if r in pal else None) or \
            (wall_c if r in ("parapet", "mumty") and wall_c else None) or _DEFAULT.get(r, "#E5E2DB")
        if r == "wall" and s.get("top_is_roof"):
            top = "#D6D2CA"           # light roof screed, not a dark slab
        elif r in ("slab",):
            top = "#D9D6CF"
        else:
            top = None
        if r == "tank" and s.get("stand"):
            # the massing placed it on a steel stand on the roof terrace beside a tiled mumty (as the elevation)
            for (px_, py_) in ((x0, y0), (x1 - 0.15, y0), (x0, y1 - 0.15), (x1 - 0.15, y1 - 0.15)):
                mesh.box(px_, py_, px_ + 0.15, py_ + 0.15, z0 - 3.0, z0, "#2B2F36")
            mesh.box(x0, y0, x1, y1, z0 - 0.2, z0, "#2B2F36")
        if r == "bar_rail":        # the style's railing: top rail + bars / balusters / timber rails / jaali
            rc = s.get("color") or "#1C1917"
            kind = s.get("kind", "iron")
            along_x = (x1 - x0) >= (y1 - y0)
            mesh.box(x0, y0, x1, y1, z1 - 0.2, z1, rc, spec=0.3)
            if kind == "jaali":
                mesh.box(x0, y0, x1, y1, z0, z1 - 0.2, rc, alpha=0.75)
                continue
            if kind == "timber":
                zz = z0 + 0.25
                while zz < z1 - 0.3:
                    mesh.box(x0, y0, x1, y1, zz, zz + 0.18, rc)
                    zz += 0.45
                continue
            step, bw = (0.7, 0.3) if kind == "balustrade" else (0.45, 0.1)
            a, b = (x0, x1) if along_x else (y0, y1)
            u = a + 0.3
            while u < b - 0.1:
                if along_x:
                    mesh.box(u, y0, u + bw, y1, z0, z1 - 0.2, rc)
                else:
                    mesh.box(x0, u, x1, u + bw, z0, z1 - 0.2, rc)
                u += step
            continue
        if r == "tile_eave":       # lean-to clay-tile eave sloping down to the street side
            c_ = _hex(s.get("color") or tile_c)
            g = mesh.new_group()
            lo, hi = (y0, y1) if s.get("down", "front") == "front" else (y1, y0)
            A, B = (x0, lo, z0), (x1, lo, z0)
            C_, D = (x1, hi, z1), (x0, hi, z1)
            mesh.tri(A, B, C_, c_, group=g)
            mesh.tri(A, C_, D, c_, group=g)
            mesh.tri(A, D, (x0, hi, z0), c_ * 0.85, group=g)
            mesh.tri(B, (x1, hi, z0), C_, c_ * 0.85, group=g)
            n_ = max(2, int((z1 - z0) / 0.3))
            for k in range(1, n_):          # tile courses
                t_ = k / n_
                yy, zz = lo + (hi - lo) * t_, z0 + (z1 - z0) * t_
                mesh.quad((x0, yy, zz + 0.03), (x1, yy, zz + 0.03), (x1, yy + 0.06, zz + 0.05),
                          (x0, yy + 0.06, zz + 0.05), c_ * 0.72)
            continue
        if r == "column" and s.get("round"):   # round (Tuscan) porch column with base and capital, as drawn
            cx_, cy_, rr_ = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
            mesh.box(x0 - 0.15, y0 - 0.15, x1 + 0.15, y1 + 0.15, z0, z0 + 0.6, col)
            mesh.cylinder(cx_, cy_, z0 + 0.6, z1 - 0.8, rr_ * 0.85, col, seg=14)
            mesh.box(x0 - 0.25, y0 - 0.25, x1 + 0.25, y1 + 0.25, z1 - 0.8, z1, col)
            continue
        if r == "chhatri":         # roof kiosk: four posts, a slab and a dome
            cc = s.get("color") or "#D97706"
            for (px_, py_) in ((x0 + 0.2, y0 + 0.2), (x1 - 0.6, y0 + 0.2), (x0 + 0.2, y1 - 0.6), (x1 - 0.6, y1 - 0.6)):
                mesh.box(px_, py_, px_ + 0.4, py_ + 0.4, z0, z0 + 2.4, cc)
            mesh.box(x0 - 0.2, y0 - 0.2, x1 + 0.2, y1 + 0.2, z0 + 2.4, z0 + 2.7, cc)
            mesh.sphere((x0 + x1) / 2, (y0 + y1) / 2, z0 + 2.7, (x1 - x0) / 2, cc, rz=(z1 - z0 - 2.7), seg=12, rings=5)
            continue
        if r == "tank":            # plastic overhead water tank: dark cylinder with a lid
            cx_, cy_, rr_ = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
            mesh.cylinder(cx_, cy_, z0, z1, rr_, "#2F3337", seg=16)
            mesh.cylinder(cx_, cy_, z1, z1 + 0.35, rr_ * 0.45, "#1F2226", seg=12)
            continue
        if r == "mumty_rail":      # steel railing: top rail and posts
            mesh.box(x0, y0, x1, y1, z1 - 0.15, z1, "#2B2F36", spec=0.35)
            px = x0
            while px <= x1 + 1e-6:
                mesh.box(px, y0, min(px + 0.12, x1), y1, z0, z1, "#2B2F36", spec=0.35)
                px += 1.5
            continue
        if r == "terrace_floor" and (x1 - x0) > 6 and (y1 - y0) > 4:
            for (px_, py_) in ((x0 + 1.0, y0 + 1.0), (x1 - 1.0, y0 + 1.0)):
                mesh.cylinder(px_, py_, z1, z1 + 1.2, 0.55, "#A4573A", seg=10)
                mesh.sphere(px_, py_, z1 + 1.9, 0.8, "#4F8A3A", rz=0.9, seg=8, rings=5)
        if r == "terrace_floor":   # tiles: base plus a joint grid every 2 ft
            tile = s.get("color") or ("#C08A62" if "spanish" in str(style or layout.get("style") or "").lower()
                                      else "#C9C2B6")
            mesh.box(x0, y0, x1, y1, z0, z1, "#A79A88", top=tile)
            j = "#8E8273"
            gx = x0 + 2.0
            while gx < x1 - 0.1:
                mesh.quad((gx - 0.03, y0, z1 + 0.01), (gx + 0.03, y0, z1 + 0.01), (gx + 0.03, y1, z1 + 0.01),
                          (gx - 0.03, y1, z1 + 0.01), j)
                gx += 2.0
            gy = y0 + 2.0
            while gy < y1 - 0.1:
                mesh.quad((x0, gy - 0.03, z1 + 0.01), (x1, gy - 0.03, z1 + 0.01), (x1, gy + 0.03, z1 + 0.01),
                          (x0, gy + 0.03, z1 + 0.01), j)
                gy += 2.0
            continue
        if r in _GLASS_ROLES:
            mesh.box(x0, y0, x1, y1, z0, z1, "#A9D6EE" if r == "rail" else col, alpha=0.38 if r == "rail" else 0.85,
                     spec=0.6)
            if r == "rail":                              # handrail on top of the glass
                mesh.box(x0, y0, x1, y1, z1, z1 + 0.15, frame_c)
            continue
        if r == "cap" and tiled and any(o_["role"] == "mumty" and abs(o_["z1"] - z0) < 0.6
                                          for o_ in m["solids"]):
            # tiled style: hip roof on every roof block (stair mumty, servant quarter ...), as the elevation tiles them
            mesh.box(x0, y0, x1, y1, z0, z0 + 0.35, "#E9E1D2")
            mesh.hip(x0 - 0.6, y0 - 0.6, x1 + 0.6, y1 + 0.6, z0 + 0.35, min(4.0, (min(x1 - x0, y1 - y0) + 1.2) * 0.45),
                     tile_c)
            continue
        mesh.box(x0, y0, x1, y1, z0, z1, col, top=top, spec=0.35 if r in _METAL_ROLES else 0.05)
        if s.get("open"):
            _openings(mesh, s, frame_c)
            # wall lanterns beside the main door and street-side doors
            for o in s["open"]:
                if o.get("kind") in ("main", "door") and o["face"] == "front":
                    for lx in (o["a0"] - 0.9, o["a1"] + 0.6):
                        mesh.box(lx, y0 - 0.45, lx + 0.3, y0 - 0.05, o["z0"] + 5.6, o["z0"] + 6.4, lamp_c,
                                 top="#2B2F36")
        if r == "pier":
            # pillar cap + lantern (or a light cube on modern piers)
            mesh.box(x0 - 0.2, y0 - 0.2, x1 + 0.2, y1 + 0.2, z1, z1 + 0.35, "#D9CBB2" if spanish else "#2B2F36")
            mesh.box((x0 + x1) / 2 - 0.25, (y0 + y1) / 2 - 0.25, (x0 + x1) / 2 + 0.25, (y0 + y1) / 2 + 0.25,
                     z1 + 0.35, z1 + 1.2, lamp_c, top="#2B2F36")
        if r == "boundary_wall" and y0 < 1.0:
            # planting bed behind the front wall: low shrubs and flowers
            px_ = x0 + 1.0
            while px_ < x1 - 1.0:
                mesh.sphere(px_, y1 + 1.0, 0.9, 0.85, "#4F7F33", rz=0.7, seg=8, rings=5)
                if int(px_) % 3 == 0:
                    mesh.sphere(px_ + 0.4, y1 + 0.8, 1.5, 0.3, "#D9486E", seg=6, rings=4)
                px_ += 2.2

    for t in trees:
        if _poly is not None and 0.0 <= t["y"] <= L and not _poly.buffer(-0.5).contains(_Pt(t["x"], t["y"])):
            continue          # a garden tree that would stand outside the plot
        x, y, rr, th = t["x"], t["y"], t["r"], t.get("trunk_h", 6.5)
        mesh.cylinder(x, y, 0, th + rr * 0.6, 0.32, "#6B4F3A")
        mesh.sphere(x, y, th + rr * 0.85, rr, "#4E7F3E", rz=rr * 0.85)
        mesh.sphere(x - rr * 0.45, y + rr * 0.2, th + rr * 1.35, rr * 0.7, "#5B8F48")
        mesh.sphere(x + rr * 0.5, y - rr * 0.15, th + rr * 1.25, rr * 0.65, "#62984F")
    return mesh, m


# ------------------------------------------------------------------------------------------------- rasteriser
def _raster(sx, sy, depth, H, W, zbuf, ids, idx, closer_is_greater: bool, mask_tris=None):
    """sx, sy, depth: (N,3) per vertex. Writes nearest triangle index into ids where it wins the depth test."""
    for t in idx:
        x0, x1, x2 = sx[t]
        y0, y1, y2 = sy[t]
        minx = max(int(math.floor(min(x0, x1, x2))), 0)
        maxx = min(int(math.ceil(max(x0, x1, x2))), W - 1)
        miny = max(int(math.floor(min(y0, y1, y2))), 0)
        maxy = min(int(math.ceil(max(y0, y1, y2))), H - 1)
        if minx > maxx or miny > maxy:
            continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9:
            continue
        xs = np.arange(minx, maxx + 1, dtype=np.float32) + 0.5
        ys = np.arange(miny, maxy + 1, dtype=np.float32)[:, None] + 0.5
        w0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
        w1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not inside.any():
            continue
        d0, d1, d2 = depth[t]
        d = w0 * d0 + w1 * d1 + w2 * d2
        zb = zbuf[miny:maxy + 1, minx:maxx + 1]
        win = inside & ((d > zb) if closer_is_greater else (d < zb))
        if mask_tris is not None:
            win &= mask_tris[miny:maxy + 1, minx:maxx + 1] < d
        zb[win] = d[win]
        ids[miny:maxy + 1, minx:maxx + 1][win] = t


def _basis(az_deg: float, el_deg: float):
    az, el = math.radians(az_deg), math.radians(el_deg)
    v = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    f = -v / np.linalg.norm(v)
    r = np.cross(f, np.array([0.0, 0.0, 1.0]))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return v, f, r, u


def _prepare(layout, front, style):
    """Mesh arrays + the sun's shadow map: built once, shared by every camera."""
    mesh, m = build_scene_mesh(layout, front, style)
    T = np.array(mesh.tris)
    col = np.array(mesh.col, dtype=np.float32)
    alpha = np.array(mesh.alpha, dtype=np.float32)
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    nl = np.linalg.norm(nrm, axis=1)
    nrm[nl > 1e-9] /= nl[nl > 1e-9][:, None]
    W_, L_ = m["W"], m["L"]
    lf = -SUN
    lr = np.cross(lf, np.array([0.0, 0.0, 1.0]))
    lr /= np.linalg.norm(lr)
    lu = np.cross(lr, lf)
    LX, LY, LD = T @ lr, T @ lu, T @ lf
    S = 2048
    clip = 140.0
    cx_, cy_ = (np.array([W_ / 2, L_ / 2, 0]) @ lr), (np.array([W_ / 2, L_ / 2, 0]) @ lu)
    lminx, lmaxx = max(LX.min(), cx_ - clip), min(LX.max(), cx_ + clip)
    lminy, lmaxy = max(LY.min(), cy_ - clip), min(LY.max(), cy_ + clip)
    lsc = max(lmaxx - lminx, lmaxy - lminy) / (S - 2)
    sbuf = np.full((S, S), np.inf, dtype=np.float32)
    sid = np.full((S, S), -1, dtype=np.int32)
    caster = np.where((alpha >= 0.99) & (T[:, :, 2].max(axis=1) > 0.2))[0]
    _raster((LX - lminx) / lsc, (lmaxy - LY) / lsc, LD, S, S, sbuf, sid, caster, False)
    solid = [s_ for s_ in m["solids"] if s_["role"] not in ("lawn", "paving", "water")]
    bbox = (min(s_["y1"] for s_ in solid) if solid else L_, max(s_["y1"] for s_ in solid) if solid else L_)
    return {"mesh": mesh, "m": m, "T": T, "col": col, "alpha": alpha, "nrm": nrm,
            "shadow": (lf, lr, lu, lminx, lmaxy, lsc, sbuf, S), "house_back": bbox[1]}


def render_views(layout: Dict[str, Any], paths: Dict[str, str], front: Optional[Dict[str, Any]] = None,
                 titles: Optional[Dict[str, str]] = None, style: Optional[str] = None,
                 size: Tuple[int, int] = (1600, 1100)) -> Dict[str, str]:
    """{"front_right": path, "front_left": path} rendered from one mesh and one shadow map."""
    prep = _prepare(layout, front, style)
    out = {}
    for key, path in paths.items():
        out[key] = render_view(layout, path, 1 if key.endswith("right") else -1, front=front,
                               title=(titles or {}).get(key, ""), size=size, _prep=prep)
    return out


def render_view(layout: Dict[str, Any], out_path: str, side: int = 1, front: Optional[Dict[str, Any]] = None,
                title: str = "", size: Tuple[int, int] = (1600, 1100), ss: int = 2,
                style: Optional[str] = None, _prep: Optional[Dict[str, Any]] = None) -> str:
    prep = _prep or _prepare(layout, front, style)
    mesh, m = prep["mesh"], prep["m"]
    T = prep["T"]                           # (N,3,3)
    N = len(T)
    col, alpha, nrm = prep["col"], prep["alpha"], prep["nrm"]
    spec = np.array(mesh.spec, dtype=np.float32)
    face = np.array(mesh.face)
    W_, L_ = m["W"], m["L"]
    Ht = max(m["total_height"], 12.0)
    back = min(L_, prep["house_back"] + 2.0)
    target = np.array([W_ / 2.0, back * 0.45, Ht * 0.40])
    v, f, r, u = _basis(32.0 * side, 16.0)
    dist = max(W_, Ht * 1.6, 40.0) * 2.6
    C = target + v * dist
    Wpx, Hpx = size[0] * ss, size[1] * ss

    # camera projection, fitted to the house + plot front
    rel = T - C
    xv, yv, zv = rel @ r, rel @ u, rel @ f
    zv = np.maximum(zv, 0.5)
    px, py = xv / zv, -yv / zv
    probe = np.array([[0, -5, 0], [W_, -5, 0], [0, back, 0], [W_, back, 0], [0, -1, Ht], [W_, -1, Ht],
                      [0, back, Ht], [W_, back, Ht]], dtype=np.float64) - C
    pz = np.maximum(probe @ f, 0.5)
    ppx, ppy = (probe @ r) / pz, -(probe @ u) / pz
    span = max((ppx.max() - ppx.min()) / (Wpx * 0.84), (ppy.max() - ppy.min()) / (Hpx * 0.84))
    cxp, cyp = (ppx.max() + ppx.min()) / 2, (ppy.max() + ppy.min()) / 2
    sx = (px - cxp) / span + Wpx / 2
    sy = (py - cyp) / span + Hpx * 0.48
    invz = 1.0 / zv

    # every face is double sided: the depth buffer decides what is seen (no culling, so winding cannot hide walls)
    opaque = np.where(alpha >= 0.99)[0]
    glass = np.where(alpha < 0.99)[0]
    zbuf = np.zeros((Hpx, Wpx), dtype=np.float32)
    ids = np.full((Hpx, Wpx), -1, dtype=np.int32)
    order = opaque[np.argsort(-invz[opaque].mean(axis=1))]       # near first: fewer overwrites
    _raster(sx, sy, invz, Hpx, Wpx, zbuf, ids, order, True)

    lf, lr, lu, lminx, lmaxy, lsc, sbuf, S = prep["shadow"]

    # world position of every pixel (ray / triangle-plane intersection)
    hit = ids >= 0
    yy, xx = np.nonzero(hit)
    tid = ids[yy, xx]
    qx = (xx + 0.5 - Wpx / 2) * span + cxp
    qy = (yy + 0.5 - Hpx * 0.48) * span + cyp
    dirs = f[None, :] + qx[:, None] * r[None, :] - qy[:, None] * u[None, :]
    nn = nrm[tid]
    p0 = T[tid, 0]
    denom = np.einsum("ij,ij->i", nn, dirs)
    denom = np.where(np.abs(denom) < 1e-9, 1e-9, denom)
    tt = np.einsum("ij,ij->i", nn, p0 - C[None, :]) / denom
    P = C[None, :] + dirs * tt[:, None]

    # lighting: sun (with shadows) + sky + ground bounce, a little specular on glass / metal
    ndl = np.einsum("ij,j->i", nn, SUN)
    flip = np.einsum("ij,ij->i", nn, C[None, :] - P) < 0
    ndl = np.where(flip, -ndl, ndl)
    nface = np.where(flip, -1.0, 1.0)[:, None] * nn          # normal towards the viewer = the lit side
    Ps = P + nface * (0.12 + 1.5 * lsc) + SUN[None, :] * 0.08   # normal-offset lookup: no shadow acne
    sxp = ((Ps @ lr) - lminx) / lsc
    syp = (lmaxy - (Ps @ lu)) / lsc
    ix = np.clip(sxp.astype(np.int32), 0, S - 1)
    iy = np.clip(syp.astype(np.int32), 0, S - 1)
    dl = Ps @ lf
    lit = np.ones(len(P), dtype=np.float32)
    for dx_, dy_ in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)):            # soft-ish shadow edge (5-tap PCF)
        jx = np.clip(ix + dx_, 0, S - 1)
        jy = np.clip(iy + dy_, 0, S - 1)
        lit -= 0.2 * (dl > sbuf[jy, jx] + 0.05)
    lit = np.clip(lit, 0.0, 1.0)
    diffuse = np.clip(ndl, 0, 1) * lit
    sky = 0.42 + 0.18 * np.clip(nn[:, 2] * np.where(flip, -1, 1), -1, 1)
    base = col[tid]
    shade = base * (sky[:, None] + 0.78 * diffuse[:, None])
    vdir = C[None, :] - P
    vdir /= np.linalg.norm(vdir, axis=1)[:, None]
    hvec = vdir + SUN[None, :]
    hvec /= np.linalg.norm(hvec, axis=1)[:, None]
    nsign = np.where(flip, -1.0, 1.0)[:, None] * nn
    spec_t = spec[tid] * lit * np.clip(np.einsum("ij,ij->i", nsign, hvec), 0, 1) ** 24
    shade = shade + spec_t[:, None] * 0.9
    # plaster / paving grain (2-3%) and darker wall feet (ambient occlusion near the ground)
    hsh = (np.floor(P[:, 0] * 3.0) * 73856093 + np.floor(P[:, 1] * 3.0) * 19349663 +
           np.floor(P[:, 2] * 3.0) * 83492791) % 997 / 997.0
    vert = np.abs(nn[:, 2]) < 0.5
    shade = shade * np.where(vert, 1.0, 0.975 + 0.05 * hsh)[:, None]      # grain on floors / paving only
    ao = np.where(vert, 0.80 + 0.20 * np.clip(P[:, 2] / 2.5, 0, 1), 1.0)
    shade = shade * ao[:, None]
    shade = shade * np.array([1.03, 1.0, 0.95])[None, :]        # warm afternoon light

    img = np.zeros((Hpx, Wpx, 3), dtype=np.float32)
    grad = np.linspace(0.0, 1.0, Hpx, dtype=np.float32)[:, None]
    img[:] = (np.array([0.58, 0.74, 0.91])[None, None, :] * (1 - grad[..., None]) +
              np.array([0.92, 0.94, 0.96])[None, None, :] * grad[..., None])
    img[yy, xx] = shade

    # glass over what is behind it (nearest glass layer, depth-tested against the opaque buffer)
    if len(glass):
        gbuf = np.zeros((Hpx, Wpx), dtype=np.float32)
        gid = np.full((Hpx, Wpx), -1, dtype=np.int32)
        _raster(sx, sy, invz, Hpx, Wpx, gbuf, gid, glass, True, mask_tris=zbuf)
        gy, gx = np.nonzero(gid >= 0)
        gt = gid[gy, gx]
        a = alpha[gt][:, None]
        gcol = col[gt] * 0.85 + 0.12
        img[gy, gx] = img[gy, gx] * (1 - a) + gcol * a
        ids_edge = ids.copy()
        ids_edge[gy, gx] = gid[gy, gx]
    else:
        ids_edge = ids

    # outlines: between different faces that fold or sit at different depths
    fid = np.where(ids_edge >= 0, face[np.clip(ids_edge, 0, N - 1)], -1)
    nz = np.where(ids_edge[..., None] >= 0, nrm[np.clip(ids_edge, 0, N - 1)], 0)
    edge = np.zeros((Hpx, Wpx), dtype=bool)
    for dy_, dx_ in ((0, 1), (1, 0)):
        a_f, b_f = fid[:Hpx - dy_, :Wpx - dx_], fid[dy_:, dx_:]
        a_n, b_n = nz[:Hpx - dy_, :Wpx - dx_], nz[dy_:, dx_:]
        a_z, b_z = zbuf[:Hpx - dy_, :Wpx - dx_], zbuf[dy_:, dx_:]
        diff_f = a_f != b_f
        fold = np.einsum("ijk,ijk->ij", a_n, b_n) < 0.95
        jump = np.abs(a_z - b_z) > 0.02 * np.maximum(a_z, b_z)
        e = diff_f & (fold | jump) & ((a_f >= 0) | (b_f >= 0))
        edge[:Hpx - dy_, :Wpx - dx_] |= e
    ground = (fid >= 0) & (np.abs(nz[..., 2]) > 0.99) & (zbuf < 1.0 / (dist * 3.5))
    edge &= ~ground
    img[edge] = img[edge] * 0.72 + np.array([0.12, 0.13, 0.15]) * 0.28

    img = np.clip(img, 0, 1)
    pil = Image.fromarray((img * 255).astype(np.uint8)).resize(size, Image.LANCZOS)
    if title:
        canvas = Image.new("RGB", (size[0], size[1] + 56), (255, 255, 255))
        canvas.paste(pil, (0, 0))
        d = ImageDraw.Draw(canvas)
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", 17)
        except Exception:
            try:
                font = ImageFont.truetype("arialbd.ttf", 17)
            except Exception:
                font = ImageFont.load_default()
        tw = d.textlength(title, font=font)
        d.text(((size[0] - tw) / 2, size[1] + 18), title, fill=(31, 41, 55), font=font)
        pil = canvas
    pil.save(out_path)
    return out_path
