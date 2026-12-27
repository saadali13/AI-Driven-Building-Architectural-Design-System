"""Exports of a saved design, built on the server from its own folder (output/web_generated/<design id>/).

Every export takes only the design folder, so the browser sends nothing but the project id:

* PDF  - one multi-page drawing set: cover, rules applied (with sources), every floor plan, furnished plans, front elevation, 3D views.
* PNG  - one sheet with all floor plans side by side (the drawings the website shows).
* SVG  - vector floor plans of every floor on one sheet (from the same DrawingModel as the PNG / DXF).
* OBJ  - a 3D model (walls with door and window openings cut, glass panes, slabs, stairs, columns, plinth,
         parapets) with its .mtl, zipped; opens in Blender, SketchUp, 3ds Max, Revit (import) and online viewers.
* BLEND - the same OBJ plus a small Blender script that imports it and saves a .blend.

Nothing here changes the design. Units: drawings in feet; the OBJ is in metres, Y up.
"""
from __future__ import annotations

import gc
import glob
import io
import json
import math
import os
import re
import threading
import uuid
import zipfile
from typing import Any, Callable, Dict, List, Optional, Tuple

FT = 0.3048


# ------------------------------------------------------------------------------------------------ pictures
def _pick(proj_dir: str, *patterns: str) -> List[str]:
    out: List[str] = []
    for pat in patterns:
        for p in sorted(glob.glob(os.path.join(proj_dir, pat))):
            if p not in out and not os.path.basename(p).startswith("photoreal_"):
                out.append(p)
    return out


def _plan_images(proj_dir: str, furnished: bool) -> List[str]:
    kind = "furnishing" if furnished else "plan"
    order = ("ground", "first", "second", "third", "roof", "rooftop")
    files = _pick(proj_dir, f"*_floor_{kind}_2d.png", f"*_roof_{kind}_2d.png", f"*_rooftop_slab_{kind}_2d.png")
    return sorted(files, key=lambda p: next((i for i, k in enumerate(order) if f"_{k}_" in os.path.basename(p)), 9))


def _label(path: str) -> str:
    b = os.path.basename(path).lower()
    for k, v in (("rooftop_slab", "Roof slab plan"), ("roof_furnishing", "Roof plan (furnished)"),
                 ("roof_plan", "Roof plan"), ("front_elevation", "Front elevation"),
                 ("3d_view_front_left", "3D view - front left"), ("3d_view_front_right", "3D view - front right")):
        if k in b:
            return v
    m = re.search(r"_(ground|first|second|third)_floor_(plan|furnishing)", b)
    if m:
        return f"{m.group(1).title()} floor {'plan' if m.group(2) == 'plan' else 'furnished plan'}"
    return os.path.splitext(os.path.basename(path))[0]


def _font(n: int):
    """Arial on Windows, DejaVu on Linux servers, Pillow's scalable default otherwise."""
    from PIL import ImageFont
    for name in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, n)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=n)
    except TypeError:
        return ImageFont.load_default()


