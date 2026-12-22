# tests/test_core_and_bounds.py
"""Tests for Task I3: Room Size Bounds, Mumty Constraints, and Core-First (C1-C3)."""

import json
import pytest
from pathlib import Path
from generation.plan_geometry_engine import validate_floor, validate_vertical, ROOM_ROLE_LIMITS, derive_room_role
from generation.core_planner import plan_fixed_cores
from generation.design_script import build_statutory_constraints_block


def test_room_role_limits_table_completeness():
    """Verify single canonical table of engineering defaults contains required roles and limits."""
    required_roles = ["servant_bath", "powder_bath", "family_bath", "store", "servant_room", "staircase", "stair_mumty"]
    for role in required_roles:
        assert role in ROOM_ROLE_LIMITS, f"Missing role in ROOM_ROLE_LIMITS: {role}"
        lim = ROOM_ROLE_LIMITS[role]
        assert "max_area" in lim and lim["max_area"] > 0
        assert "max_width" in lim and lim["max_width"] > 0
        if role != "family_bath":
            assert "max_aspect_ratio" in lim and lim["max_aspect_ratio"] > 0
        assert "code_area" in lim
        assert "code_width" in lim


def test_bc80c8_fails_due_to_oversized_stair_and_bath():
    """Project bc80c8 has STAIRWELL 180 sqft and BATH 2/3 > 105 sqft, which must fail hard gates."""
    proj_path = Path("output/web_generated/archi_35x65_traditiona_bc80c8/layout_geometry.json")
    if not proj_path.exists():
        pytest.skip("bc80c8 layout_geometry.json not found")

    with open(proj_path, "r", encoding="utf-8") as f:
        geo = json.load(f)

    all_err_codes = set()
    for fl in geo.get("floors", []):
        lvl = fl.get("level", 0)
        errs = validate_floor(
            fl["rooms"], fl.get("doors", []), fl.get("windows", []), fl.get("furniture", []),
            plot_w=35.0, plot_l=65.0, front_sb=10.0, rear_sb=7.0, level=lvl, side_sb=5.0
        )
        for e in errs:
            if e.get("level") == "error":
                all_err_codes.add(e.get("code"))

    assert "OVERSIZED_STAIR" in all_err_codes, f"Expected OVERSIZED_STAIR in bc80c8: {all_err_codes}"
    assert "OVERSIZED_BATH" in all_err_codes, f"Expected OVERSIZED_BATH in bc80c8: {all_err_codes}"


def test_oversized_servant_bath_fails_hard_gate():
    """A layout with oversized servant bath (e.g. 10x12 = 120 sq ft, limit 35 sq ft) fails OVERSIZED_SERVANT_BATH."""
    rooms = [
        {"id": "sb_1", "name": "SERVANT BATH", "category": "bath", "x_ft": 0, "y_ft": 0, "w_ft": 10.0, "l_ft": 12.0},
    ]
    errs = validate_floor(rooms, [], [], [], plot_w=35.0, plot_l=65.0, front_sb=10.0, rear_sb=5.0, level=0)
    codes = {e["code"] for e in errs if e.get("level") == "error"}
    assert "OVERSIZED_SERVANT_BATH" in codes


def test_mumty_invalid_room_fails_hard_gate():
    """Mumty floor (level >= 2) containing a master bedroom or lounge must fail MUMTY_ROOM_ROLE."""
    rooms_fail = [
        {"id": "rf_mumty", "name": "STAIR MUMTY", "category": "stair", "x_ft": 0, "y_ft": 0, "w_ft": 8.0, "l_ft": 14.0},
        {"id": "rf_bed", "name": "MASTER BEDROOM", "category": "bedroom", "x_ft": 8.0, "y_ft": 0, "w_ft": 14.0, "l_ft": 16.0},
    ]
    errs = validate_floor(rooms_fail, [], [], [], plot_w=35.0, plot_l=65.0, front_sb=10.0, rear_sb=5.0, level=2)
    codes = {e["code"] for e in errs if e.get("level") == "error"}
    assert "MUMTY_ROOM_ROLE" in codes

    # Compliant mumty with stair + servant room + servant bath
    rooms_pass = [
        {"id": "rf_mumty", "name": "STAIR MUMTY", "category": "stair", "x_ft": 0, "y_ft": 0, "w_ft": 8.0, "l_ft": 14.0},
        {"id": "rf_servant", "name": "SERVANT ROOM", "category": "servant", "x_ft": 8.0, "y_ft": 0, "w_ft": 10.0, "l_ft": 10.0},
        {"id": "rf_sbath", "name": "SERVANT BATH", "category": "bath", "x_ft": 8.0, "y_ft": 10.0, "w_ft": 4.0, "l_ft": 6.0},
    ]
    errs_pass = validate_floor(rooms_pass, [], [], [], plot_w=35.0, plot_l=65.0, front_sb=10.0, rear_sb=5.0, level=2)
    codes_pass = {e["code"] for e in errs_pass if e.get("level") == "error"}
    assert "MUMTY_ROOM_ROLE" not in codes_pass


