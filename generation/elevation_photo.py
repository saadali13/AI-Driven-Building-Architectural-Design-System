"""
generation/elevation_photo.py - the front elevation sheet: a true orthographic view of the 3D model, rendered with
real materials, sunlight and shadows (generation.render3d), set on a drawing sheet with level marks, dimensions, a
person and trees for scale.

The picture is made from the same solids as the 3D views and the walkthrough, so the three cannot disagree. The
house is shown without its boundary wall and gate (the street elevation in the DXF set shows those).
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

INK, SOFT, HAIR, PAPER = (33, 38, 43), (92, 99, 106), (176, 180, 184), (251, 250, 247)
_FONTS: Dict[Tuple[bool, int], Any] = {}


def _font(size: int, bold: bool = False):
    key = (bold, size)
    if key not in _FONTS:
        try:
            import matplotlib
            base = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
            _FONTS[key] = ImageFont.truetype(os.path.join(base, "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), size)
        except OSError:
            _FONTS[key] = ImageFont.load_default()
    return _FONTS[key]


def ft_in(v: float) -> str:
    n = int(round(abs(v) * 12))
    return f"{n // 12}'-{n % 12}\""


def _person(d: ImageDraw.ImageDraw, x: float, y: float, h: float) -> None:
    """A plain standing figure, h pixels tall, feet at (x, y): the scale of the house at a glance."""
    c = (58, 64, 70)
    r = h * 0.065
    d.ellipse([x - r, y - h, x + r, y - h + 2.1 * r], fill=c)
    d.rounded_rectangle([x - h * 0.115, y - h * 0.845, x + h * 0.115, y - h * 0.46], radius=h * 0.05, fill=c)
    for s in (-1, 1):
        d.line([(x + s * h * 0.05, y - h * 0.48), (x + s * h * 0.065, y)], fill=c, width=max(2, int(h * 0.075)))
        d.line([(x + s * h * 0.105, y - h * 0.80), (x + s * h * 0.14, y - h * 0.43)], fill=c, width=max(2, int(h * 0.045)))


def _segments(layout: Dict[str, Any], W: float) -> List[float]:
    """Widths along the street face: the plot edges, the house corners and the porch columns' line."""
    xs = {0.0, W}
    for f in (layout.get("floors") or [])[:1]:
        rooms = [r for r in f.get("rooms", []) if str(r.get("category")) not in
                 ("outdoor", "lawn", "open", "void", "ots", "pool", "garden")]
        if rooms:
            y_front = min(float(r["y_ft"]) for r in rooms)
            for r in rooms:
                if float(r["y_ft"]) < y_front + 14.0 and str(r.get("category")) in ("porch", "drawing", "bedroom", "lounge",
                                                                                    "dining", "shop", "study"):
                    xs.add(round(float(r["x_ft"]), 2))
                    xs.add(round(float(r["x_ft"]) + float(r["w_ft"]), 2))
    out: List[float] = []
    for x in sorted(xs):
        if not out or x - out[-1] >= 2.5:
            out.append(x)
        elif x == W:
            out[-1] = W
    return out


