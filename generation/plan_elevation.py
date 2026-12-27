"""
generation/plan_elevation.py - front elevation projected from the checked floor plans.

Every wall face, opening, parapet and porch drawn here is read from the layout the plan engine
validated; nothing is invented:

* storeys   - layout["storeys"]; floors whose level >= storeys are the roof (mumty / servant block).
* heights   - engineering_defaults.get_building_section_profile (rule layer, with provenance).
* faces     - for each level, the street-facing edge of every enclosed room, at its true depth (y).
              Nearer faces hide farther ones (painter's algorithm, far to near).
* openings  - the plan's own windows / doors that sit on a visible face (same id as in the 2D plan).
* porch     - an open bay: the wall behind it is drawn deep in shadow, with the slab over it.
* parapets  - wherever a slab of the level below sticks out in front of the rooms above
              (front terrace, balcony) and along the roof edge.

The style recipe (generation.style_recipes) only changes materials, colours, window shapes,
railings, columns and the roof edge - never the geometry.
"""

from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon, Rectangle, Wedge, Circle

from generation import angled
from generation.material_colours import brick as _brick, clay as _clay, natural, natural_deep
from generation.style_recipes import STYLE_RECIPES, StyleRecipe, normalize_style_key

OPEN_CATS = {"outdoor", "lawn", "open", "void", "ots", "pool", "terrace", "balcony", "garden", "passage"}
EPS = 0.05

# legacy 4-theme ids used by massing_render -> recipe keys
THEME_TO_RECIPE = {
    "modern_cantilever": "modern_box_frame",
    "spanish_neoclassical": "spanish_revival_villa",
    "brick_timber_sloped": "traditional_brick_vernacular",
    "jaali_courtyard": "traditional_jaali_courtyard",
    "modern_contemporary": "modern_box_frame",
    "classical_traditional": "classical_neoclassical",
    "minimalist_timber": "modern_stone_wood_contemporary",
}


def resolve_recipe_key(style: Optional[str] = None, sub_style: Optional[str] = None,
                       variant_key: Optional[str] = None) -> str:
    for k in (variant_key, style):
        if k and k in THEME_TO_RECIPE:
            return THEME_TO_RECIPE[k]
        if k and k in STYLE_RECIPES:
            return k
    try:
        k = normalize_style_key(style or "modern", sub_style)
        if k in STYLE_RECIPES:
            return k
    except Exception:
        pass
    s = (style or "").lower()
    if "spanish" in s:
        return "spanish_revival_villa"
    if "classic" in s or "colonial" in s:
        return "classical_neoclassical"
    if "mughal" in s:
        return "traditional_mughal"
    if "jaali" in s or "traditional" in s:
        return "traditional_jaali_courtyard"
    if "brick" in s:
        return "traditional_brick_vernacular"
    return "modern_box_frame"


# --------------------------------------------------------------------------------------------
# geometry: build the front view model from the plan
# --------------------------------------------------------------------------------------------

def _heights(layout: Dict[str, Any]) -> Dict[str, Any]:
    plinth, ftf, slab, parapet, mumty = 1.5, 10.0, 0.5, 3.0, 8.5
    prov = {}
    try:
        from generation.engineering_defaults import get_building_section_profile
        p = get_building_section_profile(layout.get("bylaw_context"), authority=str(layout.get("authority") or "LDA"))
        plinth, ftf, slab = p.plinth_height_ft, p.floor_to_floor_height_ft, p.slab_thickness_ft
        parapet, mumty = p.parapet_height_ft, p.mumty_height_ft
        prov = dict(getattr(p, "provenance", {}) or {})
    except Exception:
        prov = {"all": "engineering default, unverified"}
    return {"plinth": plinth, "ftf": ftf, "slab": slab, "parapet": parapet, "mumty": mumty, "provenance": prov}


def _is_enclosed(r: Dict[str, Any]) -> bool:
    cat = str(r.get("category", "")).lower()
    if cat in OPEN_CATS or cat == "porch":
        return False
    return "PASSAGE" not in str(r.get("name", "")).upper()


def _rect(r):
    x, y = float(r["x_ft"]), float(r["y_ft"])
    return x, y, x + float(r["w_ft"]), y + float(r["l_ft"])


def _front_profile(rects: List[Tuple[float, float, float, float, Any]], merge: bool = False) -> List[Dict[str, Any]]:
    """Given plan rects (x0, y0, x1, y1, tag) return the street-facing silhouette:
    merged x-intervals with the smallest y covering them."""
    if not rects:
        return []
    xs = sorted({round(v, 3) for r in rects for v in (r[0], r[2])})
    segs = []
    for a, b in zip(xs, xs[1:]):
        if b - a < 1e-3:
            continue
        m = (a + b) / 2.0
        cover = [r for r in rects if r[0] - 1e-6 <= m <= r[2] + 1e-6]
        if not cover:
            continue
        best = min(cover, key=lambda r: r[1])
        if segs and abs(segs[-1]["x1"] - a) < 1e-3 and abs(segs[-1]["y"] - best[1]) < 1e-3 and (merge or segs[-1]["tag"] is best[4]):
            segs[-1]["x1"] = b
            if best[4] not in segs[-1]["tags"]:
                segs[-1]["tags"].append(best[4])
        else:
            segs.append({"x0": a, "x1": b, "y": best[1], "tag": best[4], "tags": [best[4]]})
    return segs


def _profile_at(segs: List[Dict[str, Any]], x: float) -> Optional[Dict[str, Any]]:
    for s in segs:
        if s["x0"] - 1e-6 <= x <= s["x1"] + 1e-6:
            return s
    return None


