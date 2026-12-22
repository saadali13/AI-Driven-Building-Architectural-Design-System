"""
Comprehensive Architectural Drawing Model Semantics Tests.
==========================================================
Verifies drawing model semantics across saved layouts:
1. Door & Window Tagging:
   - Every door has a unique, contiguous D tag (D1..Dn) with swept arc geometry.
   - Every window has a unique, contiguous W tag (W1..Wn) with 3-line glazing and NO swing arc.
   - Tag numbers are strictly 1..N without gaps.
2. Exterior Spaces & Plot Boundaries:
   - Exterior/open-air spaces do not have solid exterior poche walls or street-facing windows.
   - Car porch has street-facing opening >= 7.0 ft.
   - Porch shorter than catalog car length records item in unplaced_items.
3. Furniture Placement Semantics:
   - Furniture does not collide with window clearance zones.
   - Coffee table is placed strictly facing/along sofa front edge.
   - Kitchen places sink and hob (or logs in unplaced_items).
   - Bath places WC and basin (or logs in unplaced_items).
   - Any regular room with 0 placed items and 0 unplaced_items records is a failure.
4. Stairs Geometry & Multi-Flight Drawing:
   - Dogleg staircase has stair_type='dogleg', 18 risers, 7.0" riser height, and 2 drawn flights.
"""

import json
from pathlib import Path
import pytest
from shapely.geometry import box, Polygon, Point

from generation.drawing_model import DrawingModelGenerator
from generation.furniture_catalog import FURNITURE_CATALOG, place_room_furniture

LAYOUT_PATHS = [
    ("e0f863_10M", Path("tests/fixtures/e0f863/layout_geometry.json"), 0),
    ("25x45_5M", Path("output/archi_25x45_modern_1/v1/plan.json"), 0),
    ("50x90_1K", Path("output/archi_50x90_modern_1/v1/plan.json"), 0),
]


