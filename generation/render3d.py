"""
generation/render3d.py - photographic-style 3D views of the designed house with a real depth buffer.

The geometry is the same massing the elevation and the walkthrough use (generation.massing_render.build_massing,
with the street front of generation.front_compose), so the views can never disagree with the drawings. What this
module adds is the rendering:

* z-buffer rasterisation (every pixel shows the nearest surface: no painter's-order overlaps)
* perspective camera from the front-left / front-right street corner
* sunlight with cast shadows (shadow map) + sky / ambient light
* see-through glass (railings, windows, glass slot) blended over what is behind it
* window and door frames, mullions, handrails; trees with leafy canopies
* materials computed from the world position, so they are to scale: 9 x 3 in bricks, 2 ft paving, clay tiles, timber
  boards, ashlar, plaster, grass, asphalt; window glass that reflects the sky
* light worked out in linear colour with a filmic tone curve, contact shading in corners, haze in the distance
* street, footpath, side and rear boundary walls and the neighbouring open plots for context
numpy + Pillow only.
"""
from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from generation.material_colours import brick as _brick, clay as _clay, natural

SUN = np.array([-0.55, -0.65, 0.78])
SUN = SUN / np.linalg.norm(SUN)

# role -> (albedo, material) for solids that carry no explicit colour
_DEFAULT = {"wall": "#EDEAE3", "mumty": "#E4E1DA", "parapet": "#E4E1DA", "cap": "#9AA0A6", "slab": "#D9D6CF",
            "plinth": "#A39E94", "paving": "#C9C5BD", "lawn": "#8DB86B", "column": "#E2E2E2", "rail": "#BFE3F5",
            "boundary_wall": "#E8E3D8", "gate": "#1F2937", "pier": "#374151", "coping": "#374151", "roof": "#D6D2CA",
            "hedge": "#4A7C3A", "water": "#7DD3FC", "terrace_floor": "#C9B79C", "tank": "#2F3337",
            "mumty_rail": "#2B2F36", "cover": "#D9D6CF", "cover_post": "#3A4047"}
_GLASS_ROLES = {"rail", "glass_slot"}
_METAL_ROLES = {"gate", "frame", "fin", "pier", "coping", "pergola_post", "window_box", "post", "grille"}


# materials (see _materials)
PLAIN, PLASTER, BRICK, STONE, WOOD, TILE, PAVING, GRASS, ASPHALT, GLASS, LEAF, METAL, SCREED, WATER = range(14)
_MAT_NAME = {"brick": BRICK, "stone": STONE, "travertine": STONE, "marble": STONE, "wood": WOOD, "timber": WOOD,
             "clay_tile": TILE, "metal": METAL, "glass": GLASS, "plaster": PLASTER, "stucco": PLASTER,
             "concrete": SCREED}
_MAT_ROLE = {"wall": PLASTER, "mumty": PLASTER, "parapet": PLASTER, "boundary_wall": PLASTER, "column": PLASTER,
             "pilaster": PLASTER, "slab": PLASTER, "cap": PLASTER, "plinth": STONE, "paving": PAVING,
             "terrace_floor": PAVING, "lawn": GRASS, "hedge": LEAF, "gate": METAL, "gate_main": METAL,
             "gate_wicket": METAL, "frame": METAL, "fin": METAL, "pier": STONE, "coping": SCREED, "tank": PLAIN,
             "roof_tiles": TILE, "tile_eave": TILE, "water": WATER, "soffit": WOOD, "cover": PLASTER, "cover_post": METAL}


def _hex(c: str) -> np.ndarray:
    c = natural(c or "#CCCCCC").lstrip("#")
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
        self.mat: List[int] = []
        self.nrm: Dict[int, np.ndarray] = {}  # triangle index -> shading normal (leaves shade as a round crown)
        self.cur = PLAIN                      # material given to everything added next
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
            self.mat.append(self.cur)
        self._fid += 1

    def tri(self, a, b, c, color, alpha=1.0, group=None):
        self.tris.append(np.stack([np.asarray(p, dtype=np.float64) for p in (a, b, c)]))
        self.col.append(_hex(color) if isinstance(color, str) else np.asarray(color, dtype=np.float32))
        self.face.append(self._fid if group is None else group)
        self.alpha.append(alpha)
        self.spec.append(0.0)
        self.mat.append(self.cur)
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

    def crown(self, cx, cy, cz, r, color, rz=None, n=420, leaf=0.4, seed=1):
        """A tree crown / shrub: small leaf clusters spread over a few overlapping lobes."""
        rng = np.random.default_rng(abs(int(seed)) * 7919 + 13)
        rz = rz or r * 0.85
        base, was = _hex(color), self.cur
        self.cur = LEAF
        lobes = [(0.0, 0.0, 0.0, 0.78)]
        k = 6
        for i in range(k):
            a = 2 * math.pi * i / k + rng.uniform(-0.3, 0.3)
            lobes.append((math.cos(a) * 0.48, math.sin(a) * 0.48, rng.uniform(-0.25, 0.35), rng.uniform(0.42, 0.56)))
        lobes.append((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 0.5, 0.5))
        g = self.new_group()
        weights = np.array([lb[3] ** 2 for lb in lobes])
        weights /= weights.sum()
        for i in range(n):
            lx, ly, lz, lr = lobes[int(rng.choice(len(lobes), p=weights))]
            d = rng.normal(size=3)
            d /= np.linalg.norm(d) + 1e-9
            rad = lr * rng.uniform(0.80, 1.03)
            q = np.array([lx, ly, lz]) + d * rad
            p = np.array([cx + q[0] * r, cy + q[1] * r, cz + q[2] * rz])
            t1 = np.cross(d, rng.normal(size=3))
            t1 /= np.linalg.norm(t1) + 1e-9
            t2 = np.cross(d, t1) + d * rng.uniform(-0.5, 0.5)
            s1, s2 = leaf * rng.uniform(0.6, 1.25), leaf * rng.uniform(0.5, 1.0)
            tone = rng.uniform(0.72, 1.22) * (0.78 + 0.30 * float(np.clip((q[2] + 0.7) / 1.5, 0, 1)))
            c = np.clip(base * tone * np.array([rng.uniform(0.9, 1.15), 1.0, rng.uniform(0.75, 1.0)]), 0, 1)
            sn = d * 0.75 + q / (np.linalg.norm(q) + 1e-9) * 0.6 + np.array([0, 0, 0.25])
            sn /= np.linalg.norm(sn)
            a_, b_, c_ = p - t1 * s1, p + t2 * s2, p + t1 * s1
            d_ = p - t2 * s2
            for tri in ((a_, b_, c_), (a_, c_, d_)):
                self.nrm[len(self.tris)] = sn
                self.tri(*tri, c, group=g)
        self.cur = was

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

    def cone(self, cx, cy, z0, z1, r0, r1, color, seg=16):
        g = self.new_group()
        for j in range(seg):
            a0, a1 = 2 * math.pi * j / seg, 2 * math.pi * (j + 1) / seg
            p = lambda a, z, r: (cx + r * math.cos(a), cy + r * math.sin(a), z)  # noqa: E731
            self.tri(p(a0, z0, r0), p(a1, z0, r0), p(a1, z1, r1), color, group=g)
            self.tri(p(a0, z0, r0), p(a1, z1, r1), p(a0, z1, r1), color, group=g)

    def cylinder(self, cx, cy, z0, z1, r, color, seg=10, cap=False):
        if cap:
            g_ = self.new_group()
            for j in range(seg):
                a0, a1 = 2 * math.pi * j / seg, 2 * math.pi * (j + 1) / seg
                self.tri((cx, cy, z1), (cx + r * math.cos(a0), cy + r * math.sin(a0), z1),
                         (cx + r * math.cos(a1), cy + r * math.sin(a1), z1), color, group=g_)
        g = self.new_group()
        for j in range(seg):
            a0 = 2 * math.pi * j / seg
            a1 = 2 * math.pi * (j + 1) / seg
            p = lambda a, z: (cx + r * math.cos(a), cy + r * math.sin(a), z)  # noqa: E731
            self.tri(p(a0, z0), p(a1, z0), p(a1, z1), color, group=g)
            self.tri(p(a0, z0), p(a1, z1), p(a0, z1), color, group=g)


# ------------------------------------------------------------------------------------------------- scene building
_ARCH = {"on": False}


REVEAL_FT = 0.42       # how far the glass stands back in a 9 in wall


