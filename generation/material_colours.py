"""Real building-material colours for the drawings and 3D views.

The style recipes name colours from a web palette (amber #B45309, red #991B1B, navy #0F172A ...). Those are screen
colours: painted on a whole wall they look like plastic. This module maps each one to the material it stands for
(teak, clay tile, fair-faced brick, charcoal aluminium, off-white plaster ...). The recipes themselves are not
changed; the painters call natural() / natural_deep() just before they draw.

frontend-v2/src/components/architectural/materialColours.ts holds the same table for the browser 3D viewer.
"""
from __future__ import annotations

import colorsys
import copy
import dataclasses
from typing import Any

NATURAL = {
    # timber
    "#B45309": "#9A6A43", "#D97706": "#B5895C", "#92400E": "#7F5838", "#78350F": "#6B4A33", "#451A03": "#403026",
    "#F59E0B": "#C7A474", "#7C2D12": "#6F4636",
    # clay tile / brick / sandstone
    "#C2410C": "#A4593D", "#EA580C": "#B26A4A", "#9A3412": "#8E4E38", "#B4532A": "#A25A3E", "#991B1B": "#945A47",
    "#B91C1C": "#9D5F4B", "#7F1D1D": "#824E3F", "#9A3F25": "#955643", "#450A0A": "#4C332C",
    # plaster and limewash
    "#FEF3C7": "#EEE5D3", "#FDE68A": "#EADFC8", "#FEF9C3": "#F0E9DB", "#FEF08A": "#EEE5D2", "#F5D894": "#EEE4D0", "#FFFBEB": "#F3EDE1",
    "#E8CCC2": "#DCD0C4", "#FAF5FF": "#F2EFE9", "#F3E8FF": "#E9E4DB", "#F8FAFC": "#F4F3EF", "#FFFFFF": "#F7F6F2", "#F1F5F9": "#EBEBE7",
    "#E2E8F0": "#DCDCD8", "#CBD5E1": "#C8C9C6",
    # aluminium, steel, slate
    "#0F172A": "#26292D", "#111827": "#27292C", "#1E293B": "#363B40", "#1F2937": "#34383C", "#334155": "#4B5055",
    "#374151": "#4A4E52", "#64748B": "#7A7E80", "#94A3B8": "#9CA0A0",
    "#9CA3AF": "#A39E94", "#78716C": "#857C72", "#8B5A2B": "#7C5B40",
    # glass
    "#BAE6FD": "#A9C2CC", "#93C5FD": "#9DB9C6", "#BFDBFE": "#A9C0CB", "#E0F2FE": "#C3D3D9", "#CFFAFE": "#B9D0D4",
    # accents that must stay recognisable (Multan tile blue, warm lamps)
    "#0369A1": "#3E6A86", "#1D4ED8": "#40618F", "#1E40AF": "#3B5880", "#1E3A8A": "#364F74", "#FCD34D": "#F3D796",
}


def natural(c: Any) -> Any:
    """Material colour for a hex colour; anything that is not '#RRGGBB' is returned unchanged."""
    if not (isinstance(c, str) and len(c) == 7 and c[0] == "#"):
        return c
    hit = NATURAL.get(c.upper())
    if hit:
        return hit
    try:
        r, g, b = (int(c[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    except ValueError:
        return c
    h, light, s = colorsys.rgb_to_hls(r, g, b)
    chroma = max(r, g, b) - min(r, g, b)
    if light > 0.72 and chroma > 0.10 and 0.08 < h < 0.20:      # pale yellow wash -> cream limewash
        r, g, b = colorsys.hls_to_rgb(0.105, light, s * 0.095 / chroma)
        return "#" + "".join(f"{int(round(max(0.0, min(1.0, v)) * 255)):02X}" for v in (r, g, b))
    if light > 0.55 and chroma > 0.17 and 0.08 < h < 0.20:      # ochre on a wall -> sand render
        r, g, b = colorsys.hls_to_rgb(0.105, light, s * 0.16 / chroma)
        return "#" + "".join(f"{int(round(max(0.0, min(1.0, v)) * 255)):02X}" for v in (r, g, b))
    if chroma <= 0.34:                 # already a believable material colour
        return c
    r, g, b = colorsys.hls_to_rgb(h, light, s * 0.34 / chroma)
    return "#" + "".join(f"{int(round(max(0.0, min(1.0, v)) * 255)):02X}" for v in (r, g, b))


def natural_deep(obj: Any) -> Any:
    """A copy of a recipe / front spec (dataclass, dict, list ...) with every colour replaced by natural()."""
    if isinstance(obj, str):
        return natural(obj)
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        out = copy.copy(obj)
        for f in dataclasses.fields(obj):
            object.__setattr__(out, f.name, natural_deep(getattr(obj, f.name)))
        return out
    if isinstance(obj, dict):
        return {k: natural_deep(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return type(obj)(natural_deep(v) for v in obj)
    return obj


def _blend(c: Any, target, keep: float) -> str:
    v = natural(c) if isinstance(c, str) else None
    if not (isinstance(v, str) and len(v) == 7):
        v = "#A06040"
    rgb = [int(v[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(round(a * keep + b * (1 - keep))):02X}" for a, b in zip(rgb, target))


def clay(c: Any) -> str:
    """Fired-clay red for roof tiles, keeping a little of the style's own shade."""
    return _blend(c, (158, 90, 64), 0.3)


def brick(c: Any) -> str:
    """Fair-faced brick, whatever amber or red the style names."""
    return _blend(c, (166, 102, 80), 0.35)
