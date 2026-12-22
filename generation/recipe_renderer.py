"""
generation/recipe_renderer.py: High-Fidelity 2D Elevation & 3D Massing Renderer for Style Recipes.
===================================================================================================
Renders the 14 Canonical Style Recipes from FacadeSpec into:
1. 2D Architectural Front Elevations (PNG & SVG) with exact materials, colors, and signature elements.
2. 3D Axonometric Massing Views (PNG) matching Three.js live nodes.
3. Side-by-side presentation composites (Elevation | 3D View).
4. Full 14-recipe Gallery Contact Sheet.
"""

from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Tuple
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import (
    Circle,
    Polygon as MplPolygon,
    Rectangle,
    Wedge,
)
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from generation.facade_spec import FacadeSpec, FacadeElement
from generation.style_recipes import (
    StyleRecipe,
    get_recipe,
    list_all_recipes,
    STYLE_RECIPES,
    normalize_style_key,
)
from generation.massing_render import (
    build_massing,
    level_heights,
    _rect,
    _ft_in,
    PAPER,
    INK,
    INK_MID,
    INK_LIGHT,
)


def render_recipe_elevation(
    layout: Dict[str, Any],
    project_id: str,
    recipe_key: str,
    out_dir: str,
    dpi: int = 200,
) -> str:
    """Renders high-precision 2D architectural front elevation from FacadeSpec."""
    os.makedirs(out_dir, exist_ok=True)
    norm_key = normalize_style_key(recipe_key)
    # Elevation projected from the checked floor plans; ARCHAI_ELEVATION=legacy keeps the FacadeSpec drawing.
    if os.environ.get("ARCHAI_ELEVATION", "plan").lower() != "legacy":
        try:
            from generation.plan_elevation import render_plan_elevation
            fpath = os.path.join(out_dir, f"{project_id}_{norm_key}_elevation.png")
            render_plan_elevation(layout, fpath, norm_key if norm_key in STYLE_RECIPES else recipe_key, dpi=dpi)
            return fpath
        except Exception as exc:
            print(f"[plan_elevation] fallback to legacy recipe elevation: {exc}")
    rec = STYLE_RECIPES[norm_key]
    spec = FacadeSpec.from_layout(layout, style=rec.style, sub_style=rec.sub_style, project_id=project_id)

    W = spec.plot_width
    storeys = spec.storeys
    total = spec.heights.get_mumty_top_z(storeys) + 1.0
    extra_top = 4.0 if rec.parapet_roof.type in ("chhatri", "tiled_canopy", "sloped_tile") else 2.0

    fig_w = max(13.5, (W + 16.0) * 0.30)
    fig_h = max(10.5, (total + extra_top + 8.0) * 0.30)
    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=dpi)

    bg_color = "#FAFAF9"
    fig.patch.set_facecolor(bg_color)
    ax.set_facecolor(bg_color)

    scale = max(0.75, min(1.25, 35.0 / max(W, total)))
    lw_h, lw_m, lw_l = 2.2 * scale, 1.3 * scale, 0.7 * scale
    frame_col = spec.palette.frame_color

    # Sky wash
    ax.add_patch(Rectangle((-3.5, 0.0), W + 7.0, total + extra_top + 2.0,
                           facecolor="#F1F5F9", edgecolor="none", zorder=0.5))

    # Ground road line
    ax.plot([-3.5, W + 4.5], [0, 0], color=frame_col, linewidth=lw_h * 1.5, zorder=30)
    ax.add_patch(Rectangle((-3.5, -1.2), W + 8.0, 1.2, facecolor="#E2E8F0", edgecolor="none", zorder=1))

    # Render concrete facade elements in depth order
    # Sort: large solid elements first (plinth, wall, slab), then openings, then signature feature overlays
    type_priority = {
        "plinth": 2,
        "wall": 3,
        "slab": 4,
        "cantilever_slab": 5,
        "floating_cantilever_slab": 5,
        "opening": 6,
        "opening_frame": 7,
        "arched_transom": 8,
        "column": 9,
        "fluted_tuscan_columns": 9,
        "double_height_fluted_columns": 9,
        "round_stucco_columns": 9,
        "tapered_round_columns": 9,
        "square_panelled_columns": 9,
        "corbelled_brick_piers": 9,
        "railing": 10,
        "frameless_glass_railing": 10,
        "frameless_glass_balustrade": 10,
        "bronze_glass_railing": 10,
        "wrought_iron_curved_grille": 10,
        "steel_rod_railing": 10,
        "stone_baluster_railing": 10,
        "colonial_cross_brace_railing": 10,
        "parapet": 11,
        "dentil_cornice": 11,
        "terracotta_mission_eaves": 11,
        "barrel_tile_roof": 11,
        "roman_tile_eaves_coping": 11,
        "stepped_parapet_crown": 11,
        "stepped_coping_crown": 11,
        "vernacular_sloped_tile_eaves": 11,
        "timber_soffit_fascia": 11,
        "monolithic_coping": 11,
        "boundary_wall": 25,
        "main_gate": 26,
    }

    elements_sorted = sorted(spec.facade_elements, key=lambda el: type_priority.get(el.element_type, 15))

    for el in elements_sorted:
        x, z = el.x0, el.z0
        w = el.x1 - el.x0
        h = el.z1 - el.z0
        base_zo = type_priority.get(el.element_type, 15)

        # Skip drawing boundary wall directly in front of main building so full elevation remains visible
        if el.element_type == "boundary_wall":
            # Draw boundary wall lightly at the bottom corners
            ax.add_patch(Rectangle((0.0, 0.0), el.x1, min(h, 4.5), facecolor=el.color,
                                   edgecolor=frame_col, linewidth=lw_m, alpha=0.35, zorder=base_zo))
            continue
        elif el.element_type == "main_gate":
            # Architectural Boundary Gate with Piers and Infill Pickets
            pier_w = 1.2
            # Left Pier
            ax.add_patch(Rectangle((x, z), pier_w, h + 0.6, facecolor=spec.palette.wall_accent,
                                   edgecolor=frame_col, linewidth=lw_m, zorder=base_zo))
            ax.add_patch(Rectangle((x - 0.15, z + h + 0.6), pier_w + 0.3, 0.3, facecolor=frame_col,
                                   edgecolor=frame_col, linewidth=lw_h, zorder=base_zo + 0.1))
            # Right Pier
            ax.add_patch(Rectangle((x + w - pier_w, z), pier_w, h + 0.6, facecolor=spec.palette.wall_accent,
                                   edgecolor=frame_col, linewidth=lw_m, zorder=base_zo))
            ax.add_patch(Rectangle((x + w - pier_w - 0.15, z + h + 0.6), pier_w + 0.3, 0.3, facecolor=frame_col,
                                   edgecolor=frame_col, linewidth=lw_h, zorder=base_zo + 0.1))
            # Metal gate panels
            gate_w = w - 2 * pier_w - 0.4
            gx0 = x + pier_w + 0.2
            ax.add_patch(Rectangle((gx0, z), gate_w, h, facecolor=spec.palette.gate_color, edgecolor=frame_col,
                                   linewidth=lw_h, alpha=0.90, zorder=base_zo))
            # Horizontal gate accent rails
            for gy in np.linspace(z + 0.8, z + h - 0.8, 5):
                ax.plot([gx0, gx0 + gate_w], [gy, gy], color="#94A3B8", linewidth=lw_m * 0.9, zorder=base_zo + 0.1)
            continue

        # Render custom geometry per architectural element type
        if el.element_type == "pediment_portico":
            pts = [[x, z], [x + w, z], [x + w / 2.0, z + h]]
            ax.add_patch(MplPolygon(pts, closed=True, facecolor=el.color, edgecolor=frame_col, linewidth=lw_h, zorder=base_zo))
        elif el.element_type == "rooftop_chhatri_pavilion":
            # Kiosk with pillars and dome
            ax.add_patch(Rectangle((x, z), 0.45, h * 0.55, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, zorder=base_zo))
            ax.add_patch(Rectangle((x + w - 0.45, z), 0.45, h * 0.55, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, zorder=base_zo))
            # Domed roof
            dome_pts = [[x - 0.3, z + h * 0.55], [x + w + 0.3, z + h * 0.55], [x + w / 2.0, z + h]]
            ax.add_patch(MplPolygon(dome_pts, closed=True, facecolor=el.color, edgecolor=frame_col, linewidth=lw_h, zorder=base_zo + 0.1))
        elif el.element_type in ("semicircular_arched_loggia", "arched_colonnade_loggia"):
            # Header rectangular panel
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=lw_h, zorder=base_zo))
            # Semicircular open arch head inside opening (width = opening width, never full circle overlapping porch)
            arch_r = min(w / 2.0, h)
            ax.add_patch(Wedge((x + w / 2.0, z), arch_r, 0, 180, facecolor=bg_color, edgecolor=frame_col, linewidth=lw_m, zorder=base_zo + 0.1))
        elif el.element_type == "arched_transom" or el.role == "arch":
            # Semicircular arch head sitting on top of opening (same width)
            arch_r = w / 2.0
            ax.add_patch(Wedge((x + w / 2.0, z), arch_r, 0, 180, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, zorder=base_zo + 0.2))
            for ang in (45, 90, 135):
                rad = math.radians(ang)
                ax.plot([x + w / 2.0, x + w / 2.0 + arch_r * math.cos(rad)],
                        [z, z + arch_r * math.sin(rad)], color=frame_col, linewidth=lw_l * 0.8, zorder=base_zo + 0.3)
        elif el.element_type == "cusped_multifoil_arches":
            pts = [[x, z], [x + w, z], [x + w * 0.8, z + h * 0.7], [x + w / 2.0, z + h], [x + w * 0.2, z + h * 0.7]]
            ax.add_patch(MplPolygon(pts, closed=True, facecolor=el.color, edgecolor=frame_col, linewidth=lw_h, zorder=base_zo))
        elif el.element_type == "geometric_jaali_screen":
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, hatch="++", zorder=base_zo))
        elif el.element_type in ("vertical_timber_louvers", "vertical_teak_screens"):
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, hatch="||", zorder=base_zo))
        elif el.element_type == "exposed_brick_jali_lattice":
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, hatch="xx", zorder=base_zo))
        elif el.element_type == "stone_baluster_railing":
            ax.add_patch(Rectangle((x, z + h - 0.35), w, 0.35, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, zorder=base_zo))
            ax.add_patch(Rectangle((x, z), w, 0.35, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, zorder=base_zo))
            for bx in np.arange(x + 0.5, x + w - 0.4, 0.75):
                ax.add_patch(Rectangle((bx, z + 0.35), 0.28, h - 0.7, facecolor=el.color, edgecolor=frame_col, linewidth=lw_l, zorder=base_zo + 0.1))
        elif el.element_type == "colonial_cross_brace_railing":
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=lw_m, hatch="X", zorder=base_zo))
        elif el.element_type == "dentil_cornice":
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=lw_h, zorder=base_zo))
            for dx in np.arange(x + 0.4, x + w - 0.4, 0.8):
                ax.add_patch(Rectangle((dx, z + 0.2), 0.35, 0.45, facecolor=frame_col, edgecolor=frame_col, zorder=base_zo + 0.1))
        # Projecting Box Frame / Cantilever Drop Shadow
        if el.element_type in ("cantilever_slab", "floating_cantilever_slab", "opening_frame") or "box" in el.element_type:
            ax.add_patch(Rectangle((x + 0.35, z - 0.45), w, 0.45, facecolor="#000000", edgecolor="none", alpha=0.18, zorder=base_zo - 0.2))

        if el.element_type == "plinth":
            # Rusticated Plinth Datum Band
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=lw_h, zorder=base_zo))
            ax.plot([x, x + w], [z + h / 2.0, z + h / 2.0], color=frame_col, linewidth=lw_l * 0.9, zorder=base_zo + 0.1)
            for sx in np.arange(x + 3.0, x + w - 1.0, 3.0):
                ax.plot([sx, sx], [z, z + h], color=frame_col, linewidth=lw_l * 0.8, zorder=base_zo + 0.1)
        elif getattr(el, "material", "") in ("stone", "travertine") or "stone" in el.element_type:
            # Ashlar Stone Course Lines
            edge_w = lw_h if el.signature else (lw_m if el.element_type in ("wall", "slab", "parapet") else lw_l)
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=edge_w, zorder=base_zo))
            for sy in np.arange(z + 1.2, z + h - 0.5, 1.2):
                ax.plot([x, x + w], [sy, sy], color=frame_col, linewidth=lw_l * 0.7, alpha=0.6, zorder=base_zo + 0.05)
        elif getattr(el, "material", "") == "brick" or "brick" in el.element_type:
            # Brick Course Lines
            edge_w = lw_h if el.signature else (lw_m if el.element_type in ("wall", "slab", "parapet") else lw_l)
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=edge_w, zorder=base_zo))
            for by in np.arange(z + 0.5, z + h - 0.2, 0.5):
                ax.plot([x, x + w], [by, by], color=frame_col, linewidth=lw_l * 0.6, alpha=0.5, zorder=base_zo + 0.05)
        elif getattr(el, "material", "") in ("wood", "timber") or "timber" in el.element_type:
            # Timber Slat Louver Lines
            edge_w = lw_h if el.signature else (lw_m if el.element_type in ("wall", "slab", "parapet") else lw_l)
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=edge_w, zorder=base_zo))
            for wy in np.arange(z + 0.4, z + h - 0.2, 0.4):
                ax.plot([x, x + w], [wy, wy], color=frame_col, linewidth=lw_l * 0.8, alpha=0.7, zorder=base_zo + 0.05)
        else:
            # Standard solid rectangular element
            edge_w = lw_h if el.signature else (lw_m if el.element_type in ("wall", "slab", "parapet") else lw_l)
            ax.add_patch(Rectangle((x, z), w, h, facecolor=el.color, edgecolor=frame_col, linewidth=edge_w, zorder=base_zo))

    # Datum levels
    def datum(z, label):
        ax.plot([-4.2, W + 1.2], [z, z], color=INK_LIGHT, linewidth=lw_l * 0.75, linestyle=(0, (6, 4)), zorder=2)
        ax.add_patch(MplPolygon([[-1.4, z], [-2.1, z + 0.55], [-2.1, z - 0.55]], closed=True, facecolor=frame_col,
                                edgecolor=frame_col, zorder=31))
        txt = f"{label}  (+{_ft_in(z)})" if z > 0 else f"{label}  (±0'-0\")"
        ax.text(-2.4, z, txt, ha="right", va="center", fontsize=max(5.5, 6.8 * scale), fontweight="bold", color=frame_col,
                zorder=32)

    ordinal = ["GROUND", "FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH"]
    datum(0.0, "ROAD LVL")
    for i in range(storeys):
        z_fl = spec.heights.get_floor_base_z(i)
        datum(z_fl, "PLINTH / GROUND FFL" if i == 0 else f"{ordinal[i] if i < len(ordinal) else f'LEVEL {i}'} FLOOR FFL")
    roof_z = spec.heights.get_roof_slab_z(storeys)
    datum(roof_z, "ROOF SLAB LVL")
    datum(spec.heights.get_parapet_top_z(storeys), "PARAPET TOP")

    # Overall height (right) and width (bottom)
    dx = W + 2.8
    ax.plot([dx, dx], [0, total], color=frame_col, linewidth=lw_l, zorder=12)
    for py in (0, total):
        ax.plot([dx - 0.4, dx + 0.4], [py - 0.4, py + 0.4], color=frame_col, linewidth=lw_m, zorder=13)
    ax.text(dx + 0.9, total / 2.0, f"TOTAL HEIGHT: {_ft_in(total)}", ha="center", va="center", rotation=90,
            fontsize=max(6.0, 7.5 * scale), fontweight="bold", color=frame_col)

    dy = -2.2
    ax.plot([0, W], [dy, dy], color=frame_col, linewidth=lw_l, zorder=12)
    for px in (0, W):
        ax.plot([px - 0.4, px + 0.4], [dy - 0.4, dy + 0.4], color=frame_col, linewidth=lw_m, zorder=13)
    ax.text(W / 2.0, dy - 0.5, f"OVERALL PLOT WIDTH: {_ft_in(W)}", ha="center", va="top", fontsize=max(6.0, 7.5 * scale),
            fontweight="bold", color=frame_col)

    # Title block
    ax.text(W / 2.0, -4.5,
            f"FRONT ELEVATION   |   {rec.name.upper()}   |   STYLE: {rec.style.upper()} / {rec.sub_style.upper()}   |   SCALE: 1/8\" = 1'-0\"",
            ha="center", va="top", fontsize=max(7.0, 9.0 * scale), fontweight="bold", color=frame_col)

    ax.set_xlim(-13.5, W + 6.5)
    ax.set_ylim(-6.6, total + extra_top + 2.5)
    ax.set_aspect("equal")
    ax.axis("off")
    plt.tight_layout(pad=0.4)

    fpath = os.path.join(out_dir, f"{project_id}_{norm_key}_elevation.png")
    plt.savefig(fpath, dpi=dpi, bbox_inches="tight", facecolor=bg_color)
    plt.close(fig)
    return fpath