def _wall_with_holes(mesh: _Mesh, s: Dict[str, Any], col, top=None):
    """A wall box whose openings are real holes: the faces are cut round them and each hole gets its reveals."""
    x0, y0, x1, y1, z0, z1 = s["x0"], s["y0"], s["x1"], s["y1"], s["z0"], s["z1"]
    faces = {"front": (x0, x1), "back": (x0, x1), "left": (y0, y1), "right": (y0, y1)}
    mesh.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), top or col, 1.0, 0.05)
    c_ = _hex(col) if isinstance(col, str) else col
    for face, (a0, a1) in faces.items():
        if face in ("front", "back"):
            yy, dr = (y0, REVEAL_FT) if face == "front" else (y1, -REVEAL_FT)
            pt = lambda u, z, d=0.0, yy=yy, dr=dr: (u, yy + dr * d, z)  # noqa: E731
        else:
            xx, dr = (x0, REVEAL_FT) if face == "left" else (x1, -REVEAL_FT)
            pt = lambda u, z, d=0.0, xx=xx, dr=dr: (xx + dr * d, u, z)  # noqa: E731
        holes = [(max(a0, o["a0"]), min(a1, o["a1"]), max(z0, o["z0"]), min(z1, o["z1"]))
                 for o in s.get("open", []) if o["face"] == face]
        holes = [h for h in holes if h[1] - h[0] > 0.1 and h[3] - h[2] > 0.1]
        us = sorted({a0, a1, *[h[0] for h in holes], *[h[1] for h in holes]})
        zs = sorted({z0, z1, *[h[2] for h in holes], *[h[3] for h in holes]})
        g = mesh.new_group()
        for ua, ub in zip(us, us[1:]):
            for za, zb in zip(zs, zs[1:]):
                um, zm = (ua + ub) / 2, (za + zb) / 2
                if any(h[0] < um < h[1] and h[2] < zm < h[3] for h in holes):
                    continue
                mesh.tri(pt(ua, za), pt(ua, zb), pt(ub, zb), c_, group=g)
                mesh.tri(pt(ua, za), pt(ub, zb), pt(ub, za), c_, group=g)
        for (ha, hb, hz0, hz1) in holes:
            for p_, q_ in (((ha, hz0), (ha, hz1)), ((hb, hz0), (hb, hz1)), ((ha, hz0), (hb, hz0)), ((ha, hz1), (hb, hz1))):
                mesh.quad(pt(*p_), pt(*q_), pt(*q_, 1.0), pt(*p_, 1.0), c_ * 0.94)


def _openings(mesh: _Mesh, s: Dict[str, Any], frame_c: str):
    for o in s.get("open", []):
        f = o["face"]
        a0, a1, z0, z1 = o["a0"], o["a1"], o["z0"], o["z1"]
        kind = o.get("kind", "window")
        is_door = kind in ("door", "main")
        glazed = kind == "glazed"
        fill = "#5F4330" if kind == "main" else ("#6E503A" if is_door else "#9CC9E4")
        off, fo = (0.04, 0.07) if _ARCH["on"] and kind in ("window", "main") else (-REVEAL_FT + 0.02, -REVEAL_FT + 0.14)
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
        mesh.cur = WOOD if is_door else GLASS
        mesh.quad(*q(a0, a1, z0, z1, y), fill, 1.0, 0.0 if is_door else 0.55)
        mesh.cur = METAL
        t = 0.17
        for (u0, u1, w0, w1) in ((a0, a1, z1 - t, z1), (a0, a0 + t, z0, z1), (a1 - t, a1, z0, z1)) + \
                (((a0, a1, z0, z0 + t),) if not is_door else ()):
            mesh.quad(*q(u0, u1, w0, w1, yf), frame_c)
        if not is_door and a1 - a0 > 2.4:
            m = (a0 + a1) / 2.0
            mesh.quad(*q(m - 0.06, m + 0.06, z0, z1, yf), frame_c)
        if glazed:                      # two glass leaves with a kick rail and pull handles
            m = (a0 + a1) / 2.0
            mesh.quad(*q(m - 0.09, m + 0.09, z0, z1, yf), frame_c)
            mesh.quad(*q(a0, a1, z0, z0 + 0.55, yf), frame_c)
            mesh.quad(*q(a0, a1, z0 + 5.6, z0 + 5.72, yf), frame_c)
            for hx in (m - 0.22, m + 0.14):
                mesh.quad(*q(hx, hx + 0.08, z0 + 2.7, z0 + 3.8, yf), "#C9CDD0")
        elif not is_door:                 # projecting stone sill
            mesh.cur = SCREED
            so = 0.28
            if off < 0:             # the sill runs into the reveal
                y0_, y1_, x0_s, x1_s = s["y0"] + REVEAL_FT, s["y1"] - REVEAL_FT, s["x0"] + REVEAL_FT, s["x1"] - REVEAL_FT
            else:
                y0_, y1_, x0_s, x1_s = s["y0"], s["y1"], s["x0"], s["x1"]
            if f == "front":
                mesh.box(a0 - 0.2, s["y0"] - so, a1 + 0.2, y0_, z0 - 0.2, z0 + 0.02, "#D8D3C8")
            elif f == "back":
                mesh.box(a0 - 0.2, y1_, a1 + 0.2, s["y1"] + so, z0 - 0.2, z0 + 0.02, "#D8D3C8")
            elif f == "left":
                mesh.box(s["x0"] - so, a0 - 0.2, x0_s, a1 + 0.2, z0 - 0.2, z0 + 0.02, "#D8D3C8")
            else:
                mesh.box(x1_s, a0 - 0.2, s["x1"] + so, a1 + 0.2, z0 - 0.2, z0 + 0.02, "#D8D3C8")
        elif f in ("front", "left", "right"):   # door: a rail line and a handle so it reads as a door
            for w_ in (z0 + (z1 - z0) * 0.36, z0 + (z1 - z0) * 0.70):
                mesh.quad(*q(a0 + 0.3, a1 - 0.3, w_ - 0.03, w_ + 0.03, yf), "#4A3426")
            mesh.quad(*q(a1 - 0.45, a1 - 0.35, z0 + 2.9, z0 + 3.7, yf), "#C9CDD0")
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
                mesh.cur = GLASS if not is_door else WOOD
                mesh.tri(p(m, z1, y), p(u0, w0, y), p(u1, w1, y), _hex(fill), group=None)
                mesh.cur = PLASTER
                ro = rr + 0.35
                v0, x0_ = m + ro * math.cos(t0), z1 + ro * 0.8 * math.sin(t0)
                v1, x1_ = m + ro * math.cos(t1), z1 + ro * 0.8 * math.sin(t1)
                mesh.quad(p(u0, w0, yf), p(v0, x0_, yf), p(v1, x1_, yf), p(u1, w1, yf), "#D9CBB2")


def spiral_steps(s: Dict[str, Any]):
    """[(angle0, angle1, z)] of the treads and the number of risers: about 7 1/2 in each, 27 degrees a tread,
    ending at the wall it serves. The browser viewer uses the same numbers."""
    n = max(6, int(round((s["z1"] - s["z0"]) / 0.64)))
    end = {"right": 180.0, "left": 0.0, "back": 270.0, "front": 90.0}.get(s.get("side"), 180.0)   # where the mumty is
    da = 27.0
    return [(math.radians(end - (n - k) * da), math.radians(end - (n - k - 1) * da),
             s["z0"] + (s["z1"] - s["z0"]) * (k + 1) / n) for k in range(n)]


def _spiral(mesh: "_Mesh", s: Dict[str, Any]) -> None:
    """Steel spiral stair: centre pole, wedge treads, balusters and a handrail."""
    cx, cy, r = (s["x0"] + s["x1"]) / 2, (s["y0"] + s["y1"]) / 2, (s["x1"] - s["x0"]) / 2
    c, dark = "#3A4047", "#24282D"
    mesh.cur = METAL
    mesh.cylinder(cx, cy, s["z0"], s["z1"] + 3.0, 0.16, dark, seg=8)
    prev = None
    for a0, a1, z in spiral_steps(s):
        P0 = (cx + 0.14 * math.cos(a0), cy + 0.14 * math.sin(a0))
        P1 = (cx + r * math.cos(a0), cy + r * math.sin(a0))
        P2 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
        g = mesh.new_group()
        for zz, k in ((z, 1.15), (z - 0.12, 0.7)):
            mesh.tri((*P0, zz), (*P1, zz), (*P2, zz), _hex(c) * k, group=g)
        mesh.quad((*P0, z - 0.12), (*P1, z - 0.12), (*P1, z), (*P0, z), dark)
        mesh.quad((*P1, z - 0.12), (*P2, z - 0.12), (*P2, z), (*P1, z), dark)
        am = (a0 + a1) / 2
        bx, by = cx + (r - 0.06) * math.cos(am), cy + (r - 0.06) * math.sin(am)
        mesh.box(bx - 0.045, by - 0.045, bx + 0.045, by + 0.045, z, z + 3.0, dark)
        if prev is not None:
            (qx, qy, qz) = prev
            mesh.quad((qx, qy, qz - 0.09), (bx, by, z + 2.91), (bx, by, z + 3.09), (qx, qy, qz + 0.09), dark)
            mesh.quad((qx - 0.07, qy - 0.07, qz + 0.09), (bx - 0.07, by - 0.07, z + 3.09), (bx + 0.07, by + 0.07, z + 3.09),
                      (qx + 0.07, qy + 0.07, qz + 0.09), dark)
        prev = (bx, by, z + 3.0)


