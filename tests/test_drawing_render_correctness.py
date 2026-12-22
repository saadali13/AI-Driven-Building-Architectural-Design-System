"""
Rigorous CAD Drawing Model & Renderer Correctness Tests.
========================================================
Tests the drawing model and multi-format renderer across 3 real saved layouts:
1. e0f863 ground floor (10 Marla multi-storey reference)
2. 25x45 modern layout (5 Marla standard)
3. 50x90 modern layout (1 Kanal luxury)

Verifies:
- 2.1 Model-level: wall area / footprint ratio between 0.05 and 0.35; no wall >= 0.6 footprint.
- 2.2 Raster-level: room interiors are light (luminance > 200) unless hatched; no solid poche infill.
- 2.3 Labels: room label anchor points lie inside their respective room boundaries.
- 2.4 Furniture: required rooms contain fixtures/furniture inside boundaries with zero door collisions.
- 2.5 Determinism: byte-identical SVG/DXF, pixel-identical PNG across independent runs.
- 2.6 DXF: layered standard AIA output with 0 audit errors and populated geometry.
"""

import hashlib
import json
import os
from pathlib import Path
import pytest
import numpy as np
from PIL import Image
from shapely.geometry import box, Polygon, MultiPolygon
from shapely.ops import unary_union
import ezdxf

from generation.drawing_model import DrawingModelGenerator
from generation.drawing_renderer import (
    render_drawing_model_to_cad_sheet,
    export_drawing_model_to_dxf,
    export_drawing_model_to_svg,
    export_drawing_model_to_pdf,
    render_drawing_model_to_axis,
)

LAYOUT_PATHS = [
    ("e0f863_10M", Path("tests/fixtures/e0f863/layout_geometry.json"), 0),
    ("25x45_5M", Path("output/archi_25x45_modern_1/v1/plan.json"), 0),
    ("50x90_1K", Path("output/archi_50x90_modern_1/v1/plan.json"), 0),
]