def render_recipe_3d(
    layout: Dict[str, Any],
    project_id: str,
    recipe_key: str,
    out_dir: str,
    dpi: int = 160,
) -> str:
    """Renders 3D axonometric massing view drawing concrete elements from FacadeSpec."""
    os.makedirs(out_dir, exist_ok=True)
    norm_key = normalize_style_key(recipe_key)
    rec = STYLE_RECIPES[norm_key]
    spec = FacadeSpec.from_layout(layout, style=rec.style, sub_style=rec.sub_style, project_id=project_id)

    W = float(layout.get("plot_width_ft", 35.0))
    L = float(layout.get("plot_length_ft", 65.0))

    az, tilt = math.radians(38.0), math.radians(27.0)
    ca, sa, ct, st = math.cos(az), math.sin(az), math.cos(tilt), math.sin(tilt)
    side = 1

    def P(x, y, z):
        sx = x * ca + side * y * sa
        d = -side * x * sa + y * ca
        return (sx, z * ct + d * st)

    fig, ax = plt.subplots(figsize=(13.0, 10.0), dpi=dpi)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")
    pts: List[Tuple[float, float]] = []

    def poly(points3, color, lw=0.6, edge="#3A3F47", z=3):
        p2 = [P(*p) for p in points3]
        pts.extend(p2)
        ax.add_patch(MplPolygon(p2, closed=True, facecolor=color, edgecolor=edge, linewidth=lw, zorder=z, joinstyle="round"))

    # Street ground and plot
    poly([(-8, -14, 0), (W + 8, -14, 0), (W + 8, -2, 0), (-8, -2, 0)], "#B9BDC4", lw=0.0, edge="none", z=1)
    poly([(-8, -2, 0), (W + 8, -2, 0), (W + 8, L + 6, 0), (-8, L + 6, 0)], "#E7E9EC", lw=0.0, edge="none", z=1)
    poly([(0, 0, 0), (W, 0, 0), (W, L, 0), (0, L, 0)], "#D7DADF", lw=0.6, z=1)

    # 3D Solids from FacadeSpec elements and building massing
    m = build_massing(layout, style=spec.style)

    # Render rear/roof massing solids
    for s in m["solids"]:
        if s.get("role") in ("mumty", "cap", "roof", "paving", "lawn"):
            x0, y0, x1, y1 = s["x0"], s["y0"], s["x1"], s["y1"]
            z0, z1 = s["z0"], s["z1"]
            col = spec.palette.wall_base if s["role"] == "mumty" else spec.palette.roof_color
            # Top face
            poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], col, z=5)
            # Front face
            poly([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], col, z=6)
            # Side face
            poly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], col, z=5.5)

    # Render boundary wall with main gate and wicket gate in 3D (y=0 street frontage)
    bw = spec.boundary_wall
    wall_col = spec.palette.wall_accent
    gate_col = spec.palette.gate_color
    frame_col = spec.palette.frame_color
    bw_h = bw.height

    # 1. Left boundary wall
    if bw.main_gate_x0 > 0.5:
        poly([(0, 0, 0), (bw.main_gate_x0, 0, 0), (bw.main_gate_x0, 0, bw_h), (0, 0, bw_h)], wall_col, lw=0.8, z=12)
        poly([(0, 0, bw_h), (bw.main_gate_x0, 0, bw_h), (bw.main_gate_x0, 0.75, bw_h), (0, 0.75, bw_h)], wall_col, lw=0.6, z=12.1)

    # 2. Main Gate
    poly([(bw.main_gate_x0, 0, 0), (bw.main_gate_x1, 0, 0), (bw.main_gate_x1, 0, bw.main_gate_h), (bw.main_gate_x0, 0, bw.main_gate_h)],
         gate_col, lw=1.0, edge=frame_col, z=12.2)
    for gy in np.linspace(0.8, bw.main_gate_h - 0.8, 5):
        p1 = P(bw.main_gate_x0, 0, gy)
        p2 = P(bw.main_gate_x1, 0, gy)
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="#94A3B8", linewidth=0.8, zorder=12.3)

    # 3. Pier between main gate and wicket gate
    if bw.wicket_gate_x0 > bw.main_gate_x1:
        poly([(bw.main_gate_x1, 0, 0), (bw.wicket_gate_x0, 0, 0), (bw.wicket_gate_x0, 0, bw_h + 0.8), (bw.main_gate_x1, 0, bw_h + 0.8)],
             wall_col, lw=0.8, z=12.4)

    # 4. Wicket Gate
    poly([(bw.wicket_gate_x0, 0, 0), (bw.wicket_gate_x1, 0, 0), (bw.wicket_gate_x1, 0, bw.wicket_gate_h), (bw.wicket_gate_x0, 0, bw.wicket_gate_h)],
         gate_col, lw=1.0, edge=frame_col, z=12.2)

    # 5. Right boundary wall
    if W > bw.wicket_gate_x1:
        poly([(bw.wicket_gate_x1, 0, 0), (W, 0, 0), (W, 0, bw_h), (bw.wicket_gate_x1, 0, bw_h)], wall_col, lw=0.8, z=12)
        poly([(bw.wicket_gate_x1, 0, bw_h), (W, 0, bw_h), (W, 0.75, bw_h), (bw.wicket_gate_x1, 0.75, bw_h)], wall_col, lw=0.6, z=12.1)

    # Render concrete facade elements in 3D
    for el in spec.facade_elements:
        if el.element_type in ("boundary_wall", "main_gate", "plinth"):
            continue
        x0, x1 = el.x0, el.x1
        z0, z1 = el.z0, el.z1
        y0, y1 = el.y0, el.y1
        c_face = el.color
        zo = 9.2 if el.role in ("glazing", "opening") else (9.0 if el.role == "frame" else (9.4 if el.role == "arch" else 8))
        # Front face
        poly([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], c_face, z=zo)
        # Top face if depth > 0.1
        if y1 - y0 > 0.1 and el.role not in ("glazing", "opening"):
            poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], c_face, z=zo - 0.5)
        # Side face if depth > 0.1
        if y1 - y0 > 0.1 and el.role not in ("glazing", "opening"):
            poly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], c_face, z=zo - 0.2)

    # Auto-fit bounds
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax.set_xlim(min(xs) - 4, max(xs) + 4)
    ax.set_ylim(min(ys) - 4, max(ys) + 4)
    ax.set_aspect("equal")
    ax.axis("off")
    plt.tight_layout(pad=0.2)

    fpath = os.path.join(out_dir, f"{project_id}_{norm_key}_3d.png")
    plt.savefig(fpath, dpi=dpi, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    return fpath


def render_recipe_side_by_side(
    layout: Dict[str, Any],
    project_id: str,
    recipe_key: str,
    out_dir: str,
) -> str:
    """Renders Elevation | 3D side-by-side composite presentation sheet."""
    norm_key = normalize_style_key(recipe_key)
    rec = STYLE_RECIPES[norm_key]

    elev_path = render_recipe_elevation(layout, project_id, norm_key, out_dir, dpi=180)
    d3_path = render_recipe_3d(layout, project_id, norm_key, out_dir, dpi=150)

    im_elev = Image.open(elev_path).convert("RGBA")
    im_3d = Image.open(d3_path).convert("RGBA")

    # Match heights
    target_h = 1000
    w_elev = int(im_elev.width * (target_h / im_elev.height))
    im_elev_resized = im_elev.resize((w_elev, target_h), Image.Resampling.LANCZOS)

    w_3d = int(im_3d.width * (target_h / im_3d.height))
    im_3d_resized = im_3d.resize((w_3d, target_h), Image.Resampling.LANCZOS)

    # Composite header and canvas
    header_h = 130
    canvas_w = w_elev + w_3d + 30
    canvas_h = target_h + header_h + 30
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (250, 250, 249, 255))
    draw = ImageDraw.Draw(canvas)

    # Draw header banner
    draw.rectangle([(0, 0), (canvas_w, header_h)], fill=(30, 41, 59, 255))
    draw.text((30, 22), f"ARCHICRAFT AI STUDIO  |  {rec.name.upper()}", fill=(255, 255, 255, 255))
    draw.text((30, 60), f"STYLE RECIPE: {rec.style.upper()} - {rec.sub_style.upper()}  |  COMPOSITION: {rec.composition.symmetry.upper()}  |  SOLID-TO-GLASS: {rec.composition.solid_to_glass_ratio:.2f}", fill=(203, 213, 225, 255))
    draw.text((30, 92), f"SIGNATURE ELEMENTS: {', '.join(rec.signature_elements)}", fill=(253, 224, 71, 255))

    # Paste elevation and 3D images
    canvas.paste(im_elev_resized, (15, header_h + 15), im_elev_resized)
    canvas.paste(im_3d_resized, (w_elev + 25, header_h + 15), im_3d_resized)

    # Thin vertical dividing line
    draw.line([(w_elev + 20, header_h + 10), (w_elev + 20, canvas_h - 10)], fill=(203, 213, 225, 255), width=2)

    out_composite_path = os.path.join(out_dir, f"{project_id}_{norm_key}_side_by_side.png")
    canvas.save(out_composite_path, format="PNG")
    return out_composite_path