# car paints: white, silver, graphite, deep red, navy, forest, champagne, sky blue
CAR_PAINTS = ("#F3F4F4", "#B9BEC3", "#43484E", "#8E2A2A", "#27405F", "#2F4F43", "#C2AF92", "#6E92AE")
_CAR_PARTS = ("#F3F4F4", "#1D252B", "#24272A", "#C8CCD0", "#1B1C1E", "#A9AEB3", "#A3262A", "#EDEFEF", "#A8834A")
_CARS: Dict[str, Any] = {}


def _car(mesh: "_Mesh", item: Dict[str, Any], z: float, paint: str, odd: bool = False) -> None:
    """The parked car of the plan's furniture list (generation/assets/cars.npz: triangles in 1/200 ft, front +x)."""
    if not _CARS:
        try:
            with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "cars.npz")) as f:
                _CARS.update({k: f[k] for k in f.files})
        except (OSError, ValueError):
            _CARS["missing"] = True
    typ = str(item.get("type"))
    kind = "bike" if typ == "motorbike" else "suv" if "suv" in typ else "coupe" if typ == "car_sedan" and odd else "sedan"
    if kind + "_v" not in _CARS:
        return
    v = _CARS[kind + "_v"].astype(np.float64) / 200.0
    parts = _CARS[kind + "_m"]
    w, d = float(item["w_ft"]), float(item["l_ft"])
    th = (math.pi / 2 if d >= w else math.pi) + math.radians(float(item.get("rotation_deg", 0) or 0))
    k = min(1.0, (max(w, d) - 0.35) / np.ptp(v[:, :, 0]), (min(w, d) - 0.1) / np.ptp(v[:, :, 2]))
    x, y, zz = v[:, :, 0] * k, v[:, :, 1] * k, v[:, :, 2] * k
    X = x * math.cos(th) + zz * math.sin(th) + float(item["x_ft"]) + w / 2
    Y = -(-x * math.sin(th) + zz * math.cos(th)) + float(item["y_ft"]) + d / 2
    T = np.stack([X, Y, y + z], axis=2)
    cols = np.stack([_hex(c) for c in (paint, *_CAR_PARTS[1:])])
    was = mesh.cur
    gid = {int(p_): mesh.new_group() for p_ in np.unique(parts)}
    for t, p_ in zip(T, parts):
        mesh.cur = GLASS if p_ == 1 else METAL if p_ in (0, 3, 5) else PLAIN
        mesh.tri(t[0], t[1], t[2], cols[p_], group=gid[int(p_)])
    mesh.cur = was


def _arcade(mesh: "_Mesh", s: Dict[str, Any], col) -> None:
    """The stucco wall over a porch opening, cut to one wide arch."""
    x0, x1, y0, y1, z0, z1 = s["x0"], s["x1"], s["y0"], s["y1"], s["z0"], s["z1"]
    j, rise, n = s.get("jamb", 1.1), s.get("rise", 2.0), 22
    c = _hex(col) if isinstance(col, str) else col
    a, b = x0 + j, x1 - j
    m, h = (a + b) / 2, (b - a) / 2
    arc = [(m - h * math.cos(math.pi * k / n), z0 + rise * math.sin(math.pi * k / n)) for k in range(n + 1)]
    mesh.cur = PLASTER
    for yy in (y0, y1):
        g = mesh.new_group()
        for (ua, za), (ub, zb) in zip(arc, arc[1:]):
            mesh.tri((ua, yy, za), (ua, yy, z1), (ub, yy, z1), c, group=g)
            mesh.tri((ua, yy, za), (ub, yy, z1), (ub, yy, zb), c, group=g)
        for u0, u1 in ((x0, a), (b, x1)):
            mesh.tri((u0, yy, z0), (u0, yy, z1), (u1, yy, z1), c, group=g)
            mesh.tri((u0, yy, z0), (u1, yy, z1), (u1, yy, z0), c, group=g)
    g = mesh.new_group()
    for (ua, za), (ub, zb) in zip(arc, arc[1:]):
        mesh.tri((ua, y0, za), (ub, y0, zb), (ub, y1, zb), c * 0.9, group=g)
        mesh.tri((ua, y0, za), (ub, y1, zb), (ua, y1, za), c * 0.9, group=g)
    for u in (x0, x1):
        mesh.quad((u, y0, z0), (u, y1, z0), (u, y1, z1), (u, y0, z1), c)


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



def _slant_opening(mesh: _Mesh, o: Dict[str, Any], frame_c: str) -> None:
    """A door or window in a slanted wall (generation.angled): glass or leaf set back in the wall, frame, sill, lanterns."""
    from generation.angled import at
    op, a1, z0, z1, door = o["op"], float(o["a1"]), o["z0"], o["z1"], o["kind"] != "window"

    def q(u0, u1, w0, w1, d):
        (ax, ay), (bx, by) = at(op, u0, d), at(op, u1, d)
        return (ax, ay, w0), (bx, by, w0), (bx, by, w1), (ax, ay, w1)

    mesh.cur = WOOD if door else GLASS
    mesh.quad(*q(0, a1, z0, z1, REVEAL_FT - 0.02), "#5F4330" if door else "#9CC9E4", 1.0, 0.0 if door else 0.55)
    mesh.cur = METAL
    t, d = 0.17, REVEAL_FT - 0.14
    bars = [(0, a1, z1 - t, z1), (0, t, z0, z1), (a1 - t, a1, z0, z1)] + ([] if door else [(0, a1, z0, z0 + t)])
    if a1 > 2.4 and (not door or o["kind"] == "main"):
        bars.append((a1 / 2 - 0.06, a1 / 2 + 0.06, z0, z1))
    for b in bars:
        mesh.quad(*q(*b, d), frame_c)
    if door:
        for u in (-0.9, a1 + 0.6):
            mesh.cur = PLAIN
            mesh.quad(*q(u, u + 0.3, z0 + 5.6, z0 + 6.4, -0.12), "#FFE3A3")
        return
    mesh.cur = SCREED
    (ax, ay), (bx, by), (cx, cy), (dx_, dy_) = at(op, -0.2, -0.28), at(op, a1 + 0.2, -0.28), at(op, a1 + 0.2, REVEAL_FT), at(op, -0.2, REVEAL_FT)
    mesh.quad((ax, ay, z0), (bx, by, z0), (cx, cy, z0), (dx_, dy_, z0), "#D8D3C8")
    mesh.quad((ax, ay, z0 - 0.2), (bx, by, z0 - 0.2), (bx, by, z0), (ax, ay, z0), "#D8D3C8")