def _merge_runs(items: List[Dict[str, Any]], keys: Tuple[str, ...]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for it in sorted(items, key=lambda d: tuple(str(d.get(k)) for k in keys) + (d["x0"],)):
        if out and all(out[-1].get(k) == it.get(k) for k in keys) and abs(out[-1]["x1"] - it["x0"]) < 0.05:
            out[-1]["x1"] = max(out[-1]["x1"], it["x1"])
        else:
            out.append(dict(it))
    return out


def build_front_view(layout: Dict[str, Any]) -> Dict[str, Any]:
    """Pure geometry: everything visible from the street, with depth.  Units: feet."""
    H = _heights(layout)
    floors = layout.get("floors", []) or []
    storeys = int(layout.get("storeys") or sum(1 for f in floors if not f.get("roof")) or 1)
    W = float(layout.get("plot_width_ft", 35.0))

    faces, openings, parapets, slabs, porches, columns = [], [], [], [], [], []
    built_below: List[Tuple[float, float, float, float, Any]] = []   # footprint of level-1 (rooms + porch)
    top_z = 0.0

    for fi, fl in enumerate(sorted(floors, key=lambda f: int(f.get("level", 0)))):
        lv = int(fl.get("level", fi))
        is_roof = lv >= storeys
        z0 = H["plinth"] + lv * H["ftf"]
        hgt = H["mumty"] if is_roof else H["ftf"]
        rooms = fl.get("rooms", []) or []
        enc = [r for r in rooms if _is_enclosed(r)]
        porch = [r for r in rooms if str(r.get("category", "")).lower() == "porch"]
        enc_rects = [(*q, r) for r in enc for q in angled.front_rects(r)]      # a slanted front corner stands back
        prof = _front_profile(enc_rects)

        for s in _front_profile(enc_rects, merge=True):
            r = s["tag"]
            faces.append({"level": lv, "x0": s["x0"], "x1": s["x1"], "y": s["y"], "z0": z0, "z1": z0 + hgt,
                          "room_id": r.get("id"), "room": r.get("name"), "category": r.get("category"),
                          "room_ids": [t.get("id") for t in s["tags"]], "roof_block": is_roof})
            top_z = max(top_z, z0 + hgt)

        # porch bays (ground floor, open towards the street)
        for p in porch:
            px0, py0, px1, py1 = _rect(p)
            porches.append({"level": lv, "x0": px0, "x1": px1, "y": py0, "y_back": py1, "z0": z0,
                            "z1": z0 + H["ftf"], "room_id": p.get("id")})

        # openings on a visible face (taken from the plan, same ids)
        for kind, items in (("window", fl.get("windows", []) or []), ("door", fl.get("doors", []) or [])):
            for o in items:
                if o.get("orient") == "d" and o.get("ny", 0) > 0:      # in a slanted wall, seen at an angle
                    if kind == "door" and lv == 0 and not str(o.get("kind", "")).startswith("main"):
                        continue
                    xs_ = sorted((float(o["p0"][0]), float(o["p1"][0])))
                    openings.append({"id": o.get("id"), "level": lv, "kind": "window" if kind == "window" else "main_door",
                                     "x0": round(xs_[0], 3), "x1": round(xs_[1], 3), "y": round((o["p0"][1] + o["p1"][1]) / 2.0, 3),
                                     "z0": z0 + (3.0 if kind == "window" else 0.0), "z1": z0 + (7.0 if kind == "window" else 7.5),
                                     "room_id": o.get("room_id"), "roof_block": is_roof, "slant": True})
                    continue
                if o.get("orient") != "h":
                    continue
                s_, e_ = float(o["s"]), float(o["e"])
                c = float(o["coord"])
                seg = _profile_at(prof, (s_ + e_) / 2.0)
                if seg is None or abs(seg["y"] - c) > 0.5:
                    continue
                # must not be hidden by a nearer element of this level (porch counts as open)
                okind = kind if kind == "door" else str(o.get("kind", "window"))
                if okind == "door":
                    sub = "main_door" if (lv == 0) else "balcony_door"
                    if lv == 0 and any(abs(c - pp["y_back"]) < 0.5 for pp in porches if pp["level"] == 0):
                        sub = "main_door"
                    oz0, oz1 = z0, z0 + 7.5
                elif okind == "ventilator":
                    sub = "ventilator"
                    oz0, oz1 = z0 + 6.0, z0 + 7.5
                else:
                    sub = "window"
                    oz0, oz1 = z0 + 3.0, z0 + 7.0
                openings.append({"id": o.get("id"), "level": lv, "kind": sub, "x0": s_, "x1": e_, "y": c,
                                 "z0": oz0, "z1": oz1, "room_id": o.get("room_id"), "roof_block": is_roof})

        # slab edge + parapet where the slab of the level below projects in front of this level
        if lv >= 1 and built_below:
            below = _front_profile(built_below)
            for b in below:
                # split b by this level's enclosed profile
                xs = sorted({b["x0"], b["x1"], *[v for s in prof for v in (s["x0"], s["x1"]) if b["x0"] < v < b["x1"]]})
                for a, c2 in zip(xs, xs[1:]):
                    m = (a + c2) / 2.0
                    up = _profile_at(prof, m)
                    slabs.append({"level": lv, "x0": a, "x1": c2, "y": b["y"], "z": z0})
                    if up is None or up["y"] > b["y"] + 1.0:
                        parapets.append({"level": lv, "x0": a, "x1": c2, "y": b["y"], "z0": z0,
                                         "z1": z0 + H["parapet"], "roof": is_roof,
                                         "kind": "roof" if (is_roof or up is None) else "terrace"})
            top_z = max(top_z, z0 + H["parapet"])
        built_below = enc_rects + [(*_rect(p), p) for p in porch]

        if lv == 0:
            for p in porches:
                columns.append({"x0": p["x0"], "x1": p["x0"] + 1.0, "y": p["y"], "z0": p["z0"], "z1": p["z1"] - H["slab"]})
                columns.append({"x0": p["x1"] - 1.0, "x1": p["x1"], "y": p["y"], "z0": p["z0"], "z1": p["z1"] - H["slab"]})

    # roof of the topmost storey when there is no roof floor in the layout
    if not any(int(f.get("level", 0)) >= storeys for f in floors) and built_below:
        zr = H["plinth"] + storeys * H["ftf"]
        for b in _front_profile(built_below):
            slabs.append({"level": storeys, "x0": b["x0"], "x1": b["x1"], "y": b["y"], "z": zr})
            parapets.append({"level": storeys, "x0": b["x0"], "x1": b["x1"], "y": b["y"], "z0": zr,
                             "z1": zr + H["parapet"], "roof": True, "kind": "roof"})
        top_z = max(top_z, zr + H["parapet"])

    # porch slab: the porch is covered by the slab of level 1 (or the porch roof)
    for p in porches:
        slabs.append({"level": 1, "x0": p["x0"], "x1": p["x1"], "y": p["y"], "z": p["z1"], "porch": True})

    slabs = _merge_runs(slabs, ("level", "y", "z", "porch"))
    parapets = _merge_runs(parapets, ("level", "y", "z0", "z1", "kind"))
    xs = [f["x0"] for f in faces] + [f["x1"] for f in faces] + [p["x0"] for p in porches] + [p["x1"] for p in porches]
    return {
        "plot_width": W, "storeys": storeys, "heights": H, "faces": faces, "openings": openings,
        "parapets": parapets, "slabs": slabs, "porches": porches, "columns": columns,
        "build_x0": min(xs) if xs else 0.0, "build_x1": max(xs) if xs else W,
        "front_y": min([f["y"] for f in faces] + [p["y"] for p in porches] or [0.0]),
        "top_z": top_z,
    }


# --------------------------------------------------------------------------------------------
# drawing
# --------------------------------------------------------------------------------------------

def _mix(c1: str, c2: str, t: float) -> str:
    def h2(c):
        c = c.lstrip("#")
        return [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    a, b = h2(c1), h2(c2)
    t = max(0.0, min(1.0, t))
    return "#" + "".join(f"{int(round(a[i] + (b[i] - a[i]) * t)):02x}" for i in range(3))


def _real(c):
    """Real material colour (generation.material_colours), a touch towards a warm grey."""
    if isinstance(c, str) and c.startswith("#") and len(c) == 7:
        return _mix(natural(c), "#9A9389", 0.05)
    return c


def _gradient(ax, x0, z0, x1, z1, top, bottom, zorder, clip=None, alpha=1.0):
    """Vertical colour gradient in a box (sky, glass)."""
    import numpy as _np
    from matplotlib.colors import LinearSegmentedColormap
    cm = LinearSegmentedColormap.from_list("g", [bottom, top])
    im = ax.imshow(_np.linspace(0, 1, 64).reshape(-1, 1), extent=(x0, x1, z0, z1), origin="lower", cmap=cm,
                   aspect="auto", zorder=zorder, interpolation="bicubic", alpha=alpha)
    if clip is not None:
        im.set_clip_path(clip)
    return im


def _ft_in(v: float) -> str:
    total = int(round(abs(v) * 12))
    return f"{total // 12}'-{total % 12}\""


class _Painter:
    def __init__(self, ax, rec: StyleRecipe, model: Dict[str, Any], lw: float, front=None):
        self.ax, self.rec, self.m, self.lw = ax, rec, model, lw
        self.front = front
        pal = rec.colour_palette
        self.ink = pal.get("frame_color", "#0F172A")
        if _mix(self.ink, "#000000", 0) in ("#ffffff",):
            self.ink = "#1F2937"
        self.ink = "#1F2937" if self.ink.upper() in ("#FFFFFF", "#F8FAFC") else self.ink
        self.wall0 = pal.get("wall_base", "#FFFFFF")
        self.wall1 = pal.get("wall_upper", self.wall0)
        self.accent = pal.get("wall_accent", "#334155")
        self.glass = pal.get("glass_color", "#BAE6FD")
        self.slab = pal.get("slab_color", "#E2E8F0")
        self.plinth = pal.get("plinth_color", "#94A3B8")
        self.gate = pal.get("gate_color", "#1E293B")
        self.wood = pal.get("wood_accent", "#92400E")
        self.door_leaf = _mix(self.wood, "#000000", 0.15)
        if front is not None:                      # the chosen front: two tones + one shared accent
            self.wall0, self.wall1 = front.wall_base, front.wall_upper
            self.gate = front.accent
            self.door_leaf = front.accent
        if self._facade_material() == "brick":
            self.wall0, self.wall1 = _brick(self.wall0), _brick(self.wall1)
        self.front_y = model["front_y"]

    # depth tint: farther faces get a little darker so set-backs read
    def tint(self, col: str, y: float) -> str:
        d = max(0.0, y - self.front_y)
        return _mix(natural(col), "#7C8790", min(0.34, d / 75.0))

    def z(self, y: float, bump: float = 0.0) -> float:
        return 100.0 - y + bump

    def rect(self, x0, z0, x1, z1, y, fc, ec=None, lw=None, bump=0.0, **kw):
        fc = _real(fc)
        self.ax.add_patch(Rectangle((x0, z0), x1 - x0, z1 - z0, facecolor=fc,
                                    edgecolor=ec if ec is not None else self.ink,
                                    linewidth=self.lw * (lw if lw is not None else 1.0),
                                    zorder=self.z(y, bump), **kw))

    def hlines(self, x0, x1, z0, z1, y, step, alpha=0.35, lw=0.35):
        z = z0 + step
        while z < z1 - 0.05:
            self.ax.plot([x0, x1], [z, z], color=self.ink, linewidth=self.lw * lw, alpha=alpha, zorder=self.z(y, 0.01))
            z += step

    # ---- walls ------------------------------------------------------------------------------
    def wall(self, f: Dict[str, Any], clad: Optional[Tuple[str, str, float, float]] = None):
        base = self.wall1 if f["level"] >= 1 else self.wall0
        fc = self.tint(base, f["y"])
        self.rect(f["x0"], f["z0"], f["x1"], f["z1"], f["y"], fc, lw=1.1)
        self.texture(self._facade_material(), f["x0"], f["z0"], f["x1"], f["z1"], f["y"])
        # soft shadow under the slab / sunshade above this wall, and a darker foot (sun from upper left)
        self.ax.add_patch(Rectangle((f["x0"], f["z1"] - 0.9), f["x1"] - f["x0"], 0.9, facecolor="#000000",
                                    alpha=0.10, edgecolor="none", zorder=self.z(f["y"], 0.004)))
        self.ax.add_patch(Rectangle((f["x0"], f["z1"] - 0.35), f["x1"] - f["x0"], 0.35, facecolor="#000000",
                                    alpha=0.08, edgecolor="none", zorder=self.z(f["y"], 0.0041)))
        if f["level"] == 0:
            self.ax.add_patch(Rectangle((f["x0"], f["z0"]), f["x1"] - f["x0"], 0.5, facecolor="#000000",
                                        alpha=0.07, edgecolor="none", zorder=self.z(f["y"], 0.004)))
        if clad:
            mat, col, cx0, cx1 = clad
            self.rect(cx0, f["z0"], cx1, f["z1"], f["y"] - 0.005, self.tint(col, f["y"]), lw=0.9, bump=0.0)
            self.texture(mat, cx0, f["z0"], cx1, f["z1"], f["y"] - 0.005)

    def _facade_material(self) -> str:
        for c in self.rec.cladding_zones:
            if c.location == "all_facade":
                return c.material
        return "plaster"

    def texture(self, mat, x0, z0, x1, z1, y):
        if mat == "brick":
            self.hlines(x0, x1, z0, z1, y, 0.5, alpha=0.30, lw=0.3)
            row = 0
            zz = z0
            while zz < z1 - 0.1:
                off = 0.0 if row % 2 == 0 else 0.75
                xx = x0 + off + 1.5
                while xx < x1 - 0.1:
                    self.ax.plot([xx, xx], [zz, min(z1, zz + 0.5)], color=self.ink, linewidth=self.lw * 0.25,
                                 alpha=0.25, zorder=self.z(y, 0.01))
                    xx += 1.5
                zz += 0.5
                row += 1
        elif mat in ("stone", "travertine", "marble"):
            self.hlines(x0, x1, z0, z1, y, 1.25, alpha=0.35, lw=0.4)
            row = 0
            zz = z0
            while zz < z1 - 0.2:
                xx = x0 + (1.6 if row % 2 else 0.8)
                while xx < x1 - 0.2:
                    self.ax.plot([xx, xx], [zz, min(z1, zz + 1.25)], color=self.ink, linewidth=self.lw * 0.3,
                                 alpha=0.3, zorder=self.z(y, 0.01))
                    xx += 2.4
                zz += 1.25
                row += 1
        elif mat in ("timber", "wood"):
            xx = x0 + 0.35
            while xx < x1 - 0.1:
                self.ax.plot([xx, xx], [z0, z1], color=_mix(self.wood, "#000000", 0.35), linewidth=self.lw * 0.35,
                             alpha=0.55, zorder=self.z(y, 0.01))
                xx += 0.35

    # ---- openings ---------------------------------------------------------------------------
    def opening(self, o: Dict[str, Any], framed: bool):
        rec = self.rec
        x0, x1, z0, z1, y = o["x0"], o["x1"], o["z0"], o["z1"], o["y"] - 0.02
        w = x1 - x0
        shape = rec.opening_shape
        frame_c = rec.window_frame.color
        ft = max(0.2, min(0.45, rec.window_frame.thickness_ft or 0.25))
        is_door = o["kind"] in ("main_door", "balcony_door")
        if framed and rec.frames.target_openings != "none" and rec.frames.depth_ft > 0:
            fw = max(0.6, min(1.2, rec.frames.depth_ft * 0.6))
            self.rect(x0 - fw, z0 - (0 if is_door else fw), x1 + fw, z1 + fw, y + 0.01, rec.frames.color, lw=1.0)
            # frame shadow (sun from upper left)
            self.ax.add_patch(Rectangle((x0 - fw + 0.35, z0 - (0 if is_door else fw) - 0.35), w + 2 * fw, 0.35,
                                        facecolor="#000000", alpha=0.10, edgecolor="none", zorder=self.z(y, 0.005)))
        top = z1
        if shape in ("arched", "cusped") and o["kind"] != "ventilator":
            r = w / 2.0
            top = z1 - r * 0.6
        # glass / door leaf
        if o["kind"] == "main_door":
            leaf = self.door_leaf
            self.rect(x0, z0, x1, top, y, leaf, lw=1.1)
            nleaf = 2 if w > 4.2 else 1
            for i in range(nleaf):
                lx0 = x0 + i * w / nleaf
                lx1 = lx0 + w / nleaf
                for k in range(3):
                    pz0 = z0 + 0.6 + k * (top - z0 - 1.0) / 3.0
                    pz1 = pz0 + (top - z0 - 1.0) / 3.0 - 0.35
                    self.rect(lx0 + 0.35, pz0, lx1 - 0.35, pz1, y, _mix(leaf, "#FFFFFF", 0.12), lw=0.5, bump=0.002)
                self.ax.plot([lx1 - 0.4 if i == 0 else lx0 + 0.4] * 2, [z0 + 3.3, z0 + 3.9], color="#D4AF37",
                             linewidth=self.lw * 1.6, zorder=self.z(y, 0.003))
        else:
            self.rect(x0, z0, x1, top, y, self.glass, ec=frame_c, lw=1.0)
            # real glass: dark tinted pane reflecting the sky (lighter at the top), a drawn curtain inside
            _pane = Rectangle((x0, z0), w, top - z0, transform=self.ax.transData)
            _gradient(self.ax, x0, z0, x1, top, _mix(self.glass, "#E8EEF4", 0.35), _mix(self.glass, "#1B2633", 0.62),
                      self.z(y, 0.0015), clip=_pane)
            if o["kind"] == "window" and w >= 2.5:
                cw = min(w * 0.28, 1.6)
                self.ax.add_patch(Rectangle((x0 + 0.08, z0 + 0.1), cw, top - z0 - 0.2, facecolor="#EFE6D2",
                                            alpha=0.55, edgecolor="none", zorder=self.z(y, 0.0017)))
            # window reveal: the wall's thickness throws a shadow on the glass (top and left edge)
            self.ax.add_patch(Rectangle((x0, top - 0.45), w, 0.45, facecolor="#000000", alpha=0.28,
                                        edgecolor="none", zorder=self.z(y, 0.0019)))
            self.ax.add_patch(Rectangle((x0, z0), 0.3, top - z0, facecolor="#000000", alpha=0.20,
                                        edgecolor="none", zorder=self.z(y, 0.0019)))
            # reflection streak
            self.ax.add_patch(MplPolygon([[x0 + w * 0.15, z0 + 0.2], [x0 + w * 0.35, z0 + 0.2],
                                          [x0 + w * 0.6, top - 0.2], [x0 + w * 0.4, top - 0.2]],
                                         closed=True, facecolor="#FFFFFF", alpha=0.35, edgecolor="none",
                                         zorder=self.z(y, 0.002)))
            self._mullions(x0, x1, z0, top, y, frame_c, o["kind"])
            if o["kind"] == "window":
                # sill
                self.rect(x0 - 0.3, z0 - 0.25, x1 + 0.3, z0, y - 0.01, _mix(self.slab, "#000000", 0.05), lw=0.6)
        if shape == "arched" and o["kind"] != "ventilator":
            r = w / 2.0
            cx = (x0 + x1) / 2.0
            self.ax.add_patch(Wedge((cx, top), r, 0, 180, facecolor=self.glass if o["kind"] != "main_door" else self.door_leaf,
                                    edgecolor=frame_c, linewidth=self.lw, zorder=self.z(y, 0.001)))
            self.ax.add_patch(Wedge((cx, top), r + 0.45, 0, 180, width=0.45, facecolor=self.accent,
                                    edgecolor=self.ink, linewidth=self.lw * 0.6, zorder=self.z(y, 0.002)))
            # keystone
            self.ax.add_patch(MplPolygon([[cx - 0.3, top + r - 0.1], [cx + 0.3, top + r - 0.1], [cx + 0.4, top + r + 0.55],
                                          [cx - 0.4, top + r + 0.55]], closed=True, facecolor=self.accent,
                                         edgecolor=self.ink, linewidth=self.lw * 0.5, zorder=self.z(y, 0.003)))
        elif shape == "cusped" and o["kind"] != "ventilator":
            # trefoil (multifoil) arch: two side lobes and a raised, pointed centre lobe
            cx = (x0 + x1) / 2.0
            r = w / 2.0
            rs = w * 0.22
            pts = [[x0, top]]
            for t in range(0, 181, 15):                       # left lobe
                a = math.radians(180 - t)
                pts.append([x0 + rs + rs * math.cos(a), top + rs * math.sin(a)])
            rc = w * 0.30
            for t in range(0, 91, 15):                        # centre lobe, left half up to the point
                a = math.radians(180 - t)
                pts.append([cx + rc * math.cos(a), top + rs * 0.6 + rc * math.sin(a)])
            pts.append([cx, top + rs * 0.6 + rc + r * 0.25])  # ogee point
            for t in range(90, 181, 15):
                a = math.radians(180 - t)
                pts.append([cx + rc * math.cos(a), top + rs * 0.6 + rc * math.sin(a)])
            for t in range(0, 181, 15):                       # right lobe
                a = math.radians(180 - t)
                pts.append([x1 - rs + rs * math.cos(a), top + rs * math.sin(a)])
            pts.append([x1, top])
            self.ax.add_patch(MplPolygon(pts, closed=True, facecolor=self.glass, edgecolor=frame_c,
                                         linewidth=self.lw * 1.1, zorder=self.z(y, 0.001)))
        # flower planter box under the window (recipe projections.has_planter_boxes)
        if rec.projections.has_planter_boxes and o["kind"] == "window":
            pz = z0 - 0.25
            self.rect(x0 - 0.2, pz - 0.9, x1 + 0.2, pz, y - 0.04, _mix(self.accent, "#FFFFFF", 0.15), lw=0.8)
            for k in range(max(2, int(w / 0.9))):
                cx_ = x0 + (k + 0.5) * w / max(2, int(w / 0.9))
                self.ax.add_patch(Circle((cx_, pz + 0.15), 0.32, facecolor="#4D7C0F", edgecolor="none",
                                         zorder=self.z(y, -0.035)))
                self.ax.add_patch(Circle((cx_ + 0.15, pz + 0.35), 0.12, facecolor="#E11D48", edgecolor="none",
                                         zorder=self.z(y, -0.036)))
        # sunshade (chajja)
        if rec.projections.has_sunshades and o["kind"] in ("window", "balcony_door") and shape == "rect" and not framed:
            d = max(0.25, min(0.6, rec.projections.sunshade_depth_ft * 0.3))
            self.rect(x0 - 0.6, top + 0.35, x1 + 0.6, top + 0.35 + d, y - 0.03, _mix(self.slab, "#000000", 0.08), lw=0.9)
            self.ax.add_patch(Rectangle((x0 - 0.3, top + 0.35 - 0.9), w + 0.9, 0.9, facecolor="#000000", alpha=0.12,
                                        edgecolor="none", zorder=self.z(y, 0.004)))

    def _mullions(self, x0, x1, z0, z1, y, col, kind):
        pat = self.rec.window_frame.mullion_pattern
        w, h = x1 - x0, z1 - z0
        nv, nh = 1, 1
        if kind == "ventilator":
            nv, nh = (2 if w > 2.5 else 1), 1
        elif pat == "minimal":
            nv = 2 if w > 3.0 else 1
        elif pat == "single_cross":
            nv, nh = 2, 2
        elif pat == "georgian_multipanel":
            nv, nh = max(2, int(round(w / 1.4))), 3
        elif pat == "industrial_grid":
            nv, nh = max(3, int(round(w / 1.1))), 4
        for i in range(1, nv):
            xx = x0 + i * w / nv
            self.ax.plot([xx, xx], [z0, z1], color=col, linewidth=self.lw * 0.9, zorder=self.z(y, 0.003))
        for j in range(1, nh):
            zz = z0 + j * h / nh
            self.ax.plot([x0, x1], [zz, zz], color=col, linewidth=self.lw * 0.9, zorder=self.z(y, 0.003))

    # ---- railings / parapets ----------------------------------------------------------------
    def railing(self, x0, x1, z0, z1, y):
        rr = self.rec.railings
        col = rr.color
        t = rr.type
        # solid upstand 1 ft, then the railing
        up = z0 + 0.9
        self.rect(x0, z0, x1, up, y, self.tint(self.wall1, y), lw=0.9)
        if t == "glass":
            self.ax.add_patch(Rectangle((x0 + 0.1, up), x1 - x0 - 0.2, z1 - up, facecolor=col, alpha=0.45,
                                        edgecolor=self.ink, linewidth=self.lw * 0.6, zorder=self.z(y, 0.01)))
            self.ax.plot([x0, x1], [z1, z1], color=self.ink, linewidth=self.lw * 1.4, zorder=self.z(y, 0.02))
        elif t == "balustrade":
            self.rect(x0, z1 - 0.35, x1, z1, y, col, lw=0.8, bump=0.02)
            xx = x0 + 0.35
            while xx < x1 - 0.3:
                self.ax.add_patch(MplPolygon([[xx, up], [xx + 0.32, up], [xx + 0.24, (up + z1) / 2], [xx + 0.32, z1 - 0.35],
                                              [xx, z1 - 0.35], [xx + 0.08, (up + z1) / 2]], closed=True, facecolor=col,
                                             edgecolor=self.ink, linewidth=self.lw * 0.4, zorder=self.z(y, 0.01)))
                xx += 0.7
        elif t == "jaali":
            self.ax.add_patch(Rectangle((x0, up), x1 - x0, z1 - up, facecolor=col, edgecolor=self.ink, hatch="xx",
                                        linewidth=self.lw * 0.6, zorder=self.z(y, 0.01)))
        elif t == "timber":
            zz = up + 0.25
            while zz < z1:
                self.rect(x0, zz, x1, zz + 0.18, y, col, lw=0.4, bump=0.01)
                zz += 0.45
        else:  # iron
            self.ax.plot([x0, x1], [z1, z1], color=col, linewidth=self.lw * 1.6, zorder=self.z(y, 0.02))
            xx = x0 + 0.3
            while xx < x1 - 0.1:
                self.ax.plot([xx, xx], [up, z1], color=col, linewidth=self.lw * 0.7, zorder=self.z(y, 0.01))
                xx += 0.45

    def parapet(self, p: Dict[str, Any]):
        x0, x1, z0, z1, y = p["x0"], p["x1"], p["z0"], p["z1"], p["y"]
        pr = self.rec.parapet_roof
        if p["kind"] == "terrace":
            self.railing(x0, x1, z0, z1, y)
            return
        col = self.tint(self.wall1, y)
        self.rect(x0, z0, x1, z1, y, col, lw=1.1)
        # coping
        self.rect(x0 - 0.25, z1 - 0.3, x1 + 0.25, z1, y - 0.01, _mix(pr.color or self.accent, "#000000", 0.05), lw=0.9)
        if pr.type == "cornice" or pr.dentil_cornice:
            self.rect(x0 - 0.5, z0, x1 + 0.5, z0 + 0.6, y - 0.02, pr.color or self.accent, lw=1.0)
            xx = x0
            while xx < x1 - 0.2:
                self.rect(xx, z0 - 0.35, xx + 0.3, z0, y - 0.02, pr.color or self.accent, lw=0.4)
                xx += 0.65
        elif pr.type in ("tiled_canopy", "sloped_tile"):
            self.tiles(x0, x1, z1 - 0.3, y - 0.05, pr.tile_color or "#B45309")
        elif pr.type == "chhatri":
            pass  # chhatris are added on the roof corners by the caller

    def tiles(self, x0, x1, zb, y, tc, ov=1.0, h=1.6):
        """Sloped clay-tile eave seen in elevation: a band of barrel tiles with a shadow under it."""
        tc = _clay(tc)
        self.ax.add_patch(MplPolygon([[x0 - ov, zb], [x1 + ov, zb], [x1 + ov - 0.9, zb + h], [x0 - ov + 0.9, zb + h]],
                                     closed=True, facecolor=tc, edgecolor=self.ink, linewidth=self.lw,
                                     zorder=self.z(y, 0.05)))
        xx = x0 - ov + 0.45
        while xx < x1 + ov - 0.45:
            lean = 0.25 if xx < (x0 + x1) / 2 else -0.25
            hh = h * min(1.0, (xx - (x0 - ov)) / 0.9, ((x1 + ov) - xx) / 0.9)     # stop at the hipped ends
            self.ax.plot([xx, xx + lean * hh / h], [zb + 0.05, zb + hh - 0.05],
                         color=_mix(tc, "#000000", 0.35), linewidth=self.lw * 0.45, zorder=self.z(y, 0.051))
            xx += 0.5
        self.ax.add_patch(Rectangle((x0 - ov + 0.2, zb - 0.6), x1 - x0 + 2 * ov - 0.4, 0.6, facecolor="#000000",
                                    alpha=0.14, edgecolor="none", zorder=self.z(y, 0.049)))

    def chhatri(self, cx, zb, y, size=3.0):
        col = self.rec.parapet_roof.color or self.accent
        s = size
        for dx in (-s / 2 + 0.2, s / 2 - 0.6):
            self.rect(cx + dx, zb, cx + dx + 0.4, zb + s * 0.8, y, col, lw=0.6)
        self.rect(cx - s / 2 - 0.2, zb + s * 0.8, cx + s / 2 + 0.2, zb + s * 0.8 + 0.3, y, col, lw=0.8)
        self.ax.add_patch(Wedge((cx, zb + s * 0.8 + 0.3), s / 2, 0, 180, facecolor=col, edgecolor=self.ink,
                                linewidth=self.lw * 0.8, zorder=self.z(y, 0.01)))
        self.ax.plot([cx, cx], [zb + s * 0.8 + 0.3 + s / 2, zb + s * 0.8 + 0.3 + s / 2 + 0.6], color=self.ink,
                     linewidth=self.lw, zorder=self.z(y, 0.02))

    def column(self, c: Dict[str, Any]):
        cr = self.rec.columns
        x0, x1, z0, z1, y = c["x0"], c["x1"], c["z0"], c["z1"], c["y"] - 0.05
        col = cr.color if cr.type != "none" else self.wall0
        if cr.type == "none":
            self.rect(x0, z0, x1, z1, y, self.tint(col, y), lw=1.0)
            return
        w = x1 - x0
        if cr.type in ("round", "tuscan"):
            self.rect(x0 + 0.1, z0 + 0.6, x1 - 0.1, z1 - 0.8, y, col, lw=0.9)
            self.rect(x0 - 0.15, z0, x1 + 0.15, z0 + 0.6, y, col, lw=0.9, bump=0.01)
            self.rect(x0 - 0.25, z1 - 0.8, x1 + 0.25, z1, y, col, lw=0.9, bump=0.01)
            if cr.has_fluting or cr.type == "tuscan":
                for k in (0.33, 0.66):
                    xx = x0 + 0.1 + (w - 0.2) * k
                    self.ax.plot([xx, xx], [z0 + 0.7, z1 - 0.9], color=self.ink, linewidth=self.lw * 0.4,
                                 zorder=self.z(y, 0.01))
            # round shading
            self.ax.add_patch(Rectangle((x0 + 0.1 + (w - 0.2) * 0.65, z0 + 0.6), (w - 0.2) * 0.35, z1 - z0 - 1.4,
                                        facecolor="#000000", alpha=0.12, edgecolor="none", zorder=self.z(y, 0.005)))
        else:
            self.rect(x0, z0, x1, z1, y, col, lw=1.0)
            self.rect(x0 + 0.2, z0 + 0.8, x1 - 0.2, z1 - 0.8, y, _mix(col, "#000000", 0.06), lw=0.4, bump=0.01)


# --------------------------------------------------------------------------------------------
# street front: gates, wicket gate, boundary wall, planting, paving
# --------------------------------------------------------------------------------------------

BOUNDARY_H = 4.5          # boundary wall height drawn in elevation (design default, not a bylaw number)
WICKET_W = 3.5


def _front_lawns(layout: Dict[str, Any]) -> List[Tuple[float, float]]:
    """x-ranges of the ground-floor lawns / gardens nearest the street (from the plan)."""
    fl0 = next((f for f in layout.get("floors", []) or [] if int(f.get("level", 0)) == 0), None)
    if not fl0:
        return []
    out = []
    for r in fl0.get("rooms", []) or []:
        nm = str(r.get("name", "")).upper()
        if any(k in nm for k in ("LAWN", "GARDEN", "GREEN")) and "REAR" not in nm:
            x0, y0, x1, y1 = _rect(r)
            if x1 - x0 >= 3.0:
                out.append((x0, x1))
    return out


def _gate(ax, P, g0, g1, top, gtype, lw, leaves=2, z=142.0):
    """One gate in the boundary opening g0..g1 (feet), bottom at 0.2, in the shared accent colour."""
    acc, ink = P.gate, P.ink
    w, h = g1 - g0, top - 0.2
    light = _mix(acc, "#FFFFFF", 0.35)
    arch = gtype in ("arched_iron", "timber_arched")
    rise = min(1.4, w * 0.12) if arch else 0.0

    def frame():
        ax.add_patch(Rectangle((g0, 0.2), w, h, facecolor="none", edgecolor=acc, linewidth=lw * 2.2, zorder=z + 0.3))

    if gtype == "horizontal_slat":
        zz = 0.45
        while zz < top - 0.25:
            ax.add_patch(Rectangle((g0, zz), w, 0.28, facecolor=acc, edgecolor=ink, linewidth=lw * 0.3, zorder=z))
            zz += 0.42
        frame()
    elif gtype == "solid_panel":
        ax.add_patch(Rectangle((g0, 0.2), w, h, facecolor=acc, edgecolor=ink, linewidth=lw * 0.8, zorder=z))
        ax.add_patch(Rectangle((g0 + 0.3, top - 1.0), w - 0.6, 0.18, facecolor=light, edgecolor="none", zorder=z + 0.1))
    elif gtype == "perforated":
        ax.add_patch(Rectangle((g0, 0.2), w, h, facecolor=acc, edgecolor=ink, linewidth=lw * 0.8, zorder=z))
        xx = g0 + 0.3
        while xx < g1 - 0.2:
            zz = 0.6
            while zz < top - 0.3:
                ax.add_patch(Circle((xx, zz), 0.07, facecolor=light, edgecolor="none", zorder=z + 0.1))
                zz += 0.35
            xx += 0.35
    elif gtype in ("vertical_bar", "spear_iron", "panel_iron", "arched_iron"):
        z_bars = 0.2
        if gtype == "panel_iron":
            ax.add_patch(Rectangle((g0, 0.2), w, h * 0.4, facecolor=acc, edgecolor=ink, linewidth=lw * 0.8, zorder=z))
            z_bars = 0.2 + h * 0.4
        xx = g0 + 0.35
        mid = (g0 + g1) / 2.0
        while xx < g1 - 0.2:
            t = 1.0 - ((xx - mid) / (w / 2.0)) ** 2 if arch else 0.0
            bar_top = top + rise * t
            ax.plot([xx, xx], [z_bars, bar_top], color=acc, linewidth=lw * 1.1, zorder=z)
            if gtype == "spear_iron":
                ax.add_patch(MplPolygon([[xx - 0.12, bar_top], [xx + 0.12, bar_top], [xx, bar_top + 0.4]],
                                        closed=True, facecolor=acc, edgecolor="none", zorder=z))
            xx += 0.4
        for rz in (0.5, top - 0.35):
            ax.plot([g0, g1], [rz, rz], color=acc, linewidth=lw * 1.6, zorder=z + 0.1)
        if arch:
            pts = [[g0 + k * w / 24.0, top + rise * (1.0 - ((k / 12.0) - 1.0) ** 2)] for k in range(25)]
            ax.plot([p_[0] for p_ in pts], [p_[1] for p_ in pts], color=acc, linewidth=lw * 1.8, zorder=z + 0.1)
            for k in range(max(2, int(w / 1.6))):
                cx = g0 + (k + 0.5) * w / max(2, int(w / 1.6))
                ax.add_patch(Circle((cx, top - 0.85), 0.28, facecolor="none", edgecolor=acc, linewidth=lw * 0.9,
                                    zorder=z + 0.1))
    elif gtype == "timber_arched":
        pts = [[g0, 0.2], [g1, 0.2]] + [[g1 - k * w / 24.0, top + rise * (1.0 - ((k / 12.0) - 1.0) ** 2)]
                                         for k in range(25)]
        ax.add_patch(MplPolygon(pts, closed=True, facecolor=acc, edgecolor=ink, linewidth=lw * 0.9, zorder=z))
        xx = g0 + 0.5
        while xx < g1 - 0.2:
            ax.plot([xx, xx], [0.25, top + rise * 0.6], color=_mix(acc, "#000000", 0.35), linewidth=lw * 0.4, zorder=z + 0.1)
            xx += 0.5
        for rz in (1.0, top - 0.8):
            ax.plot([g0 + 0.1, g1 - 0.1], [rz, rz], color="#1F2937", linewidth=lw * 1.6, zorder=z + 0.2)
    elif gtype == "timber_panel":
        ax.add_patch(Rectangle((g0, 0.2), w, h, facecolor=acc, edgecolor=ink, linewidth=lw * 0.9, zorder=z))
        cols = max(1, int(round(w / 2.2)))
        for i in range(cols):
            for j in range(2):
                px0 = g0 + 0.3 + i * (w - 0.6) / cols
                pz0 = 0.5 + j * (h - 0.6) / 2.0
                ax.add_patch(Rectangle((px0 + 0.15, pz0 + 0.1), (w - 0.6) / cols - 0.3, (h - 0.6) / 2.0 - 0.3,
                                       facecolor=_mix(acc, "#FFFFFF", 0.12), edgecolor=ink, linewidth=lw * 0.4, zorder=z + 0.1))
        xx = g0 + 0.4
        while xx < g1 - 0.2:
            for zz in (0.45, top - 0.25):
                ax.add_patch(Circle((xx, zz), 0.07, facecolor="#D4AF37", edgecolor="none", zorder=z + 0.2))
            xx += 0.6
    elif gtype == "ornamental_cast":
        gold = "#C8A24A"
        xx = g0 + 0.3
        while xx < g1 - 0.15:
            ax.plot([xx, xx], [0.2, top], color=acc, linewidth=lw * 1.0, zorder=z)
            xx += 0.35
        for rz in (0.5, h * 0.45, top - 0.3):
            ax.plot([g0, g1], [rz, rz], color=acc, linewidth=lw * 1.8, zorder=z + 0.1)
        mid = (g0 + g1) / 2.0
        crest = min(1.2, w * 0.1)
        pts = [[g0 + k * w / 24.0, top + crest * (1.0 - ((k / 12.0) - 1.0) ** 2)] for k in range(25)]
        ax.plot([p_[0] for p_ in pts], [p_[1] for p_ in pts], color=acc, linewidth=lw * 2.0, zorder=z + 0.1)
        nsc = max(2, int(w / 1.5))
        for k in range(nsc):
            cx = g0 + (k + 0.5) * w / nsc
            for cz, rr in ((h * 0.7, 0.42), (h * 0.25 + 0.3, 0.3)):
                ax.add_patch(Circle((cx, cz), rr, facecolor="none", edgecolor=gold, linewidth=lw * 1.1, zorder=z + 0.2))
        ax.add_patch(Circle((mid, top + crest * 0.6), 0.35, facecolor=gold, edgecolor=acc, linewidth=lw * 0.6, zorder=z + 0.3))
    elif gtype == "jaali_metal":
        ax.add_patch(Rectangle((g0, 0.2), w, h * 0.45, facecolor=acc, edgecolor=ink, linewidth=lw * 0.8, zorder=z))
        ax.add_patch(Rectangle((g0, 0.2 + h * 0.45), w, h * 0.55, facecolor="none", edgecolor=acc, hatch="xx",
                               linewidth=lw * 0.9, zorder=z))
        frame()
    else:
        frame()
    if leaves == 2 and w > 6.0:
        ax.plot([(g0 + g1) / 2.0] * 2, [0.2, top + rise], color=_mix(acc, "#000000", 0.4), linewidth=lw * 1.2, zorder=z + 0.3)


def _pillar(ax, P, x0, x1, top, lw, planter=False):
    ax.add_patch(Rectangle((x0, 0.0), x1 - x0, top, facecolor=P.gate, edgecolor=P.ink, linewidth=lw * 0.8, zorder=143))
    ax.add_patch(Rectangle((x0 - 0.15, top), x1 - x0 + 0.3, 0.3, facecolor=_mix(P.gate, "#000000", 0.2),
                           edgecolor=P.ink, linewidth=lw * 0.6, zorder=143.1))
    if planter:
        cx = (x0 + x1) / 2.0
        ax.add_patch(MplPolygon([[cx - 0.45, top + 0.3], [cx + 0.45, top + 0.3], [cx + 0.35, top + 0.95],
                                 [cx - 0.35, top + 0.95]], closed=True, facecolor="#9A6B4F", edgecolor=P.ink,
                                linewidth=lw * 0.4, zorder=143.2))
        for dx, dz, r in ((-0.25, 1.2, 0.35), (0.25, 1.2, 0.35), (0.0, 1.5, 0.4)):
            ax.add_patch(Circle((cx + dx, top + dz), r, facecolor="#3F7D3A", edgecolor="none", zorder=143.3))


def _tree(ax, cx, width, lw, z=138.5):
    """Street tree in elevation: tapering trunk with two branches, a canopy built from many irregular leaf
    clusters, shaded on the right and lit from the upper left, with a soft shadow on the ground."""
    r = max(1.8, min(3.6, width * 0.45))
    trunk_h = 6.0
    seed = int(abs(cx) * 13) % 997
    ax.add_patch(MplPolygon([[cx - 0.42, 0.0], [cx + 0.42, 0.0], [cx + 0.2, trunk_h + r * 0.5],
                             [cx - 0.2, trunk_h + r * 0.5]], closed=True, facecolor="#5E4632", edgecolor="#33261B",
                            linewidth=lw * 0.4, zorder=z))
    for sgn in (-1, 1):
        ax.plot([cx, cx + sgn * r * 0.45], [trunk_h * 0.85, trunk_h + r * 0.35], color="#4A3727",
                linewidth=lw * 1.6, zorder=z + 0.02, solid_capstyle="round")
    cz = trunk_h + r * 0.95
    n = 16
    for i in range(n):
        a = (seed * 0.37 + i * 2.39996) % (2 * math.pi)
        d = r * 0.62 * math.sqrt(((i * 0.618) % 1.0))
        px, pz = cx + d * math.cos(a), cz + d * math.sin(a) * 0.85
        lit = -(px - cx) / r * 0.6 + (pz - cz) / r * 0.8       # upper left = lit
        col = "#7FAF52" if lit > 0.35 else "#5F9140" if lit > -0.2 else "#456F2F"
        rr = r * (0.42 - 0.12 * ((i * 0.37) % 1.0))
        ax.add_patch(Circle((px, pz), rr, facecolor=col, edgecolor="#2E4F22", linewidth=lw * 0.25,
                            zorder=z + 0.1 + i * 0.001))
    for i in range(5):
        a = 2.2 + i * 0.35
        ax.add_patch(Circle((cx + r * 0.45 * math.cos(a), cz + r * 0.45 * math.sin(a)), r * 0.16,
                            facecolor="#A6CF78", edgecolor="none", alpha=0.8, zorder=z + 0.13))


def _hedge(ax, a, b, top, lw, z=139.4):
    xx = a + 0.5
    while xx < b - 0.3:
        ax.add_patch(Circle((xx, top + 0.15), 0.62, facecolor="#4A7C3A", edgecolor="#2F4F24", linewidth=lw * 0.3,
                            zorder=z))
        xx += 0.85


def _paving(ax, P, a, b, kind, lw):
    """Driveway apron in front of a gate, seen edge-on: a paved strip with joints at street level."""
    col = {"pavers": "#B8B2A7", "stone": "#C9C1B1", "plain": "#C7C9CC"}.get(kind, "#C7C9CC")
    ax.add_patch(Rectangle((a, -0.9), b - a, 0.9, facecolor=col, edgecolor=P.ink, linewidth=lw * 0.4, zorder=0.6))
    step = 0.6 if kind == "pavers" else 1.4
    xx = a + step
    while xx < b - 0.05:
        ax.plot([xx, xx], [-0.9, 0.0], color=_mix(col, "#000000", 0.3), linewidth=lw * 0.35, zorder=0.7)
        xx += step
    ax.plot([a, b], [-0.45, -0.45], color=_mix(col, "#000000", 0.3), linewidth=lw * 0.35, zorder=0.7)


def _draw_spec_boxes(ax, P, spec, lw):
    """Facade composition boxes from generation.front_compose, projected at their plan depth."""
    for b in sorted((q for q in spec.get("boxes", []) if not q.get("side")), key=lambda b: -b["y0"]):
        k, y = b["kind"], b["y0"]
        x0, x1, z0, z1, col = b["x0"], b["x1"], b["z0"], b["z1"], b["color"]
        if k == "roof_tiles":
            continue      # the elevation draws this style's tile eaves itself (same tile colour)
        if k == "light":
            ax.add_patch(Circle(((x0 + x1) / 2, (z0 + z1) / 2), 1.1, facecolor="#FDE68A", alpha=0.35,
                                edgecolor="none", zorder=P.z(y, 0.3)))
            P.rect(x0, z0, x1, z1, y, "#FCD34D", lw=0.5, bump=0.31)
            continue
        if k == "glass_slot":
            P.rect(x0, z0, x1, z1, y, col, lw=1.0, bump=0.2)
            zz = z0 + 3.0
            while zz < z1 - 0.5:
                ax.plot([x0, x1], [zz, zz], color="#94A3B8", linewidth=lw * 0.6, zorder=P.z(y, 0.21))
                zz += 3.0
            ax.add_patch(MplPolygon([[x0 + (x1 - x0) * 0.2, z0 + 0.3], [x0 + (x1 - x0) * 0.45, z0 + 0.3],
                                     [x0 + (x1 - x0) * 0.75, z1 - 0.3], [x0 + (x1 - x0) * 0.5, z1 - 0.3]],
                                    closed=True, facecolor="#FFFFFF", alpha=0.12, edgecolor="none", zorder=P.z(y, 0.22)))
            continue
        if k == "jaali":
            ax.add_patch(Rectangle((x0, z0), x1 - x0, z1 - z0, facecolor=col, edgecolor=P.ink, hatch="xx",
                                   linewidth=lw * 0.7, zorder=P.z(y, 0.2)))
            continue
        if k == "boundary_panel":
            ax.add_patch(Rectangle((x0, z0), x1 - x0, z1 - z0, facecolor="none", edgecolor=_mix(col, "#000000", 0.3),
                                   linewidth=lw * 0.8, zorder=140.6))
            ax.add_patch(Circle(((x0 + x1) / 2, (z0 + z1) / 2), min(0.6, (x1 - x0) * 0.22), facecolor="none",
                                edgecolor=P.gate, linewidth=lw * 0.9, zorder=140.7))
            continue
        P.rect(x0, z0, x1, z1, y, col, lw=0.9 if k not in ("fin", "pergola_slat") else 0.5, bump=0.2)
        if b.get("material") in ("stone", "brick", "wood", "marble"):
            P.texture({"marble": "stone"}.get(b["material"], b["material"]), x0, z0, x1, z1, y - 0.01)
        if k == "soffit":
            ax.add_patch(Rectangle((x0, z0 - 1.0), x1 - x0, 1.0, facecolor="#000000", alpha=0.12,
                                   edgecolor="none", zorder=P.z(y, -0.1)))


def _draw_spec_front(ax, P, spec, lw):
    """Boundary wall, car gate(s), wicket gate, pillars, hedges, trees, planters and paving, at the spec positions."""
    bd = spec["boundary"]
    bh = bd["h"]
    wall_col = _mix(P.wall0, "#FFFFFF", 0.1)
    for a, b in bd["segments"]:
        ax.add_patch(Rectangle((a, 0), b - a, bh, facecolor=wall_col, edgecolor=P.ink, linewidth=lw * 0.8, zorder=140))
        ax.add_patch(Rectangle((a - 0.1, bh), b - a + 0.2, 0.3, facecolor=P.gate, edgecolor=P.ink,
                               linewidth=lw * 0.6, zorder=141))
    for hd in spec.get("hedges", []):
        _hedge(ax, hd["x0"], hd["x1"], bh + 0.3, lw)
    for t in spec.get("trees", []):
        _tree(ax, t["x"], t["r"] / 0.42, lw)
    for g in bd["gates"]:
        _gate(ax, P, g["x0"], g["x1"], g["h"], g["type"], lw, leaves=2 if g["kind"] == "car" else 1)
    for p in bd["pillars"]:
        _pillar(ax, P, p["x0"], p["x1"], p["h"], lw, planter=bool(spec.get("planters")))
    for pv in spec.get("paving", []):
        _paving(ax, P, pv["x0"], pv["x1"], pv["kind"], lw)


def _draw_street_front(ax, P, m, layout, front, W, lw, notes):
    bh = BOUNDARY_H
    land = front.landscaping
    gates = [(p["x0"] + 0.6, p["x1"] - 0.6) for p in m["porches"] if p["level"] == 0 and p["x1"] - p["x0"] > 4.0]
    door = next((o for o in m["openings"] if o["kind"] == "main_door" and o["level"] == 0), None)
    # wicket gate: in line with the main door when the door is not behind the car gate, else beside the car gate
    wicket = None
    if front.wicket_gate:
        taken = [(g0 - 1.0, g1 + 1.0) for g0, g1 in gates]

        def free(a, b):
            return a >= 0.6 and b <= W - 0.6 and all(b <= t0 or a >= t1 for t0, t1 in taken)

        cands = []
        if door is not None:
            c = (door["x0"] + door["x1"]) / 2.0
            cands.append((c - WICKET_W / 2.0, c + WICKET_W / 2.0))
        for g0, g1 in gates:
            cands += [(g1 + 1.0 + 1.0, g1 + 2.0 + WICKET_W), (g0 - 2.0 - WICKET_W, g0 - 2.0)]
        if not gates:
            cands.append((W / 2.0 - WICKET_W / 2.0, W / 2.0 + WICKET_W / 2.0))
        wicket = next(((a, b) for a, b in cands if free(a, b)), None)
        if wicket is None:
            notes.append("No room for a separate wicket gate on this frontage; people enter through the car gate.")
    openings = sorted(gates + ([wicket] if wicket else []))
    # wall segments between openings (pillars 1 ft each side of every opening)
    xs, prev = [], 0.0
    for a, b in openings:
        xs.append((prev, a - 1.0))
        prev = b + 1.0
    xs.append((prev, W))
    wall_col = _mix(P.wall0, "#FFFFFF", 0.1)
    for a, b in xs:
        if b - a > 0.2:
            ax.add_patch(Rectangle((a, 0), b - a, bh, facecolor=wall_col, edgecolor=P.ink, linewidth=lw * 0.8,
                                   zorder=140))
            ax.add_patch(Rectangle((a - 0.1, bh), b - a + 0.2, 0.3, facecolor=P.gate, edgecolor=P.ink,
                                   linewidth=lw * 0.6, zorder=141))
            if land.hedge:
                _hedge(ax, a, b, bh + 0.3, lw)
    # landscaping behind the wall: trees in the front lawns (else in the widest wall run)
    lawns = _front_lawns(layout)
    spots = [((a + b) / 2.0, b - a) for a, b in lawns]
    if not spots:
        runs = sorted(((b - a, (a + b) / 2.0) for a, b in xs if b - a >= 3.0), reverse=True)
        spots = [(c, w_) for w_, c in runs]
    for cx, wd in spots[:max(0, land.trees)]:
        _tree(ax, cx, wd, lw)
    if land.trees and not spots:
        notes.append("No front lawn or free wall run for a tree on this frontage.")
    # gates + pillars + paving
    for (g0, g1) in gates:
        _gate(ax, P, g0, g1, bh + 0.6, front.gate_type, lw, leaves=2)
        for xx in (g0 - 1.0, g1):
            _pillar(ax, P, xx, xx + 1.0, bh + 1.0, lw, planter=land.planters)
        _paving(ax, P, g0 - 1.0, g1 + 1.0, land.paving, lw)
    if wicket:
        a, b = wicket
        _gate(ax, P, a, b, bh + 0.9, front.gate_type, lw, leaves=1)
        for xx in (a - 1.0, b):
            _pillar(ax, P, xx, xx + 1.0, bh + 1.3, lw)
        _paving(ax, P, a - 1.0, b + 1.0, "stone" if land.paving == "pavers" else land.paving, lw)


def render_plan_elevation(layout: Dict[str, Any], out_path: str, recipe_key: str = "modern_box_frame",
                          dpi: int = 200, show_boundary: bool = True, show_tags: bool = True,
                          variation: Optional[str] = None, balcony: Optional[str] = None,
                          front: Any = None, thumbnail: bool = False, spec: Optional[Dict[str, Any]] = None,
                          brief: Optional[str] = None, tank: Optional[Dict[str, Any]] = None,
                          title: str = "FRONT ELEVATION", width_label: str = "PLOT WIDTH", photo: bool = True,
                          photo_layout: Optional[Dict[str, Any]] = None, photo_spec: Optional[Dict[str, Any]] = None,
                          face: str = "front") -> Dict[str, Any]:
    """Draws the front elevation of `layout` in style `recipe_key` to `out_path` (PNG).
    variation (v1..v5) / balcony ("open" | "recessed") pick the street front (generation.front_design);
    the house geometry always comes from the plan.
    Returns the front-view model (faces / openings with plan ids) for tests and the 3D builder."""
    key = recipe_key if recipe_key in STYLE_RECIPES else resolve_recipe_key(recipe_key)
    rec = STYLE_RECIPES[key]
    # ONE street-front spec (generation.front_compose) drives this elevation, the 3D views, the walkthrough and cost
    if spec is None:
        from generation.front_compose import compose
        spec = compose(layout, key, variation, balcony, brief=brief)
    key = spec["recipe_key"]
    rec = STYLE_RECIPES[key]
    fv = front
    if fv is None:
        from generation.front_design import get_variation
        fv = get_variation(key, spec["variation"]["id"], spec["variation"]["balcony"])
    # paint with real material colours (teak, clay, charcoal ...) instead of the recipes' web palette
    rec, fv, spec_drawn = natural_deep(rec), natural_deep(fv), natural_deep(spec)
    m = build_front_view(layout)
    front_notes: List[str] = []
    H = m["heights"]
    W = m["plot_width"]
    total = m["top_z"] + (3.5 if rec.parapet_roof.type == "chhatri" else 1.0)

    # the sheet is sized from what is drawn: x -19 .. W+7 and y -9 .. top, at one scale (inches per foot)
    unit = max(0.30, min(0.42, 16.0 / (W + 26.0)))
    if width_label != "PLOT WIDTH":
        unit = max(0.22, min(unit, 26.0 / (W + 26.0)))
    fig_w = (W + 26.0) * unit
    fig_h = (total + 14.5) * unit
    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=dpi)
    # text is sized to the sheet, not fixed points: the sheet is shown ~900 px wide on the website, where
    # 11 pt on an 18 in sheet was unreadable
    FS = max(11.0, min(fig_w * 1.05, 20.0))      # capped: a long side elevation must not get giant labels
    paper = "#FBFBF9"
    fig.patch.set_facecolor(paper)
    ax.set_facecolor(paper)
    lw = 1.1
    P = _Painter(ax, rec, m, lw, fv)

    # sky + ground
    _gradient(ax, -2.0, 0.0, W + 2.0, total + 6.5, "#BFD3E6", "#F3F1EC", 0.1)
    ax.add_patch(Rectangle((-2.0, -1.0), W + 4.0, 1.0, facecolor="#BDB8B0", edgecolor="none", zorder=0.2))
    ax.add_patch(Rectangle((-2.0, -0.35), W + 4.0, 0.35, facecolor="#8E8A83", edgecolor="none", zorder=0.25))
    ax.plot([-2.0, W + 2.0], [0, 0], color=P.ink, linewidth=lw * 2.2, zorder=150)

    # plinth under the built frontage
    bx0, bx1 = m["build_x0"], m["build_x1"]
    P.rect(bx0, 0.0, bx1, H["plinth"], m["front_y"], P.plinth, lw=1.0, bump=-0.5)

    # cladding zones -> which faces get which material
    def _clad_for(f, idx_map):
        return idx_map.get(id(f))

    clad_map: Dict[int, Tuple[str, str, float, float]] = {}
    gf_faces = [f for f in m["faces"] if f["level"] == 0]
    up_faces = [f for f in m["faces"] if f["level"] >= 1 and not f["roof_block"]]
    bw = max(1.0, bx1 - bx0)
    porch0 = next((p for p in m["porches"] if p["level"] == 0), None)
    for cz in rec.cladding_zones:
        cw = max(3.0, cz.width_ratio * bw)
        if cz.location == "beside_entrance" and gf_faces:
            front = min(gf_faces, key=lambda f: f["y"])
            if porch0 and porch0["x0"] >= front["x1"] - 0.1:      # porch on the right of this face
                clad_map[id(front)] = (cz.material, cz.color, max(front["x0"], front["x1"] - cw), front["x1"])
            elif porch0 and porch0["x1"] <= front["x0"] + 0.1:     # porch on the left
                clad_map[id(front)] = (cz.material, cz.color, front["x0"], min(front["x1"], front["x0"] + cw))
            else:
                clad_map[id(front)] = (cz.material, cz.color, front["x0"], min(front["x1"], front["x0"] + cw))
        elif cz.location == "accent_wall":
            cands = [f for f in up_faces if (f["x1"] - f["x0"]) >= 4.0 and id(f) not in clad_map]
            cands = cands or [f for f in m["faces"] if f["roof_block"] and id(f) not in clad_map]
            if cands:
                pick = min(cands, key=lambda f: (f["y"], f["x0"]))
                clad_map[id(pick)] = (cz.material, cz.color, pick["x0"], min(pick["x1"], pick["x0"] + cw))
        elif cz.location == "corner_quoins":
            for f in m["faces"]:
                for (qa, qb) in ((f["x0"], f["x0"] + 1.2), (f["x1"] - 1.2, f["x1"])):
                    zz, k = f["z0"], 0
                    while zz < f["z1"] - 0.2:
                        ww = 1.2 if k % 2 == 0 else 0.8
                        xa = qa if qa == f["x0"] else f["x1"] - ww
                        P.rect(xa, zz, xa + ww, min(f["z1"], zz + 0.9), f["y"] - 0.004, cz.color, lw=0.5)
                        zz += 1.0
                        k += 1
        elif cz.location == "horizontal_bands":
            for f in m["faces"]:
                zz = f["z0"] + 2.5
                while zz < f["z1"] - 0.5:
                    P.rect(f["x0"], zz, f["x1"], zz + 0.35, f["y"] - 0.004, cz.color, lw=0.4)
                    zz += 2.5

    # porch: deep shadowed back wall first (it is the wall the door sits in)
    for p in m["porches"]:
        ax.add_patch(Rectangle((p["x0"], p["z0"]), p["x1"] - p["x0"], p["z1"] - p["z0"], facecolor="#1F2937",
                               alpha=0.10, edgecolor="none", zorder=P.z(p["y"], 0.4)))

    # all faces, far to near (zorder from depth)
    for f in m["faces"]:
        P.wall(f, clad_map.get(id(f)))
        # cast shadow from a nearer element on the left (sun from upper left)
    for f in m["faces"]:
        nearer_left = [g for g in m["faces"] if g["level"] == f["level"] and abs(g["x1"] - f["x0"]) < 0.05 and g["y"] < f["y"] - 0.5]
        for g in nearer_left:
            sw = min(f["x1"] - f["x0"], (f["y"] - g["y"]) * 0.35)
            ax.add_patch(Rectangle((f["x0"], f["z0"]), sw, f["z1"] - f["z0"], facecolor="#000000", alpha=0.16,
                                   edgecolor="none", zorder=P.z(f["y"], 0.03)))

    # porch shadow under its slab
    for p in m["porches"]:
        depth = p["y_back"] - p["y"]
        sh = min(p["z1"] - p["z0"] - 0.5, max(1.5, depth * 0.35))
        ax.add_patch(Rectangle((p["x0"], p["z1"] - sh), p["x1"] - p["x0"], sh, facecolor="#000000", alpha=0.18,
                               edgecolor="none", zorder=P.z(p["y"], -0.2)))

    # openings
    upper_framed = rec.frames.target_openings in ("all", "upper_openings", "main_window")
    for o in m["openings"]:
        framed = (rec.frames.target_openings == "all") or (rec.frames.target_openings == "upper_openings" and o["level"] >= 1
                                                            and o["kind"] in ("window", "balcony_door"))
        if rec.frames.target_openings == "main_window":
            framed = o["kind"] == "window" and o["level"] == 0
        P.opening(o, framed and upper_framed)

    # slabs (edge bands) - drawn at their depth
    for s in m["slabs"]:
        th = H["slab"] + 0.25
        proj = rec.projections.slab_projection_ft if rec.projections.has_cantilever_slab else 0.0
        ext = 0.4 if not s.get("porch") else 0.6
        y = s["y"] - 0.04
        P.rect(s["x0"] - ext, s["z"] - th, s["x1"] + ext, s["z"], y, _mix(P.slab, "#000000", 0.04), lw=1.0)
        if proj > 0 and not s.get("porch"):
            ax.add_patch(Rectangle((s["x0"], s["z"] - th - min(1.2, proj * 0.6)), s["x1"] - s["x0"], min(1.2, proj * 0.6),
                                   facecolor="#000000", alpha=0.10, edgecolor="none", zorder=P.z(y, -0.02)))

    if rec.projections.has_canopy_tiles:
        for p in m["porches"]:
            P.tiles(p["x0"], p["x1"], p["z1"] + 0.25, p["y"] - 0.3, rec.parapet_roof.tile_color or "#B45309", ov=0.8, h=1.3)

    # porch columns
    for c in m["columns"]:
        P.column(c)

    # recessed balcony option: the terrace sits between cheek walls under the roof slab carried over it
    terraces = [p for p in m["parapets"] if p["kind"] == "terrace"]
    if fv.balcony == "recessed":
        if not terraces:
            front_notes.append("This plan has no first-floor front terrace, so the recessed balcony option does "
                               "not apply; the front is drawn without it.")
        for p in terraces:
            top = p["z0"] + H["ftf"]
            depth_y = p["y"] - 0.02
            ax.add_patch(Rectangle((p["x0"], p["z0"]), p["x1"] - p["x0"], top - p["z0"], facecolor="#0F172A",
                                   alpha=0.26, edgecolor="none", zorder=P.z(depth_y, -0.05)))
            cw = min(1.0, max(0.6, (p["x1"] - p["x0"]) * 0.08))
            for (a, b) in ((p["x0"], p["x0"] + cw), (p["x1"] - cw, p["x1"])):
                P.rect(a, p["z0"], b, top, depth_y - 0.03, P.tint(P.wall1, p["y"]), lw=1.0)
            P.rect(p["x0"], top - H["slab"] - 0.25, p["x1"], top, depth_y - 0.04, _mix(P.slab, "#000000", 0.06), lw=1.0)
            P.rect(p["x0"], top, p["x1"], top + H["parapet"], depth_y - 0.04, P.tint(P.wall1, p["y"]), lw=1.0)
            P.rect(p["x0"] - 0.25, top + H["parapet"] - 0.3, p["x1"] + 0.25, top + H["parapet"], depth_y - 0.05,
                   _mix(rec.parapet_roof.color or P.accent, "#000000", 0.05), lw=0.9)
        if terraces:
            sq = sum((p["x1"] - p["x0"]) for p in terraces)
            front_notes.append(f"Recessed balcony: the roof slab is carried over the front terrace "
                               f"({sq:.0f} ft of frontage); the plan's rooms are unchanged.")

    # parapets / railings
    for p in m["parapets"]:
        P.parapet(p)

    # roof-block cornice + chhatris
    roof_faces = [f for f in m["faces"] if f["roof_block"]]
    for f in roof_faces:
        if rec.parapet_roof.type in ("tiled_canopy", "sloped_tile"):
            P.tiles(f["x0"], f["x1"], f["z1"], f["y"] - 0.02, rec.parapet_roof.tile_color or "#B45309", ov=0.8, h=1.8)
        else:
            P.rect(f["x0"] - 0.3, f["z1"] - 0.0, f["x1"] + 0.3, f["z1"] + 0.6, f["y"] - 0.02, _mix(P.slab, "#000000", 0.05), lw=0.9)
    # overhead water tank: the SAME position as the 3D views (generation.massing_render.tank_rect via the massing)
    if tank is None:
        tank = _tank_from_massing(layout, spec)
    if tank is not None:
        zr_ = H["plinth"] + m["storeys"] * H["ftf"]
        tx0, tx1 = tank["x0"], tank["x1"]
        tz0, tz1 = zr_ + tank["dz0"], zr_ + tank["dz1"]
        ty = tank["y"]
        if tank.get("stand"):          # steel stand on the roof terrace
            for lx in (tx0 + 0.1, tx1 - 0.25):
                P.rect(lx, tz0 - (tank.get("leg") or 3.0), lx + 0.15, tz0, ty, "#2B2F36", lw=0.4)
            P.rect(tx0, tz0 - 0.2, tx1, tz0, ty, "#2B2F36", lw=0.4)
        ax.add_patch(Rectangle((tx0, tz0), tx1 - tx0, tz1 - tz0, facecolor="#2F3337", edgecolor=P.ink,
                               linewidth=lw * 0.6, zorder=P.z(ty)))
        for k in range(1, 4):
            ax.plot([tx0, tx1], [tz0 + k * (tz1 - tz0) / 4.0] * 2, color="#4B5058", linewidth=lw * 0.6,
                    zorder=P.z(ty, 0.01))
        trr = (tx1 - tx0) / 2.0
        ax.add_patch(Rectangle((tx0 + trr * 0.55, tz1), trr * 0.9, 0.35, facecolor="#1F2226",
                               edgecolor="none", zorder=P.z(ty, 0.02)))
        m["top_z"] = max(m["top_z"], tz1 + 0.35)
    if rec.parapet_roof.type == "chhatri" or rec.parapet_roof.has_chhatri:
        roof_par = [p for p in m["parapets"] if p["kind"] == "roof"]
        if roof_par:
            xl = min(p["x0"] for p in roof_par)
            xr = max(p["x1"] for p in roof_par)
            zt = max(p["z1"] for p in roof_par)
            yy = min(p["y"] for p in roof_par) - 0.1
            for cx in (xl + 1.8, xr - 1.8):
                P.chhatri(cx, zt, yy)

    # facade composition (frame, vertical element, soffit, pergola, feature wall, pilasters, lights) - from the spec
    _draw_spec_boxes(ax, P, spec_drawn, lw)

    # street front: boundary wall, car gate(s), wicket gate, landscaping - from the spec
    if show_boundary:
        _draw_spec_front(ax, P, spec_drawn, lw)
    front_notes.extend(spec.get("notes", []))

    # opening tags (plan ids) - proves the openings are the plan's
    if show_tags:
        for o in m["openings"]:
            if o["kind"] == "ventilator":
                continue
            ax.text((o["x0"] + o["x1"]) / 2, o["z0"] - (0.55 if o["kind"] == "window" else -0.25) - (0 if o["kind"] == "window" else 0),
                    str(o["id"]), ha="center", va="top" if o["kind"] == "window" else "bottom", fontsize=FS * 0.55,
                    color="#475569", zorder=200)

    # datums: collected first, then the labels are spread so two close levels (road / low plinth) never overprint
    levels_: List[Tuple[float, str]] = []

    def datum(z, label):
        levels_.append((z, f"{label}  +{_ft_in(z)}" if z > 0 else f"{label}  ±0'-0\""))

    def draw_datums():
        gap = max(1.5, FS / 72.0 * 1.35 / unit)
        ys: List[float] = []
        for z, _l in sorted(levels_):
            ys.append(z if not ys else max(z, ys[-1] + gap))
        for (z, lab), ty in zip(sorted(levels_), ys):
            ax.plot([-3.2, W + 1.5], [z, z], color="#94A3B8", linewidth=lw * 0.5, linestyle=(0, (6, 4)), zorder=1)
            ax.add_patch(MplPolygon([[-2.5, z], [-3.1, z + 0.45], [-3.1, z - 0.45]], closed=True, facecolor=P.ink,
                                    zorder=160))
            ax.plot([-3.1, -3.7, -4.2], [z, ty, ty], color=P.ink, linewidth=lw * 0.6, zorder=160)
            ax.text(-4.5, ty, lab, ha="right", va="center", fontsize=FS * 0.82, fontweight="bold", color=P.ink,
                    zorder=160)

    ordinal = ["GROUND", "FIRST", "SECOND", "THIRD", "FOURTH"]
    if thumbnail:
        ax.set_xlim(-3.0, W + 3.0)
        ax.set_ylim(-1.5, total + 2.5)
        ax.set_aspect("equal")
        ax.axis("off")
        plt.tight_layout(pad=0.1)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        plt.savefig(out_path, dpi=dpi, bbox_inches="tight", facecolor=paper)
        plt.close(fig)
        m.update(recipe_key=key, image_path=out_path, front=fv.to_dict(), front_notes=front_notes, front_spec=spec)
        return m
    if photo and dpi >= 90 and os.environ.get("ARCHAI_ELEVATION_PHOTO", "1") != "0":
        # the sheet people see: the 3D model itself, seen square-on (generation.elevation_photo). The line drawing
        # below stays as the fallback and for low-resolution previews.
        try:
            from generation.elevation_photo import render as _photo
            _photo(photo_layout or layout, out_path, photo_spec or spec, title=title, width_label=width_label,
                   style_name=rec.name, face=face)
            plt.close(fig)
            m.update(recipe_key=key, image_path=out_path, front=fv.to_dict(), front_notes=front_notes, front_spec=spec)
            return m
        except Exception as e_ph:
            print(f"[elevation] photo sheet failed, drawing the line version: {e_ph}")
    datum(0.0, "ROAD")
    for i in range(m["storeys"]):
        datum(H["plinth"] + i * H["ftf"], f"{ordinal[i] if i < len(ordinal) else f'LEVEL {i}'} FFL")
    zr = H["plinth"] + m["storeys"] * H["ftf"]
    datum(zr, "ROOF")
    if roof_faces:
        datum(max(f["z1"] for f in roof_faces), "MUMTY TOP")
    draw_datums()
    # a room on the roof stands well behind the street face: name it, or the house reads as one storey more
    for f in roof_faces:
        nm = str(f.get("room") or "").upper()
        if nm and not any(k in nm for k in ("STAIR", "MUMTY")) and f["x1"] - f["x0"] > 5.0:
            ax.text((f["x0"] + f["x1"]) / 2, f["z1"] + 0.85, f"{nm} ON ROOF - SET BACK {_ft_in(max(0.0, f['y'] - m['front_y']))}",
                    ha="center", va="bottom", fontsize=FS * 0.55, color="#475569", zorder=200)

    dx = W + 3.0
    ax.plot([dx, dx], [0, m["top_z"]], color=P.ink, linewidth=lw * 0.6, zorder=160)
    for py in (0, m["top_z"]):
        ax.plot([dx - 0.4, dx + 0.4], [py - 0.4, py + 0.4], color=P.ink, linewidth=lw, zorder=160)
    ax.text(dx + 2.0, m["top_z"] / 2, f"HEIGHT {_ft_in(m['top_z'])}", rotation=90, ha="center", va="center",
            fontsize=FS, fontweight="bold", color=P.ink)
    dy = -2.4
    _poly = (((layout.get("site_context") or {}).get("shape") or {}).get("polygon")) or None
    _fx = [float(x) for x, y in (_poly or []) if abs(float(y)) < 0.6]
    if width_label == "PLOT WIDTH" and len(_fx) >= 2 and (max(_fx) - min(_fx)) < W - 0.5:
        # irregular plot: the dimension is the frontage on the road, the widest point is named
        d0, d1 = min(_fx), max(_fx)
        lab = f"ROAD FRONTAGE {_ft_in(d1 - d0)} (PLOT {_ft_in(W)} AT ITS WIDEST)"
    else:
        d0, d1, lab = 0.0, W, f"{width_label} {_ft_in(W)}"
    ax.plot([d0, d1], [dy, dy], color=P.ink, linewidth=lw * 0.6, zorder=160)
    for px in (d0, d1):
        ax.plot([px - 0.4, px + 0.4], [dy - 0.4, dy + 0.4], color=P.ink, linewidth=lw, zorder=160)
    ax.text((d0 + d1) / 2, dy - 0.6, lab, ha="center", va="top", fontsize=FS, fontweight="bold", color=P.ink)
    if not thumbnail:
        ax.text(W / 2, -5.2, title, ha="center", va="top", fontsize=FS * 1.15, fontweight="bold", color=P.ink)
        roof_room = any(not any(k in str(f.get("room") or "").upper() for k in ("STAIR", "MUMTY")) for f in roof_faces)
        ax.text(W / 2, -5.2 - FS * 1.15 / 72 * 1.5 / unit,
                f"{rec.name}  ·  {m['storeys']} storey{'s' if m['storeys'] > 1 else ''}"
                f"{' + roof room' if roof_room else ''}  ·  drawn from the floor plans",
                ha="center", va="top", fontsize=FS * 0.72, color="#475569")

    ax.set_xlim(-19.0, W + 7.0)
    ax.set_ylim(-8.0, total + 6.5)
    ax.set_aspect("equal")
    ax.axis("off")
    plt.tight_layout(pad=0.3)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    plt.savefig(out_path, dpi=dpi, bbox_inches="tight", facecolor=paper)
    plt.close(fig)
    m["recipe_key"] = key
    m["image_path"] = out_path
    m["front"] = fv.to_dict()
    m["front_notes"] = front_notes
    m["front_spec"] = spec
    return m


# --------------------------------------------------------------------------------------------
# one water tank for every drawing, and the side elevation of a corner plot
# --------------------------------------------------------------------------------------------

def _tank_from_massing(layout: Dict[str, Any], spec: Optional[Dict[str, Any]], side: Optional[str] = None
                       ) -> Optional[Dict[str, Any]]:
    """The tank of generation.massing_render.build_massing (the 3D views), in elevation coordinates:
    x along the view, depth y, z relative to the roof level. side=None: the street front; 'left'/'right': the
    link-road side of a corner plot."""
    try:
        from generation.massing_render import build_massing
        mm = build_massing(layout, style=layout.get("style"), front=spec)
    except Exception:
        return None
    tk = next((s_ for s_ in mm["solids"] if s_["role"] == "tank"), None)
    if tk is None:
        return None
    W, L = mm["W"], mm["L"]
    if side == "right":
        x0, x1, y = tk["y0"], tk["y1"], W - tk["x1"]
    elif side == "left":
        x0, x1, y = L - tk["y1"], L - tk["y0"], tk["x0"]
    else:
        x0, x1, y = tk["x0"], tk["x1"], tk["y0"]
    return {"x0": x0, "x1": x1, "y": y, "dz0": tk["z0"] - mm["top"], "dz1": tk["z1"] - mm["top"],
            "stand": bool(tk.get("stand")), "leg": tk["z0"] - tk.get("base", tk["z0"])}


def rotate_layout_to_side(layout: Dict[str, Any], side: str) -> Dict[str, Any]:
    """The plan turned so that the `side` ('left' or 'right') boundary becomes the street front: the side
    elevation is then drawn by the same front-view code, from the same rooms, windows and doors."""
    import copy
    W = float(layout.get("plot_width_ft", 35.0))
    L = float(layout.get("plot_length_ft", 65.0))
    out = copy.deepcopy(layout)
    out["plot_width_ft"], out["plot_length_ft"] = L, W

    def room(r):
        x, y, w, l_ = float(r["x_ft"]), float(r["y_ft"]), float(r["w_ft"]), float(r["l_ft"])
        if side == "right":
            r["x_ft"], r["y_ft"] = y, W - (x + w)
        else:
            r["x_ft"], r["y_ft"] = L - (y + l_), x
        r["w_ft"], r["l_ft"] = l_, w
        turn = {"sw": "nw", "se": "sw", "nw": "ne", "ne": "se"} if side == "right" else {"sw": "se", "se": "ne", "nw": "sw", "ne": "nw"}
        if r.get("cuts"):
            r["cuts"] = [dict(c, corner=turn[c["corner"]]) for c in r["cuts"]]
        if r.get("poly"):
            r["poly"] = [list(spot(p)) for p in r["poly"]]

    def spot(p):
        return (float(p[1]), W - float(p[0])) if side == "right" else (L - float(p[1]), float(p[0]))

    def opening(o):
        if "s" not in o or "e" not in o or "coord" not in o:
            return
        if o.get("orient") == "d":
            o["p0"], o["p1"] = list(spot(o["p0"])), list(spot(o["p1"]))
            o["nx"], o["ny"] = (o["ny"], -o["nx"]) if side == "right" else (-o["ny"], o["nx"])
            return
        s_, e_, c = float(o["s"]), float(o["e"]), float(o["coord"])
        if o.get("orient") == "v":          # wall along y at x = c  ->  now a street-facing wall
            if side == "right":
                o["coord"], o["s"], o["e"] = W - c, s_, e_
            else:
                o["coord"], o["s"], o["e"] = c, L - e_, L - s_
            o["orient"] = "h"
        else:                               # wall along x at y = c  ->  now runs away from the road
            if side == "right":
                o["coord"], o["s"], o["e"] = c, W - e_, W - s_
            else:
                o["coord"], o["s"], o["e"] = L - c, s_, e_
            o["orient"] = "v"

    for fl in out.get("floors", []) or []:
        for r in fl.get("rooms", []) or []:
            room(r)
        for key in ("windows", "doors"):
            for o in fl.get(key, []) or []:
                opening(o)
    return out


def corner_link_side(layout: Dict[str, Any]) -> Optional[str]:
    """'left' / 'right' when the layout is a corner plot with a link road on that side."""
    sc = layout.get("site_context") or {}
    if not sc.get("corner"):
        return None
    for rd in sc.get("roads") or []:
        if rd.get("kind") == "link" and rd.get("side") in ("left", "right"):
            return rd["side"]
    return sc.get("corner_road") if sc.get("corner_road") in ("left", "right") else None


def render_side_elevation(layout: Dict[str, Any], out_path: str, recipe_key: str, spec: Dict[str, Any],
                          side: Optional[str] = None, dpi: int = 200) -> Optional[Dict[str, Any]]:
    """Corner plot: the elevation seen from the link road, in the same style, colours and tank position as the
    front elevation and the 3D views. Returns None when the plot is not a corner plot."""
    side = side or corner_link_side(layout)
    if side not in ("left", "right"):
        return None
    rot = rotate_layout_to_side(layout, side)
    Lr = float(rot["plot_width_ft"])
    bd = dict(spec.get("boundary") or {})
    h = float(bd.get("h", BOUNDARY_H))
    pillars = []
    x = 0.0
    while x <= Lr + 0.01:                   # street-style side wall: pillars every 10 ft, no gate
        pillars.append({"x0": max(0.0, x - 0.5), "x1": min(Lr, x + 0.5), "h": h + 1.0})
        x += 10.0
    side_spec = dict(spec)
    side_spec.update(boxes=[], trees=[], hedges=[], paving=[], recessed_balcony=[], notes=[],
                     boundary={"h": h, "t": float(bd.get("t", 0.75)), "y": 0.0, "segments": [[0.0, Lr]],
                               "gates": [], "pillars": pillars})
    tank = _tank_from_massing(layout, spec, side=side)
    return render_plan_elevation(rot, out_path, recipe_key, dpi=dpi, spec=side_spec, show_tags=False, tank=tank,
                                 title=f"SIDE ELEVATION ({side.upper()} LINK ROAD)", width_label="PLOT LENGTH",
                                 photo_layout=layout, photo_spec=spec, face=side)