def _load_layout(path: Path) -> dict:
    if not path.exists():
        pytest.skip(f"Saved layout not found at {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _get_room_boxes(layout: dict, floor_idx: int = 0) -> list[Polygon]:
    floor = layout["floors"][floor_idx]
    rooms = floor.get("rooms", [])
    boxes = []
    for r in rooms:
        x = float(r.get("x_ft", r.get("x", 0)))
        y = float(r.get("y_ft", r.get("y", 0)))
        w = float(r.get("w_ft", r.get("width", 0)))
        l = float(r.get("l_ft", r.get("length", 0)))
        cat = str(r.get("category") or r.get("type", "")).lower()
        name = str(r.get("name", "")).upper()
        if w > 0.5 and l > 0.5 and cat not in ("outdoor", "lawn", "open") and "LAWN" not in name:
            boxes.append(box(x, y, x + w, y + l))
    return boxes


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_2_1_model_level_wall_ratio(name, path, floor_idx):
    """Assert total wall area / footprint area is 0.05-0.35, and no single wall polygon >= 0.6 footprint."""
    layout = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx)

    room_boxes = _get_room_boxes(layout, floor_idx)
    footprint = unary_union(room_boxes) if room_boxes else Polygon()
    footprint_area = footprint.area
    assert footprint_area > 100.0, f"Invalid footprint area {footprint_area} for {name}"

    walls = dm.get("walls", [])
    assert len(walls) > 0, f"No walls compiled for {name}"

    total_wall_area = 0.0
    for i, w in enumerate(walls):
        # Calculate polygon area
        if "interiors" in w and w["interiors"]:
            # Polygon with holes: exterior area minus holes area
            p = Polygon(w.get("exterior") or w["polygon"], w["interiors"])
        else:
            p = Polygon(w.get("exterior") or w["polygon"])
        poly_area = p.area
        total_wall_area += poly_area

        # Assert no single wall polygon is >= 0.6 x footprint area
        assert poly_area < 0.6 * footprint_area, (
            f"Wall [{i}] in {name} is excessively large ({poly_area:.1f} sq ft >= 0.6 * {footprint_area:.1f}). "
            f"The wall poche is likely filling the entire building footprint solid!"
        )

    wall_ratio = total_wall_area / footprint_area
    assert 0.05 <= wall_ratio <= 0.35, (
        f"Wall area ratio {wall_ratio:.4f} in {name} is out of realistic architectural range [0.05, 0.35]. "
        f"(Total wall area: {total_wall_area:.1f} sq ft, Footprint: {footprint_area:.1f} sq ft)"
    )


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_2_2_raster_level_room_luminance(name, path, floor_idx, tmp_path):
    """Render to PNG and verify that room interior representative points are light (luminance > 200)."""
    layout = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx)

    # Render PNG using standard renderer
    png_path = str(tmp_path / f"{name}_render.png")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    dpi = 150
    meta = dm.get("metadata", {})
    plot_w = float(meta.get("plot_w", 35.0))
    plot_l = float(meta.get("plot_l", 65.0))
    fig_w = max(11.0, min(17.0, (plot_w + 14.0) * 0.26))
    fig_h = max(13.0, min(20.0, (plot_l + 18.0) * 0.26))

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=dpi)
    render_drawing_model_to_axis(ax, dm, is_furnishing=False)

    plt.tight_layout(pad=0.3)
    fig.savefig(png_path, dpi=dpi, bbox_inches="tight", facecolor="#FFFFFF")

    im = Image.open(png_path).convert("RGB")
    im_w, im_h = im.size

    # Compute tight bbox offset
    renderer = fig.canvas.get_renderer()
    bbox = fig.get_tightbbox(renderer)
    x0, y0 = bbox.x0 * dpi, bbox.y0 * dpi
    plt.close(fig)

    floor = layout["floors"][floor_idx]
    rooms = floor.get("rooms", [])

    sampled_values = {}
    for r in rooms:
        r_name = r.get("name", "ROOM")
        cat = str(r.get("category") or r.get("type", "")).lower()
        if cat in ("outdoor", "lawn", "open", "stair", "stairs") or any(k in r_name.upper() for k in ("LAWN", "STAIR")):
            continue

        rx = float(r.get("x_ft", r.get("x", 0)))
        ry = float(r.get("y_ft", r.get("y", 0)))
        rw = float(r.get("w_ft", r.get("width", 0)))
        rl = float(r.get("l_ft", r.get("length", 0)))
        if rw < 3.0 or rl < 3.0:
            continue

        # Sample room interior space (35% across width and length) away from walls and center text
        sample_x = rx + 0.35 * rw
        sample_y = ry + 0.35 * rl

        # Transform to pixel coords
        px, py = ax.transData.transform((sample_x, sample_y))
        col = int(round(px - x0))
        row = int(round(im_h - 1 - (py - y0)))

        col = max(0, min(im_w - 1, col))
        row = max(0, min(im_h - 1, row))

        rgb = im.getpixel((col, row))
        luminance = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
        sampled_values[r_name] = round(luminance, 1)

        # Intentionally cross-hatched OTS lightwells can be slightly darker, but all habitable rooms must be light
        is_hatched = cat == "ots" or "OTS" in r_name.upper()
        min_lum = 150.0 if is_hatched else 200.0

        assert luminance >= min_lum, (
            f"Room '{r_name}' in {name} is covered in dark solid fill! "
            f"Sampled pixel at ({col}, {row}) has luminance {luminance:.1f} < {min_lum} (RGB={rgb}). "
            f"The room interior was obscured by the wall poche fill!"
        )


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_2_3_labels_inside_rooms(name, path, floor_idx):
    """Verify that every room label anchor point lies strictly inside its room boundary."""
    layout = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx)
    labels = dm.get("labels", [])

    floor = layout["floors"][floor_idx]
    room_map = {}
    for r in floor.get("rooms", []):
        rx = float(r.get("x_ft", r.get("x", 0)))
        ry = float(r.get("y_ft", r.get("y", 0)))
        rw = float(r.get("w_ft", r.get("width", 0)))
        rl = float(r.get("l_ft", r.get("length", 0)))
        r_id = r.get("id")
        if r_id:
            room_map[r_id] = box(rx, ry, rx + rw, ry + rl)

    for lbl in labels:
        rid = lbl.get("room_id")
        pos = lbl.get("pos", [0, 0])
        from shapely.geometry import Point
        pt = Point(pos[0], pos[1])
        if rid in room_map:
            assert room_map[rid].buffer(0.5).contains(pt), (
                f"Label '{lbl.get('name')}' anchor {pos} is outside room {rid} boundary!"
            )


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_2_4_furniture_fit_and_zero_door_collision(name, path, floor_idx):
    """Verify bedroom, living, kitchen, and bath contain fixtures inside room and clear of door swings."""
    layout = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx)

    floor = layout["floors"][floor_idx]
    rooms = floor.get("rooms", [])
    doors = dm.get("doors", [])
    furniture = dm.get("furniture", [])

    door_boxes = [box(d["x_ft"] - 0.5, d["y_ft"] - 0.5, d["x_ft"] + d["width_ft"] + 0.5, d["y_ft"] + d["width_ft"] + 0.5)
                  for d in doors]

    checked_rooms = 0
    for r in rooms:
        cat = str(r.get("category") or r.get("type", "")).lower()
        name_u = str(r.get("name", "")).upper()
        rx = float(r.get("x_ft", r.get("x", 0)))
        ry = float(r.get("y_ft", r.get("y", 0)))
        rw = float(r.get("w_ft", r.get("width", 0)))
        rl = float(r.get("l_ft", r.get("length", 0)))
        r_box = box(rx + 0.25, ry + 0.25, rx + rw - 0.25, ry + rl - 0.25)

        if cat in ("bedroom", "living", "lounge", "drawing", "kitchen", "bath", "powder") or \
           any(k in name_u for k in ("BED", "LOUNGE", "DRAWING", "KITCHEN", "BATH")):
            # Find furniture in this room
            matching_f = [
                f for f in furniture
                if r_box.intersects(box(f["x_ft"], f["y_ft"], f["x_ft"] + f["w_ft"], f["y_ft"] + f["l_ft"]))
            ]
            if rw >= 5.0 and rl >= 5.0:
                assert len(matching_f) >= 1, f"Expected furniture in {name_u} ({rw}x{rl} ft) in {name}"
                checked_rooms += 1

                for f in matching_f:
                    f_box = box(f["x_ft"], f["y_ft"], f["x_ft"] + f["w_ft"], f["y_ft"] + f["l_ft"])
                    for d_idx, d_box in enumerate(door_boxes):
                        assert f_box.intersection(d_box).area < 0.1, (
                            f"Furniture '{f.get('name')}' in {name_u} intersects door swing #{d_idx}!"
                        )


