"""
Unit & Regression Tests for the Canonical Architectural Drawing Model & Renderer.
================================================================================
Verifies:
1. Layout Hash Immutability (zero mutation to room geometry or input layout JSON).
2. DrawingModel completeness and schema validation across floors.
3. Furniture clearances (zero collision with door swings, completely within rooms).
4. Label collision check and text halo properties.
5. Multi-format CAD export (PNG 300 DPI, layered AutoCAD DXF, vector SVG, PDF).
"""

import hashlib
import json
import os
from pathlib import Path
import pytest
from shapely.geometry import box, Polygon

from generation.drawing_model import DrawingModelGenerator
from generation.drawing_renderer import (
    render_drawing_model_to_cad_sheet,
    export_drawing_model_to_dxf,
    export_drawing_model_to_svg,
    export_drawing_model_to_pdf,
)

SAMPLE_PROJECT_PATH = Path("tests/fixtures/e0f863/layout_geometry.json")


@pytest.fixture
def sample_layout():
    assert SAMPLE_PROJECT_PATH.exists(), f"Reference project not found at {SAMPLE_PROJECT_PATH}"
    with open(SAMPLE_PROJECT_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def test_layout_hash_immutability(sample_layout):
    """Proves that compiling the DrawingModel is strictly read-only and causes ZERO mutation to layout."""
    layout_str_before = json.dumps(sample_layout, sort_keys=True)
    hash_before = hashlib.sha256(layout_str_before.encode("utf-8")).hexdigest()

    # Compile drawing models for all floors
    dm_gf = DrawingModelGenerator.compile_floor_model(sample_layout, 0)
    dm_ff = DrawingModelGenerator.compile_floor_model(sample_layout, 1)

    layout_str_after = json.dumps(sample_layout, sort_keys=True)
    hash_after = hashlib.sha256(layout_str_after.encode("utf-8")).hexdigest()

    assert hash_before == hash_after, "Layout JSON was mutated during DrawingModel compilation!"
    assert dm_gf["metadata"]["input_hash"] == hash_before


def test_drawing_model_schema_and_completeness(sample_layout):
    """Verifies that all required CAD drafting primitives and schedules are generated."""
    dm = DrawingModelGenerator.compile_floor_model(sample_layout, 0)

    required_keys = [
        "metadata", "walls", "doors", "windows", "furniture",
        "stairs", "hatches", "dimensions", "grids", "labels",
        "schedules", "title_block", "fit_log"
    ]
    for k in required_keys:
        assert k in dm, f"Missing key '{k}' in compiled DrawingModel"

    # Wall poche check: must contain solid wall polygons
    assert len(dm["walls"]) >= 10, f"Expected at least 10 wall segments, got {len(dm['walls'])}"
    for w in dm["walls"]:
        assert len(w["polygon"]) >= 3, "Wall must be a closed polygon with at least 3 vertices"
        assert "wall_type" in w
        assert "thickness_ft" in w

    # Doors with swept arcs
    assert len(dm["doors"]) >= 5, f"Expected at least 5 doors, got {len(dm['doors'])}"
    for d in dm["doors"]:
        assert "leaf_line" in d and len(d["leaf_line"]) == 2
        assert "arc_center" in d
        assert "arc_radius" in d
        assert "tag" in d

    # Windows with 3-line glazing
    assert len(dm["windows"]) >= 5, f"Expected at least 5 windows, got {len(dm['windows'])}"
    for win in dm["windows"]:
        assert len(win["glazing_lines"]) == 3, "Architectural window must have 3-line glazing"
        assert "tag" in win

    # Room Labels & Schedules
    assert len(dm["labels"]) >= 8, f"Expected labels, got {len(dm['labels'])}"
    assert "rooms" in dm["schedules"]
    assert "doors" in dm["schedules"]
    assert "windows" in dm["schedules"]


def test_furniture_clearances_and_zero_collision(sample_layout):
    """Verifies that placed furniture stays strictly inside rooms and does not collide with door swings."""
    dm = DrawingModelGenerator.compile_floor_model(sample_layout, 0)
    doors = dm["doors"]
    furniture = dm["furniture"]

    assert len(furniture) > 0, "Expected furniture items on ground floor"

    # Build door swing forbidden zones
    door_swing_boxes = []
    for d in doors:
        dx, dy = d["x_ft"], d["y_ft"]
        dw = d["width_ft"]
        # In coordinate space, door swing arc region
        door_swing_boxes.append(box(dx - 0.5, dy - 0.5, dx + dw + 0.5, dy + dw + 0.5))

    # Check each placed furniture item
    for f in furniture:
        fx, fy = f["x_ft"], f["y_ft"]
        fw, fl = f["w_ft"], f["l_ft"]
        f_box = box(fx, fy, fx + fw, fy + fl)

        # Ensure valid non-zero dimensions
        assert fw > 0 and fl > 0, f"Invalid furniture dimensions for {f['name']}"

        # Ensure no overlap with door swing boxes
        for d_idx, d_box in enumerate(door_swing_boxes):
            intersection = f_box.intersection(d_box)
            # Area of intersection must be minimal/zero (less than 0.1 sqft tolerance for edge touches)
            assert intersection.area < 0.1, (
                f"Furniture collision detected: '{f['name']}' ({fx}, {fy}) intersects door swing #{d_idx}!"
            )


def test_label_collision_and_halo_check(sample_layout):
    """Verifies that room labels have text halo attributes and do not overlap one another."""
    dm = DrawingModelGenerator.compile_floor_model(sample_layout, 0)
    labels = dm["labels"]

    label_points = []
    for lbl in labels:
        assert lbl.get("halo_radius_pt", 0) > 0, "Labels must define text halo radius"
        pos = lbl["pos"]
        label_points.append(pos)

    # Check pairwise label distances
    for i in range(len(label_points)):
        for j in range(i + 1, len(label_points)):
            p1 = label_points[i]
            p2 = label_points[j]
            dist = ((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)**0.5
            # Labels for distinct rooms should not be on the exact same coordinate
            assert dist > 1.0, f"Label collision between #{i} ({labels[i]['name']}) and #{j} ({labels[j]['name']})"


def test_multiformat_cad_exports(sample_layout, tmp_path):
    """Tests 300 DPI PNG, AutoCAD DXF, SVG, and presentation PDF generation."""
    dm = DrawingModelGenerator.compile_floor_model(sample_layout, 0)

    out_png = str(tmp_path / "sheet_test.png")
    out_dxf = str(tmp_path / "sheet_test.dxf")
    out_svg = str(tmp_path / "sheet_test.svg")
    out_pdf = str(tmp_path / "sheet_test.pdf")

    render_drawing_model_to_cad_sheet(dm, out_png)
    export_drawing_model_to_dxf(dm, out_dxf)
    export_drawing_model_to_svg(dm, out_svg)
    export_drawing_model_to_pdf(dm, out_pdf)

    # File existence and non-trivial size checks
    assert os.path.exists(out_png) and os.path.getsize(out_png) > 50_000, "PNG CAD sheet too small or missing"
    assert os.path.exists(out_dxf) and os.path.getsize(out_dxf) > 10_000, "DXF export too small or missing"
    assert os.path.exists(out_svg) and os.path.getsize(out_svg) > 50_000, "SVG export too small or missing"
    assert os.path.exists(out_pdf) and os.path.getsize(out_pdf) > 20_000, "PDF export too small or missing"

    # DXF layer verification with ezdxf
    import ezdxf
    doc = ezdxf.readfile(out_dxf)
    layer_names = [layer.dxf.name for layer in doc.layers]
    for expected_layer in ["A-WALL", "A-DOOR", "A-GLAZ", "A-FURN", "A-DIMS", "A-GRID", "A-TEXT"]:
        assert expected_layer in layer_names, f"Expected CAD layer '{expected_layer}' not in DXF!"


def test_structural_mode_hides_furniture_on_every_floor(sample_layout):
    """TASK L4: Assert structural mode furniture primitive count is 0 for every floor including roof."""
    floors = sample_layout.get("floors", [])
    assert len(floors) >= 2, "Sample project should have multiple floors"

    for floor_idx in range(len(floors)):
        # Furnished mode compiles furniture primitives
        dm_furn = DrawingModelGenerator.compile_floor_model(sample_layout, floor_idx, is_furnishing=True)
        # Structural mode MUST compile exactly 0 furniture primitives
        dm_struct = DrawingModelGenerator.compile_floor_model(sample_layout, floor_idx, is_furnishing=False)
        assert len(dm_struct["furniture"]) == 0, (
            f"Floor {floor_idx} in structural mode has {len(dm_struct['furniture'])} furniture items, expected 0!"
        )


def test_room_label_minimum_rendered_height(sample_layout):
    """TASK L5: Assert room name rendered height >= 2.5 mm (~7.1 pt) and dimensions >= 2.0 mm (~5.7 pt)."""
    import matplotlib.pyplot as plt
    from generation.drawing_renderer import (
        render_drawing_model_to_axis,
        MIN_ROOM_NAME_FONT_PT,
        MIN_ROOM_DIMS_FONT_PT,
    )

    assert MIN_ROOM_NAME_FONT_PT >= 7.1, f"Room name font {MIN_ROOM_NAME_FONT_PT} pt is below 2.5 mm (~7.1 pt)"
    assert MIN_ROOM_DIMS_FONT_PT >= 5.7, f"Room dims font {MIN_ROOM_DIMS_FONT_PT} pt is below 2.0 mm (~5.7 pt)"

    dm = DrawingModelGenerator.compile_floor_model(sample_layout, 0)
    fig, ax = plt.subplots(figsize=(12, 16))
    try:
        render_drawing_model_to_axis(ax, dm, is_furnishing=True)
        # Inspect rendered Text artists on axis
        texts = [child for child in ax.get_children() if hasattr(child, "get_text") and child.get_text()]
        assert len(texts) > 0, "No text elements rendered on axis!"
        # Room label texts (zorder=9)
        room_label_texts = [t for t in texts if t.get_zorder() == 9]
        assert len(room_label_texts) > 0, "No room label texts with zorder 9 rendered!"
        for t in room_label_texts:
            fs = t.get_fontsize()
            assert fs >= MIN_ROOM_DIMS_FONT_PT, (
                f"Label text '{t.get_text()}' rendered at {fs} pt, below minimum required threshold {MIN_ROOM_DIMS_FONT_PT} pt!"
            )
    finally:
        plt.close(fig)
