"""tests/test_typology_hard_gates.py
Task C4: Room-size bounds are hard gates (engineering defaults, unverified).
Tests reproducing the dbee1b failures:
1. car porch 29'-6" x 9'-3" -> OVERSIZED_PORCH, BAD_ASPECT_RATIO, CAR_PORCH_TOO_SMALL
2. stair 14'-9" x 11'-9" (ground) vs 14'-9" x 15'-6" (first), in different bands -> CORE_MOVED / STAIR_NOT_ALIGNED / OVERSIZED_STAIR
3. bedroom 2 7'-3" wide (UNDERSIZED_ROOM / MIN_ROOM_WIDTH); bedroom 3 29'-6" wide (OVERSIZED_BEDROOM)
4. bath 1 4'-3" x 14'-9" (BAD_ASPECT_RATIO); servant bath 29'-6" x 17'-3" (OVERSIZED_SERVANT_BATH)
5. front balcony 35' x 14' over whole front setback (UNSUPPORTED_TERRACE / TERRACE_UNSUPPORTED)
"""
import copy
import json
import os
import pytest

from generation.plan_geometry_engine import analyse_layout, validate_floor, validate_vertical


@pytest.fixture
def dbee1b_layout():
    path = os.path.join("output", "web_generated", "archi_35x65_modern_con_dbee1b", "layout_geometry.json")
    if not os.path.exists(path):
        pytest.skip("this saved design is only on the developer's computer")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_dbee1b_car_porch_bounds(dbee1b_layout):
    """car porch 29'-6\" x 9'-3\" fails with OVERSIZED_PORCH, BAD_ASPECT_RATIO, or CAR_PORCH_TOO_SMALL."""
    res = analyse_layout(dbee1b_layout, 35.0, 65.0, 10.75, 5.375, bedrooms=4, bathrooms=4)
    errors = res.get("validation", {}).get("errors", [])
    error_codes = {e["code"] for e in errors}
    assert any(c in error_codes for c in ("OVERSIZED_PORCH", "BAD_ASPECT_RATIO", "CAR_PORCH_TOO_SMALL")), (
        f"Expected porch size error, got codes: {error_codes}"
    )


def test_dbee1b_stair_misalignment_and_bounds(dbee1b_layout):
    """stair 14'-9\" x 11'-9\" (GF) vs 14'-9\" x 15'-6\" (FF) fails with CORE_MOVED or STAIR_NOT_ALIGNED or OVERSIZED_STAIR."""
    res = analyse_layout(dbee1b_layout, 35.0, 65.0, 10.75, 5.375, bedrooms=4, bathrooms=4)
    errors = res.get("validation", {}).get("errors", [])
    error_codes = {e["code"] for e in errors}
    assert any(c in error_codes for c in ("CORE_MOVED", "STAIR_NOT_ALIGNED", "OVERSIZED_STAIR")), (
        f"Expected stair continuity/size error, got codes: {error_codes}"
    )


def test_dbee1b_bedroom_bounds(dbee1b_layout):
    """bedroom 2 7'-3\" wide fails MIN_ROOM_WIDTH/UNDERSIZED_ROOM; bedroom 3 29'-6\" wide fails OVERSIZED_BEDROOM."""
    res = analyse_layout(dbee1b_layout, 35.0, 65.0, 10.75, 5.375, bedrooms=4, bathrooms=4)
    errors = res.get("validation", {}).get("errors", [])
    error_codes = {e["code"] for e in errors}
    assert any(c in error_codes for c in ("MIN_ROOM_WIDTH", "UNDERSIZED_ROOM")), (
        f"Expected undersized bedroom error, got codes: {error_codes}"
    )
    assert "OVERSIZED_BEDROOM" in error_codes, (
        f"Expected OVERSIZED_BEDROOM for 29'-6\" bedroom, got codes: {error_codes}"
    )


def test_dbee1b_bath_proportions_and_bounds(dbee1b_layout):
    """bath 1 4'-3\" x 14'-9\" fails BAD_ASPECT_RATIO; servant bath 29'-6\" x 17'-3\" fails OVERSIZED_SERVANT_BATH."""
    # Test synthetic bath 1 with aspect ratio 14.75 / 4.25 = 3.47
    rooms = [{
        "id": "test_bath_1", "name": "BATH 1", "category": "bath",
        "x_ft": 20.0, "y_ft": 40.0, "w_ft": 4.25, "l_ft": 14.75
    }]
    issues = validate_floor(rooms, [], [], [], 35.0, 65.0, 10.0, 7.0, 0)
    codes = {i["code"] for i in issues}
    assert "BAD_ASPECT_RATIO" in codes, f"Expected BAD_ASPECT_RATIO for 4.25x14.75 bath, got {codes}"

    # dbee1b servant bath on roof
    res = analyse_layout(dbee1b_layout, 35.0, 65.0, 10.75, 5.375, bedrooms=4, bathrooms=4)
    errors = res.get("validation", {}).get("errors", [])
    error_codes = {e["code"] for e in errors}
    assert "OVERSIZED_SERVANT_BATH" in error_codes, (
        f"Expected OVERSIZED_SERVANT_BATH for 29.5x17.25 servant bath, got codes: {error_codes}"
    )


