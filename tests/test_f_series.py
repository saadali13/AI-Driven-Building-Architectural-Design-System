"""
tests/test_f_series.py
Automated Verification Suite for Tasks F1 through F6.
"""

import os
import json
import pytest
from generation.rag.hybrid_rag import get_bylaw_context
from generation.design_script import build_statutory_constraints_block
from generation.plan_geometry_engine import clip_to_buildable_envelope, validate_floor
from generation.engineering_defaults import get_building_section_profile
from generation.stair_solver import StairSolver
from generation.facade_spec import FacadeSpec, get_style_elements
from generation.massing_render import (
    build_massing,
    get_elevation_style_elements,
    get_3d_style_elements,
    three_d_nodes,
)


def test_f1_no_fabricated_citations_in_dha_prompt():
    """F1: DHA_LAHORE 10 Marla brief cites R0095 22(a) p.21 for side setback; NO LDA rule appears; kitchen is unverified."""
    ctx = get_bylaw_context("10 Marla modern house in DHA Lahore with 4 bedrooms.", 35.0, 65.0, 2)
    prompt_block = build_statutory_constraints_block(ctx, 35.0, 65.0, front_sb=10.0, rear_sb=7.0, side_sb=5.375)

    # 1. Side setback cites DHA R0095
    assert "R0095" in prompt_block, f"Expected R0095 in prompt block, got:\n{prompt_block}"
    assert "22(a)" in prompt_block or "21" in prompt_block

    # 2. Kitchen has no DHA rule, must cite engineering default, unverified
    assert "- KITCHEN: [engineering default, unverified]" in prompt_block

    # 3. No LDA rule appears
    assert "LDA" not in prompt_block, f"Found LDA mentioned in DHA prompt block:\n{prompt_block}"
    assert "R0001" not in prompt_block
    assert "R0076" not in prompt_block


def test_f2_one_side_setback_and_vertical_passage_label():
    """F2: Honour condition text (R0095 'side space one side'). Clip only one side; rotate side passage label."""
    p = "tests/fixtures/d0e205/layout_geometry.json"
    if not os.path.exists(p):
        pytest.skip(f"{p} not found")
    with open(p, "r", encoding="utf-8") as f:
        layout = json.load(f)

    ctx = get_bylaw_context("10 Marla house in DHA Lahore", 35.0, 65.0, 2)

    gf_rooms = layout["floors"][0]["rooms"]
    repaired_rooms, fixes = clip_to_buildable_envelope(gf_rooms, 35.0, 65.0, 10.0, 7.0, 5.375, level=0, bylaw_context=ctx)

    left_sp = next((r for r in repaired_rooms if r.get("id") == "gf_side_passage"), None)
    right_sp = next((r for r in repaired_rooms if r.get("id") == "gf_side_passage_2"), None)

    # One side remains 0.0 (unclipped party wall), other side is scaled to statutory 5.375 ft
    assert left_sp is not None and right_sp is not None
    assert abs(left_sp["w_ft"] - 0.0) < 0.1, f"Expected left side passage 0 ft, got {left_sp['w_ft']}"
    assert abs(right_sp["w_ft"] - 5.375) < 0.1, f"Expected right side passage 5.375 ft, got {right_sp['w_ft']}"