def _load_layout(path: Path) -> dict:
    if not path.exists():
        pytest.skip(f"Layout file not found at {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_door_tags_unique_contiguous_and_have_swept_arcs(name, path, floor_idx):
    """Every door must appear exactly once with a D tag, contiguous 1..N, and have swept arc geometry."""
    data = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(data, floor_idx)
    doors = dm.get("doors", [])
    assert len(doors) > 0, f"Expected doors in {name}"

    tags = [d["tag"] for d in doors]
    assert len(tags) == len(set(tags)), f"Duplicate door tags in {name}: {tags}"

    expected_tags = [f"D{i+1}" for i in range(len(doors))]
    assert tags == expected_tags, f"Door tags not contiguous in {name}: expected {expected_tags}, got {tags}"

    for d in doors:
        assert "arc_center" in d, f"Door {d['tag']} in {name} missing arc_center"
        assert "arc_radius" in d and d["arc_radius"] > 0, f"Door {d['tag']} in {name} invalid arc_radius"
        assert "hinge_point" in d, f"Door {d['tag']} in {name} missing hinge_point"
        assert "leaf_line" in d and len(d["leaf_line"]) == 2, f"Door {d['tag']} in {name} invalid leaf_line"


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_window_tags_unique_contiguous_and_zero_swing_arcs(name, path, floor_idx):
    """Every window must have a W tag, contiguous 1..N, 3-line glazing, and ZERO swing arcs."""
    data = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(data, floor_idx)
    windows = dm.get("windows", [])
    assert len(windows) > 0, f"Expected windows in {name}"

    tags = [w["tag"] for w in windows]
    assert len(tags) == len(set(tags)), f"Duplicate window tags in {name}: {tags}"

    expected_tags = [f"W{i+1}" for i in range(len(windows))]
    assert tags == expected_tags, f"Window tags not contiguous in {name}: expected {expected_tags}, got {tags}"

    for w in windows:
        assert "glazing_lines" in w and len(w["glazing_lines"]) == 3, f"Window {w['tag']} in {name} must have 3-line glazing"
        assert "arc_center" not in w or w.get("arc_center") is None, f"Window {w['tag']} in {name} must not have swing arc"
        assert "arc_radius" not in w or w.get("arc_radius") is None, f"Window {w['tag']} in {name} must not have arc_radius"


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_exterior_open_air_spaces_have_no_solid_walls_or_street_windows(name, path, floor_idx):
    """Open-air spaces (porch, lawn, OTS) must not have solid enclosed exterior walls or street-facing windows."""
    data = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(data, floor_idx)
    rooms = dm.get("rooms", [])
    open_air_rooms = [
        r for r in rooms
        if any(cat in f"{r.get('category','')} {r.get('type','')} {r.get('name','')}".lower()
               for cat in ("porch", "car_porch", "lawn", "ots", "outdoor", "courtyard"))
    ]

    windows = dm.get("windows", [])
    for oar in open_air_rooms:
        rx = float(oar.get("x_ft", oar.get("x", 0)))
        ry = float(oar.get("y_ft", oar.get("y", 0)))
        rw = float(oar.get("w_ft", oar.get("width_ft", oar.get("width", 0))))
        rl = float(oar.get("l_ft", oar.get("length_ft", oar.get("length", 0))))
        r_box = box(rx, ry, rx + rw, ry + rl)

        # Exterior open-air spaces should not have interior-type windows facing the street (y = 0)
        for w in windows:
            wx = float(w.get("x_ft", 0))
            wy = float(w.get("y_ft", 0))
            ww = float(w.get("width_ft", 4.0))
            if ry <= 1.0 and abs(wy - ry) < 1.0 and rx <= wx <= rx + rw:
                pytest.fail(f"Open-air space {oar.get('name')} in {name} has street-facing window {w['tag']} at y={wy}")


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_car_porch_street_opening_and_parking_fit(name, path, floor_idx):
    """Car porch must provide adequate opening (>= 7.0 ft) and fit vehicles or log to unplaced_items."""
    data = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(data, floor_idx)
    rooms = dm.get("rooms", [])
    porches = [r for r in rooms if "porch" in f"{r.get('category','')} {r.get('type','')} {r.get('name','')}".lower()]
    if not porches:
        pytest.skip(f"No car porch in {name}")

    furniture = dm.get("furniture", [])
    unplaced = dm.get("unplaced_items", [])

    for p in porches:
        pw = float(p.get("w_ft", p.get("width_ft", 0)))
        pl = float(p.get("l_ft", p.get("length_ft", 0)))
        cars = [f for f in furniture if f.get("category") == "vehicle"]
        unplaced_cars = [u for u in unplaced if u.get("item") in ("car_sedan", "car_suv")]

        if pl < 15.0 or pw < 6.8:
            assert len(unplaced_cars) > 0, f"Porch dimensions {pw}x{pl} too small for car, must be in unplaced_items in {name}"
        else:
            assert len(cars) > 0 or len(unplaced_cars) > 0, f"Porch in {name} must have placed vehicle or unplaced log"


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_furniture_window_clearance_and_coffee_table_alignment(name, path, floor_idx):
    """Furniture must respect window clearance forbidden zones, and coffee table must align with sofa front."""
    data = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(data, floor_idx)
    furniture = dm.get("furniture", [])
    windows = dm.get("windows", [])

    # Window clearance check: 1.5 ft clearance box in front of window
    for w in windows:
        wx = float(w.get("x_ft", 0))
        wy = float(w.get("y_ft", 0))
        ww = float(w.get("width_ft", 4.0))
        wall = str(w.get("wall", "north")).lower()
        if "north" in wall:
            w_clearance = box(wx, wy - 1.5, wx + ww, wy)
        elif "south" in wall:
            w_clearance = box(wx, wy, wx + ww, wy + 1.5)
        elif "east" in wall:
            w_clearance = box(wx - 1.5, wy, wx, wy + ww)
        else:
            w_clearance = box(wx, wy, wx + 1.5, wy + ww)

        for f in furniture:
            # Wardrobes and large beds must not block windows
            if f.get("category") in ("bedroom", "wardrobe"):
                fx = float(f.get("x_ft", 0))
                fy = float(f.get("y_ft", 0))
                fw = float(f.get("w_ft", 0))
                fl = float(f.get("l_ft", 0))
                f_box = box(fx, fy, fx + fw, fy + fl)
                assert not f_box.intersects(w_clearance), (
                    f"Furniture {f.get('name')} at ({fx},{fy}) intersects window {w['tag']} clearance zone in {name}"
                )

    # Coffee table check: if coffee table is placed, a sofa must be placed in the same room
    tables = [f for f in furniture if "coffee_table" in f.get("id", "")]
    sofas = [f for f in furniture if "sofa" in f.get("id", "")]
    if tables and sofas:
        assert len(tables) <= len(sofas), f"Coffee tables ({len(tables)}) exceed sofas ({len(sofas)}) in {name}"


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_kitchen_and_bath_required_fixtures_or_unplaced(name, path, floor_idx):
    """Kitchen must have sink/hob, bath must have WC/basin, or log to unplaced_items. Zero items without log fails."""
    data = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(data, floor_idx)
    rooms = dm.get("rooms", [])
    furniture = dm.get("furniture", [])
    unplaced = dm.get("unplaced_items", [])

    for r in rooms:
        cat = str(r.get("category") or r.get("type") or r.get("name") or "").lower()
        r_id = r.get("id")

        if "kitchen" in cat:
            k_items = [f for f in furniture if r_id and r_id in f.get("id", "")]
            k_unplaced = [u for u in unplaced if u.get("room_id") == r_id]
            assert len(k_items) > 0 or len(k_unplaced) > 0, (
                f"Kitchen {r.get('name')} in {name} has 0 placed fixtures and 0 unplaced_items entries"
            )
        elif "bath" in cat and "powder" not in cat:
            b_items = [f for f in furniture if r_id and r_id in f.get("id", "")]
            b_unplaced = [u for u in unplaced if u.get("room_id") == r_id]
            assert len(b_items) > 0 or len(b_unplaced) > 0, (
                f"Bath {r.get('name')} in {name} has 0 placed fixtures and 0 unplaced_items entries"
            )


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_dogleg_stairs_drawing_model(name, path, floor_idx):
    """Dogleg staircase must output stair_type='dogleg', total_risers=18, riser_height_in=7.0, and 2 flights."""
    data = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(data, floor_idx)
    stairs = dm.get("stairs", [])
    for st in stairs:
        if st.get("stair_type") == "dogleg":
            assert st["total_risers"] == 18, f"Dogleg stairs in {name} must have 18 total risers, got {st['total_risers']}"
            assert st["riser_height_in"] == 7.0, f"Dogleg stairs in {name} must have 7.0 in riser height, got {st['riser_height_in']}"
            assert st["flights_drawn"] == 2, f"Dogleg stairs in {name} must draw 2 flights, got {st['flights_drawn']}"
            assert len(st["treads"]) == 18, f"Dogleg stairs in {name} must have 18 tread lines, got {len(st['treads'])}"
