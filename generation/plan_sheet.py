"""The technical drawing sheet (same renderer as the PNG/PDF CAD sheets) as a vector SVG for the screen.

Only the text is enlarged (screen_text) - the geometry, line weights, symbols and layout are exactly the
technical drawing. Also returns where every room sits on the SVG, so the browser can highlight/zoom rooms.
"""
from __future__ import annotations

import io
import re
import threading
from collections import OrderedDict
from typing import Any, Dict, List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

_LOCK = threading.Lock()          # matplotlib is not thread-safe
_CACHE: "OrderedDict[tuple, Dict[str, Any]]" = OrderedDict()
_CACHE_MAX = 24


def _enlarge_text(ax, screen_text: float) -> None:
    """Room names x screen_text; small notes (dimension chains, tags, scale bar) more, so nothing is tiny."""
    if screen_text == 1.0:
        return
    for t in ax.texts:
        fs = t.get_fontsize()
        k = screen_text * (1.6 if fs < 4.5 else 1.25 if fs < 6.0 else 1.0)
        t.set_fontsize(fs * k)
        for eff in t.get_path_effects() or []:
            gc = getattr(eff, "_gc", None)
            if isinstance(gc, dict) and "linewidth" in gc:
                gc["linewidth"] = gc["linewidth"] * min(k, 1.6)


def render_sheet(dm: Dict[str, Any], is_furnishing: bool = True, screen_text: float = 1.5) -> Dict[str, Any]:
    from generation.drawing_renderer import PAPER_WHITE, render_drawing_model_to_axis

    meta = dm.get("metadata", {})
    plot_w = float(meta.get("plot_w", 35.0))
    plot_l = float(meta.get("plot_l", 65.0))
    fig_w = max(11.0, min(17.0, (plot_w + 14.0) * 0.26))
    fig_h = max(13.0, min(20.0, (plot_l + 18.0) * 0.26))

    with _LOCK:
        fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=72)
        try:
            fig.patch.set_facecolor(PAPER_WHITE)
            ax.set_facecolor(PAPER_WHITE)
            render_drawing_model_to_axis(ax, dm, is_furnishing=is_furnishing)
            _enlarge_text(ax, screen_text)
            plt.tight_layout(pad=0.3)
            fig.canvas.draw()
            # no bbox_inches="tight": the page is exactly fig_w x fig_h inches, so the feet -> SVG mapping is known
            buf = io.StringIO()
            fig.savefig(buf, format="svg", facecolor=PAPER_WHITE, metadata={"Date": None})
            svg = buf.getvalue()
            W, H = fig_w * 72.0, fig_h * 72.0          # SVG user units are points
            to_disp = ax.transData.transform
            s = 72.0 / fig.dpi

            def pt(x: float, y: float) -> List[float]:
                dx, dy = to_disp((x, y))
                return [round(float(dx) * s, 2), round(float(H - dy * s), 2)]

            rooms = []
            for r in dm.get("rooms", []) or []:
                try:
                    x, y, w, l = (float(r[k]) for k in ("x_ft", "y_ft", "w_ft", "l_ft"))
                except (KeyError, TypeError, ValueError):
                    continue
                (x0, y1), (x1, y0) = pt(x, y), pt(x + w, y + l)
                rooms.append({"id": r.get("id"), "name": r.get("name"), "type": r.get("type"),
                              "w_ft": w, "l_ft": l, "area_sqft": round(w * l, 1),
                              "box": [x0, y0, round(x1 - x0, 2), round(y1 - y0, 2)]})
            p0, p1 = pt(0, 0), pt(plot_w, plot_l)
            ft = round((p1[0] - p0[0]) / plot_w, 4) if plot_w else None
        finally:
            plt.close(fig)

    svg = re.sub(r"<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!DOCTYPE[^>]*>\s*", "", svg)
    return {"svg": svg, "width": round(W, 2), "height": round(H, 2), "units_per_ft": ft,
            "plot_box": [p0[0], p1[1], round(p1[0] - p0[0], 2), round(p0[1] - p1[1], 2)], "rooms": rooms}


# ---------------------------------------------------------------- screen view
# The same drawing (same renderer, walls, symbols, hatches, dimension chains), cropped to the plot and its
# dimension chains, with the text sized in SCREEN pixels: the sheet is REF_H units tall, so at "fit page" on a
# canvas about REF_H px tall every label shows at the px size below - readable without zooming - and every room
# label is fitted to its room (shrink, wrap to two lines, then hide the size line) so nothing overflows a wall.
REF_H = 680.0
PX_NAME, PX_DIMS, PX_CHAIN, PX_TAG = 12.5, 10.5, 11.0, 6.8
MIN_NAME, MIN_DIMS = 8.5, 8.0