def _watermark(page, text: str):
    """Free plan: a light diagonal-free footer band on every page (the drawings stay readable)."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(page)
    w, h = page.size
    d.rectangle([0, h - 150, w, h - 95], fill="#FFF4D6")
    d.text((w // 2, h - 122), text, fill="#8A5A00", font=_font(40), anchor="mm")
    return page


def _page(img_path: str, title: str, project: str, size=(3508, 2480)):
    """A landscape A4 page (300 dpi) with a title bar and the picture fitted below it."""
    from PIL import Image, ImageDraw, ImageFont
    page = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(page)
    f_big, f_small = _font(64), _font(40)
    d.rectangle([0, 0, size[0], 150], fill="#14181C")
    d.text((80, 40), title.upper(), fill="#C6F35E", font=f_big)
    d.text((size[0] - 80, 55), project, fill="#E8ECEF", font=f_small, anchor="ra")
    im = Image.open(img_path).convert("RGB")
    box_w, box_h = size[0] - 160, size[1] - 150 - 160
    s = min(box_w / im.width, box_h / im.height)
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    page.paste(im, ((size[0] - im.width) // 2, 150 + 60 + (box_h - im.height) // 2))
    d.text((80, size[1] - 70), "ArchiCraft AI - design set, to be checked and stamped by a licensed architect and engineer before construction",
           fill="#6B7280", font=f_small)
    return page


def _cover(layout: Dict[str, Any], size=(3508, 2480)):
    from PIL import Image, ImageDraw, ImageFont
    page = Image.new("RGB", size, "#14181C")
    d = ImageDraw.Draw(page)
    f1, f2 = _font(110), _font(52)
    w, l = layout.get("plot_width_ft"), layout.get("plot_length_ft")
    rows = [
        str(layout.get("project_title") or "ArchiCraft AI design"),
        f"Plot {w:g} x {l:g} ft" if isinstance(w, (int, float)) and isinstance(l, (int, float)) else "",
        f"Authority: {layout.get('authority') or ''}   Storeys: {layout.get('storeys') or ''}   "
        f"Style: {layout.get('style') or ''}",
        f"Setbacks: front {layout.get('front_setback_ft')} ft, rear {layout.get('rear_setback_ft')} ft, "
        f"side {layout.get('side_setback_ft')} ft",
    ]
    d.text((200, 700), "DRAWING SET", fill="#C6F35E", font=f2)
    d.text((200, 800), rows[0], fill="#FFFFFF", font=f1)
    y = 1000
    for r in rows[1:]:
        if r:
            d.text((200, y), r, fill="#E8ECEF", font=f2)
            y += 90
    brief = str(layout.get("brief") or "")
    if brief:
        import textwrap
        for line in textwrap.wrap("Brief: " + brief, 95)[:6]:
            d.text((200, y + 60), line, fill="#8A949C", font=f2)
            y += 70
    return page


def _rules_page(layout: Dict[str, Any], size=(3508, 2480)):
    """Which society rules the design follows, with the source of every number (for cross-checking)."""
    from PIL import Image, ImageDraw, ImageFont
    from generation.rules_applied import report
    rep = layout.get("rules_applied") or report(layout)
    page = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(page)
    f_big, f_mid, f_small = _font(64), _font(44), _font(34)
    d.rectangle([0, 0, size[0], 150], fill="#14181C")
    d.text((80, 40), "RULES APPLIED", fill="#C6F35E", font=f_big)
    d.text((size[0] - 80, 55), f"{rep.get('authority', '')}  {rep.get('city', '')}", fill="#E8ECEF", font=f_mid, anchor="ra")
    y = 220
    cols = (80, 760, 1300, 1900, 2150)
    for x, h in zip(cols, ("Rule", "Required", "In this design", "Met", "Source")):
        d.text((x, y), h, fill="#111827", font=f_mid)
    y += 70
    d.line([(80, y), (size[0] - 80, y)], fill="#9CA3AF", width=3)
    y += 30
    import textwrap
    for it in rep.get("items") or []:
        req = it.get("required")
        req = f"{req:g} ft" if isinstance(req, (int, float)) else str(req)
        des = it.get("design")
        des = f"{des:g} ft" if isinstance(des, (int, float)) else str(des)
        met = "YES" if it.get("met") else ("NO" if it.get("met") is False else "-")
        d.text((cols[0], y), it.get("label", ""), fill="#111827", font=f_mid)
        d.text((cols[1], y), req, fill="#111827", font=f_mid)
        d.text((cols[2], y), des, fill="#111827", font=f_mid)
        d.text((cols[3], y), met, fill="#15803D" if met == "YES" else "#B91C1C", font=f_mid)
        src = (f"{it.get('rule_id', '')}  {it.get('document', '')}  clause {it.get('clause', '')}, p.{it.get('page', '')}"
               if it.get("rule_id") else "no rule in the data (engineering default)")
        lines = textwrap.wrap(src, 62) + [it.get("status_label", "")]
        if it.get("links", {}).get("official"):
            lines.append(it["links"]["official"])
        for i, ln in enumerate(lines[:5]):
            d.text((cols[4], y + i * 44), ln, fill="#374151" if i < len(lines) - 1 else "#2563EB", font=f_small)
        y += max(90, 44 * min(5, len(lines)) + 30)
        d.line([(80, y - 15), (size[0] - 80, y - 15)], fill="#E5E7EB", width=2)
    y += 20
    for ln in textwrap.wrap(rep.get("note", ""), 130) + [w for w in (rep.get("warnings") or [])][:2]:
        for sub in textwrap.wrap(ln, 140):
            d.text((80, y), sub, fill="#92400E", font=f_small)
            y += 46
    d.text((80, size[1] - 70), "Cross-check: admin console > Building Regulations (search the rule id), or open the "
           "official document link.", fill="#6B7280", font=f_small)
    return page


WATERMARK = "FREE PLAN PREVIEW - clean drawings come with Plot Pass or Homeowner Pro"


def export_pdf(proj_dir: str, layout: Dict[str, Any], out_path: str, watermark: bool = False) -> str:
    project = str(layout.get("project_title") or "")
    pics = _plan_images(proj_dir, False) + _plan_images(proj_dir, True) + \
        _pick(proj_dir, "*_front_elevation_2d*.png", "*_side_elevation_2d*.png", "*_3d_view_front_right.png",
              "*_3d_view_front_left.png")
    if not pics:
        raise ValueError("This design has no drawings yet.")

    def pages():
        yield _cover(layout)
        try:
            yield _rules_page(layout)
        except Exception as e:
            print(f"[export] rules page skipped: {e}")
        for p in pics:
            yield _page(p, _label(p), project)

    # one page in memory at a time: a sheet at 300 dpi is about 50 MB, and a whole set held together took the server down
    # when a few people downloaded at once
    for n, page in enumerate(pages()):
        if watermark:
            page = _watermark(page, WATERMARK)
        page.save(out_path, "PDF", resolution=300.0, append=n > 0)
        page.close()
    return out_path


_ONE_AT_A_TIME = threading.Lock()


def exported(make: Callable[[str], str], out_path: str) -> bytes:
    """Makes a file and gives its content. One export at a time in the whole server (they need a lot of memory and the drawing
    library is not made for threads), into a file of its own, so two downloads of one design never write over each other."""
    base, ext = os.path.splitext(out_path)
    tmp = f"{base}.{uuid.uuid4().hex[:8]}{ext}"
    with _ONE_AT_A_TIME:
        try:
            made = make(tmp)
            with open(made, "rb") as fh:
                data = fh.read()
            os.replace(made, out_path)
            return data
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
            gc.collect()


def export_png(proj_dir: str, layout: Dict[str, Any], out_path: str) -> str:
    """All floor plans (furnished when available) side by side on one sheet."""
    from PIL import Image
    pics = _plan_images(proj_dir, True) or _plan_images(proj_dir, False)
    if not pics:
        raise ValueError("This design has no drawings yet.")
    ims = [Image.open(p).convert("RGB") for p in pics]
    h = min(2400, max(i.height for i in ims))
    ims = [i.resize((max(1, int(i.width * h / i.height)), h), Image.LANCZOS) for i in ims]
    gap = 60
    sheet = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) + 1), h + 2 * gap), "white")
    x = gap
    for i in ims:
        sheet.paste(i, (x, gap))
        x += i.width + gap
    sheet.save(out_path, "PNG", optimize=True)
    return out_path


def export_svg(layout: Dict[str, Any], out_path: str) -> str:
    """Vector floor plans of every floor on one sheet."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from generation.drawing_model import DrawingModelGenerator
    from generation.drawing_renderer import render_drawing_model_to_axis
    floors = sorted(layout.get("floors") or [], key=lambda f: int(f.get("level", 0)))
    if not floors:
        raise ValueError("This design has no floors to export.")
    w = float(layout.get("plot_width_ft") or 35)
    l = float(layout.get("plot_length_ft") or 65)
    n = len(floors)
    fig, axes = plt.subplots(1, n, figsize=(max(8.0, (w + 14) * 0.2) * n, (l + 20) * 0.2))
    axes = [axes] if n == 1 else list(axes)
    for ax, fl in zip(axes, floors):
        dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx=int(fl.get("level", 0)), is_furnishing=True)
        render_drawing_model_to_axis(ax, dm, is_furnishing=True)
        ax.set_title(str(fl.get("label") or "").upper(), fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, format="svg", bbox_inches="tight")
    plt.close(fig)
    return out_path


