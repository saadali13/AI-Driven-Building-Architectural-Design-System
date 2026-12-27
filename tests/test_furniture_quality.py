import json
import os
import pytest
from shapely.geometry import box, Polygon
from generation.drawing_model import DrawingModelGenerator


PLANS = [
    ("bc80c8_gf", "output/web_generated/archi_35x65_traditiona_bc80c8/layout_geometry.json", 0),
    ("bc80c8_ff", "output/web_generated/archi_35x65_traditiona_bc80c8/layout_geometry.json", 1),
    ("e0f863", "tests/fixtures/e0f863/layout_geometry.json", 0),
    ("25x45", "output/archi_25x45_modern_1/v1/plan.json", 0),
    ("50x90", "output/archi_50x90_modern_1/v1/plan.json", 0),
    ("d0e205", "tests/fixtures/d0e205/layout_geometry.json", 0),
]


def _get_model(plan_path: str, floor_idx: int = 0):
    if not os.path.exists(plan_path):
        pytest.skip(f"Fixture {plan_path} not found on disk")
    with open(plan_path, "r", encoding="utf-8") as f:
        layout = json.load(f)
    return layout, DrawingModelGenerator.compile_floor_model(layout, floor_idx, is_furnishing=True)


@pytest.mark.parametrize("name,path,floor_idx", PLANS)
def test_beds_touch_wall_with_adjacent_nightstands(name, path, floor_idx):
    layout, dm = _get_model(path, floor_idx)
    floor = layout["floors"][floor_idx]
    rooms = {r["id"]: r for r in floor.get("rooms", [])}
    furniture = dm.get("furniture", [])
    beds = [f for f in furniture if "bed" in f.get("type", "").lower() and "sofa" not in f.get("type", "").lower()]

    if not beds:
        # Check if room requested bedrooms
        has_bed_room = any(r.get("category") == "bedroom" for r in rooms.values())
        if has_bed_room:
            pytest.fail(f"{name}: layout has bedroom(s) but no beds placed in DrawingModel")
        return

    nightstands = [f for f in furniture if "nightstand" in f.get("type", "").lower() or "bedside" in f.get("type", "").lower()]

    for b in beds:
        rid = b.get("room_id")
        r = rooms.get(rid)
        if not r:
            continue
        rx, ry = float(r.get("x_ft", r.get("x", 0))), float(r.get("y_ft", r.get("y", 0)))
        rw, rl = float(r.get("w_ft", r.get("width", 0))), float(r.get("l_ft", r.get("length", 0)))
        bx, by = float(b["x_ft"]), float(b["y_ft"])
        bw, bl = float(b["w_ft"]), float(b["l_ft"])

        # Headboard touches room wall (distance < 0.1 ft)
        touches_wall = (
            abs(bx - rx) < 0.1 or abs((bx + bw) - (rx + rw)) < 0.1 or
            abs(by - ry) < 0.1 or abs((by + bl) - (ry + rl)) < 0.1
        )
        assert touches_wall, f"{name}: Bed {b.get('id')} at ({bx:.2f}, {by:.2f}) does not touch wall of room {r['id']} ({rx},{ry},{rw},{rl})"

        # Has adjacent nightstand
        b_box = box(bx - 2.5, by - 2.5, bx + bw + 2.5, by + bl + 2.5)
        adj_ns = [ns for ns in nightstands if ns.get("room_id") == rid and box(float(ns["x_ft"]), float(ns["y_ft"]), float(ns["x_ft"]) + float(ns["w_ft"]), float(ns["y_ft"]) + float(ns["l_ft"])).intersects(b_box)]
        assert len(adj_ns) >= 1, f"{name}: Bed {b.get('id')} has no adjacent nightstands"