def _target_px(fs: float) -> float:
    if fs < 3.6:
        return PX_TAG            # stair numbers, door/window tags
    if fs < 4.6:
        return PX_CHAIN          # dimension chains, UP
    if fs < 6.5:
        return PX_DIMS           # room sizes
    return PX_NAME               # room names


def _stroke(t, px: float) -> None:
    for eff in t.get_path_effects() or []:
        gc = getattr(eff, "_gc", None)
        if isinstance(gc, dict) and "linewidth" in gc:
            gc["linewidth"] = max(2.0, px * 0.28)


def render_screen(dm: Dict[str, Any], is_furnishing: bool = True, text_k: float = 1.0) -> Dict[str, Any]:
    from generation.drawing_renderer import PAPER_WHITE, render_drawing_model_to_axis

    meta = dm.get("metadata", {})
    plot_w = float(meta.get("plot_w", 35.0))
    plot_l = float(meta.get("plot_l", 65.0))
    x0, x1 = -3.4, plot_w + 1.2           # left overall chain sits at -2.5 ft; grid bubbles (-4.5) stay out
    y0, y1 = -3.9, plot_l + 1.2           # bottom chains at -1.2 / -2.5 ft
    U = REF_H / (y1 - y0)                 # sheet units (= px at reference size) per foot
    W, H = (x1 - x0) * U, REF_H

    labels = dm.get("labels", []) or []
    rooms_by_id = {r.get("id"): r for r in dm.get("rooms", []) or []}

    with _LOCK:
        fig = plt.figure(figsize=(W / 72.0, H / 72.0), dpi=72)
        try:
            fig.patch.set_facecolor(PAPER_WHITE)
            ax = fig.add_axes([0, 0, 1, 1])
            ax.set_facecolor(PAPER_WHITE)
            render_drawing_model_to_axis(ax, dm, is_furnishing=is_furnishing)
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
            ax.set_aspect("auto")
            ax.set_axis_off()

            # drop what lies outside the crop (grid bubbles, north arrow, scale bar, title block)
            for t in list(ax.texts):
                tx, ty = t.get_position()
                if not (x0 - 0.01 <= tx <= x1 + 0.01 and y0 - 0.01 <= ty <= y1 + 0.01):
                    t.remove()
            # screen sizes
            for t in ax.texts:
                px = _target_px(t.get_fontsize()) * text_k
                t.set_fontsize(px)
                _stroke(t, px)

            # fit every room label to its room
            fig.canvas.draw()
            rend = fig.canvas.get_renderer()

            def wpx(t):
                return t.get_window_extent(rend).width if t.get_text() else 0.0

            def hpx(t):
                return t.get_window_extent(rend).height if t.get_text() else 0.0

            texts = list(ax.texts)
            for lbl in labels:
                room = rooms_by_id.get(lbl.get("room_id"))
                pos = lbl.get("pos") or [0, 0]
                name_t = next((t for t in texts if t.get_text() == lbl.get("name")
                               and abs(t.get_position()[0] - pos[0]) < 1.6 and abs(t.get_position()[1] - pos[1]) < 1.6),
                              None)
                dims_t = next((t for t in texts if lbl.get("dimensions") and t.get_text() == lbl.get("dimensions")
                               and abs(t.get_position()[0] - pos[0]) < 1.6 and abs(t.get_position()[1] - pos[1]) < 1.6),
                              None)
                if name_t is None:
                    continue
                rot = lbl.get("rotation", 0) or 0
                if room and not rot:
                    avail_w = float(room["w_ft"]) * U - 8
                    avail_h = float(room["l_ft"]) * U - 6
                else:                               # rotated strip labels (side passage): along the strip
                    avail_w, avail_h = 10 ** 6, 10 ** 6
                # name: shrink, then two lines, then shrink again
                while wpx(name_t) > avail_w and name_t.get_fontsize() > MIN_NAME * text_k:
                    name_t.set_fontsize(name_t.get_fontsize() - 0.5)
                if wpx(name_t) > avail_w and " " in name_t.get_text().strip():
                    words = name_t.get_text().split()
                    best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
                    name_t.set_text(" ".join(words[:best]) + "\n" + " ".join(words[best:]))
                    name_t.set_multialignment("center")
                    while wpx(name_t) > avail_w and name_t.get_fontsize() > 7.0:
                        name_t.set_fontsize(name_t.get_fontsize() - 0.5)
                if dims_t is not None:
                    while wpx(dims_t) > avail_w and dims_t.get_fontsize() > MIN_DIMS * text_k:
                        dims_t.set_fontsize(dims_t.get_fontsize() - 0.5)
                    if wpx(dims_t) > avail_w and " x " in dims_t.get_text():
                        dims_t.set_text(dims_t.get_text().replace(" x ", "\n× "))
                        dims_t.set_multialignment("center")
                    if wpx(dims_t) > avail_w or hpx(name_t) + hpx(dims_t) + 3 > avail_h:
                        dims_t.set_visible(False)         # still in the room list / tooltip
                        dims_t = None
                # stack name over size around the label point (no overlap at screen size)
                hn = hpx(name_t) / U
                if rot:
                    if dims_t is not None:
                        name_t.set_position((pos[0] - (wpx(name_t) / U) / 2 - 0.15, pos[1]))
                        dims_t.set_position((pos[0] + (wpx(dims_t) / U) / 2 + 0.15, pos[1]))
                    continue
                if dims_t is not None:
                    hd = hpx(dims_t) / U
                    gap = 1.5 / U
                    total = hn + gap + hd
                    name_t.set_position((pos[0], pos[1] + total / 2 - hn / 2))
                    dims_t.set_position((pos[0], pos[1] - total / 2 + hd / 2))
                else:
                    name_t.set_position((pos[0], pos[1]))

            buf = io.StringIO()
            fig.savefig(buf, format="svg", facecolor=PAPER_WHITE, metadata={"Date": None})
            svg = buf.getvalue()

            def pt(x: float, y: float) -> List[float]:
                return [round((x - x0) * U, 2), round(H - (y - y0) * U, 2)]

            rooms = []
            for r in dm.get("rooms", []) or []:
                try:
                    x, y, w, l = (float(r[k]) for k in ("x_ft", "y_ft", "w_ft", "l_ft"))
                except (KeyError, TypeError, ValueError):
                    continue
                (bx0, by1), (bx1, by0) = pt(x, y), pt(x + w, y + l)
                rooms.append({"id": r.get("id"), "name": r.get("name"), "type": r.get("type"),
                              "w_ft": w, "l_ft": l, "area_sqft": round(w * l, 1),
                              "box": [bx0, by0, round(bx1 - bx0, 2), round(by1 - by0, 2)]})
            p0, p1 = pt(0, 0), pt(plot_w, plot_l)
        finally:
            plt.close(fig)

    svg = re.sub(r"<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!DOCTYPE[^>]*>\s*", "", svg)
    return {"svg": svg, "width": round(W, 2), "height": round(H, 2), "units_per_ft": round(U, 4), "view": "screen",
            "reference_height_px": REF_H, "plot_box": [p0[0], p1[1], round(p1[0] - p0[0], 2), round(p0[1] - p1[1], 2)],
            "rooms": rooms}


