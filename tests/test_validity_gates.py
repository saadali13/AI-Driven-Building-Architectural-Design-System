import json
import pytest
from types import SimpleNamespace
from generation.plan_geometry_engine import validate_floor
from generation.feasibility_engine import FeasibilityEngine


def test_d0e205_fails_all_five_validity_gates():
    with open("tests/fixtures/d0e205/layout_geometry.json", "r") as f:
        geo = json.load(f)
    target_codes = {"STAIR_MISSING", "BATH_MISSING", "KITCHEN_FLOOR", "SETBACK_AS_ROOM", "REACHABILITY"}
    found_codes = set()
    for fl in geo["floors"]:
        lvl = fl.get("level", 0)
        errs = validate_floor(
            fl["rooms"], fl.get("doors", []), fl.get("windows", []), fl.get("furniture", []),
            plot_w=35.0, plot_l=65.0, front_sb=10.75, rear_sb=5.375, level=lvl, side_sb=5.375
        )
        for e in errs:
            if e.get("level") == "error":
                found_codes.add(e.get("code"))
    assert target_codes.issubset(found_codes), f"Missing target error codes in d0e205: {target_codes - found_codes}"


def test_e0f863_produces_none_of_five_validity_gates():
    with open("tests/fixtures/e0f863/layout_geometry.json", "r") as f:
        geo = json.load(f)
    target_codes = {"STAIR_MISSING", "BATH_MISSING", "KITCHEN_FLOOR", "SETBACK_AS_ROOM", "REACHABILITY"}
    found_codes = set()
    for fl in geo["floors"]:
        lvl = fl.get("level", 0)
        errs = validate_floor(
            fl["rooms"], fl.get("doors", []), fl.get("windows", []), fl.get("furniture", []),
            plot_w=35.0, plot_l=65.0, front_sb=10.75, rear_sb=5.375, level=lvl, side_sb=0.0
        )
        for e in errs:
            if e.get("level") == "error" and e.get("code") in target_codes:
                found_codes.add(e.get("code"))
    assert found_codes == set(), f"Unexpected error codes found in e0f863: {found_codes}"


def make_door(id_, room_id, from_id, kind="gate", orient="h", coord=0.0, s=0.0, e=3.0):
    return {
        "id": id_, "room_id": room_id, "from_id": from_id, "kind": kind,
        "orient": orient, "coord": coord, "s": s, "e": e, "width": e - s,
        "hinge": "s", "into": 1, "band": [coord - 0.2, coord + 0.2]
    }


