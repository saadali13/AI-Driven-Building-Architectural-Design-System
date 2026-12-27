"""Slanted and round corners: the same outline in the plan, the checks, the DXF, the 3D model and the cost."""
from __future__ import annotations

import copy
import functools
import math

import pytest
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from generation import angle_planner as A
from generation import angled
from generation.program_solver import solve

CASES = [("5 marla house 25x45 double storey 3 bedrooms lounge kitchen 1 car porch LDA Lahore", 25, 45, 2, "Modern"),
         ("10 marla house 35x65 double storey 4 bedrooms drawing room lounge kitchen 1 car porch LDA Lahore", 35, 65, 2, "Modern"),
         ("10 marla house 35x65 single storey 2 bedrooms drawing room lounge kitchen 1 car porch LDA Lahore", 35, 65, 1, "Modern"),
         ("1 kanal house 50x90 double storey 5 bedrooms drawing room lounge kitchen dining 2 car porch LDA Lahore", 50, 90, 2, "Spanish villa")]


@functools.lru_cache(maxsize=None)
def _made(i, mode="angle"):
    b, w, l_, s, st = CASES[i]
    lay = solve(b, w, l_, storeys=s, authority="LDA", style=st)
    assert lay["success"]
    return lay, A.apply(lay, mode, budget_s=40)


def _diagonals(dm):
    return sum(1 for w in dm["walls"] for a, b in zip(w["exterior"], w["exterior"][1:]) if abs(a[0] - b[0]) > 0.4 and abs(a[1] - b[1]) > 0.4)


@pytest.mark.parametrize("i", range(len(CASES)))
def test_slanted_plan_passes_every_check_and_tiles_the_plot(i):
    before, lay = _made(i)
    assert A.has_cuts(lay) and lay["validation"]["status"] == "PASS" and not lay["validation"]["errors"]
    assert not A.has_cuts(before), "the plan it started from must stay as it was"
    for f in lay["floors"]:
        shapes = [angled.shape(r) for r in f["rooms"]]
        assert abs(sum(s.area for s in shapes) - unary_union(shapes).area) < 0.5
        for r in f["rooms"]:
            for it in (q for q in f["furniture"] if q["room_id"] == r["id"]):
                fp = box(it["x_ft"], it["y_ft"], it["x_ft"] + it["w_ft"], it["y_ft"] + it["l_ft"])
                assert fp.difference(angled.shape(r)).area < 0.05, (r["name"], it["type"])


def test_setbacks_are_kept():
    _b, lay = _made(1)
    for f in lay["floors"]:
        for r in f["rooms"]:
            if not angled.is_open(r):
                assert angled.shape(r).bounds[1] >= lay["front_setback_ft"] - 0.01


def test_every_slanted_opening_lies_in_a_wall_of_its_room():
    _b, lay = _made(1)
    n = 0
    for f in lay["floors"]:
        by = {r["id"]: r for r in f["rooms"]}
        for o in f["doors"] + f["windows"]:
            if o["orient"] != "d":
                continue
            n += 1
            room = angled.shape(by[o["room_id"]])
            for p in (o["p0"], o["p1"]):
                assert room.boundary.distance(__import__("shapely").Point(p)) < 0.05
            mid = angled.at(o, o["e"] / 2, 1.5)
            assert room.contains(__import__("shapely").Point(mid)), "the normal must point into the room"
            assert abs(math.dist(o["p0"], o["p1"]) - o["width"]) < 0.02
    assert n >= 3


def test_round_corner_is_drawn_round_everywhere():
    from generation.drawing_model import DrawingModelGenerator
    from generation.scene3d import build_scene
    _b, lay = _made(3, "round")
    assert any(c["kind"] == "round" for f in lay["floors"] for r in f["rooms"] for c in r.get("cuts") or [])
    assert max(len(w["exterior"]) for w in DrawingModelGenerator.compile_floor_model(lay, 0)["walls"]) > 15
    assert any(len(s.get("poly") or []) > 8 for s in build_scene(lay)["floors"])


