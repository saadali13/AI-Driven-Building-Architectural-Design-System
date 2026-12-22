"""Day 5 walkthrough: the stair rises through an open well to the floor above; steps stay in the stair room;
the 3D model gets the style's opening shape (same rule as the front elevation)."""
import pytest

from generation.program_solver import solve
from generation.scene3d import build_scene, _rect_minus

DHA = ("10 Marla DHA house, 2 storey, 4 bedrooms with attached baths, drawing room, lounge, kitchen, "
       "dirty kitchen, car porch for 2 cars, servant quarter")


@pytest.fixture(scope="module")
def layout():
    r = solve(DHA, 35, 65, storeys=2, authority="DHA_LAHORE")
    assert r.get("success")
    return r


def _stair_rooms(layout, lv):
    f = next(x for x in layout["floors"] if int(x["level"]) == lv)
    return [r for r in f["rooms"] if str(r.get("category")).lower() == "stair"]


def test_rect_minus():
    parts = _rect_minus((0, 0, 10, 10), (2, 2, 4, 4))
    assert abs(sum((p[2] - p[0]) * (p[3] - p[1]) for p in parts) - 96) < 1e-6
    assert _rect_minus((0, 0, 10, 10), (20, 20, 30, 30)) == [(0, 0, 10, 10)]


def test_steps_stay_in_the_stair_room_and_reach_the_next_floor(layout):
    sc = build_scene(layout, "spanish_mission")
    z_of = {l["level"]: l["z0"] for l in sc["levels"]}
    assert sc["stairs"]
    for st in sc["stairs"]:
        r = next(q for q in sc["rooms"] if q["level"] == st["level"] and q["category"] == "stair"
                 and all(q["x0"] - 1e-3 <= s[0] and s[2] <= q["x1"] + 1e-3 and q["y0"] - 1e-3 <= s[1]
                         and s[3] <= q["y1"] + 1e-3 for s in st["steps"]))
        assert r
        assert abs(st["steps"][-1][4] - z_of[st["level"] + 1]) < 0.01     # top step = next floor level
        rises = [b[4] - a[4] for a, b in zip(st["steps"], st["steps"][1:])]
        assert max(rises) < 1.6                                           # walkable


def test_floor_above_is_open_over_the_flights(layout):
    sc = build_scene(layout, "spanish_mission")
    assert sc["wells"]
    for w in sc["wells"]:
        for f in sc["floors"]:
            if f["level"] != w["level"]:
                continue
            ox = min(f["x1"], w["x1"]) - max(f["x0"], w["x0"])
            oy = min(f["y1"], w["y1"]) - max(f["y0"], w["y0"])
            assert ox <= 1e-6 or oy <= 1e-6, (f, w)                      # no floor over the well
        for s in sc["slabs"]:
            if s["level"] != w["level"] - 1:
                continue
            ox = min(s["x1"], w["x1"]) - max(s["x0"], w["x0"])
            oy = min(s["y1"], w["y1"]) - max(s["y0"], w["y0"])
            assert ox <= 1e-6 or oy <= 1e-6, (s, w)                      # no ceiling over the flights
    # the arrival strip is still floor at the upper level
    up = [f for f in sc["floors"] if f["level"] == sc["wells"][0]["level"] and "STAIR" in str(f["room"]).upper()]
    assert up


def test_no_well_where_nothing_is_above():
    lay = solve("10 marla single storey, 3 bedrooms, drawing room, lounge, kitchen, car porch", 35, 65, authority="LDA")
    sc = build_scene(lay)
    top = max(int(f["level"]) for f in lay["floors"])
    assert all(w["level"] <= top for w in sc["wells"])


def test_opening_shape_follows_the_style(layout):
    assert build_scene(layout, "spanish_mission")["palette"]["opening_shape"] == "arched"
    assert build_scene(layout, "modern_box_frame")["palette"]["opening_shape"] == "rect"