def render_14_recipes_gallery(
    layout: Dict[str, Any],
    project_id: str,
    out_dir: str,
) -> Dict[str, Any]:
    """Renders all 14 recipes side-by-side plus a master contact sheet."""
    os.makedirs(out_dir, exist_ok=True)
    all_recs = list_all_recipes()
    side_by_side_paths: Dict[str, str] = {}

    print(f"Rendering all {len(all_recs)} style recipes for project {project_id}...")
    for rec in all_recs:
        path = render_recipe_side_by_side(layout, project_id, rec.sub_style, out_dir)
        side_by_side_paths[rec.sub_style] = path
        print(f"  ✓ Rendered {rec.name} -> {path}")

    # Build master contact sheet: 7 rows x 2 columns grid
    cols = 2
    rows = (len(all_recs) + cols - 1) // cols
    cell_w = 1100
    cell_h = 550

    cs_w = cols * cell_w + (cols + 1) * 20
    cs_h = rows * cell_h + (rows + 1) * 20 + 150
    contact_sheet = Image.new("RGBA", (cs_w, cs_h), (15, 23, 42, 255))
    cs_draw = ImageDraw.Draw(contact_sheet)

    # Master title
    cs_draw.text((40, 35), "ARCHICRAFT AI STUDIO — MASTER FACADE RECIPES GALLERY (14 ARCHITECTURAL STYLES)", fill=(255, 255, 255, 255))
    cs_draw.text((40, 85), f"PROJECT: {project_id} (10 MARLA 35'x65' VILLA)  |  ONE GEOMETRIC FACADESPEC  |  ELEVATION + 3D MASSING", fill=(148, 163, 184, 255))

    for idx, rec in enumerate(all_recs):
        r = idx // cols
        c = idx % cols
        x_pos = 20 + c * (cell_w + 20)
        y_pos = 150 + r * (cell_h + 20)

        sbs_img = Image.open(side_by_side_paths[rec.sub_style]).convert("RGBA")
        thumb = sbs_img.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        contact_sheet.paste(thumb, (x_pos, y_pos))

    master_cs_path = os.path.join(out_dir, f"{project_id}_all_14_recipes_contact_sheet.png")
    contact_sheet.save(master_cs_path, format="PNG")
    print(f"✓ Master Contact Sheet saved to {master_cs_path}")

    return {
        "side_by_side_paths": side_by_side_paths,
        "contact_sheet_path": master_cs_path,
    }
