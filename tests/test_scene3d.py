"""3D scene is built from the same checked layout as the 2D plans (generation/scene3d.py)."""
import json

import pytest

from generation.program_solver import solve
from generation.scene3d import build_scene, write_scene


@pytest.fixture(scope="module")
def dha():
    r = solve("10 Marla DHA house, 2 storey, 4 bedrooms with attached baths, drawing room, lounge, kitchen, "
              "dirty kitchen, car porch for 2 cars, servant quarter", 35, 65, storeys=2, authority="DHA_LAHORE")
    assert r.get("success")
    return r


def test_scene_matches_the_plan(dha):
    sc = build_scene(dha, "spanish_revival_villa")
    levels = {int(f["level"]) for f in dha["floors"]}
    assert {lv["level"] for lv in sc["levels"]} == levels
    assert {w["level"] for w in sc["walls"]} == levels
    n_open = sum(1 for f in dha["floors"] for o in (f.get("doors") or []) + (f.get("windows") or [])
                 if o.get("kind") != "gate")
    assert len(sc["openings"]) == n_open
    assert len(sc["furniture"]) == sum(len(f.get("furniture") or []) for f in dha["floors"])
    assert {f["type"] for f in sc["furniture"]} >= {"car_sedan", "kitchen_counter", "water_closet"}
    assert sc["stairs"] and all(len(s["steps"]) >= 14 for s in sc["stairs"])
    assert sc["boundary"]["gate"] is not None


def test_railings_only_on_open_deck_edges(dha):
    sc = build_scene(dha)
    W = dha["plot_width_ft"]
    for p in sc["parapets"]:
        xs = [pt[0] for pt in p["line"]]
        assert not all(abs(x - W) < 0.01 for x in xs)           # never along the plot edge over a side passage


def test_pipeline_writes_scene(dha, tmp_path):
    out = tmp_path / "s.json"
    write_scene(dha, str(out), "modern_box_frame")
    d = json.loads(out.read_text())
    assert d["units"] == "ft" and d["walls"] and d["floors"]
