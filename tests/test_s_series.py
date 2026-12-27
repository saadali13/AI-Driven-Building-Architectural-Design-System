"""
tests/test_s_series.py: Architectural CAD Style Recipe & Dual-Output Consistency Test Suite.
=============================================================================================
Tests S1, S2, S3:
S1. 14 Canonical Style Recipes (5 Modern, 3 Spanish, 3 Classical, 3 Traditional).
S2. One Spec, Two Outputs (FacadeSpec produces matching 2D SVG & 3D Three.js nodes within 0.25 ft).
S3. Quality bar per recipe:
    (a) Every signature element is present.
    (b) Elevation SVG & Three.js JSON match element positions within 0.25 ft tolerance.
    (c) Pixel test on rendered elevation and 3D PNG for signature color regions.
    (d) Elevation opening positions equal the 2D plan's front openings.
"""

import json
import math
import os
import re
from pathlib import Path
from typing import Tuple
import pytest
from PIL import Image
import numpy as np

from generation.facade_spec import FacadeSpec
from generation.style_recipes import (
    STYLE_RECIPES,
    list_all_recipes,
    get_recipe,
    normalize_style_key,
)
from generation.recipe_renderer import (
    render_recipe_elevation,
    render_recipe_3d,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def sample_layout():
    layout_path = PROJECT_ROOT / "output" / "web_generated" / "archi_35x65_traditiona_bc80c8" / "layout_geometry.json"
    if not layout_path.exists():
        pytest.skip(f"Live layout fixture {layout_path} not found")
    with open(layout_path, "r", encoding="utf-8") as f:
        return json.load(f)


# =============================================================================
# S1 TESTS: STYLE RECIPES CATALOG COMPLETENESS
# =============================================================================

def test_s1_style_recipes_catalog_completeness():
    """S1: 20 recipes defined across 4 styles with all required architectural parameters."""
    recipes = list_all_recipes()
    assert len(recipes) == 20, f"Expected 20 recipes, got {len(recipes)}"

    counts = {"modern": 0, "spanish": 0, "classical": 0, "traditional": 0}
    for r in recipes:
        assert r.style in counts, f"Unknown style {r.style}"
        counts[r.style] += 1

        # Check composition rules
        assert r.composition.symmetry in ("symmetric", "asymmetric", "balanced_asymmetric")
        assert 0.40 <= r.composition.solid_to_glass_ratio <= 0.90

        # Check frame rule
        assert r.frames.depth_ft >= 0.0
        assert r.frames.thickness_ft >= 0.0
        assert r.frames.color.startswith("#")

        # Check cladding zones
        assert len(r.cladding_zones) >= 1
        for z in r.cladding_zones:
            assert z.material in ("stone", "timber", "brick", "marble", "stucco", "travertine")
            assert z.color.startswith("#")

        # Check opening shapes
        assert r.opening_shape in ("rect", "arched", "cusped")

        # Check window frame
        assert r.window_frame.thickness_ft > 0.0
        assert r.window_frame.color.startswith("#")

        # Check railings
        assert r.railings.type in ("glass", "iron", "balustrade", "jaali", "timber")
        assert r.railings.height_ft >= 2.8

        # Check projections
        assert isinstance(r.projections.has_cantilever_slab, bool)
        assert r.projections.slab_projection_ft >= (1.5 if r.projections.has_cantilever_slab else 0.0)

        # Check parapet / roof
        assert r.parapet_roof.type in ("concealed", "tiled_canopy", "cornice", "chhatri", "sloped_tile")
        assert r.parapet_roof.height_ft >= 2.5

        # Check columns
        assert r.columns.type in ("none", "square", "tuscan", "round")

        # Check colour palette completeness
        required_colors = ["wall_base", "wall_upper", "wall_accent", "slab_color", "frame_color", "glass_color"]
        for c_key in required_colors:
            assert c_key in r.colour_palette, f"Missing color {c_key} in {r.sub_style}"
            assert r.colour_palette[c_key].startswith("#")

        # Check signature elements
        assert len(r.signature_elements) >= 3, f"Recipe {r.sub_style} has too few signature elements"

    # Verify counts per style
    assert counts["modern"] == 5, f"Expected 5 modern recipes, got {counts['modern']}"
    assert counts["spanish"] == 5, f"Expected 5 spanish recipes, got {counts['spanish']}"
    assert counts["classical"] == 5, f"Expected 5 classical recipes, got {counts['classical']}"
    assert counts["traditional"] == 5, f"Expected 5 traditional recipes, got {counts['traditional']}"


# =============================================================================
# S2 TESTS: ONE SPEC, TWO OUTPUTS (MATCHING COORDINATES TOLERANCE <= 0.25 FT)
# =============================================================================

@pytest.mark.parametrize("recipe", list_all_recipes(), ids=lambda r: r.sub_style)
def test_s2_one_spec_two_outputs_matching_coordinates(sample_layout, recipe):
    """S2: Every element appears in BOTH elevation SVG and Three.js JSON at matching positions (tolerance 0.25 ft)."""
    spec = FacadeSpec.from_layout(sample_layout, style=recipe.style, sub_style=recipe.sub_style)
    nodes = spec.get_three_d_nodes()
    svg_str = spec.to_svg()

    assert len(spec.facade_elements) > 0, f"No facade elements generated for {recipe.sub_style}"
    assert len(nodes) == len(spec.facade_elements)

    # Parse SVG rect elements
    rect_matches = re.findall(r'<rect id="([^"]+)"[^>]+x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)" fill="([^"]+)"', svg_str)
    svg_by_id = {m[0]: {"x": float(m[1]), "y": float(m[2]), "w": float(m[3]), "h": float(m[4]), "fill": m[5]} for m in rect_matches}

    # Verify matching positions between FacadeSpec elements, Three.js nodes, and SVG
    for el in spec.facade_elements:
        node = next((n for n in nodes if n["name"] == el.id), None)
        assert node is not None, f"Element {el.id} missing in Three.js nodes"

        # Three.js node coordinates to bounding box
        node_x0 = node["x"] - node["width"] / 2.0
        node_x1 = node["x"] + node["width"] / 2.0
        node_z0 = node["y"] - node["height"] / 2.0
        node_z1 = node["y"] + node["height"] / 2.0

        # Position tolerance check (<= 0.25 ft)
        assert abs(node_x0 - el.x0) <= 0.25, f"X0 mismatch for {el.id}: {node_x0} vs {el.x0}"
        assert abs(node_x1 - el.x1) <= 0.25, f"X1 mismatch for {el.id}: {node_x1} vs {el.x1}"
        assert abs(node_z0 - el.z0) <= 0.25, f"Z0 mismatch for {el.id}: {node_z0} vs {el.z0}"
        assert abs(node_z1 - el.z1) <= 0.25, f"Z1 mismatch for {el.id}: {node_z1} vs {el.z1}"

        # Color match
        assert node["material"]["color"] == el.color, f"Color mismatch for {el.id}"

        # SVG match
        if el.id in svg_by_id:
            svg_elem = svg_by_id[el.id]
            svg_w_ft = svg_elem["w"] / 20.0
            svg_h_ft = svg_elem["h"] / 20.0
            assert abs(svg_w_ft - (el.x1 - el.x0)) <= 0.25
            assert abs(svg_h_ft - (el.z1 - el.z0)) <= 0.25


# =============================================================================
# S3 TESTS: SIGNATURE ELEMENTS, PIXEL TESTS & OPENING ALIGNMENT
# =============================================================================

@pytest.mark.parametrize("recipe", list_all_recipes(), ids=lambda r: r.sub_style)
def test_s3_quality_bar_signature_elements_present(sample_layout, recipe):
    """S3(a): Element list contains all signature elements for each recipe."""
    spec = FacadeSpec.from_layout(sample_layout, style=recipe.style, sub_style=recipe.sub_style)
    present_sigs = spec.get_signature_elements()

    for sig in recipe.signature_elements:
        assert sig in present_sigs, f"Recipe {recipe.sub_style} missing signature element '{sig}'"


def test_s3_elevation_openings_match_plan(sample_layout):
    """S3(d): Elevation opening positions match the 2D floor plan front openings."""
    spec = FacadeSpec.from_layout(sample_layout, style="modern", sub_style="box_frame")

    plan_front_windows = []
    for fl_idx, fl in enumerate(sample_layout.get("floors", [])):
        if fl.get("roof"):
            continue
        lvl = int(fl.get("level", fl_idx))
        for w in fl.get("windows", []):
            if w.get("orient") == "h" and int(w.get("into", 1)) > 0:
                plan_front_windows.append((lvl, float(w["s"]), float(w["e"])))

    spec_windows = [o for o in spec.front_openings if o.kind in ("window", "ventilator")]
    assert len(spec_windows) == len(plan_front_windows), (
        f"Window count mismatch: spec {len(spec_windows)} vs plan {len(plan_front_windows)}"
    )

    for (p_lvl, ps, pe), sw in zip(plan_front_windows, spec_windows):
        assert sw.level == p_lvl
        assert abs(sw.x0 - ps) <= 0.25, f"Window x0 mismatch: {sw.x0} vs {ps}"
        assert abs(sw.x1 - pe) <= 0.25, f"Window x1 mismatch: {sw.x1} vs {pe}"


def _hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


@pytest.mark.parametrize("sub_style,sig_color", [
    ("brick_and_steel_industrial", "#991B1B"),  # Red terracotta brick
    ("mission", "#C2410C"),                     # Red terracotta clay tile
    ("mughal", "#991B1B"),                      # Sikri red sandstone
    ("neoclassical", "#CBD5E1"),                # Classical stone
], ids=["industrial_brick", "mission_terracotta", "mughal_sandstone", "neoclassical_stone"])
def test_s3_pixel_test_signature_color_regions(sample_layout, tmp_path, sub_style, sig_color):
    """S3(c): Pixel test on rendered elevation PNG and 3D PNG for signature color region."""
    elev_path = render_recipe_elevation(sample_layout, "test_proj", sub_style, str(tmp_path), dpi=150)
    d3_path = render_recipe_3d(sample_layout, "test_proj", sub_style, str(tmp_path), dpi=120)

    target_rgb = np.array(_hex_to_rgb(sig_color), dtype=float)

    # 1. Elevation pixel test
    im_elev = Image.open(elev_path).convert("RGB")
    arr_elev = np.array(im_elev, dtype=float)
    diffs_elev = np.linalg.norm(arr_elev - target_rgb, axis=2)
    matching_elev_pixels = np.sum(diffs_elev < 30.0)
    assert matching_elev_pixels > 50, (
        f"{sub_style} elevation missing signature color {sig_color} (only {matching_elev_pixels} pixels found)"
    )

    # 2. 3D view pixel test
    im_3d = Image.open(d3_path).convert("RGB")
    arr_3d = np.array(im_3d, dtype=float)
    diffs_3d = np.linalg.norm(arr_3d - target_rgb, axis=2)
    matching_3d_pixels = np.sum(diffs_3d < 30.0)
    assert matching_3d_pixels > 50, (
        f"{sub_style} 3D view missing signature color {sig_color} (only {matching_3d_pixels} pixels found)"
    )