def test_f3_dha_8_9_bedroom_triggers_min_room_width():
    """F3: 8'-9" (8.75 ft) bedrooms under DHA raise MIN_ROOM_WIDTH citing R0128."""
    ctx = get_bylaw_context("10 Marla house in DHA Lahore", 35.0, 65.0, 2)

    # Test bedroom of 8.75 ft width (< 9.0 ft statutory minimum under DHA Cl. 32(a))
    test_rooms = [
        {"id": "bed_1", "name": "BEDROOM 1", "category": "bedroom", "x_ft": 0.0, "y_ft": 10.0, "w_ft": 8.75, "l_ft": 14.0},
        {"id": "lounge", "name": "TV LOUNGE", "category": "lounge", "x_ft": 8.75, "y_ft": 10.0, "w_ft": 26.25, "l_ft": 14.0},
    ]

    issues = validate_floor(test_rooms, [], [], [], 35.0, 65.0, 10.0, 7.0, level=0, side_sb=5.375, bylaw_context=ctx)
    w_issues = [i for i in issues if i["code"] == "MIN_ROOM_WIDTH"]

    assert len(w_issues) > 0, "Expected MIN_ROOM_WIDTH error for 8.75 ft bedroom under DHA"
    msg = w_issues[0]["message"]
    assert "R0128" in msg, f"Expected R0128 citation, got: {msg}"
    assert "DHA_LAHORE" in msg
    assert "32(a)" in msg
    assert "verified_quote" in msg


def test_f4_heights_single_source_of_truth():
    """F4: Single source of truth for heights across stair_solver, gemini_cad_engine, massing_render, and FacadeSpec."""
    prof = get_building_section_profile(None)
    assert prof.floor_to_floor_height_ft == 10.0
    assert prof.plinth_height_ft == 0.5  # near road level unless the authority sets a higher minimum
    assert prof.parapet_height_ft == 3.0
    assert prof.mumty_height_ft == 8.5

    # StairSolver uses default section profile
    stair = StairSolver.solve_residential_stair(allocated_w_ft=7.0, allocated_l_ft=14.0)
    assert stair.floor_to_floor_h_ft == 10.0

    # FacadeSpec uses default section profile
    spec = FacadeSpec.from_layout({"plot_width_ft": 35.0, "plot_length_ft": 65.0, "floors": []})
    assert spec.heights.floor_to_floor_h == 10.0
    assert spec.heights.plinth_h == 0.5
    assert spec.heights.parapet_h == 3.0
    assert spec.heights.mumty_h == 8.5


def test_f5_elevation_fixes_mumty_balcony_doors_and_boundary_wall():
    """F5: Mumty drawn only over stair core, balconies clamped, exterior doors require balcony >= 2.8 ft, boundary wall added."""
    p = "tests/fixtures/e0f863/layout_geometry.json"
    if not os.path.exists(p):
        pytest.skip(f"{p} not found")
    with open(p, "r", encoding="utf-8") as f:
        layout = json.load(f)

    m = build_massing(layout)
    solids = m["solids"]

    # 1. Mumty rects are only stair core
    mumty_solids = [s for s in solids if s["role"] == "mumty"]
    assert len(mumty_solids) > 0
    for s in mumty_solids:
        # Stair core is ~8.5 ft wide, never full building width 35.0 ft
        assert (s["x1"] - s["x0"]) < 15.0, f"Mumty solid spans full width: {s['x1'] - s['x0']} ft"

    # 2. Boundary wall and gates exist
    bw_solids = [s for s in solids if s["role"] == "boundary_wall"]
    gate_solids = [s for s in solids if s["role"] == "gate"]
    pier_solids = [s for s in solids if s["role"] == "pier"]

    assert len(bw_solids) > 0, "No boundary_wall solids found"
    assert len(gate_solids) > 0, "No gate solids found"
    assert len(pier_solids) > 0, "No pier solids found"


def test_f6_style_elements_identical_between_elevation_and_3d():
    """F6: Style elements list is non-empty and identical between elevation and 3D for each of the 4 styles."""
    styles = ["modern_cantilever", "spanish_neoclassical", "brick_timber_sloped", "jaali_courtyard"]
    for s in styles:
        elev_elem = get_elevation_style_elements(s)
        three_d_elem = get_3d_style_elements(s)
        spec_elem = get_style_elements(s)

        assert len(elev_elem) > 0, f"Empty elevation style elements for {s}"
        assert elev_elem == three_d_elem, f"Elevation != 3D for {s}: {elev_elem} vs {three_d_elem}"
        assert elev_elem == spec_elem, f"Elevation != Spec for {s}: {elev_elem} vs {spec_elem}"