def test_core_first_deterministic_planner():
    """C1: Deterministic core planner computes valid fixed cores."""
    cores = plan_fixed_cores(plot_w=35.0, plot_l=65.0, front_sb=10.0, rear_sb=7.0, side_sb=5.0, authority="LDA")
    assert "stair_core" in cores
    assert "wet_core" in cores
    sc = cores["stair_core"]
    assert sc["w_ft"] >= 6.5 and sc["w_ft"] <= 9.5
    assert sc["l_ft"] >= 9.0 and sc["l_ft"] <= 15.0
    assert sc["area_sqft"] <= 140.0


def test_core_first_constraints_prompt_injection():
    """C2: Prompt statutory constraints block includes fixed cores and room size bounds."""
    block = build_statutory_constraints_block(None, plot_w=35.0, plot_l=65.0, front_sb=10.0, rear_sb=7.0, side_sb=5.0)
    assert "[CORE-FIRST-01] FIXED STAIR CORE" in block
    assert "[CORE-FIRST-02] FIXED WET CORE" in block
    assert "[ROOM-BOUNDS-01] MAXIMUM ROOM SIZE LIMITS" in block
    assert "OVERSIZED_STAIR" in block
    assert "OVERSIZED_BATH" in block
    assert "OVERSIZED_SERVANT_BATH" in block


@pytest.mark.parametrize("pw,pl,fsb,rsb,ssb", [
    (25.0, 45.0, 5.0, 5.0, 0.0),
    (35.0, 65.0, 10.0, 7.0, 5.0),
    (50.0, 90.0, 15.0, 10.0, 5.0),
])
def test_core_placement_matrix_plots(pw, pl, fsb, rsb, ssb):
    """Task I10: Plots 25x45, 35x65, 50x90 -> core inside envelope, no porch overlap."""
    cores = plan_fixed_cores(plot_w=pw, plot_l=pl, front_sb=fsb, rear_sb=rsb, side_sb=ssb)
    sc = cores["stair_core"]
    sx, sy, sw, sl = sc["x_ft"], sc["y_ft"], sc["w_ft"], sc["l_ft"]

    # Inside envelope
    assert sx >= 0.0, f"Stair x ({sx}) < 0"
    assert sx + sw <= pw, f"Stair x+w ({sx+sw}) > plot width ({pw})"
    assert sy >= fsb, f"Stair y ({sy}) < front setback ({fsb})"
    assert sy + sl <= pl - rsb, f"Stair y+l ({sy+sl}) > plot length - rear setback ({pl - rsb})"

    # Porch depth (front zone is [fsb, fsb + 14.5])
    min_porch_end_y = fsb + 14.5
    assert sy >= min_porch_end_y, f"Stair y ({sy}) overlaps car porch zone ending at {min_porch_end_y}"


def test_core_moved_planned_core_comparison():
    """Task I10: Comparing to planned core rectangle: 2ft shift triggers CORE_MOVED; identical passes."""
    cores = plan_fixed_cores(plot_w=35.0, plot_l=65.0, front_sb=10.0, rear_sb=7.0, side_sb=5.0)
    sc = cores["stair_core"]
    planned_core = {"x_ft": sc["x_ft"], "y_ft": sc["y_ft"], "w_ft": sc["w_ft"], "l_ft": sc["l_ft"]}

    # 1. Identical stair layout -> passes
    floors_pass = [
        {"level": 0, "rooms": [{"id": "gf_stair", "category": "stair", "x_ft": sc["x_ft"], "y_ft": sc["y_ft"], "w_ft": sc["w_ft"], "l_ft": sc["l_ft"]}]},
        {"level": 1, "rooms": [{"id": "ff_stair", "category": "stair", "x_ft": sc["x_ft"], "y_ft": sc["y_ft"], "w_ft": sc["w_ft"], "l_ft": sc["l_ft"]}]},
    ]
    errs_pass = validate_vertical(floors_pass, planned_stair_core=planned_core)
    codes_pass = {e["code"] for e in errs_pass if e.get("level") == "error"}
    assert "CORE_MOVED" not in codes_pass

    # 2. Stair shifted by 2 ft on upper floor -> triggers CORE_MOVED
    floors_shifted = [
        {"level": 0, "rooms": [{"id": "gf_stair", "category": "stair", "x_ft": sc["x_ft"], "y_ft": sc["y_ft"], "w_ft": sc["w_ft"], "l_ft": sc["l_ft"]}]},
        {"level": 1, "rooms": [{"id": "ff_stair", "category": "stair", "x_ft": sc["x_ft"] + 2.0, "y_ft": sc["y_ft"], "w_ft": sc["w_ft"], "l_ft": sc["l_ft"]}]},
    ]
    errs_shift = validate_vertical(floors_shifted, planned_stair_core=planned_core)
    codes_shift = {e["code"] for e in errs_shift if e.get("level") == "error"}
    assert "CORE_MOVED" in codes_shift