# ------------------------------------------------------------------------------------------------ 3D (OBJ)
class _Obj:
    def __init__(self):
        self.v: List[Tuple[float, float, float]] = []
        self.groups: Dict[str, List[Tuple[int, ...]]] = {}

    def box(self, mat: str, x0, y0, x1, y1, z0, z1) -> None:
        if x1 - x0 < 1e-3 or y1 - y0 < 1e-3 or z1 - z0 < 1e-3:
            return
        b = len(self.v) + 1
        for z in (z0, z1):
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                # plan (x, y) in feet, z up -> OBJ metres, Y up, -Z = into the plot
                self.v.append((x * FT, z * FT, -y * FT))
        f = self.groups.setdefault(mat, [])
        f += [(b, b + 3, b + 2, b + 1), (b + 4, b + 5, b + 6, b + 7), (b, b + 1, b + 5, b + 4),
              (b + 1, b + 2, b + 6, b + 5), (b + 2, b + 3, b + 7, b + 6), (b + 3, b, b + 4, b + 7)]

    def prism(self, mat: str, pts, z0, z1) -> None:
        """An upright piece with any convex outline: slanted walls, corner slabs, panes set at an angle."""
        n = len(pts)
        if n < 3 or z1 - z0 < 1e-3:
            return
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, list(pts[1:]) + [pts[0]])) < 0:
            pts = list(reversed(pts))
        b = len(self.v) + 1
        for z in (z0, z1):
            self.v += [(x * FT, z * FT, -y * FT) for x, y in pts]
        f = self.groups.setdefault(mat, [])
        f += [tuple(b + i for i in reversed(range(n))), tuple(b + n + i for i in range(n))]
        f += [(b + i, b + (i + 1) % n, b + n + (i + 1) % n, b + n + i) for i in range(n)]

    def text(self, name: str) -> str:
        out = ["# ArchiCraft AI design - units metres, Y up", f"mtllib {name}.mtl", f"o {name}"]
        out += [f"v {x:.4f} {y:.4f} {z:.4f}" for x, y, z in self.v]
        for mat, faces in self.groups.items():
            out += [f"g {mat}", f"usemtl {mat}"] + ["f " + " ".join(str(i) for i in fc) for fc in faces]
        return "\n".join(out) + "\n"


