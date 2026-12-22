"""
Unit tests for StructuralQualityGate column continuity and load path validation.
Verifies both True Positives (genuine floating columns) and False Positives (supported by lower walls).
"""
import pytest
from generation.structural_gate import StructuralQualityGate


def test_floating_column_false_positive_supported_by_wall():
    """Upper floor column resting on an interior or party ground-floor wall segment must PASS."""
    plot_w, plot_d = 35.0, 65.0
    floors = {
        "ground": [
            {"id": "gf_porch", "name": "CAR PORCH", "type": "car_porch", "x_ft": 0.0, "y_ft": 10.0, "w_ft": 18.0, "l_ft": 16.0},
            {"id": "gf_drawing", "name": "DRAWING ROOM", "type": "drawing", "x_ft": 18.0, "y_ft": 10.0, "w_ft": 12.0, "l_ft": 16.0},
        ],
        "first": [
            # Bedroom 3 divides at y=15.0 along x=18.0 wall
            {"id": "ff_bed", "name": "BEDROOM", "type": "bedroom", "x_ft": 0.0, "y_ft": 15.0, "w_ft": 18.0, "l_ft": 11.0},
            {"id": "ff_bath", "name": "BATH", "type": "bath", "x_ft": 18.0, "y_ft": 15.0, "w_ft": 6.0, "l_ft": 6.0},
        ]
    }
    report = StructuralQualityGate.evaluate(floors, plot_w, plot_d)
    floating_errors = [e for e in report["errors"] if "FLOATING_COLUMN" in e]
    # Point at (18.0, 15.0) rests on the GF dividing wall between porch and drawing room -> Must NOT fail
    assert len(floating_errors) == 0, f"Expected 0 floating column errors, got: {floating_errors}"


def test_floating_column_true_positive_over_open_lawn():
    """Upper floor column projecting into open ground space (lawn/setback) with no wall or column must FAIL."""
    plot_w, plot_d = 35.0, 65.0
    floors = {
        "ground": [
            # Ground floor house starts at y=20.0 (front lawn is y=0 to y=20.0)
            {"id": "gf_lounge", "name": "LOUNGE", "type": "lounge", "x_ft": 5.0, "y_ft": 20.0, "w_ft": 25.0, "l_ft": 20.0},
        ],
        "first": [
            # First floor overhang cantilevered far into open lawn at y=5.0
            {"id": "ff_bed_floating", "name": "CANTILEVERED BEDROOM", "type": "bedroom", "x_ft": 5.0, "y_ft": 5.0, "w_ft": 15.0, "l_ft": 15.0},
        ]
    }
    report = StructuralQualityGate.evaluate(floors, plot_w, plot_d)
    floating_errors = [e for e in report["errors"] if "FLOATING_COLUMN" in e]
    assert len(floating_errors) > 0, "True positive floating column over open lawn must be flagged as an error"
    assert any("(5.0', 5.0')" in e for e in floating_errors), "Expected floating column at (5.0', 5.0')"


def test_negative_first_floor_wall_over_middle_of_open_porch_fails():
    """First-floor masonry wall placed across the middle of an open car porch must FAIL with FLOATING_UPPER_WALL."""
    plot_w, plot_d = 35.0, 65.0
    floors = {
        "ground": [
            # Open car porch from y=10.0 to y=26.0 (length 16.0 ft)
            {"id": "gf_porch", "name": "CAR PORCH", "type": "car_porch", "x_ft": 0.0, "y_ft": 10.0, "w_ft": 18.0, "l_ft": 16.0},
            {"id": "gf_drawing", "name": "DRAWING ROOM", "type": "drawing", "x_ft": 18.0, "y_ft": 10.0, "w_ft": 12.0, "l_ft": 16.0},
        ],
        "first": [
            # Bedroom dividing wall sits at y=18.0 across the open porch (x=0 to x=18)
            {"id": "ff_bed_front", "name": "FRONT BEDROOM", "type": "bedroom", "x_ft": 0.0, "y_ft": 10.0, "w_ft": 18.0, "l_ft": 8.0},
            {"id": "ff_bed_back", "name": "REAR BEDROOM", "type": "bedroom", "x_ft": 0.0, "y_ft": 18.0, "w_ft": 18.0, "l_ft": 8.0},
        ]
    }
    report = StructuralQualityGate.evaluate(floors, plot_w, plot_d)
    wall_errors = [e for e in report["errors"] if "FLOATING_UPPER_WALL" in e]
    assert len(wall_errors) > 0, f"Expected FLOATING_UPPER_WALL error over open car porch, got: {report['errors']}"
    assert any("car porch" in e.lower() for e in wall_errors)


