"""Depth-buffered 3D views and non-overlapping plan dimension chains."""
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

FIX = Path(__file__).resolve().parent / "fixtures" / "front_plan_25x45.json"


@pytest.fixture(scope="module")
def plan():
    if not FIX.exists():
        pytest.skip("fixture plan missing")
    return json.loads(FIX.read_text())


def test_rasteriser_fills_a_triangle_once():
    from generation.render3d import _raster
    sx = np.array([[2.0, 10.0, 2.0]]); sy = np.array([[2.0, 2.0, 10.0]]); d = np.array([[1.0, 1.0, 1.0]])
    z = np.full((12, 12), np.inf, np.float32); ids = np.full((12, 12), -1, np.int32)
    _raster(sx, sy, d, 12, 12, z, ids, [0], False)
    assert 30 <= (ids >= 0).sum() <= 40


def test_nearer_surface_wins(plan):
    from generation.render3d import _raster
    # two overlapping squares: the nearer (larger 1/z) must own every overlapped pixel whatever the draw order
    sx = np.array([[0, 8, 8], [0, 8, 0], [4, 12, 12], [4, 12, 4]], dtype=float)
    sy = np.array([[0, 0, 8], [0, 8, 8], [4, 4, 12], [4, 12, 12]], dtype=float)
    d = np.array([[1.0] * 3, [1.0] * 3, [2.0] * 3, [2.0] * 3])
    for order in ([0, 1, 2, 3], [2, 3, 0, 1]):
        z = np.zeros((14, 14), np.float32); ids = np.full((14, 14), -1, np.int32)
        _raster(sx, sy, d, 14, 14, z, ids, order, True)
        assert set(np.unique(ids[5:7, 5:7])) <= {2, 3}


def test_views_render_bright_lit_walls(plan, tmp_path):
    from generation.front_compose import compose
    from generation.render3d import render_views
    sp = compose(plan, "modern_box_frame", "v1")
    out = render_views(plan, {"front_right": str(tmp_path / "r.png"), "front_left": str(tmp_path / "l.png")},
                       front=sp, size=(600, 420))
    for p in out.values():
        im = np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 255.0
        assert im.shape[0] >= 420 and im.mean() > 0.55        # walls lit, not the dark inner faces of boxes
        assert im.std() > 0.12                                 # a real image, not a blank frame


def test_bottom_dimension_chain_has_no_overlaps(plan):
    from generation.drawing_model import DrawingModelGenerator
    dm = DrawingModelGenerator.compile_floor_model(plan, 0, is_furnishing=True)
    bays = sorted((c["start"][0], c["end"][0]) for c in dm["dimensions"]["bottom"] if c.get("tier") == "bays")
    assert bays
    for (a0, a1), (b0, b1) in zip(bays, bays[1:]):
        assert b0 >= a1 - 1e-6, "bay dimensions overlap"
    assert all((b - a) >= 2.0 for a, b in bays)