MATERIALS = {"wall": (0.93, 0.91, 0.87, 1.0), "slab": (0.80, 0.80, 0.78, 1.0), "glass": (0.35, 0.50, 0.60, 0.45),
             "door": (0.36, 0.24, 0.16, 1.0), "stair": (0.72, 0.70, 0.66, 1.0), "plinth": (0.62, 0.60, 0.56, 1.0),
             "column": (0.85, 0.84, 0.80, 1.0), "parapet": (0.90, 0.88, 0.84, 1.0), "ground": (0.45, 0.60, 0.35, 1.0),
             "paving": (0.70, 0.68, 0.64, 1.0)}


def _mtl() -> str:
    out = []
    for m, (r, g, b, a) in MATERIALS.items():
        out += [f"newmtl {m}", f"Kd {r:.3f} {g:.3f} {b:.3f}", "Ka 0 0 0", "Ks 0.05 0.05 0.05", f"d {a:.2f}", "illum 2", ""]
    return "\n".join(out)


def _rects(poly, sloped: Optional[List] = None) -> List[Tuple[float, float, float, float]]:
    """Axis-aligned rectangles covering an (orthogonal) shapely polygon: vertical strips between the vertex xs."""
    from shapely.geometry import box as _box
    out = []
    if poly.is_empty:
        return out
    geoms = getattr(poly, "geoms", [poly])
    for g in geoms:
        if g.area <= 1e-6 or g.geom_type != "Polygon":
            continue
        xs = sorted({round(c[0], 4) for c in g.exterior.coords} |
                    {round(c[0], 4) for r in g.interiors for c in r.coords})
        miny, maxy = g.bounds[1] - 1, g.bounds[3] + 1
        for a, b in zip(xs, xs[1:]):
            if b - a < 1e-4:
                continue
            strip = g.intersection(_box(a, miny, b, maxy))
            for s in getattr(strip, "geoms", [strip]):
                if s.geom_type == "Polygon" and s.area > 1e-6:
                    x0, y0, x1, y1 = s.bounds
                    if abs(s.area - (x1 - x0) * (y1 - y0)) < 1e-3:
                        out.append((x0, y0, x1, y1))
                    elif sloped is not None:         # a piece of a slanted wall
                        sloped.append(list(s.exterior.coords)[:-1])
                    else:
                        out.append((x0, y0, x1, y1))
    return out


