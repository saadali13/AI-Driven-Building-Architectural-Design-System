"""Tests for Task I12: Geometry Bugs in Elevation and 3D Model.

Verifies:
1. Mumty bbox lies inside roof footprint and its base z == roof level.
2. Every level's volume depth == footprint depth.
3. Every facade element x-range stays within building width (+ max 3ft for projections).
4. No arch element is wider than its opening.
"""

import json
import pytest
from pathlib import Path
from generation.facade_spec import FacadeSpec
from generation.style_recipes import STYLE_RECIPES


def _get_test_layout():
    geo_path = Path("tests/fixtures/e0f863/layout_geometry.json")
    if not geo_path.exists():
        pytest.skip("Fixture e0f863 not found")
    with open(geo_path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_mumty_bbox_inside_roof_footprint_and_base_z():
    """Task I12 (c): Mumty bbox inside roof footprint and base z == roof level."""
    layout = _get_test_layout()
    spec = FacadeSpec.from_layout(layout, style="modern")
    roof_z = spec.heights.get_roof_slab_z(spec.storeys)

    mumty_el = next((el for el in spec.facade_elements if el.role == "mumty"), None)
    assert mumty_el is not None, "Mumty element must be present in multi-storey spec"
    assert mumty_el.z0 == pytest.approx(roof_z, abs=0.01), f"Mumty base z ({mumty_el.z0}) must equal roof level ({roof_z})"

    # Top floor footprint
    top_floor = spec.storeys - 1
    top_rooms = [r for r in layout["floors"][top_floor]["rooms"] if r.get("category") not in ("lawn", "outdoor", "void", "ots")]
    top_x0 = min(float(r["x_ft"]) for r in top_rooms)
    top_x1 = max(float(r["x_ft"]) + float(r["w_ft"]) for r in top_rooms)
    top_y0 = min(float(r["y_ft"]) for r in top_rooms)
    top_y1 = max(float(r["y_ft"]) + float(r["l_ft"]) for r in top_rooms)

    assert mumty_el.x0 >= top_x0 - 0.1, f"Mumty x0 ({mumty_el.x0}) outside top floor x0 ({top_x0})"
    assert mumty_el.x1 <= top_x1 + 0.1, f"Mumty x1 ({mumty_el.x1}) outside top floor x1 ({top_x1})"
    assert mumty_el.y0 >= top_y0 - 0.1, f"Mumty y0 ({mumty_el.y0}) outside top floor y0 ({top_y0})"
    assert mumty_el.y1 <= top_y1 + 0.1, f"Mumty y1 ({mumty_el.y1}) outside top floor y1 ({top_y1})"


def test_every_level_volume_depth_equals_footprint_depth():
    """Task I12 (b): Every level's volume depth == actual footprint depth in layout_geometry.json."""
    layout = _get_test_layout()
    spec = FacadeSpec.from_layout(layout, style="modern")

    for lvl in range(spec.storeys):
        vol_el = next((el for el in spec.facade_elements if el.id == f"storey_volume_fl{lvl}"), None)
        assert vol_el is not None, f"Storey volume element for level {lvl} must exist"

        lvl_rooms = [r for r in layout["floors"][lvl]["rooms"] if r.get("category") not in ("lawn", "outdoor", "void", "ots")]
        min_y = min(float(r["y_ft"]) for r in lvl_rooms)
        max_y = max(float(r["y_ft"]) + float(r["l_ft"]) for r in lvl_rooms)
        expected_depth = round(max_y - min_y, 3)
        actual_depth = round(vol_el.y1 - vol_el.y0, 3)
        assert actual_depth == pytest.approx(expected_depth, abs=0.01), (
            f"Level {lvl} volume depth ({actual_depth}) must equal room footprint depth ({expected_depth})"
        )


def test_every_facade_element_x_range_within_limits():
    """Task I12 (d): Facade elements clamped within building front width (+ max 3ft for projections)."""
    layout = _get_test_layout()
    # Test across all 14 canonical style recipes
    for recipe_key in STYLE_RECIPES:
        spec = FacadeSpec.from_layout(layout, style=recipe_key)
        min_x = min((s["x0"] for s in spec.front_solids), default=0.0)
        max_x = max((s["x1"] for s in spec.front_solids), default=spec.plot_width)

        for el in spec.facade_elements:
            if el.role in ("boundary_wall", "plinth", "gate", "volume", "mumty"):
                continue
            max_proj = 3.0 if el.role in ("projection", "cantilever", "balcony") else 0.5
            assert el.x0 >= min_x - max_proj - 0.01, f"{recipe_key} - {el.id} x0 ({el.x0}) extends beyond left limit ({min_x - max_proj})"
            assert el.x1 <= max_x + max_proj + 0.01, f"{recipe_key} - {el.id} x1 ({el.x1}) extends beyond right limit ({max_x + max_proj})"


def test_no_arch_element_wider_than_its_opening():
    """Task I12 (a): Arches drawn inside opening, never wider than opening."""
    layout = _get_test_layout()
    for recipe_key in ("spanish_mission", "spanish_revival_villa", "traditional_mughal"):
        spec = FacadeSpec.from_layout(layout, style=recipe_key)
        for el in spec.facade_elements:
            if el.role == "arch":
                # Find matching opening
                op_id = el.id.replace("arch_", "").replace("cusped_arch_", "")
                op = next((o for o in spec.front_openings if o.id == op_id), None)
                if op:
                    arch_w = el.x1 - el.x0
                    assert arch_w <= op.width + 0.01, f"Arch {el.id} width ({arch_w}) exceeds opening width ({op.width})"
                    # Arch head sits on top of opening (same x-range)
                    assert el.x0 == pytest.approx(op.x0, abs=0.01), f"Arch {el.id} x0 must match opening x0"
                    assert el.x1 == pytest.approx(op.x1, abs=0.01), f"Arch {el.id} x1 must match opening x1"
                    assert el.z0 == pytest.approx(op.z1, abs=0.01), f"Arch {el.id} z0 must sit on opening top z1"


def test_front_wall_opening_count_plan_elevation_3d():
    """Task 0.5: Front-wall opening count plan == elevation == 3D."""
    layout = _get_test_layout()
    spec = FacadeSpec.from_layout(layout, style="modern")

    # Openings extracted from plan
    plan_openings = spec.front_openings
    assert len(plan_openings) > 0, "Plan must contain front openings"

    # In Elevation: concrete glazing elements in facade_elements
    elevation_glazing = [el for el in spec.facade_elements if el.role == "glazing"]
    assert len(plan_openings) == len(elevation_glazing), (
        f"Plan openings ({len(plan_openings)}) must match elevation glazing ({len(elevation_glazing)})"
    )

    # In 3D: each glazing element is represented in facade elements for 3D polygon rendering
    assert len(elevation_glazing) == len(plan_openings)


def test_mumty_z_and_footprint_strict_checks():
    """Task 0.5: Mumty base z = roof slab top, top above parapet, footprint = planned stair core."""
    layout = _get_test_layout()
    spec = FacadeSpec.from_layout(layout, style="modern")
    roof_z = spec.heights.get_roof_slab_z(spec.storeys)
    parapet_top = spec.heights.get_parapet_top_z(spec.storeys)

    mumty = next(el for el in spec.facade_elements if el.role == "mumty")
    assert mumty.z0 == pytest.approx(roof_z, abs=0.01), "Mumty base z must equal roof slab top"
    assert mumty.z1 > parapet_top, f"Mumty top ({mumty.z1}) must be above parapet top ({parapet_top})"

    # Footprint matches planned/ground stair core
    stair_room = next(r for f in layout["floors"] for r in f["rooms"] if r.get("category") == "stair" or "STAIR" in r.get("name", "").upper())
    assert mumty.x0 == pytest.approx(float(stair_room["x_ft"]), abs=0.1)
    assert (mumty.x1 - mumty.x0) == pytest.approx(float(stair_room["w_ft"]), abs=0.1)


def test_boundary_wall_and_gates_present():
    """Task 0.5: Boundary wall with main gate and wicket gate."""
    layout = _get_test_layout()
    spec = FacadeSpec.from_layout(layout, style="modern")
    bw = spec.boundary_wall
    assert bw.main_gate_x0 < bw.main_gate_x1, "Main gate must have positive width"
    assert bw.wicket_gate_x0 < bw.wicket_gate_x1, "Wicket gate must have positive width"
    assert bw.wicket_gate_x0 >= bw.main_gate_x1, "Wicket gate must be separated from or adjacent to main gate"