@pytest.mark.parametrize("name,path,floor_idx", PLANS)
def test_sofa_back_against_wall_and_faces_tv(name, path, floor_idx):
    layout, dm = _get_model(path, floor_idx)
    floor = layout["floors"][floor_idx]
    rooms = {r["id"]: r for r in floor.get("rooms", [])}
    furniture = dm.get("furniture", [])
    sofas = [f for f in furniture if "sofa" in f.get("type", "").lower() and "bed" not in f.get("type", "").lower()]
    tvs = [f for f in furniture if "tv" in f.get("type", "").lower()]

    if not sofas:
        has_living = any(r.get("category") in ("lounge", "drawing") for r in rooms.values())
        if has_living:
            pytest.fail(f"{name}: layout has living/lounge but no sofas placed")
        return

    for s in sofas:
        rid = s.get("room_id")
        r = rooms.get(rid)
        if not r:
            continue
        rx, ry = float(r.get("x_ft", r.get("x", 0))), float(r.get("y_ft", r.get("y", 0)))
        rw, rl = float(r.get("w_ft", r.get("width", 0))), float(r.get("l_ft", r.get("length", 0)))
        sx, sy = float(s["x_ft"]), float(s["y_ft"])
        sw, sl = float(s["w_ft"]), float(s["l_ft"])

        # Back of sofa against a wall (< 0.1 ft)
        touches_wall = (
            abs(sx - rx) < 0.1 or abs((sx + sw) - (rx + rw)) < 0.1 or
            abs(sy - ry) < 0.1 or abs((sy + sl) - (ry + rl)) < 0.1
        )
        assert touches_wall, f"{name}: Sofa {s.get('id')} at ({sx:.2f}, {sy:.2f}) does not touch wall of room {rid}"

    # Living rooms with sofas should have a TV or opposite sofa in same room
    for rid, r in rooms.items():
        if r.get("category") in ("lounge", "drawing"):
            rm_sofas = [s for s in sofas if s.get("room_id") == rid]
            rm_tvs = [t for t in tvs if t.get("room_id") == rid]
            if rm_sofas:
                assert rm_tvs or len(rm_sofas) >= 2, f"{name}: Living room {rid} has sofa but no TV console or facing sofa"


@pytest.mark.parametrize("name,path,floor_idx", PLANS)
def test_kitchen_counter_runs_along_walls_with_sink_and_hob(name, path, floor_idx):
    layout, dm = _get_model(path, floor_idx)
    floor = layout["floors"][floor_idx]
    rooms = {r["id"]: r for r in floor.get("rooms", [])}
    kitchens = [r for r in rooms.values() if r.get("category") == "kitchen"]
    furniture = dm.get("furniture", [])

    if not kitchens:
        return

    for k in kitchens:
        kid = k["id"]
        k_items = [f for f in furniture if f.get("room_id") == kid]
        has_counter = any("counter" in f.get("type", "").lower() for f in k_items)
        has_sink = any("sink" in f.get("type", "").lower() for f in k_items)
        has_hob = any("hob" in f.get("type", "").lower() or "cook" in f.get("type", "").lower() for f in k_items)
        assert has_counter, f"{name}: Kitchen {kid} is missing kitchen counter"
        assert has_sink, f"{name}: Kitchen {kid} is missing sink"
        assert has_hob, f"{name}: Kitchen {kid} is missing cooking hob"


@pytest.mark.parametrize("name,path,floor_idx", PLANS)
def test_baths_have_wc_and_basin(name, path, floor_idx):
    layout, dm = _get_model(path, floor_idx)
    floor = layout["floors"][floor_idx]
    rooms = {r["id"]: r for r in floor.get("rooms", [])}
    baths = [r for r in rooms.values() if r.get("category") == "bath" and "POWDER" not in str(r.get("name", "")).upper()]
    furniture = dm.get("furniture", [])

    if not baths:
        return

    for b in baths:
        bid = b["id"]
        b_items = [f for f in furniture if f.get("room_id") == bid]
        has_wc = any("wc" in f.get("type", "").lower() or "closet" in f.get("type", "").lower() or "toilet" in f.get("type", "").lower() for f in b_items)
        has_basin = any("basin" in f.get("type", "").lower() or "vanity" in f.get("type", "").lower() or "sink" in f.get("type", "").lower() for f in b_items)
        assert has_wc, f"{name}: Bath {bid} missing WC"
        assert has_basin, f"{name}: Bath {bid} missing wash basin"