def test_upper_wall_over_enclosed_drawing_room_emits_transfer_beam_warning():
    """Upper floor wall spanning across ground-floor drawing room (span <= 20 ft) emits TRANSFER_BEAM warning."""
    plot_w, plot_d = 35.0, 65.0
    floors = {
        "ground": [
            {"id": "gf_porch", "name": "CAR PORCH", "type": "car_porch", "x_ft": 0.0, "y_ft": 10.0, "w_ft": 18.0, "l_ft": 16.0},
            # Drawing room is 11.5 ft wide (x: 18.0 to 29.5)
            {"id": "gf_drawing", "name": "DRAWING ROOM", "type": "drawing", "x_ft": 18.0, "y_ft": 10.0, "w_ft": 11.5, "l_ft": 16.0},
        ],
        "first": [
            # Bath 3 divides across drawing room at y=15.25 (span = 11.5 ft)
            {"id": "ff_bed_3", "name": "BEDROOM 3", "type": "bedroom", "x_ft": 0.0, "y_ft": 10.0, "w_ft": 18.0, "l_ft": 16.0},
            {"id": "ff_bath_3", "name": "BATH 3", "type": "bath", "x_ft": 18.0, "y_ft": 15.25, "w_ft": 11.5, "l_ft": 6.0},
        ]
    }
    report = StructuralQualityGate.evaluate(floors, plot_w, plot_d)
    transfer_warnings = [w for w in report["warnings"] if "TRANSFER_BEAM" in w]
    assert len(transfer_warnings) > 0, f"Expected TRANSFER_BEAM warning, got: {report['warnings']}"
    assert any("DRAWING ROOM" in w and "11.5" in w for w in transfer_warnings)
    assert any("engineer" in w.lower() for w in transfer_warnings)


def test_all_saved_multi_storey_projects_structural_continuity():
    """Validates that all multi-storey projects in tests/fixtures/ pass structural continuity without false positives."""
    import json
    from pathlib import Path

    fixtures_dir = Path("tests/fixtures")
    assert fixtures_dir.exists(), "tests/fixtures directory not found"

    checked = 0
    for p_dir in sorted(fixtures_dir.iterdir()):
        if not p_dir.is_dir():
            continue
        p_geom = p_dir / "layout_geometry.json"
        if not p_geom.exists():
            continue
        with open(p_geom, "r", encoding="utf-8") as gf:
            geom = json.load(gf)

        fl_list = geom.get("floors", [])
        if len(fl_list) < 2:
            continue

        floors = {}
        for fl in fl_list:
            lvl = fl.get("level")
            key = "ground" if lvl == 0 else ("first" if lvl == 1 else "roof")
            floors[key] = fl.get("rooms", [])

        if not floors.get("ground") or not floors.get("first"):
            continue

        pw = float(geom.get("plot_width_ft", 35.0))
        pl = float(geom.get("plot_length_ft", 65.0))

        report = StructuralQualityGate.evaluate(floors, pw, pl)
        floating_errs = [e for e in report["errors"] if "FLOATING_COLUMN" in e]
        assert len(floating_errs) == 0, f"Fixture project {p_dir.name} failed with floating columns: {floating_errs}"
        checked += 1

    assert checked >= 5, f"Expected at least 5 multi-storey fixture projects tested, checked: {checked}"


def test_screenshot_regression_project():
    """Regression test for the screenshot project (archi_35x65_modern_con_e0f863)."""
    import json
    from pathlib import Path

    proj_path = Path("tests/fixtures/e0f863/layout_geometry.json")
    if not proj_path.exists():
        pytest.skip("Screenshot project layout_geometry.json not found")

    with open(proj_path, "r", encoding="utf-8") as f:
        geom = json.load(f)

    floors = {}
    for fl in geom.get("floors", []):
        lvl = fl.get("level")
        key = "ground" if lvl == 0 else ("first" if lvl == 1 else "roof")
        floors[key] = fl.get("rooms", [])

    plot_w = geom.get("plot_width_ft", 35.0)
    plot_d = geom.get("plot_length_ft", 65.0)

    report = StructuralQualityGate.evaluate(floors, plot_w, plot_d)
    floating_errors = [e for e in report["errors"] if "FLOATING_COLUMN" in e]
    assert len(floating_errors) == 0, f"Screenshot project must have 0 FLOATING_COLUMN errors, found: {floating_errors}"
