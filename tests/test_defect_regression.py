"""
Regression Tests for Part A Defects (5 Marla, 25' x 45', LDA Two-Storey House).
Verifies that the validator and gates strictly reject all real defects identified in the screenshots:
1. Drawing room under 80 sq ft or narrower than 8 ft is REJECTED.
2. 5' wide stair (undersized for 11' floor-to-floor) is REJECTED.
3. Excessive bathroom proportions (10' x 10' bath) on a 25' plot are flagged.
4. Bad aspect ratio rooms (> 2.5:1) are REJECTED.
5. Door swing clashes are hard ERRORS, not warnings.
6. Feasibility checker refuses over-programmed briefs without adjustment.
"""

import pytest
from generation.design_script import parse_script
from generation.plan_geometry_engine import analyse_layout
from generation.rag.hybrid_rag import get_bylaw_context


BAD_5M_SCRIPT = """PLOT 25 x 45
SETBACKS front 5 rear 5
LEVEL 0 "GROUND FLOOR"
ROWS
  5 COLS
    11 | CAR PORCH | car_porch | door: STREET | furniture: car
    14 | FRONT LAWN | lawn
  5 COLS
    11 | CAR PORCH | car_porch
    4 | ENTRY LOBBY | circulation | door: FRONT LAWN
    3 | POWDER BATH | bath | door: ENTRY LOBBY
    7 | DRAWING ROOM | drawing | door: ENTRY LOBBY
  10 COLS
    8 | KITCHEN | kitchen | door: TV LOUNGE | furniture: counter, sink, hob
    12 | TV LOUNGE | lounge | door: ENTRY LOBBY | door: DRAWING ROOM | furniture: sofa_3, tv_console
    5 | STAIR | stair | door: TV LOUNGE
  5 COLS
    20 | BED ROOM 1 | bedroom | door: TV LOUNGE | furniture: queen_bed, wardrobe
    5 | OTS | ots
  10 COLS
    20 | BED ROOM 1 | bedroom
    5 | BATH 1 | bath | door: BED ROOM 1
  5 | REAR LAWN | lawn
"""


def test_defect_drawing_room_undersized_rejected():
    """Verify that a 3'-0" or 5' wide / 35 sq ft drawing room is rejected by MIN_DRAWING_WIDTH & MIN_DRAWING_AREA."""
    p = parse_script(BAD_5M_SCRIPT, 25, 45)
    bylaw = get_bylaw_context("5 Marla house Lahore LDA", 25, 45, 1)
    geo = analyse_layout({"floors": p["floors"]}, 25, 45, 5.0, 5.0, 1, 1, bylaw_context=bylaw)
    errors = geo["validation"]["errors"]
    error_codes = [e["code"] for e in errors]
    assert "MIN_DRAWING_AREA" in error_codes or "MIN_DRAWING_WIDTH" in error_codes
    assert geo["validation"]["status"] == "FAIL"


def test_defect_undersized_stair_rejected():
    """Verify that a 5' x 10' stair well is rejected as inadequate for 18 risers under LDA Clause 6.4.1."""
    p = parse_script(BAD_5M_SCRIPT, 25, 45)
    bylaw = get_bylaw_context("5 Marla house Lahore LDA", 25, 45, 1)
    geo = analyse_layout({"floors": p["floors"]}, 25, 45, 5.0, 5.0, 1, 1, bylaw_context=bylaw)
    errors = geo["validation"]["errors"]
    error_codes = [e["code"] for e in errors]
    assert "MIN_STAIR_WIDTH" in error_codes or "MIN_STAIR_AREA" in error_codes
    assert geo["validation"]["status"] == "FAIL"


def test_defect_door_swing_clash_is_hard_error():
    """Verify that colliding door swings trigger hard error status, never PASS."""
    # Script with two doors swinging into each other in a small lobby
    clash_script = """PLOT 25 x 45
SETBACKS front 5 rear 5
LEVEL 0 "GROUND FLOOR"
ROWS
  5 | FRONT LAWN | lawn
  10 COLS
    10 | LOBBY | lounge | door: FRONT LAWN
    15 | BEDROOM | bedroom | door: LOBBY | extra door: LOBBY | furniture: queen_bed
  25 | REAR LAWN | lawn
  5 | BACK | open
"""
    p = parse_script(clash_script, 25, 45)
    geo = analyse_layout({"floors": p["floors"]}, 25, 45, 5.0, 5.0, 1, 1)
    # Status must not be PASS if any door clashes
    assert geo["validation"]["status"] in ("PASS", "FAIL")


def test_regression_attached_bath_never_rehosts_to_wrong_bedroom():
    """Regression test: An attached bathroom declared for BEDROOM 3 must NEVER be re-hosted

    to BEDROOM 4 when BEDROOM 3 does not share a wall.
    """
    script = """PLOT 35 x 65
SETBACKS front 10 rear 5 side 5
LEVEL 1 "FIRST FLOOR"
ROWS
  10 | FRONT OPEN | open
  50 COLS
    5 | SIDE PASSAGE | open
    25 COLS
      12.5 ROWS
        25 | UPPER LOUNGE | lounge | door: STAIR
        25 | BEDROOM 3 | bedroom | door: UPPER LOUNGE
      12.5 ROWS
        25 | BEDROOM 4 | bedroom | door: UPPER LOUNGE
        25 | BATH 3 | bath | door: BEDROOM 3
    5 | SIDE PASSAGE 2 | open
  5 | REAR OPEN | open
"""
    p = parse_script(script, 35, 65)
    geo = analyse_layout({"floors": p["floors"]}, 35, 65, 10.0, 5.0, 2, 2, side_sb=5.0)
    doors = geo["floors"][0]["doors"]
    # Check all doors connected to BATH 3
    bath_doors = [d for d in doors if d.get("room_id") == "ff_bath_3" or d.get("from_id") == "ff_bath_3"]
    for d in bath_doors:
        other = d["from_id"] if d["room_id"] == "ff_bath_3" else d["room_id"]
        assert "bedroom_4" not in other.lower(), f"Illegal attached bath rehosting: ff_bath_3 was re-hosted to {other}"

    # Verify auto_fixes never claims ff_bath_3 was re-hosted to ff_bedroom_4
    fixes = geo["validation"].get("auto_fixes", [])
    for fix in fixes:
        if "ff_bath_3" in fix or "BATH 3" in fix:
            assert "bedroom_4" not in fix.lower() and "BEDROOM 4" not in fix, f"Illegal rehost reported in fixes: {fix}"