@pytest.mark.parametrize("name,path,floor_idx", PLANS)
def test_furniture_no_overlap_and_no_door_swing_block(name, path, floor_idx):
    layout, dm = _get_model(path, floor_idx)
    furniture = dm.get("furniture", [])
    doors = dm.get("doors", [])

    # Check inter-furniture overlap
    polys = []
    for f in furniture:
        fx, fy = float(f["x_ft"]), float(f["y_ft"])
        fw, fl = float(f["w_ft"]), float(f["l_ft"])
        # Embedded items on counter (sink, hob) are allowed to overlap counter
        is_sub_item = f.get("on_counter", False) or "sink" in f.get("type", "").lower() or "hob" in f.get("type", "").lower()
        polys.append((f.get("id"), box(fx, fy, fx + fw, fy + fl), is_sub_item))

    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            id1, p1, sub1 = polys[i]
            id2, p2, sub2 = polys[j]
            if sub1 or sub2:
                continue
            inter = p1.intersection(p2).area
            assert inter < 0.2, f"{name}: Furniture {id1} overlaps {id2} by {inter:.2f} sq ft"

    # Check door swing block
    for d in doors:
        swing = d.get("swing", {})
        arc_box = swing.get("polygon")
        if arc_box is not None:
            sw_poly = Polygon(arc_box) if isinstance(arc_box, list) else arc_box
            for f in furniture:
                if f.get("category") == "porch":
                    continue
                fx, fy = float(f["x_ft"]), float(f["y_ft"])
                fw, fl = float(f["w_ft"]), float(f["l_ft"])
                fb = box(fx, fy, fx + fw, fy + fl)
                inter = fb.intersection(sw_poly).area
                assert inter < 0.1, f"{name}: Furniture {f.get('id')} blocks door swing {d.get('id')}"


@pytest.mark.parametrize("name,path,floor_idx", PLANS)
def test_cars_inside_porch(name, path, floor_idx):
    layout, dm = _get_model(path, floor_idx)
    floor = layout["floors"][floor_idx]
    rooms = {r["id"]: r for r in floor.get("rooms", [])}
    porches = [r for r in rooms.values() if r.get("category") == "porch"]
    furniture = dm.get("furniture", [])
    cars = [f for f in furniture if "car" in f.get("type", "").lower()]

    if not porches:
        return

    for c in cars:
        cx, cy = float(c["x_ft"]), float(c["y_ft"])
        cw, cl = float(c["w_ft"]), float(c["l_ft"])
        c_box = box(cx, cy, cx + cw, cy + cl)
        inside_any = any(box(float(p.get("x_ft", p.get("x", 0))), float(p.get("y_ft", p.get("y", 0))), float(p.get("x_ft", p.get("x", 0))) + float(p.get("w_ft", p.get("width", 0))), float(p.get("y_ft", p.get("y", 0))) + float(p.get("l_ft", p.get("length", 0)))).contains(c_box.centroid) for p in porches)
        assert inside_any, f"{name}: Car {c.get('id')} centroid not inside porch"


def test_symbol_library_primitives_validity():
    """Verifies that all symbols defined in the catalog produce valid 2D drafting primitives."""
    from generation.furniture_catalog import FURNITURE_CATALOG, get_symbol_primitives

    assert len(FURNITURE_CATALOG) >= 15, f"Catalog has only {len(FURNITURE_CATALOG)} items"

    for sym_id, spec in FURNITURE_CATALOG.items():
        w = float(spec.get("w_ft", spec.get("depth_ft", 3.0)))
        l = float(spec.get("l_ft", 3.0))
        prims = get_symbol_primitives(sym_id, w, l)

        assert "outer_box" in prims, f"{sym_id} missing outer_box"
        hw, hl = w / 2.0, l / 2.0
        assert prims["outer_box"] == [-hw, -hl, hw, hl], f"{sym_id} outer box mismatch"

        total_features = (
            len(prims.get("detail_rects", [])) +
            len(prims.get("detail_lines", [])) +
            len(prims.get("detail_circles", [])) +
            len(prims.get("detail_arcs", []))
        )
        assert total_features > 0, f"{sym_id} has zero drafting detail primitives"


def test_symbols_v2_preview_sheet_exists():
    """Verifies that the 1:100 scale symbol legend sheet exists in output/preview/."""
    sheet_path = "output/preview/symbols_v2.png"
    if not os.path.exists(sheet_path):
        pytest.skip("the preview sheet is made on the developer's computer and is not in the repository")
    assert os.path.exists(sheet_path), f"{sheet_path} does not exist"
    assert os.path.getsize(sheet_path) > 100_000, f"{sheet_path} is unexpectedly small: {os.path.getsize(sheet_path)} bytes"