@pytest.mark.parametrize("name,path,floor_idx", [LAYOUT_PATHS[0]])
def test_2_5_renderer_determinism(name, path, floor_idx, tmp_path):
    """Verify identical SVG and DXF bytes, and identical PNG pixel arrays across two independent runs."""
    layout = _load_layout(path)
    dm1 = DrawingModelGenerator.compile_floor_model(layout, floor_idx)
    dm2 = DrawingModelGenerator.compile_floor_model(layout, floor_idx)

    # SVG export
    svg1 = str(tmp_path / "run1.svg")
    svg2 = str(tmp_path / "run2.svg")
    export_drawing_model_to_svg(dm1, svg1)
    export_drawing_model_to_svg(dm2, svg2)

    with open(svg1, "rb") as f1, open(svg2, "rb") as f2:
        assert f1.read() == f2.read(), "SVG exports are not byte-identical across runs!"

    # DXF export
    dxf1 = str(tmp_path / "run1.dxf")
    dxf2 = str(tmp_path / "run2.dxf")
    export_drawing_model_to_dxf(dm1, dxf1)
    export_drawing_model_to_dxf(dm2, dxf2)

    with open(dxf1, "rb") as f1, open(dxf2, "rb") as f2:
        assert f1.read() == f2.read(), "DXF exports are not byte-identical across runs!"

    # PNG pixel arrays
    png1 = str(tmp_path / "run1.png")
    png2 = str(tmp_path / "run2.png")
    render_drawing_model_to_cad_sheet(dm1, png1)
    render_drawing_model_to_cad_sheet(dm2, png2)

    arr1 = np.array(Image.open(png1))
    arr2 = np.array(Image.open(png2))
    assert np.array_equal(arr1, arr2), "PNG pixel arrays differ across runs!"


@pytest.mark.parametrize("name,path,floor_idx", LAYOUT_PATHS)
def test_2_6_dxf_layers_and_audit(name, path, floor_idx, tmp_path):
    """Verify DXF has 0 audit errors, contains required AIA layers, and A-WALL and A-FURN are non-empty."""
    layout = _load_layout(path)
    dm = DrawingModelGenerator.compile_floor_model(layout, floor_idx)

    dxf_path = str(tmp_path / f"{name}.dxf")
    export_drawing_model_to_dxf(dm, dxf_path)

    doc = ezdxf.readfile(dxf_path)
    auditor = doc.audit()
    assert len(auditor.errors) == 0, f"DXF audit failed with {len(auditor.errors)} errors: {auditor.errors}"

    layers = {l.dxf.name for l in doc.layers}
    required = ["A-WALL", "A-DOOR", "A-GLAZ", "A-FURN", "A-DIMS", "A-GRID", "A-TEXT"]
    for req in required:
        assert req in layers, f"Layer '{req}' missing from DXF for {name}"

    msp = doc.modelspace()
    wall_entities = [e for e in msp if e.dxf.layer == "A-WALL"]
    furn_entities = [e for e in msp if e.dxf.layer == "A-FURN"]

    assert len(wall_entities) > 0, f"No entities on layer A-WALL for {name}"
    assert len(furn_entities) > 0, f"No entities on layer A-FURN for {name}"