def _slab_of(op: Dict[str, Any], a: float, b: float) -> List[Tuple[float, float]]:
    """The piece of a slanted wall an opening takes, between the distances a and b across it."""
    (x0, y0), (x1, y1) = op["p0"], op["p1"]
    ln = math.hypot(x1 - x0, y1 - y0) or 1.0
    nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
    return [(x0 + nx * a, y0 + ny * a), (x1 + nx * a, y1 + ny * a), (x1 + nx * b, y1 + ny * b), (x0 + nx * b, y0 + ny * b)]


def build_obj(scene: Dict[str, Any], name: str = "design") -> Tuple[str, str]:
    from shapely.geometry import Polygon, box as _box
    from shapely.ops import unary_union
    o = _Obj()
    ops = scene.get("openings") or []
    for w in scene.get("walls") or []:
        lv, z0, h = w.get("level"), float(w.get("z0", 0)), float(w.get("h", 9))
        try:
            poly = Polygon(w["outer"], [hh for hh in (w.get("holes") or []) if len(hh) >= 3]).buffer(0)
        except Exception:
            continue
        mine = [op for op in ops if op.get("level") == lv]
        cuts = sorted({0.0, h} | {float(op.get("sill", 0)) for op in mine} | {float(op.get("head", 7)) for op in mine})
        cuts = [c for c in cuts if 0.0 <= c <= h]
        for a, b in zip(cuts, cuts[1:]):
            mid = (a + b) / 2.0
            holes = []
            for op in mine:
                if float(op.get("sill", 0)) <= mid <= float(op.get("head", 7)):
                    s, e, t0, t1 = float(op["s"]), float(op["e"]), float(op["t0"]), float(op["t1"])
                    if op.get("orient") == "d":
                        holes.append(Polygon(_slab_of(op, t0 - 0.05, t1 + 0.05)))
                        continue
                    rect = _box(s, t0 - 0.05, e, t1 + 0.05) if op.get("orient") == "h" else _box(t0 - 0.05, s, t1 + 0.05, e)
                    holes.append(rect)
            piece = poly.difference(unary_union(holes)) if holes else poly
            slanted: List = []
            for (x0, y0, x1, y1) in _rects(piece, slanted):
                o.box("wall", x0, y0, x1, y1, z0 + a, z0 + b)
            for pts in slanted:
                o.prism("wall", pts, z0 + a, z0 + b)
        for op in mine:   # glass panes and door leaves in the openings
            s, e, t0, t1 = float(op["s"]), float(op["e"]), float(op["t0"]), float(op["t1"])
            mid_t = (t0 + t1) / 2.0
            mat = "door" if op.get("kind") == "door" else "glass"
            th = 0.12 if mat == "glass" else 0.15
            zz0, zz1 = z0 + float(op.get("sill", 0)), z0 + float(op.get("head", 7))
            if mat == "door":
                continue    # doors drawn open: leave the opening clear
            if op.get("orient") == "d":
                o.prism(mat, _slab_of(op, mid_t - th / 2, mid_t + th / 2), zz0, zz1)
            elif op.get("orient") == "h":
                o.box(mat, s, mid_t - th / 2, e, mid_t + th / 2, zz0, zz1)
            else:
                o.box(mat, mid_t - th / 2, s, mid_t + th / 2, e, zz0, zz1)
    for sl in scene.get("slabs") or []:
        z, t = float(sl.get("z", 0)), float(sl.get("t", 0.5))
        if sl.get("poly"):
            o.prism("slab", sl["poly"], z - t, z)
            continue
        o.box("slab", float(sl["x0"]), float(sl["y0"]), float(sl["x1"]), float(sl["y1"]), z - t, z)
    for c in scene.get("columns") or []:
        hw = float(c.get("w", 1.0)) / 2
        o.box("column", c["x"] - hw, c["y"] - hw, c["x"] + hw, c["y"] + hw, float(c["z0"]), float(c["z1"]))
    for st in scene.get("stairs") or []:
        z0 = float(st.get("z0", 0))
        for s in st.get("steps") or []:
            if len(s) >= 5:
                o.box("stair", s[0], s[1], s[2], s[3], max(z0, s[4] - 0.6), s[4])
        ld = st.get("landing")
        if isinstance(ld, (list, tuple)) and len(ld) >= 5:
            o.box("stair", ld[0], ld[1], ld[2], ld[3], ld[4] - 0.5, ld[4])
    for pa in scene.get("parapets") or []:
        z0, h = float(pa.get("z0", 0)), float(pa.get("h", 3))
        pts = pa.get("line") or []
        mat = "glass" if pa.get("kind") == "railing" else "parapet"
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            t = 0.25
            o.box(mat, min(ax, bx) - t, min(ay, by) - t, max(ax, bx) + t, max(ay, by) + t, z0, z0 + h)
    for pl in scene.get("plinth") or []:
        try:
            for (x0, y0, x1, y1) in _rects(Polygon(pl).buffer(0)):
                o.box("plinth", x0, y0, x1, y1, 0.0, float((scene.get("heights") or {}).get("plinth", 1.5)))
        except Exception:
            pass
    for pb in scene.get("porch_base") or []:
        try:
            for (x0, y0, x1, y1) in _rects(Polygon(pb["poly"]).buffer(0)):
                o.box("paving", x0, y0, x1, y1, 0.0, float(pb.get("h", 0.5)))
        except Exception:
            pass
    plot = scene.get("plot") or {}
    if plot.get("w") and plot.get("l"):
        o.box("ground", 0.0, 0.0, float(plot["w"]), float(plot["l"]), -0.3, 0.0)
    return o.text(name), _mtl()