def render(layout: Dict[str, Any], out_path: str, spec: Optional[Dict[str, Any]] = None, title: str = "FRONT ELEVATION", width_label: str = "PLOT WIDTH", px_width: int = 2400,
           style_name: str = "", face: str = "front") -> str:
    """face "front" is the street; "left" / "right" the link road of a corner plot (the same model, seen from there)."""
    from generation.render3d import _prepare, render_view
    prep = _prepare(layout, spec, layout.get("style"), elevation=True,
                    sun=None if face != "right" else (0.70, -0.45, 0.72))
    m = prep["m"]
    W = float(m["W"] if face == "front" else m["L"])
    top_z = max(s["z1"] for s in m["solids"] if s["role"] not in ("tree", "tree_trunk"))
    # sheet window, in feet
    left, right, sky = 17.0, 12.0, 5.0
    ppf = px_width / (W + left + right)
    view = (-9.0, W + 9.0, 0.0, top_z + sky)
    vw, vh = int(round((view[1] - view[0]) * ppf)), int(round((view[3] - view[2]) * ppf))
    pic = render_view(layout, "", front=spec, size=(vw, vh), ss=1.35, _prep=prep, elev=view, elev_face=face)
    below = int(11.5 * ppf) if ppf * 11.5 < 760 else 760
    margin = int(1.2 * ppf)
    H_px = margin + vh + below
    sheet = Image.new("RGB", (px_width, H_px), PAPER)
    ox, oy = int((left - 9.0) * ppf), margin
    # soft edges: the sky fades into the paper instead of ending in a hard box
    mask = Image.new("L", (vw, vh), 255)
    md = ImageDraw.Draw(mask)
    fade = int(3.2 * ppf)
    for i in range(fade):
        a = int(255 * (i / fade) ** 1.4)
        md.line([(i, 0), (i, vh)], fill=a)
        md.line([(vw - 1 - i, 0), (vw - 1 - i, vh)], fill=a)
    top_mask = Image.new("L", (vw, vh), 255)
    td = ImageDraw.Draw(top_mask)
    for i in range(int(3.5 * ppf)):
        td.line([(0, i), (vw, i)], fill=int(255 * (i / (3.5 * ppf)) ** 1.2))
    from PIL import ImageChops
    sheet.paste(pic, (ox, oy), ImageChops.multiply(mask, top_mask))
    d = ImageDraw.Draw(sheet)

    def X(ft):
        return ox + (ft - view[0]) * ppf

    def Z(ft):
        return oy + vh - ft * ppf

    lw = max(2, int(ppf * 0.045))
    fs = max(20, min(34, int(px_width / 88)))
    # ground: section line, earth hatch
    gy = Z(0.0)
    d.rectangle([X(-9.0), gy, X(W + 9.0), gy + 0.42 * ppf], fill=(120, 118, 112))
    d.line([(X(-10.0), gy), (X(W + 10.0), gy)], fill=INK, width=lw * 2)
    x = X(-9.0)
    while x < X(W + 9.0):
        d.line([(x, gy + 0.95 * ppf), (x + 0.55 * ppf, gy + 0.42 * ppf)], fill=HAIR, width=max(1, lw // 2))
        x += 0.8 * ppf
    _person(d, X(-2.6), gy, 5.75 * ppf)

    # levels
    H = m["base"]
    names = ["GROUND FLOOR", "FIRST FLOOR", "SECOND FLOOR", "THIRD FLOOR", "FOURTH FLOOR"]
    levels = [(0.0, "ROAD LEVEL")] + [(z, names[i] if i < len(names) else f"LEVEL {i}") for i, z in enumerate(H)]
    levels.append((m["top"], "ROOF"))
    if m.get("has_mumty"):
        mz = [s["z1"] for s in m["solids"] if s["role"] == "mumty"]
        if mz:
            levels.append((max(mz), "MUMTY TOP"))
    xr = X(-9.0) - 0.4 * ppf
    last = None
    for z, nm in levels:
        y = Z(z)
        d.line([(xr - 0.9 * ppf, y), (X(-7.8), y)], fill=HAIR, width=max(1, lw // 2))
        t = 0.3 * ppf
        d.polygon([(xr, y), (xr - t, y - t), (xr + t, y - t)], fill=INK)
        ty = y - fs * 1.62
        if last is not None and last - y < fs * 2.3:
            ty = last - fs * 4.0 if last - y > fs * 1.2 else y - fs * 1.62 - (fs * 2.4 - (last - y))
        last = min(y, ty + fs * 1.62)
        lab = f"+{ft_in(z)}" if z > 0.01 else "±0'-0\""
        d.text((xr - 0.6 * ppf, ty - fs * 0.28), nm, font=_font(int(fs * 0.72)), fill=SOFT, anchor="rs")
        d.text((xr - 0.6 * ppf, ty + fs * 0.85), lab, font=_font(fs, True), fill=INK, anchor="rs")

    # overall height on the right
    xh = X(W + 9.0) + 0.6 * ppf
    top_h = max(s["z1"] for s in m["solids"] if s["role"] in ("mumty", "cap", "parapet", "wall"))
    d.line([(xh, Z(0)), (xh, Z(top_h))], fill=SOFT, width=max(1, lw // 2))
    for z in (0.0, top_h):
        d.line([(xh - 0.35 * ppf, Z(z) + 0.35 * ppf), (xh + 0.35 * ppf, Z(z) - 0.35 * ppf)], fill=INK, width=lw)
    txt = Image.new("RGBA", (int(12 * ppf), int(fs * 1.6)), (0, 0, 0, 0))
    ImageDraw.Draw(txt).text((6 * ppf, fs * 0.8), f"{ft_in(top_h)}", font=_font(fs, True), fill=INK, anchor="mm")
    txt = txt.rotate(90, expand=True)
    sheet.paste(txt, (int(xh + 0.2 * ppf), int((Z(0) + Z(top_h)) / 2 - txt.height / 2)), txt)

    # width chain under the ground line
    yd = gy + 2.2 * ppf
    xs = _segments(layout, W) if face == "front" else [0.0, W]
    rows = [(yd, xs), (yd + 1.5 * ppf, [0.0, W])] if len(xs) > 2 else [(yd, [0.0, W])]
    for yy, pts in rows:
        d.line([(X(pts[0]), yy), (X(pts[-1]), yy)], fill=SOFT, width=max(1, lw // 2))
        for p in pts:
            d.line([(X(p), yy - 0.5 * ppf), (X(p), yy + 0.25 * ppf)], fill=HAIR, width=max(1, lw // 2))
            d.line([(X(p) - 0.28 * ppf, yy + 0.28 * ppf), (X(p) + 0.28 * ppf, yy - 0.28 * ppf)], fill=INK, width=lw)
        for a, b in zip(pts, pts[1:]):
            overall = b - a >= W - 0.01
            lab = f"{width_label} {ft_in(b - a)}" if overall else ft_in(b - a)
            f_ = _font(int(fs * (0.9 if overall else 0.8)), overall)
            if d.textlength(lab, font=f_) < (b - a) * ppf - 8:
                d.text(((X(a) + X(b)) / 2, yy - 0.22 * ppf), lab, font=f_, fill=INK, anchor="ms")

    # title
    yt = rows[-1][0] + 2.0 * ppf
    cx = (X(0) + X(W)) / 2
    f_t = _font(int(fs * 1.45), True)
    d.text((cx, yt), title, font=f_t, fill=INK, anchor="mt")
    tw = d.textlength(title, font=f_t)
    d.line([(cx - tw / 2, yt + fs * 1.95), (cx + tw / 2, yt + fs * 1.95)], fill=INK, width=lw)
    st = int(m.get("storeys") or 1)
    sub = " · ".join(t_ for t_ in (style_name, f"{st} storey" + ("s" if st > 1 else ""), "from the same model as the floor plans") if t_)
    d.text((cx, yt + fs * 2.45), sub, font=_font(int(fs * 0.8)), fill=SOFT, anchor="mt")
    bottom = min(H_px, int(yt + fs * 4.6))
    sheet = sheet.crop((0, 0, px_width, bottom))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    sheet.save(out_path)
    return out_path