def sheet_for(layout: Dict[str, Any], floor_idx: int, key: tuple, is_furnishing: bool = True,
              screen_text: float = 1.5, view: str = "screen") -> Dict[str, Any]:
    """Cached per (design, layout mtime, floor, furnishing, text size, view).
    view="screen": cropped, text sized for screens (default for the viewer); view="sheet": the full print sheet."""
    view = "sheet" if view == "sheet" else "screen"
    ck = key + (floor_idx, bool(is_furnishing), round(screen_text, 2), view)
    with _LOCK:
        if ck in _CACHE:
            _CACHE.move_to_end(ck)
            return _CACHE[ck]
    from generation.drawing_model import DrawingModelGenerator

    dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx, is_furnishing=is_furnishing)
    if view == "screen":
        out = render_screen(dm, is_furnishing=is_furnishing, text_k=screen_text / 1.5)
    else:
        out = render_sheet(dm, is_furnishing=is_furnishing, screen_text=screen_text)
        out["view"] = "sheet"
    fl = (layout.get("floors") or [{}])[floor_idx] if floor_idx < len(layout.get("floors") or []) else {}
    out["level"] = fl.get("level", floor_idx)
    out["label"] = fl.get("label") or (dm.get("metadata") or {}).get("floor_name")
    with _LOCK:
        _CACHE[ck] = out
        while len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)
    return out