BLENDER_SCRIPT = '''# Open Blender, go to the Scripting tab, open this file and press Run Script.
# It imports {name}.obj (next to this script) and saves {name}.blend in the same folder.
import bpy, os
here = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else os.path.dirname(os.path.abspath(__file__))
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.wm.obj_import(filepath=os.path.join(here, "{name}.obj"), forward_axis="NEGATIVE_Z", up_axis="Y")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(here, "{name}.blend"))
print("Saved", os.path.join(here, "{name}.blend"))
'''


def export_obj_zip(scene: Dict[str, Any], out_path: str, name: str, with_blender_script: bool = False) -> str:
    obj, mtl = build_obj(scene, name)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{name}.obj", obj)
        z.writestr(f"{name}.mtl", mtl)
        z.writestr("README.txt", "3D model of the house (metres, Y up). Open the .obj in Blender (File > Import > "
                   "Wavefront), SketchUp, 3ds Max or an online OBJ viewer. Keep the .mtl next to the .obj.\n")
        if with_blender_script:
            z.writestr("make_blend.py", BLENDER_SCRIPT.format(name=name))
    return out_path


def scene_for(proj_dir: str, layout: Dict[str, Any]) -> Dict[str, Any]:
    files = sorted(glob.glob(os.path.join(proj_dir, "*_scene3d.json")))
    if files:
        with open(files[-1], "r", encoding="utf-8") as f:
            return json.load(f)
    from generation.scene3d import build_scene
    return build_scene(layout)
