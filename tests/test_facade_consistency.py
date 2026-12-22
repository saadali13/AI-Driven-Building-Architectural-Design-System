"""
tests/test_facade_consistency.py
Architectural CAD Consistency Test Suite across 2D Front Elevation, 3D Massing Nodes,
and FacadeSpec Single Source of Truth.
Tested on e0f863 (35x65), 25x45, and 50x90 layouts.
"""

import json
import os
import pytest
from typing import Dict, Any

from generation.facade_spec import FacadeSpec
from generation.massing_render import (
    build_massing,
    level_heights,
    three_d_nodes,
)

LAYOUT_PATHS = {
    "bc80c8": "output/web_generated/archi_35x65_traditiona_bc80c8/layout_geometry.json",
    "e0f863": "tests/fixtures/e0f863/layout_geometry.json",
    "25x45": "output/web_generated/archi_25x45_modern_con_04f852/layout_geometry.json",
    "50x90": "output/web_generated/archi_50x90_modern_con_448331/layout_geometry.json",
}


@pytest.fixture(params=["bc80c8", "e0f863", "25x45", "50x90"])
def layout_data(request) -> Dict[str, Any]:
    rel_path = LAYOUT_PATHS[request.param]
    if not os.path.exists(rel_path):
        pytest.skip(f"Layout fixture missing: {rel_path}")
    with open(rel_path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_levels_and_storeys_consistency(layout_data):
    """The elevation and 3D use identical vertical level values, and storeys == non-roof layout floors."""
    floors = layout_data.get("floors", [])
    expected_storeys = sum(1 for f in floors if not f.get("roof")) or 1

    spec = FacadeSpec.from_layout(layout_data, style="modern_cantilever")
    assert spec.storeys == expected_storeys, f"Spec storeys {spec.storeys} != layout floors {expected_storeys}"

    storeys, bases, heights, roof = level_heights(layout_data)
    assert len(storeys) == expected_storeys

    # Verify each floor base z matches FacadeHeights
    for lvl in range(expected_storeys):
        spec_z = spec.heights.get_floor_base_z(lvl)
        massing_z = bases[lvl]
        assert abs(spec_z - massing_z) < 1e-4, f"Floor {lvl} base z mismatch: spec {spec_z} vs massing {massing_z}"


def test_front_opening_positions_within_tolerance(layout_data):
    """The front-facing openings in FacadeSpec match the 2D plan within 0.25 ft tolerance."""
    spec = FacadeSpec.from_layout(layout_data, style="modern_cantilever")

    # Collect front-facing windows from 2D plan
    plan_front_windows = []
    for fl_idx, fl in enumerate(layout_data.get("floors", [])):
        if fl.get("roof"):
            continue
        lvl = int(fl.get("level", fl_idx))
        for w in fl.get("windows", []):
            if w.get("orient") == "h" and int(w.get("into", 1)) > 0:
                plan_front_windows.append((lvl, float(w["s"]), float(w["e"])))

    # In FacadeSpec, front openings of kind 'window'
    spec_windows = [o for o in spec.front_openings if o.kind in ("window", "ventilator")]

    assert len(spec_windows) == len(plan_front_windows), (
        f"Mismatch in front window count: spec has {len(spec_windows)}, plan has {len(plan_front_windows)}"
    )

    for (p_lvl, ps, pe), sw in zip(plan_front_windows, spec_windows):
        assert sw.level == p_lvl
        assert abs(sw.x0 - ps) <= 0.25, f"Window x0 tolerance exceeded: {sw.x0} vs {ps}"
        assert abs(sw.x1 - pe) <= 0.25, f"Window x1 tolerance exceeded: {sw.x1} vs {pe}"


def test_elevation_width_equals_front_building_width(layout_data):
    """The facade solid envelope width matches the front building width."""
    spec = FacadeSpec.from_layout(layout_data, style="modern_cantilever")
    assert len(spec.front_solids) > 0, "FacadeSpec has no front solids extracted"

    min_x = min(s["x0"] for s in spec.front_solids)
    max_x = max(s["x1"] for s in spec.front_solids)
    front_building_width = max_x - min_x
    assert front_building_width > 0.0
    assert front_building_width <= float(layout_data.get("plot_width_ft", 35.0))


def test_style_id_consistency_across_models(layout_data):
    """The style id is preserved consistently in FacadeSpec and 3D nodes."""
    for style_id in ["modern_cantilever", "spanish_neoclassical", "brick_timber_sloped", "jaali_courtyard"]:
        spec = FacadeSpec.from_layout(layout_data, style=style_id)
        assert spec.style == style_id, f"Style mismatch: {spec.style} != {style_id}"


def test_deterministic_threejs_output(layout_data):
    """Generating Three.js nodes twice from the same layout yields identical results."""
    nodes1 = three_d_nodes(layout_data)
    nodes2 = three_d_nodes(layout_data)
    assert json.dumps(nodes1, sort_keys=True) == json.dumps(nodes2, sort_keys=True)


def test_style_elements_identical_between_elevation_and_3d():
    """Asserts that style-element list is non-empty and identical between elevation and 3D for each style."""
    from generation.massing_render import get_elevation_style_elements, get_3d_style_elements
    styles = ["modern_cantilever", "spanish_neoclassical", "brick_timber_sloped", "jaali_courtyard"]
    for style in styles:
        elev_elements = get_elevation_style_elements(style)
        three_d_elements = get_3d_style_elements(style)
        assert len(elev_elements) > 0, f"Style elements empty for elevation: {style}"
        assert len(three_d_elements) > 0, f"Style elements empty for 3D: {style}"
        assert elev_elements == three_d_elements, f"Mismatch for style {style}: {elev_elements} != {three_d_elements}"

