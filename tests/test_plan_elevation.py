"""Front elevation is a projection of the checked floor plans (generation.plan_elevation)."""
import os

import pytest

from generation.program_solver import solve
from generation.plan_elevation import build_front_view, render_plan_elevation, resolve_recipe_key
from generation.style_recipes import STYLE_RECIPES

DHA = ("Design a prestigious 10 Marla (35x65 ft) villa in DHA Pakistan with 4 bedrooms (2 on ground floor, "
       "2 on first floor) with attached baths, drawing room, TV lounge, kitchen and dirty kitchen, car porch "
       "for 2 cars and a servant quarter")
ONE = ("10 marla 35x65 single storey house in Lahore with 3 bedrooms, drawing room, lounge, kitchen, porch "
       "for one car")


@pytest.fixture(scope="module")
def dha():
    lay = solve(DHA, 35, 65, storeys=2, authority="DHA_LAHORE")
    assert lay.get("success"), lay.get("problems")
    return lay


@pytest.fixture(scope="module")
def one():
    lay = solve(ONE, 35, 65, storeys=1, authority="LDA")
    assert lay.get("success"), lay.get("problems")
    return lay


def _plan_openings(lay):
    ids = {}
    for f in lay["floors"]:
        for o in (f.get("windows") or []) + (f.get("doors") or []):
            ids[o["id"]] = o
    return ids


def test_openings_come_from_the_plan(dha):
    m = build_front_view(dha)
    plan = _plan_openings(dha)
    assert m["openings"], "the elevation must show the plan's front openings"
    for o in m["openings"]:
        p = plan[o["id"]]                       # same id as in the 2D plan
        assert p["orient"] == "h"
        assert abs(float(p["s"]) - o["x0"]) < 1e-6 and abs(float(p["e"]) - o["x1"]) < 1e-6
    assert any(o["kind"] == "main_door" for o in m["openings"])


def test_storeys_and_roof_block(dha, one):
    m2 = build_front_view(dha)
    assert m2["storeys"] == 2                    # the roof floor is not a storey
    assert any(f["roof_block"] for f in m2["faces"])     # mumty / servant block on the roof
    m1 = build_front_view(one)
    assert m1["storeys"] == 1
    assert {f["level"] for f in m1["faces"] if not f["roof_block"]} == {0}


def test_porch_is_open_and_upper_floor_setback_gets_a_railing(dha):
    m = build_front_view(dha)
    assert m["porches"], "car porch must be drawn as an open bay"
    porch = m["porches"][0]
    gf_in_porch = [f for f in m["faces"] if f["level"] == 0 and f["x0"] < porch["x1"] - 0.1 and f["x1"] > porch["x0"] + 0.1]
    assert all(f["y"] >= porch["y_back"] - 0.01 for f in gf_in_porch)   # wall behind the porch, not at its front
    up_front = min(f["y"] for f in m["faces"] if f["level"] == 1)
    if up_front > m["front_y"] + 1.0:
        assert any(p["level"] == 1 and p["kind"] == "terrace" for p in m["parapets"])


def test_every_front_room_has_a_street_window(one):
    gf = one["floors"][0]
    fsb = float(one["front_setback_ft"])
    habitable = [r for r in gf["rooms"] if r["category"] in ("drawing", "bedroom", "lounge")
                 and abs(float(r["y_ft"]) - fsb) < 0.05]
    for r in habitable:
        assert any(w["room_id"] == r["id"] and w["orient"] == "h" and abs(float(w["coord"]) - fsb) < 0.05
                   for w in gf["windows"]), f"{r['name']} has no window on the street"


@pytest.mark.parametrize("key", ["modern_box_frame", "spanish_revival_villa", "traditional_mughal",
                                 "classical_pakistani_classic"])
def test_render_each_style(dha, tmp_path, key):
    out = tmp_path / f"elev_{key}.png"
    m = render_plan_elevation(dha, str(out), key, dpi=60)
    assert out.exists() and out.stat().st_size > 10_000
    assert m["recipe_key"] == key


def test_style_resolution():
    assert resolve_recipe_key("modern_cantilever") in STYLE_RECIPES
    assert resolve_recipe_key("spanish", "mission") == "spanish_mission"
    assert resolve_recipe_key("jaali_courtyard") == "traditional_jaali_courtyard"
    assert resolve_recipe_key("anything") in STYLE_RECIPES


def test_every_style_family_has_five_designs():
    fams = {}
    for k, r in STYLE_RECIPES.items():
        fams.setdefault(r.style, []).append(k)
    assert all(len(v) >= 5 for v in fams.values()), fams


@pytest.mark.parametrize("key", sorted(STYLE_RECIPES))
def test_all_styles_render(dha, tmp_path, key):
    out = tmp_path / f"e_{key}.png"
    render_plan_elevation(dha, str(out), key, dpi=40, show_tags=False)
    assert out.exists() and out.stat().st_size > 5_000


def test_upper_floor_has_a_street_front_bedroom(dha):
    ff = next(f for f in dha["floors"] if f["level"] == 1)
    enc = [r for r in ff["rooms"] if r["category"] not in ("outdoor", "ots", "porch")]
    y_front = min(r["y_ft"] for r in enc)
    assert any(r["category"] == "bedroom" and abs(r["y_ft"] - y_front) < 0.1 for r in enc)