def test_plan_dxf_model_and_cost_agree(tmp_path):
    import ezdxf
    from generation.design_cost import measure
    from generation.design_export import build_obj
    from generation.drawing_model import DrawingModelGenerator
    from generation.dxf_export import export_layout_dxf
    from generation.front_compose import compose, consistency
    from generation.scene3d import build_scene
    straight, lay = _made(1)
    assert _diagonals(DrawingModelGenerator.compile_floor_model(lay, 0)) >= 4
    front = compose(lay, style="Modern")
    assert consistency(lay, front)["passed"]
    p = export_layout_dxf(lay, str(tmp_path / "a.dxf"), front)
    doc = ezdxf.readfile(p)
    slanted = [e for e in doc.modelspace().query("LWPOLYLINE") if e.dxf.layer == "A-WALL" and any(
        abs(a[0] - b[0]) > 0.4 and abs(a[1] - b[1]) > 0.4 for a, b in zip(e.get_points(), e.get_points()[1:]))]
    assert slanted and not doc.audit().errors
    sc = build_scene(lay)
    ids = {o["id"] for f in lay["floors"] for o in f["doors"] + f["windows"] if o["orient"] == "d"}
    assert ids and ids <= {o["id"] for o in sc["openings"] if o["orient"] == "d" and o["p0"] and o["p1"]}
    assert "g glass" in build_obj(sc)[0]
    a, b = measure(straight), measure(lay)
    assert 0.85 < b["per_floor"][0]["covered_sqft"] / a["per_floor"][0]["covered_sqft"] < 1.1


def test_slab_follows_the_walls():
    from generation.scene3d import build_scene
    _b, lay = _made(1)
    sc = build_scene(lay)
    f = lay["floors"][1]
    built = unary_union([angled.shape(r) for r in f["rooms"] if not angled.is_open(r) and r["category"] != "stair"])
    slab = unary_union([Polygon(s["poly"]) if s.get("poly") else box(s["x0"], s["y0"], s["x1"], s["y1"]) for s in sc["slabs"] if s["level"] == 1])
    assert slab.buffer(0.02).covers(built.buffer(-0.02))
    house = unary_union([angled.shape(r) for r in f["rooms"] if not angled.is_open(r)])
    assert slab.difference(house.buffer(0.45, join_style=2)).area < 1.0


@pytest.mark.parametrize("text,want", [("slanted walls", "angle"), ("rectangular plot", None), ("plot is not rectangular", None), ("round stair", None),
                                       ("curved metal stair", None), ("curved walls outside", "round"), ("no slanted walls", "straight"),
                                       ("straight walls only", "straight"), ("tirchi deewar", "angle"), ("corner plot", None)])
def test_reading_the_wish(text, want):
    assert A.wish(text) == want


def test_edits_keep_or_remove_the_corners():
    from generation import layout_editor as E
    _b, lay = _made(1)
    lay = copy.deepcopy(lay)
    out = E.edit(lay, "make all walls straight walls only")
    assert out["status"] == "APPLIED" and not A.has_cuts(out["layout"]) and out["layout"]["validation"]["status"] == "PASS"
    back = E.edit(out["layout"], "I want slanted corners")
    assert back["status"] == "APPLIED" and A.has_cuts(back["layout"])
    again = E.reanalyse(lay)
    assert again["success"] and A.has_cuts(again)


def test_a_cut_that_no_longer_fits_is_dropped():
    _b, lay = _made(1)
    rooms = copy.deepcopy(lay["floors"][0]["rooms"])
    r = next(q for q in rooms if q.get("cuts"))
    r["cuts"][0]["to"] = "NOBODY"
    n = len(r["cuts"])
    angled.sync(rooms)
    assert len(r.get("cuts") or []) == n - 1


def test_side_view_of_a_corner_plot_turns_the_slanted_walls_too():
    from generation.plan_elevation import rotate_layout_to_side
    _b, lay = _made(1)
    for side in ("left", "right"):
        t = rotate_layout_to_side(lay, side)
        for f in t["floors"]:
            for r in f["rooms"]:
                for c in r.get("cuts") or []:
                    assert angled.shape(r).intersection(angled.removed(r, c)).area < 0.05
            by = {r["id"]: r for r in f["rooms"]}
            for o in f["windows"]:
                if o["orient"] == "d":
                    x, y = angled.at(o, o["e"] / 2, 1.5)
                    assert angled.inside(by[o["room_id"]], x, y)


def test_interview_asks_and_writes_it_down():
    from generation import architect_interview as I
    import inspect
    assert "walls" in I.STAGE_OF and "slanted walls" in inspect.getsource(I.final_brief)


def test_layout_options_show_both_kinds(monkeypatch, tmp_path):
    from generation import variety as V
    monkeypatch.setattr(V, "_dir", lambda: str(tmp_path))
    r = V.options(CASES[1][0], 35, 65, 2, "LDA", "Modern", want=3, owner="x", budget_s=40)
    slanted = [any(q.get("p") for f in o["plan"] for q in f["rooms"]) for o in r["options"]]
    assert True in slanted and False in slanted