def test_synthetic_stair_missing():
    # Level 1 upper floor with bedroom, no stair -> FAILS STAIR_MISSING
    rooms_fail = [{"id": "ff_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 0, "y_ft": 0, "w_ft": 15, "l_ft": 15}]
    errs_fail = validate_floor(rooms_fail, [], [], [], 30, 50, 0, 0, level=1)
    assert any(e["code"] == "STAIR_MISSING" for e in errs_fail)

    # Level 1 with stair and door -> PASSES STAIR_MISSING
    rooms_pass = [
        {"id": "ff_stair", "name": "STAIR", "category": "stair", "x_ft": 0, "y_ft": 0, "w_ft": 8, "l_ft": 16},
        {"id": "ff_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 8, "y_ft": 0, "w_ft": 15, "l_ft": 15},
        {"id": "ff_bath", "name": "BATH", "category": "bath", "x_ft": 8, "y_ft": 15, "w_ft": 8, "l_ft": 8},
    ]
    doors_pass = [
        make_door("d1", "ff_bed", "STAIR_LINK", orient="v", coord=8.0, s=2.0, e=5.0),
        make_door("d2", "ff_bath", "STAIR_LINK", orient="v", coord=8.0, s=16.0, e=19.0),
    ]
    errs_pass = validate_floor(rooms_pass, doors_pass, [], [], 30, 50, 0, 0, level=1)
    assert not any(e["code"] == "STAIR_MISSING" for e in errs_pass)


def test_synthetic_bath_missing():
    # Floor with bedroom and no bath -> FAILS BATH_MISSING
    rooms_fail = [{"id": "gf_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 0, "y_ft": 0, "w_ft": 15, "l_ft": 15}]
    errs_fail = validate_floor(rooms_fail, [], [], [], 30, 50, 0, 0, level=0)
    assert any(e["code"] == "BATH_MISSING" for e in errs_fail)

    # Floor with bedroom and reachable bath -> PASSES BATH_MISSING
    rooms_pass = [
        {"id": "gf_lounge", "name": "LOUNGE", "category": "lounge", "x_ft": 0, "y_ft": 0, "w_ft": 15, "l_ft": 15},
        {"id": "gf_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 15, "y_ft": 0, "w_ft": 15, "l_ft": 15},
        {"id": "gf_bath", "name": "BATH", "category": "bath", "x_ft": 15, "y_ft": 15, "w_ft": 8, "l_ft": 8},
        {"id": "gf_porch", "name": "CAR PORCH", "category": "porch", "x_ft": 0, "y_ft": 15, "w_ft": 15, "l_ft": 15},
    ]
    doors_pass = [
        make_door("d_main", "gf_lounge", "STREET", kind="main", orient="h", coord=0.0, s=5.0, e=8.0),
        make_door("d_bed", "gf_bed", "gf_lounge", orient="v", coord=15.0, s=5.0, e=8.0),
        make_door("d_bath", "gf_bath", "gf_lounge", orient="v", coord=15.0, s=10.0, e=13.0),
    ]
    errs_pass = validate_floor(rooms_pass, doors_pass, [], [], 30, 50, 0, 0, level=0)
    assert not any(e["code"] == "BATH_MISSING" for e in errs_pass)


def test_synthetic_kitchen_floor():
    # Ground floor without kitchen -> FAILS KITCHEN_FLOOR
    rooms_fail_gf = [
        {"id": "gf_lounge", "name": "LOUNGE", "category": "lounge", "x_ft": 0, "y_ft": 0, "w_ft": 15, "l_ft": 15},
    ]
    errs_fail_gf = validate_floor(rooms_fail_gf, [], [], [], 30, 50, 0, 0, level=0)
    assert any(e["code"] == "KITCHEN_FLOOR" for e in errs_fail_gf)

    # First floor with main kitchen -> FAILS KITCHEN_FLOOR
    rooms_fail_ff = [
        {"id": "ff_kitchen", "name": "MAIN KITCHEN", "category": "kitchen", "x_ft": 0, "y_ft": 0, "w_ft": 10, "l_ft": 12},
    ]
    errs_fail_ff = validate_floor(rooms_fail_ff, [], [], [], 30, 50, 0, 0, level=1)
    assert any(e["code"] == "KITCHEN_FLOOR" for e in errs_fail_ff)

    # Ground floor with main kitchen -> PASSES KITCHEN_FLOOR
    rooms_pass = [
        {"id": "gf_kitchen", "name": "KITCHEN", "category": "kitchen", "x_ft": 0, "y_ft": 0, "w_ft": 10, "l_ft": 12},
    ]
    errs_pass = validate_floor(rooms_pass, [], [], [], 30, 50, 0, 0, level=0)
    assert not any(e["code"] == "KITCHEN_FLOOR" for e in errs_pass)


def test_synthetic_setback_as_room():
    # Side passage modeled inside building or enclosed -> FAILS SETBACK_AS_ROOM
    rooms_fail = [
        {"id": "gf_sp", "name": "SIDE PASSAGE", "category": "room", "x_ft": 5.0, "y_ft": 10.0, "w_ft": 4.0, "l_ft": 15.0},
    ]
    errs_fail = validate_floor(rooms_fail, [], [], [], 35, 65, 0, 0, level=0, side_sb=5.0)
    assert any(e["code"] == "SETBACK_AS_ROOM" for e in errs_fail)

    # Side passage as exterior strip touching boundary with full width -> PASSES SETBACK_AS_ROOM
    rooms_pass = [
        {"id": "gf_sp", "name": "SIDE PASSAGE", "category": "outdoor", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 5.0, "l_ft": 65.0},
    ]
    errs_pass = validate_floor(rooms_pass, [], [], [], 35, 65, 0, 0, level=0, side_sb=5.0)
    assert not any(e["code"] == "SETBACK_AS_ROOM" for e in errs_pass)


def test_synthetic_reachability():
    # Bedroom with no door leading to entrance -> FAILS REACHABILITY
    rooms_fail = [
        {"id": "gf_porch", "name": "PORCH", "category": "porch", "x_ft": 0, "y_ft": 0, "w_ft": 15, "l_ft": 15},
        {"id": "gf_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 15, "y_ft": 0, "w_ft": 15, "l_ft": 15},
    ]
    doors_fail = [
        make_door("d_main", "gf_porch", "STREET", kind="main", orient="h", coord=0.0, s=5.0, e=8.0)
    ]
    errs_fail = validate_floor(rooms_fail, doors_fail, [], [], 30, 50, 0, 0, level=0)
    assert any(e["code"] == "REACHABILITY" for e in errs_fail)

    # Bedroom connected to porch which has main entrance -> PASSES REACHABILITY
    doors_pass = [
        make_door("d_main", "gf_porch", "STREET", kind="main", orient="h", coord=0.0, s=5.0, e=8.0),
        make_door("d_bed", "gf_bed", "gf_porch", orient="v", coord=15.0, s=5.0, e=8.0),
    ]
    errs_pass = validate_floor(rooms_fail, doors_pass, [], [], 30, 50, 0, 0, level=0)
    assert not any(e["code"] == "REACHABILITY" for e in errs_pass)


def test_citation_from_data_verified_quote():
    # Fake bylaw context with known verified_quote rule
    citation = SimpleNamespace(
        rule_id="R_TEST_01", authority="TEST_AUTH", clause="9.8.7", page=42, status="verified_quote"
    )
    rule = SimpleNamespace(citation=citation)
    bylaw_ctx = SimpleNamespace(
        authority="TEST_AUTH",
        rules={"min_habitable_room_width_ft": rule, "min_habitable_room_area_sqft": rule},
        min_habitable_room_width_ft=10.0,
        min_habitable_room_area_sqft=120.0,
    )
    # Undersized bedroom to trigger MIN_ROOM_WIDTH
    rooms = [{"id": "gf_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 0, "y_ft": 0, "w_ft": 7.0, "l_ft": 10.0}]
    errs = validate_floor(rooms, [], [], [], 30, 50, 0, 0, level=0, bylaw_context=bylaw_ctx)
    w_err = next(e for e in errs if e["code"] == "MIN_ROOM_WIDTH")
    assert "[R_TEST_01 TEST_AUTH Clause 9.8.7, p.42, verified_quote]" in w_err["message"]


def test_citation_from_data_unverified_fallback():
    # No rule backs the check -> produces "[engineering default, unverified]"
    rooms = [{"id": "gf_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 0, "y_ft": 0, "w_ft": 7.0, "l_ft": 10.0}]
    errs = validate_floor(rooms, [], [], [], 30, 50, 0, 0, level=0, bylaw_context=None)
    w_err = next(e for e in errs if e["code"] == "MIN_ROOM_WIDTH")
    assert "[engineering default, unverified]" in w_err["message"]


def test_early_bathroom_feasibility_conflict():
    brief = "House, 4 bedrooms, 1 bathroom in total, 2 storeys"
    res = FeasibilityEngine.evaluate(brief, plot_w=35.0, plot_l=65.0, storeys=2, bedrooms=4, bathrooms=1, auto_adjust=False)
    rep = res.to_dict()
    assert rep["feasible"] is False
    assert any("INSUFFICIENT_BATHROOMS" in c["id"] for c in rep["conflict_dicts"])
    opt_ids = [opt.get("option_id", opt.get("id")) for opt in rep.get("options", [])]
    assert "opt_add_baths" in opt_ids
    assert "opt_shared_baths" in opt_ids


def test_prompt_syntax_example_passes_all_validity_gates():
    from generation.design_script import EXAMPLE_SCRIPT, parse_script
    from generation.plan_geometry_engine import analyse_layout
    parsed = parse_script(EXAMPLE_SCRIPT, 30.0, 60.0)
    layout = {"floors": parsed["floors"]}
    geo = analyse_layout(layout, 30.0, 60.0, 7.5, 5.0, 5, 5)
    target_codes = {"STAIR_MISSING", "BATH_MISSING", "KITCHEN_FLOOR", "SETBACK_AS_ROOM", "REACHABILITY"}
    for fl in geo.get("floors", []):
        lvl = fl.get("level", 0)
        errs = validate_floor(
            fl.get("rooms", []), fl.get("doors", []), fl.get("windows", []), fl.get("furniture", []),
            plot_w=30.0, plot_l=60.0, front_sb=7.5, rear_sb=5.0, level=lvl, side_sb=0.0
        )
        gate_errs = [e for e in errs if e.get("level") == "error" and e.get("code") in target_codes]
        assert not gate_errs, f"Level {lvl} failed validity gates: {gate_errs}"


def test_prompt_setbacks_match_gate_setbacks():
    from generation.design_script import build_statutory_constraints_block
    from generation.rag.bylaw_context import get_bylaw_context
    bylaw_ctx = get_bylaw_context("35x65 plot in DHA Lahore", plot_w=35.0, plot_l=65.0, authority="DHA_LAHORE")
    block = build_statutory_constraints_block(bylaw_ctx, 35.0, 65.0, front_sb=10.75, rear_sb=5.375, side_sb=5.375)
    assert "Front Setback >= 10.75 ft" in block
    assert "Rear Setback >= 5.375 ft" in block
    assert "Side Setback >= 5.375 ft" in block