def _outline_solid(mesh: _Mesh, s: Dict[str, Any], col, top=None, alpha: float = 1.0) -> None:
    """A solid with slanted or round corners: every side of its outline is a wall face with its openings cut out."""
    from shapely.geometry import Polygon
    from generation.angled import at
    pg = Polygon(s["poly"])
    z0, z1 = s["z0"], s["z1"]
    c_ = _hex(col) if isinstance(col, str) else col
    _poly_top(mesh, pg, z1, top or col)
    pts = list(pg.exterior.coords)
    round_g = None
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        ln = math.hypot(bx - ax, by - ay)
        if ln < 0.02:
            continue
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        holes = []
        for o in s.get("open", []):
            if o["face"] == "slant":
                ends = [at(o["op"], 0.0, 0.0), at(o["op"], float(o["a1"]), 0.0)]
            elif o["face"] in ("front", "back"):
                yy = s["y0"] if o["face"] == "front" else s["y1"]
                ends = [(o["a0"], yy), (o["a1"], yy)]
            else:
                xx = s["x0"] if o["face"] == "left" else s["x1"]
                ends = [(xx, o["a0"]), (xx, o["a1"])]
            off = [abs((x - ax) * uy - (y - ay) * ux) for x, y in ends]
            al = sorted((x - ax) * ux + (y - ay) * uy for x, y in ends)
            if max(off) < 0.12 and al[1] > 0.1 and al[0] < ln - 0.1:
                holes.append((max(0.0, al[0]), min(ln, al[1]), max(z0, o["z0"]), min(z1, o["z1"])))
        us = sorted({0.0, ln, *[h[0] for h in holes], *[h[1] for h in holes]})
        zs = sorted({z0, z1, *[h[2] for h in holes], *[h[3] for h in holes]})
        inner = pg.contains(Polygon([(ax + ux * ln * .4 - uy * .05, ay + uy * ln * .4 + ux * .05), (ax + ux * ln * .6 - uy * .05, ay + uy * ln * .6 + ux * .05),
                                     (ax + ux * ln * .5 - uy * .09, ay + uy * ln * .5 + ux * .09)]))
        nx, ny = (-uy, ux) if inner else (uy, -ux)       # towards the inside of the room
        if ln < 1.2:                                     # pieces of a round corner read as one smooth face
            round_g = mesh.new_group() if round_g is None else round_g
            g = round_g
        else:
            g, round_g = mesh.new_group(), None
        p = lambda u, z, d=0.0: (ax + ux * u + nx * d, ay + uy * u + ny * d, z)  # noqa: E731
        for ua, ub in zip(us, us[1:]):
            for za, zb in zip(zs, zs[1:]):
                if any(h[0] < (ua + ub) / 2 < h[1] and h[2] < (za + zb) / 2 < h[3] for h in holes):
                    continue
                mesh.tri(p(ua, za), p(ua, zb), p(ub, zb), c_, alpha, group=g)
                mesh.tri(p(ua, za), p(ub, zb), p(ub, za), c_, alpha, group=g)
        for (ha, hb, hz0, hz1) in holes:
            for p_, q_ in (((ha, hz0), (ha, hz1)), ((hb, hz0), (hb, hz1)), ((ha, hz0), (hb, hz0)), ((ha, hz1), (hb, hz1))):
                mesh.quad(p(*p_), p(*q_), p(*q_, REVEAL_FT), p(*p_, REVEAL_FT), c_ * 0.94)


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
                     style: Optional[str] = None, elevation: bool = False) -> Tuple[_Mesh, Dict[str, Any]]:
    """elevation=True leaves out the street, the boundary wall with its gates and the planting in front of it, so
    the drawing shows the whole face of the house."""
    from generation.massing_render import build_massing
    m = build_massing(layout, style=style, front=front)
    W, L = m["W"], m["L"]
    mesh = _Mesh()
    frame_c = "#2B2F36"
    # ground: surroundings, street, footpath, plot
    # (laid in tiles so the renderer can drop the ones behind the camera; the far ones fade into the haze)
    far, step = 1400.0, 100.0

    def _strip(y0_, y1_, z_, c_, mat_):
        mesh.cur = mat_
        g_ = mesh.new_group()
        x_ = -far
        while x_ < W + far:
            mesh.tri((x_, y0_, z_), (x_ + step, y0_, z_), (x_ + step, y1_, z_), c_, group=g_)
            mesh.tri((x_, y0_, z_), (x_ + step, y1_, z_), (x_, y1_, z_), c_, group=g_)
            x_ += step

    y_ = -4.0 - 6 * step
    while y_ < L + far:
        _strip(y_, y_ + step, -0.03, "#7E8864", GRASS)
        y_ += step
    _strip(-24.0, -4.6, -0.01, "#5E6063", ASPHALT)          # carriageway
    _strip(-4.6, -4.0, 0.18, "#C9C7C0", SCREED)             # kerbs
    _strip(-24.6, -24.0, 0.18, "#C9C7C0", SCREED)
    _strip(-4.0, 0.0, 0.0, "#BDB8AD", PAVING)               # footpath
    mesh.cur = PAVING
    _poly = _plot_poly(layout, W, L)
    if _poly is None:
        mesh.quad((0, 0.5, 0.01), (W, 0.5, 0.01), (W, L, 0.01), (0, L, 0.01), "#D3CFC7")
    else:
        _poly_top(mesh, _poly, 0.01, "#D3CFC7")      # only the plot itself; the rest is the neighbours' ground
    mesh.cur = PLAIN
    x = -240.0
    while x < W + 240.0:                    # lane marking
        mesh.quad((x, -14.5, 0.0), (x + 6, -14.5, 0.0), (x + 6, -14.1, 0.0), (x, -14.1, 0.0), "#DAD8D0")
        x += 14.0
    mesh.cur = _MAT_NAME.get(str(m.get("facade_material") or "plaster"), PLASTER)
    if mesh.cur == BRICK:
        bw_col = "#A5694F"
    # side + rear boundary walls (the front one comes from the street-front spec / massing)
    bw_col = (front or {}).get("colours", {}).get("ground", "#E8E3D8")
    bw_col = "#" + "".join(f"{int(min(255, v * 255 * 1.04)):02x}" for v in _hex(bw_col))
    # just outside the plot line, as on site: never coplanar with a house wall built to the plot edge
    _link = _link_side(layout)
    if _poly is not None and not elevation:
        # irregular plot: the side and rear walls run along the plot's own edges (the front edge keeps the
        # street wall from the massing, cut to the plot's width at the road)
        _c = list(_poly.exterior.coords)[:-1]
        for i_ in range(len(_c)):
            a_, b_ = _c[i_], _c[(i_ + 1) % len(_c)]
            if abs(a_[1]) < 0.6 and abs(b_[1]) < 0.6:
                continue
            _seg_wall(mesh, a_, b_, 0.75, 6.0, bw_col)
    for (x0, y0, x1, y1) in () if (_poly is not None or elevation) else tuple(b_ for b_, sd in (((-0.75, 0.0, -0.02, L + 0.75), "left"),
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
    tile_c = _clay(m.get("tile_color") or (front or {}).get("colours", {}).get("tile") or "#B5532A")
    if not elevation:
        _site_context(mesh, layout, W, L, front)
    lamp_c = "#FFE3A3"
    trees = [] if elevation else list((front or {}).get("trees") or [])
    # terrace / roof parapets are built in the same plaster as the walls
    wall_c = next((s_.get("color") for s_ in m["solids"] if s_["role"] == "wall" and s_.get("color")), None)
    # street trees on the verge beside the plot (context, as on a real society street)
    for sx_, sd_ in ((-9.0, "left"), (W + 9.0, "right")):
        if elevation:
            trees.append({"x": sx_ * 0.55 if sx_ < 0 else W + 5.0, "y": L * 0.5, "r": 3.6, "trunk_h": 7.5})
        elif sd_ != _link:          # no street tree in the middle of the link road
            trees.append({"x": sx_, "y": -2.0, "r": 3.4, "trunk_h": 7.0})
    mesh.cur = GRASS                      # planted verge beside the plot
    if _link != "left":
        mesh.quad((-60, -4, 0.01), (-1.0, -4, 0.01), (-1.0, -1.2, 0.01), (-60, -1.2, 0.01), "#86985F")
    if _link != "right":
        mesh.quad((W + 1.0, -4, 0.01), (W + 60, -4, 0.01), (W + 60, -1.2, 0.01), (W + 1.0, -1.2, 0.01), "#86985F")
    mesh.cur = PLAIN
    facade = _MAT_NAME.get(str(m.get("facade_material") or "plaster"), PLASTER)
    from generation.massing_render import style_palette
    pal = style_palette(style or layout.get("style")) if front is None else {}
    if _poly is not None:
        from shapely.geometry import Point as _Pt, box as _box
        _front_xs = [x for x, y in list(_poly.exterior.coords) if abs(y) < 0.6]
        _fx0, _fx1 = (min(_front_xs), max(_front_xs)) if len(_front_xs) >= 2 else (0.0, W)
    for fl_ in (layout.get("floors") or [])[:1]:       # the cars parked in the porch
        porch_z = max(0.05, m["plinth"] - min(0.5, m["plinth"] * 0.33))
        n_c = int(W * 7 + L * 3 + len(str(layout.get("style") or "")))
        for i_c, it in enumerate(f_ for f_ in (fl_.get("furniture") or []) if str(f_.get("type")).startswith("car") or f_.get("type") == "motorbike"):
            _car(mesh, it, porch_z if elevation else 0.3, CAR_PAINTS[(n_c + i_c * 3) % len(CAR_PAINTS)], odd=(int(round(W * 7 + L * 3)) + i_c) % 2 == 0)
    for s in m["solids"]:
        r = s["role"]
        if elevation and (r in ("boundary_wall", "boundary_panel", "gate", "gate_main", "gate_wicket", "hedge", "lawn",
                                "paving", "tree", "tree_trunk", "planter", "water")
                          or (s["y1"] < 2.0 and s["z0"] < 7.0)):
            continue
        x0, y0, x1, y1, z0, z1 = s["x0"], s["y0"], s["x1"], s["y1"], s["z0"], s["z1"]
        mesh.cur = _MAT_NAME.get(str(s.get("material") or ""), _MAT_ROLE.get(r, PLASTER))
        if r in ("wall", "mumty", "parapet", "boundary_wall") and facade != PLASTER:
            mesh.cur = facade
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
        if mesh.cur == BRICK:          # fair-faced brick, whatever amber / red the style names
            col = _brick(col)
        elif mesh.cur == TILE:
            col = _clay(col)
        elif r == "lawn":
            col = "#7E9A55"
        if r == "wall" and s.get("top_is_roof"):
            top = "#D6D2CA"           # light roof screed, not a dark slab
        elif r in ("slab",):
            top = "#D9D6CF"
        else:
            top = None
        if r == "tank" and s.get("stand"):
            # the massing placed it on a steel stand on the roof terrace beside a tiled mumty (as the elevation)
            zb_ = s.get("base", z0 - 3.0)
            for (px_, py_) in ((x0, y0), (x1 - 0.2, y0), (x0, y1 - 0.2), (x1 - 0.2, y1 - 0.2)):
                mesh.box(px_, py_, px_ + 0.2, py_ + 0.2, zb_, z0, "#2B2F36")
            mesh.box(x0, y0, x1, y1, z0 - 0.2, z0, "#2B2F36")
        if r == "hedge":
            mesh.box(x0, y0, x1, y1, z0, z1 - 0.25, "#4B6A36")
            n_h = max(1, int((x1 - x0) / 1.1))
            for k in range(n_h):
                mesh.crown(x0 + (k + 0.5) * (x1 - x0) / n_h, (y0 + y1) / 2, z1 - 0.45, 0.85, "#5B7C41", rz=0.6, n=46,
                           leaf=0.24, seed=int(x0 * 10) + k)
            continue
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
            c_ = _hex(_clay(s.get("color") or tile_c))
            g = mesh.new_group()
            if s.get("down") in ("left", "right"):
                lo, hi = (x0, x1) if s["down"] == "left" else (x1, x0)
                A, B, C_, D = (lo, y0, z0), (lo, y1, z0), (hi, y1, z1), (hi, y0, z1)
                mesh.tri(A, B, C_, c_, group=g)
                mesh.tri(A, C_, D, c_, group=g)
                mesh.tri(A, D, (hi, y0, z0), c_ * 0.85, group=g)
                mesh.tri(B, (hi, y1, z0), C_, c_ * 0.85, group=g)
                mesh.quad((hi, y0, z0), (hi, y1, z0), (hi, y1, z1), (hi, y0, z1), c_ * 0.8)
                continue
            lo, hi = (y0, y1) if s.get("down", "front") == "front" else (y1, y0)
            A, B = (x0, lo, z0), (x1, lo, z0)
            C_, D = (x1, hi, z1), (x0, hi, z1)
            mesh.tri(A, B, C_, c_, group=g)
            mesh.tri(A, C_, D, c_, group=g)
            mesh.tri(A, D, (x0, hi, z0), c_ * 0.85, group=g)
            mesh.tri(B, (x1, hi, z0), C_, c_ * 0.85, group=g)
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
        if r == "tank":            # plastic overhead water tank: ribbed drum, domed top, screw lid
            cx_, cy_, rr_ = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
            if not s.get("stand"):  # two concrete blocks under it
                mesh.cur = SCREED
                for sx_ in (-0.62, 0.62):
                    mesh.box(cx_ + sx_ * rr_ - 0.35, cy_ - rr_ * 0.9, cx_ + sx_ * rr_ + 0.35, cy_ + rr_ * 0.9, z0 - 0.55, z0,
                             "#A9A59C")
                mesh.cur = PLAIN
            h_, n_r = (z1 - z0) * 0.86, 5
            for k in range(n_r):
                za, zb = z0 + h_ * k / n_r, z0 + h_ * (k + 1) / n_r
                mesh.cylinder(cx_, cy_, za, zb - 0.1, rr_, "#2C3136", seg=22)
                mesh.cylinder(cx_, cy_, zb - 0.1, zb, rr_ * 0.965, "#22262A", seg=22)
            mesh.cone(cx_, cy_, z0 + h_, z1, rr_, rr_ * 0.42, "#2F343A", seg=22)
            mesh.cylinder(cx_, cy_, z1, z1 + 0.22, rr_ * 0.3, "#1B1E21", seg=14, cap=True)
            continue
        if r == "spiral":
            _spiral(mesh, s)
            continue
        if r == "arcade":
            _arcade(mesh, s, col)
            continue
        if r == "mumty_rail":      # steel railing: top rail and posts
            for zz_ in (z1 - 0.12, z0 + (z1 - z0) * 0.66, z0 + (z1 - z0) * 0.33):
                mesh.box(x0, y0, x1, y1, zz_, zz_ + 0.12, "#2B2F36", spec=0.35)
            ax_ = (x1 - x0) >= (y1 - y0)
            pa, pb = (x0, x1) if ax_ else (y0, y1)
            n_p = max(1, int(round((pb - pa) / 1.5)))
            for k in range(n_p + 1):
                pp = min(pa + k * (pb - pa) / n_p, pb - 0.12)
                if ax_:
                    mesh.box(pp, y0, pp + 0.12, y1, z0, z1, "#2B2F36", spec=0.35)
                else:
                    mesh.box(x0, pp, x1, pp + 0.12, z0, z1, "#2B2F36", spec=0.35)
            continue
        if r == "pediment":        # a triangular gable end: moulded front, sloping top
            mx_, cc_ = (x0 + x1) / 2, _hex(col)
            g = mesh.new_group()
            mesh.tri((x0, y0, z0), (mx_, y0, z1), (x1, y0, z0), cc_, group=g)
            mesh.tri((x0, y1, z0), (x1, y1, z0), (mx_, y1, z1), cc_, group=g)
            for a_, b_ in (((x0, z0), (mx_, z1)), ((mx_, z1), (x1, z0))):
                o_ = min(0.5, (y1 - y0) * 0.4)
                mesh.quad((a_[0], y0 - o_, a_[1] + 0.3), (b_[0], y0 - o_, b_[1] + 0.3), (b_[0], y1, b_[1] + 0.3), (a_[0], y1, a_[1] + 0.3), cc_)
                mesh.quad((a_[0], y0 - o_, a_[1]), (b_[0], y0 - o_, b_[1]), (b_[0], y0 - o_, b_[1] + 0.3), (a_[0], y0 - o_, a_[1] + 0.3), cc_ * 0.97)
                mesh.quad((a_[0], y0 - o_, a_[1]), (b_[0], y0 - o_, b_[1]), (b_[0], y0, b_[1]), (a_[0], y0, a_[1]), cc_ * 0.8)
            continue
        if r == "terrace_floor" and (x1 - x0) > 6 and (y1 - y0) > 4:
            for (px_, py_) in ((x0 + 1.0, y0 + 1.0), (x1 - 1.0, y0 + 1.0)):
                mesh.cylinder(px_, py_, z1, z1 + 1.2, 0.55, "#A4573A", seg=10)
                mesh.crown(px_, py_, z1 + 1.95, 0.85, "#5B7F43", rz=0.95, n=60, leaf=0.26, seed=int(px_ * 7 + py_))
                mesh.cur = PAVING
        if s.get("poly") and _poly is None or s.get("poly") and r not in ("lawn", "paving", "water"):
            if r == "rail":
                mesh.cur = PLAIN
                _outline_solid(mesh, s, "#A9D6EE", alpha=0.38)
                continue
            straight = [o for o in s.get("open", []) if o["face"] != "slant"]
            on_face = [o for o in straight if _ARCH["on"] and o.get("kind") in ("window", "main")]    # arches stay on the wall face
            _outline_solid(mesh, dict(s, open=[o for o in s.get("open", []) if o not in on_face]), col,
                           "#C9C2B6" if r == "terrace_floor" else top)
            if straight:
                _openings(mesh, dict(s, open=straight), frame_c)
            for o in s.get("open", []):
                if o["face"] == "slant":
                    _slant_opening(mesh, o, frame_c)
            continue
        if r == "terrace_floor":   # tiles: base plus a joint grid every 2 ft
            tile = s.get("color") or ("#C08A62" if "spanish" in str(style or layout.get("style") or "").lower()
                                      else "#C9C2B6")
            mesh.box(x0, y0, x1, y1, z0, z1, "#A79A88", top=tile)
            continue
        if r in _GLASS_ROLES:
            mesh.cur = PLAIN if r == "rail" else GLASS
            mesh.box(x0, y0, x1, y1, z0, z1, "#A9D6EE" if r == "rail" else col, alpha=0.38 if r == "rail" else 0.85,
                     spec=0.6)
            if r == "rail":                              # handrail on top of the glass
                mesh.box(x0, y0, x1, y1, z1, z1 + 0.15, frame_c)
            continue
        if r == "cap" and tiled and any(o_["role"] == "mumty" and abs(o_["z1"] - z0) < 0.6
                                          for o_ in m["solids"]):
            # tiled style: hip roof on every roof block (stair mumty, servant quarter ...), as the elevation tiles them
            mesh.box(x0, y0, x1, y1, z0, z0 + 0.35, "#E9E1D2")
            mesh.cur = TILE
            mesh.hip(x0 - 0.6, y0 - 0.6, x1 + 0.6, y1 + 0.6, z0 + 0.35, min(2.8, (min(x1 - x0, y1 - y0) + 1.2) * 0.30),
                     tile_c)
            continue
        if s.get("open") and not _ARCH["on"]:
            _wall_with_holes(mesh, dict(s, x0=x0, x1=x1), col, top)
        elif s.get("open"):
            # arched openings stay on the wall face; doors and small vents are cut in
            cut = [o for o in s["open"] if o.get("kind") not in ("window", "main")]
            _wall_with_holes(mesh, dict(s, x0=x0, x1=x1, open=cut), col, top)
        else:
            mesh.box(x0, y0, x1, y1, z0, z1, col, top=top, spec=0.35 if r in _METAL_ROLES else 0.05,
                     bottom=r in ("slab", "cover", "canopy", "soffit", "chajja", "entablature", "moulding", "window_box"))
        if s.get("open"):
            _openings(mesh, s, frame_c)
            # wall lanterns beside the main door and street-side doors
            for o in s["open"]:
                if o.get("kind") in ("main", "door") and o["face"] == "front":
                    for lx in (o["a0"] - 0.9, o["a1"] + 0.6):
                        mesh.cur = PLAIN
                        mesh.box(lx, y0 - 0.45, lx + 0.3, y0 - 0.05, o["z0"] + 5.6, o["z0"] + 6.4, lamp_c,
                                 top="#2B2F36")
        if r == "pier":
            # pillar cap + lantern (or a light cube on modern piers)
            mesh.box(x0 - 0.2, y0 - 0.2, x1 + 0.2, y1 + 0.2, z1, z1 + 0.35, "#D9CBB2" if spanish else "#2B2F36")
            mesh.box((x0 + x1) / 2 - 0.25, (y0 + y1) / 2 - 0.25, (x0 + x1) / 2 + 0.25, (y0 + y1) / 2 + 0.25,
                     z1 + 0.35, z1 + 1.2, lamp_c, top="#2B2F36")
        if r == "boundary_wall" and y0 < 1.0:
            # planting bed behind the front wall: low shrubs, some in flower
            px_ = x0 + 1.0
            while px_ < x1 - 1.0:
                mesh.crown(px_, y1 + 1.0, 0.9, 0.95, "#56763B", rz=0.75, n=50, leaf=0.26, seed=int(px_ * 11))
                if int(px_) % 3 == 0:
                    mesh.crown(px_ + 0.3, y1 + 0.9, 1.35, 0.5, "#B4587A", rz=0.35, n=18, leaf=0.14, seed=int(px_ * 13))
                px_ += 2.2

    for t in trees:
        if _poly is not None and 0.0 <= t["y"] <= L and not _poly.buffer(-0.5).contains(_Pt(t["x"], t["y"])):
            continue          # a garden tree that would stand outside the plot
        x, y, rr, th = t["x"], t["y"], t["r"], t.get("trunk_h", 6.5)
        mesh.cur = WOOD
        mesh.cylinder(x, y, 0, th + rr * 0.4, 0.26, "#6E5644")
        for k in range(4):                     # a few limbs into the crown
            a_ = k * math.pi / 2 + 0.6
            tx, ty = x + math.cos(a_) * rr * 0.5, y + math.sin(a_) * rr * 0.5
            mesh.quad((x - 0.12, y, th - 0.8), (x + 0.12, y, th - 0.8), (tx + 0.05, ty, th + rr * 0.6),
                      (tx - 0.05, ty, th + rr * 0.6), "#6E5644")
        mesh.crown(x, y, th + rr * 0.95, rr * 1.12, "#5F7F42", rz=rr * 0.98, n=int(500 + 160 * rr), leaf=0.09 * rr + 0.10,
                   seed=int(x * 3 + y * 5) + 11)
    return mesh, m


# ------------------------------------------------------------------------------------------------- rasteriser
def _raster_small(sx, sy, depth, H, W, zbuf, ids, idx, closer_is_greater, mask_tris):
    """Draws the triangles whose box is at most 24 pixels wide and high; returns the others."""
    X, Y = sx[idx], sy[idx]
    x_lo = np.floor(X.min(axis=1))
    y_lo = np.floor(Y.min(axis=1))
    span = np.maximum(np.ceil(X.max(axis=1)) - x_lo, np.ceil(Y.max(axis=1)) - y_lo)
    zf, idf = zbuf.reshape(-1), ids.reshape(-1)
    mf = mask_tris.reshape(-1) if mask_tris is not None else None
    lo = 0
    for k in (2, 4, 8, 14, 24):
        sel = np.nonzero((span > lo) & (span <= k) | ((span <= 0) & (lo == 0)))[0]
        lo = k
        gy, gx = np.mgrid[0:k + 1, 0:k + 1]
        gx, gy = gx.ravel().astype(np.float32), gy.ravel().astype(np.float32)
        chunk = max(1, 600_000 // len(gx))
        for c in range(0, len(sel), chunk):
            q = sel[c:c + chunk]
            t = idx[q]
            px, py = x_lo[q, None] + gx[None, :], y_lo[q, None] + gy[None, :]
            xs, ys = px + 0.5, py + 0.5
            x0, x1, x2 = (X[q, j, None] for j in range(3))
            y0, y1, y2 = (Y[q, j, None] for j in range(3))
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            good = np.abs(den) >= 1e-9
            den = np.where(good, den, 1.0)
            w0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
            w1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
            w2 = 1.0 - w0 - w1
            inside = good & (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4) & (px >= 0) & (px < W) & (py >= 0) & (py < H)
            r, col = np.nonzero(inside)
            if not len(r):
                continue
            D = depth[t]
            d = w0[r, col] * D[r, 0] + w1[r, col] * D[r, 1] + w2[r, col] * D[r, 2]
            at = py[r, col].astype(np.int64) * W + px[r, col].astype(np.int64)
            win = (d > zf[at]) if closer_is_greater else (d < zf[at])
            if mf is not None:
                win &= mf[at] < d
            at, d, r = at[win], d[win], r[win]
            o = np.argsort(d if closer_is_greater else -d, kind="stable")       # the nearest is written last and stays
            zf[at[o]] = d[o]
            idf[at[o]] = t[r[o]]
    return idx[span > 24]


def _raster(sx, sy, depth, H, W, zbuf, ids, idx, closer_is_greater: bool, mask_tris=None):
    """sx, sy, depth: (N,3) per vertex. Writes nearest triangle index into ids where it wins the depth test.
    Small triangles (nearly all of them: leaves, cars, railings) are drawn many at a time, the large ones one by one."""
    idx = np.asarray(idx)
    if len(idx) > 64:
        idx = _raster_small(sx, sy, depth, H, W, zbuf, ids, idx, closer_is_greater, mask_tris)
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


def _prepare(layout, front, style, elevation=False, sun=None):
    """Mesh arrays + the sun's shadow map: built once, shared by every camera."""
    SUN_ = SUN if sun is None else np.asarray(sun, dtype=np.float64) / np.linalg.norm(sun)
    mesh, m = build_scene_mesh(layout, front, style, elevation)
    T = np.array(mesh.tris)
    col = np.array(mesh.col, dtype=np.float32)
    alpha = np.array(mesh.alpha, dtype=np.float32)
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    nl = np.linalg.norm(nrm, axis=1)
    nrm[nl > 1e-9] /= nl[nl > 1e-9][:, None]
    W_, L_ = m["W"], m["L"]
    lf = -SUN_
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
    return {"mesh": mesh, "m": m, "T": T, "col": col, "alpha": alpha, "nrm": nrm, "sun": SUN_,
            "shadow": (lf, lr, lu, lminx, lmaxy, lsc, sbuf, S), "house_back": bbox[1],
            "face_y": min([s_["y0"] for s_ in m["solids"] if s_["role"] == "wall"] or [0.0])}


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


def _hash(i, j):
    v = np.sin(i * 12.9898 + j * 78.233) * 43758.5453
    return v - np.floor(v)


def _vnoise(x, y):
    """Smooth value noise in 0..1."""
    xi, yi = np.floor(x), np.floor(y)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(xi, yi), _hash(xi + 1, yi)
    c, d = _hash(xi, yi + 1), _hash(xi + 1, yi + 1)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _materials(mats, P, N_, base):
    """Albedo of every pixel from its material and its position in feet (so patterns are to scale), and its gloss."""
    out = np.array(base, dtype=np.float32)
    gloss = np.zeros(len(mats), dtype=np.float32)
    flat = np.abs(N_[:, 2]) > 0.7
    along_x = np.abs(N_[:, 1]) >= np.abs(N_[:, 0])
    u = np.where(flat | along_x, P[:, 0], P[:, 1])
    v = np.where(flat, P[:, 1], P[:, 2])

    def pick(m_, wall_only=False):
        k = mats == m_
        if wall_only:
            k &= ~flat
        return np.nonzero(k)[0]

    k = pick(PLASTER)
    if len(k):
        out[k] *= (0.965 + 0.05 * _vnoise(u[k] * 0.35, v[k] * 0.22) + 0.02 * _vnoise(u[k] * 6, v[k] * 6))[:, None]
    k = pick(BRICK, True)
    if len(k):
        row = np.floor(v[k] / 0.25)
        uu = u[k] / 0.75 + 0.5 * (row % 2)
        c_ = np.floor(uu)
        fu, fv = (uu - c_) * 0.75, v[k] - row * 0.25
        joint = (fu < 0.035) | (fv < 0.035)
        tone = 0.82 + 0.34 * _hash(c_, row)
        brick = out[k] * tone[:, None] * (0.95 + 0.1 * _vnoise(u[k] * 9, v[k] * 9))[:, None]
        brick[:, 0] *= 0.97 + 0.08 * _hash(row, c_)
        out[k] = np.where(joint[:, None], np.array([0.70, 0.66, 0.60]), brick)
    k = pick(STONE, True)
    if len(k):
        row = np.floor(v[k] / 0.9)
        ln = 1.9
        uu = u[k] / ln + _hash(row, row * 0 + 3.0)
        c_ = np.floor(uu)
        joint = ((uu - c_) * ln < 0.05) | (v[k] - row * 0.9 < 0.05)
        tone = 0.86 + 0.24 * _hash(c_, row) + 0.08 * _vnoise(u[k] * 4, v[k] * 4)
        out[k] *= np.where(joint, 0.62, tone)[:, None]
    k = pick(WOOD)
    if len(k):
        pl = np.floor(v[k] / 0.45)
        grain = _vnoise(u[k] * 1.3 + pl * 9.1, v[k] * 22)
        out[k] *= (np.where(v[k] / 0.45 - pl < 0.06, 0.6, 1.0) * (0.84 + 0.24 * grain) * (0.93 + 0.14 * _hash(pl, pl)))[:, None]
        gloss[k] = 0.10
    k = pick(TILE)
    if len(k):
        course = P[k, 2] / 0.42
        c_ = np.floor(course)
        uu = np.where(along_x[k], P[k, 0], P[k, 1]) / 0.72
        col_ = np.floor(uu)
        barrel = np.sin((uu - col_) * math.pi)
        tone = (0.60 + 0.46 * barrel) * np.where(course - c_ < 0.14, 0.62, 1.0) * (0.86 + 0.28 * _hash(col_, c_))
        out[k] *= tone[:, None]
    k = pick(PAVING)
    if len(k):
        iu, iv = np.floor(u[k] / 2.0), np.floor(v[k] / 2.0)
        joint = (u[k] - iu * 2 < 0.05) | (v[k] - iv * 2 < 0.05)
        out[k] *= (np.where(joint, 0.80, 0.94 + 0.09 * _hash(iu, iv)) * (0.97 + 0.05 * _vnoise(u[k] * 2, v[k] * 2)))[:, None]
        gloss[k] = 0.05
    k = pick(GRASS)
    if len(k):
        n1, n2 = _vnoise(u[k] * 0.12, v[k] * 0.12), _vnoise(u[k] * 0.9, v[k] * 0.9)
        n3 = _vnoise(u[k] * 7.0, v[k] * 7.0)
        out[k] *= (0.70 + 0.22 * n1 + 0.16 * n2 + 0.22 * n3)[:, None]
        out[k, 0] *= 0.92 + 0.22 * n1
    k = pick(ASPHALT)
    if len(k):
        out[k] *= (0.86 + 0.10 * _vnoise(u[k] * 0.3, v[k] * 0.5) + 0.14 * _vnoise(u[k] * 9, v[k] * 9))[:, None]
    k = pick(SCREED)
    if len(k):
        out[k] *= (0.93 + 0.10 * _vnoise(u[k] * 0.5, v[k] * 0.5))[:, None]
    k = pick(LEAF)
    if len(k):
        out[k] *= (0.85 + 0.3 * _vnoise(P[k, 0] * 3 + P[k, 2], P[k, 1] * 3 + P[k, 2] * 2))[:, None]
    gloss[mats == METAL] = 0.35
    gloss[mats == WATER] = 0.8
    return out, gloss


def _contact_shade(yy, xx, P, N_, H, W, px_per_ft):
    """Screen-space ambient occlusion on a half-size grid: 12 samples in each of two radii (about 1 and 3.5 ft)."""
    h, w = (H + 1) // 2, (W + 1) // 2
    pos = np.full((h, w, 3), np.nan, dtype=np.float32)
    nor = np.zeros((h, w, 3), dtype=np.float32)
    pos[yy // 2, xx // 2] = P
    nor[yy // 2, xx // 2] = N_
    acc = np.zeros((h, w), dtype=np.float32)
    n_s = 0
    for rad, cnt, ph in ((1.0, 8, 0.2), (3.5, 10, 0.5)):
        rp = max(1.0, rad * px_per_ft / 2.0)
        for k in range(cnt):
            a = 2 * math.pi * (k + ph) / cnt
            m_ = rp * (0.55 + 0.45 * ((k * 5) % cnt) / cnt)
            dx, dy = int(round(math.cos(a) * m_)), int(round(math.sin(a) * m_))
            y0, y1, x0, x1 = max(0, -dy), min(h, h - dy), max(0, -dx), min(w, w - dx)
            d = pos[y0 + dy:y1 + dy, x0 + dx:x1 + dx] - pos[y0:y1, x0:x1]
            ln = np.sqrt((d * d).sum(-1)) + 1e-4
            c = (d * nor[y0:y1, x0:x1]).sum(-1) / ln
            o = np.clip(c - 0.08, 0, 1) * np.clip(1.0 - ln / (rad * 2.6), 0, 1)
            acc[y0:y1, x0:x1] += np.nan_to_num(o)
            n_s += 1
    ao = np.clip(1.0 - 2.6 * acc / n_s, 0.35, 1.0)
    for _ in range(2):                                   # 3 x 3 blur
        ao = (ao + np.roll(ao, 1, 0) + np.roll(ao, -1, 0)) / 3.0
        ao = (ao + np.roll(ao, 1, 1) + np.roll(ao, -1, 1)) / 3.0
    return ao[yy // 2, xx // 2]


def _sky(H, W, haze):
    """Clear afternoon sky with thin cloud, in linear colour, ending in the haze at the horizon."""
    h, w = H // 4 + 1, W // 4 + 1
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, W / H, w)[None, :]
    t = np.clip(1 - y / 0.62, 0, 1) ** 0.8
    top, low = np.array([0.13, 0.29, 0.58]), np.asarray(haze)
    img = low * (1 - t[..., None]) + top * t[..., None]
    n = np.zeros((h, w))
    amp, fr = 0.5, 2.2
    for _ in range(5):
        n += amp * _vnoise(np.broadcast_to(x * fr, (h, w)) + 3.1, np.broadcast_to(y * fr * 3.2, (h, w)) + 1.7)
        amp *= 0.5
        fr *= 2.1
    cl = np.clip((n - 0.52) * 3.2, 0, 1)[..., None] * 0.55
    img = img * (1 - cl) + np.array([0.86, 0.89, 0.93]) * cl
    return np.repeat(np.repeat(img, 4, 0), 4, 1)[:H, :W].astype(np.float32)


def render_view(layout: Dict[str, Any], out_path: str, side: int = 1, front: Optional[Dict[str, Any]] = None,
                title: str = "", size: Tuple[int, int] = (1600, 1100), ss: float = 1.35,
                style: Optional[str] = None, _prep: Optional[Dict[str, Any]] = None,
                elev: Optional[Tuple[float, float, float, float]] = None, elev_face: str = "front",
                az: float = 33.0, el: float = 11.5, fill: float = 0.84):
    """A perspective from the street corner; with elev=(x0, x1, z0, z1) a true front elevation of that window of the
    facade plane (camera 8,000 ft away, so nothing converges), returned as a picture instead of a file."""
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
    v, f, r, u = _basis(az * side, el)
    dist = max(W_, Ht * 1.6, 40.0) * 2.6
    if elev is not None:
        v, f, r, u = _basis({"front": 0.0, "right": 90.0, "left": -90.0}[elev_face], 0.0)
        dist = 8000.0
        mid, zm = (elev[0] + elev[1]) / 2.0, (elev[2] + elev[3]) / 2.0
        target = np.array({"front": (mid, prep["face_y"], zm), "right": (W_, mid, zm), "left": (0.0, L_ - mid, zm)}[elev_face])
    C = target + v * dist
    Wpx, Hpx = int(size[0] * ss), int(size[1] * ss)

    # camera projection, fitted to the house + plot front
    rel = T - C
    xv, yv, zv = rel @ r, rel @ u, rel @ f
    zv = np.maximum(zv, 0.5)
    px, py = xv / zv, -yv / zv
    probe = np.array([[0, -5, 0], [W_, -5, 0], [0, back, 0], [W_, back, 0], [0, -1, Ht], [W_, -1, Ht],
                      [0, back, Ht], [W_, back, Ht]], dtype=np.float64) - C
    pz = np.maximum(probe @ f, 0.5)
    ppx, ppy = (probe @ r) / pz, -(probe @ u) / pz
    span = max((ppx.max() - ppx.min()) / (Wpx * fill), (ppy.max() - ppy.min()) / (Hpx * fill))
    cxp, cyp = (ppx.max() + ppx.min()) / 2, (ppy.max() + ppy.min()) / 2
    if elev is not None:
        span, cxp, cyp = (elev[1] - elev[0]) / dist / Wpx, 0.0, -0.02 * Hpx * (elev[1] - elev[0]) / dist / Wpx
    sx = (px - cxp) / span + Wpx / 2
    sy = (py - cyp) / span + Hpx * 0.48
    invz = 1.0 / zv

    # every face is double sided: the depth buffer decides what is seen (no culling, so winding cannot hide walls)
    vis = (rel @ f).min(axis=1) > 4.0           # nothing behind (or right at) the camera
    opaque = np.where((alpha >= 0.99) & vis)[0]
    glass = np.where((alpha < 0.99) & vis)[0]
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
    P = (C[None, :] + dirs * tt[:, None]).astype(np.float32)
    nn = nn.astype(np.float32)
    del dirs, denom, tt, p0                          # a full-size view has millions of pixels: free as we go
    F3 = lambda *v_: np.array(v_, dtype=np.float32)  # noqa: E731
    sun3, cam3 = prep["sun"].astype(np.float32), C.astype(np.float32)

    # lighting: sun (with shadows) + sky + ground bounce, in linear colour; a filmic curve at the end
    mats = np.array(mesh.mat, dtype=np.int16)[tid]
    if mesh.nrm:                                    # leaves shade as part of a round crown
        nn = nn.copy()
        nrm_s = nrm.astype(np.float32)
        for k_, v_ in mesh.nrm.items():
            nrm_s[k_] = v_
        leaf_px = mats == LEAF
        nn[leaf_px] = nrm_s[tid[leaf_px]]
    else:
        leaf_px = np.zeros(len(tid), dtype=bool)
    ndl = np.einsum("ij,j->i", nn, sun3)
    vdir = cam3[None, :] - P
    vlen = np.linalg.norm(vdir, axis=1)
    vdir /= vlen[:, None]
    flip = (np.einsum("ij,ij->i", nn, vdir) < 0) & ~leaf_px
    sgn = np.where(flip, -1.0, 1.0).astype(np.float32)
    ndl = ndl * sgn
    N_ = nn * sgn[:, None]                                    # normal towards the viewer = the lit side
    Ps = P + N_ * (0.12 + 1.5 * lsc) + sun3[None, :] * 0.08    # normal-offset lookup: no shadow acne
    sxp = ((Ps @ lr.astype(np.float32)) - lminx) / lsc
    syp = (lmaxy - (Ps @ lu.astype(np.float32))) / lsc
    dl = Ps @ lf.astype(np.float32)
    lit = np.zeros(len(P), dtype=np.float32)
    taps = ((0, 0), (1.3, 0.4), (-0.4, 1.3), (-1.3, -0.4), (0.4, -1.3), (2.1, 1.7), (-1.7, 2.1), (-2.1, -1.7), (1.7, -2.1))
    for dx_, dy_ in taps:                                      # soft shadow edge
        jx, jy = (sxp + dx_).astype(np.int32), (syp + dy_).astype(np.int32)
        ok = (jx >= 0) & (jx < S) & (jy >= 0) & (jy < S)
        lit += ~(ok & (dl > sbuf[np.clip(jy, 0, S - 1), np.clip(jx, 0, S - 1)] + 0.06))
    lit /= len(taps)
    del Ps, sxp, syp, dl, jx, jy, ok, nn
    diffuse = np.clip(np.where(leaf_px, ndl * 0.75 + 0.25, ndl), 0, 1) * lit

    base, gloss = _materials(mats, P, N_, col[tid])
    lin = np.clip(base, 0.0, 1.0) ** 2.2
    up = np.clip(N_[:, 2] * 0.5 + 0.5, 0, 1)[:, None]
    ambient = F3(0.42, 0.46, 0.53)[None, :] * up + F3(0.31, 0.28, 0.24)[None, :] * (1 - up)
    ao_z = np.where(np.abs(N_[:, 2]) < 0.5, 0.72 + 0.28 * np.clip(P[:, 2] / 3.0, 0, 1), 1.0).astype(np.float32)
    shade = lin * (ambient * ao_z[:, None] + F3(1.0, 0.94, 0.84)[None, :] * (2.0 * diffuse)[:, None])
    del base, lin, up, ambient, ao_z, diffuse

    # window glass: dark room behind, sky and haze reflected in it (stronger at a glancing angle)
    gl = mats == GLASS
    if gl.any():
        ng, vg = N_[gl], vdir[gl]
        cosv = np.clip(np.einsum("ij,ij->i", ng, vg), 0, 1)
        refl = 2 * cosv[:, None] * ng - vg
        t_ = np.clip(refl[:, 2] * 1.6 + 0.25, 0, 1)[:, None]
        env = F3(0.62, 0.66, 0.66) * (1 - t_) + F3(0.24, 0.40, 0.62) * t_
        fres = (0.20 + 0.80 * (1 - cosv) ** 4)[:, None]
        room = F3(0.030, 0.040, 0.048) * (0.7 + 0.8 * lit[gl][:, None])
        cur = (_vnoise(P[gl][:, 0] * 1.7 + P[gl][:, 1] * 1.7, P[gl][:, 2] * 0.12) > 0.60)[:, None]   # curtains drawn
        room = np.where(cur, F3(0.20, 0.18, 0.15) * (0.35 + 0.65 * lit[gl][:, None]), room)
        shade[gl] = room * (1 - fres) + env * fres
    hvec = vdir + sun3[None, :]
    hvec /= np.linalg.norm(hvec, axis=1)[:, None]
    ndh = np.clip(np.einsum("ij,ij->i", N_, hvec), 0, 1)
    shade += (np.maximum(gloss, spec[tid] * 0.6) * lit * ndh ** 40)[:, None] * 0.7
    del hvec, ndh, vdir, gloss

    # haze: far ground dissolves into the horizon
    haze = F3(0.66, 0.74, 0.82)
    fog = 1 - np.exp(-np.clip(vlen - (dist * 1.6 if elev is None else dist + 120.0), 0, None) / 900.0)
    shade = shade * (1 - fog[:, None]) + haze[None, :] * fog[:, None]

    # contact shading: a pixel is darker where close neighbours on screen stand in front of its surface
    occ = _contact_shade(yy, xx, P, N_, Hpx, Wpx, 1.0 / (span * dist))
    shade *= occ[:, None]

    img = _sky(Hpx, Wpx, haze)
    img[yy, xx] = shade
    del shade, P, N_, occ, fog

    # glass over what is behind it (nearest glass layer, depth-tested against the opaque buffer)
    if len(glass):
        gbuf = np.zeros((Hpx, Wpx), dtype=np.float32)
        gid = np.full((Hpx, Wpx), -1, dtype=np.int32)
        _raster(sx, sy, invz, Hpx, Wpx, gbuf, gid, glass, True, mask_tris=zbuf)
        gy, gx = np.nonzero(gid >= 0)
        gt = gid[gy, gx]
        a = alpha[gt][:, None]
        gcol = np.array([0.50, 0.62, 0.68])[None, :] * 0.9
        a = a * 0.75
        img[gy, gx] = img[gy, gx] * (1 - a) + gcol * a
        ids_edge = ids.copy()
        ids_edge[gy, gx] = gid[gy, gx]
    else:
        ids_edge = ids

    # outlines: between different faces that fold or sit at different depths
    fid = np.where(ids_edge >= 0, face[np.clip(ids_edge, 0, N - 1)], -1)
    nz = np.where(ids_edge[..., None] >= 0, nrm.astype(np.float32)[np.clip(ids_edge, 0, N - 1)], np.float32(0))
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
    leaf_tri = np.array(mesh.mat, dtype=np.int16) == LEAF
    edge &= ~((ids_edge >= 0) & leaf_tri[np.clip(ids_edge, 0, N - 1)])
    img[edge] *= 0.80

    # filmic tone curve (ACES fit), then sRGB
    img = np.clip(img * 0.76, 0, None)
    img = np.clip(img * (2.51 * img + 0.03) / (img * (2.43 * img + 0.59) + 0.14), 0, 1) ** (1 / 2.2)
    grey = img @ np.array([0.30, 0.59, 0.11], dtype=img.dtype)
    img = np.clip(img * 0.86 + grey[..., None] * 0.14, 0, 1)      # the tone curve pushes colours: a little calmer
    pil = Image.fromarray((img * 255).astype(np.uint8)).resize(size, Image.LANCZOS)
    if elev is not None:
        return pil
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