def test_dbee1b_unsupported_front_balcony(dbee1b_layout):
    """front balcony 35' x 14' over front setback fails UNSUPPORTED_TERRACE / TERRACE_UNSUPPORTED."""
    res = analyse_layout(dbee1b_layout, 35.0, 65.0, 10.75, 5.375, bedrooms=4, bathrooms=4)
    errors = res.get("validation", {}).get("errors", [])
    error_codes = {e["code"] for e in errors}
    assert any(c in error_codes for c in ("UNSUPPORTED_TERRACE", "TERRACE_UNSUPPORTED")), (
        f"Expected unsupported terrace error for 35'x14' front balcony, got codes: {error_codes}"
    )


# ---------------------------------------------------------------------------
# G2 PLAN-QUALITY GATES TESTS
# ---------------------------------------------------------------------------

def test_g2_furniture_outside_room_and_crosses_wall():
    """Furniture extending outside host room polygon triggers FURNITURE_OUTSIDE_ROOM & FURNITURE_CROSSES_WALL."""
    rooms = [{"id": "r1", "name": "BEDROOM 1", "category": "bedroom", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 12.0, "l_ft": 14.0}]
    furniture = [
        {"id": "bed1", "type": "bed_queen", "room_id": "r1", "x": 10.0, "y": 2.0, "w": 5.0, "h": 6.5}
    ]
    issues = validate_floor(rooms, [], [], furniture, 25.0, 45.0, 5.0, 5.0, 0)
    codes = {i["code"] for i in issues}
    assert "FURNITURE_OUTSIDE_ROOM" in codes
    assert "FURNITURE_CROSSES_WALL" in codes


def test_g2_key_furniture_missing():
    """Habitable enclosed rooms missing primary key furniture trigger KEY_FURNITURE_MISSING."""
    rooms = [
        {"id": "r1", "name": "BEDROOM 1", "category": "bedroom", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 12.0, "l_ft": 14.0},
        {"id": "k1", "name": "KITCHEN", "category": "kitchen", "x_ft": 12.0, "y_ft": 0.0, "w_ft": 8.0, "l_ft": 10.0},
    ]
    issues = validate_floor(rooms, [], [], [], 25.0, 45.0, 5.0, 5.0, 0)
    codes = {i["code"] for i in issues}
    assert "KEY_FURNITURE_MISSING" in codes


def test_g2_bed_symbol_invalid():
    """Non-standard bed dimensions trigger BED_SYMBOL_INVALID."""
    rooms = [{"id": "r1", "name": "BEDROOM 1", "category": "bedroom", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 16.0, "l_ft": 16.0}]
    furniture = [
        {"id": "bed_bad", "type": "bed_giant", "room_id": "r1", "x": 2.0, "y": 2.0, "w": 10.0, "h": 10.0}
    ]
    issues = validate_floor(rooms, [], [], furniture, 25.0, 45.0, 5.0, 5.0, 0)
    codes = {i["code"] for i in issues}
    assert "BED_SYMBOL_INVALID" in codes


def test_g2_bath_access():
    """Bathroom connecting only to exterior/outdoor space triggers BATH_ACCESS."""
    rooms = [
        {"id": "b1", "name": "BATH 1", "category": "bath", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 6.0, "l_ft": 6.0},
        {"id": "lawn", "name": "REAR LAWN", "category": "outdoor", "x_ft": 6.0, "y_ft": 0.0, "w_ft": 10.0, "l_ft": 6.0},
    ]
    doors = [{"room_id": "b1", "from_id": "lawn", "orient": "v", "coord": 6.0, "s": 1.0, "e": 3.5, "width": 2.5, "kind": "single", "into": 1, "hinge": "s", "band": (5.8, 6.2)}]
    issues = validate_floor(rooms, doors, [], [], 25.0, 45.0, 5.0, 5.0, 0)
    codes = {i["code"] for i in issues}
    assert "BATH_ACCESS" in codes


def test_g2_enclosed_role_open():
    """Enclosed role with outdoor category triggers ENCLOSED_ROLE_OPEN."""
    rooms = [{"id": "r1", "name": "BEDROOM 1", "category": "outdoor", "role": "bedroom", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 12.0, "l_ft": 14.0}]
    issues = validate_floor(rooms, [], [], [], 25.0, 45.0, 5.0, 5.0, 0)
    codes = {i["code"] for i in issues}
    assert "ENCLOSED_ROLE_OPEN" in codes


def test_g2_porch_depth_and_kitchen_size_warnings():
    """Porch depth < 18 ft and 10M+ kitchen < 100 sq ft trigger warnings."""
    rooms = [
        {"id": "p1", "name": "CAR PORCH", "category": "porch", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 10.0, "l_ft": 15.0},
        {"id": "k1", "name": "KITCHEN", "category": "kitchen", "x_ft": 10.0, "y_ft": 0.0, "w_ft": 8.0, "l_ft": 10.0},
    ]
    issues = validate_floor(rooms, [], [], [], 35.0, 65.0, 10.0, 7.0, 0)
    codes = {i["code"] for i in issues}
    assert "PORCH_DEPTH" in codes
    assert "KITCHEN_SIZE" in codes

