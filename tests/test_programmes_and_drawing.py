"""Briefs of any size get exactly what they ask for; doors and cars are drawn from the checked plan."""
import pytest

from generation.program_solver import solve
from generation.drawing_model import DrawingModelGenerator


def _names(lay):
    return {r["name"] for f in lay["floors"] for r in f["rooms"]}


def test_only_named_rooms_single_storey():
    r = solve("10 marla plot, I want a house with only 1 bedroom, kitchen and living room", 35, 65, authority="LDA")
    assert r.get("success"), r.get("problems")
    assert r["storeys"] == 1
    names = _names(r)
    assert {"BEDROOM 1", "KITCHEN", "TV LOUNGE"} <= names
    assert not names & {"DRAWING ROOM", "CAR PORCH", "DINING", "STAIRWELL"}
    assert "VERANDAH" in names                       # the entrance when there is no car porch


def test_single_storey_stated_is_respected():
    r = solve("10 marla house single storey with 1 bedroom with attached bath, kitchen and lounge only, "
              "no drawing room, no car porch", 35, 65, authority="LDA")
    assert r.get("success") and r["storeys"] == 1


def test_small_programme_falls_back_to_two_storeys_when_one_does_not_fit():
    r = solve("5 marla, 2 bedrooms, kitchen, lounge only", 25, 45, authority="LDA")
    assert r.get("success") and r["storeys"] == 2


def test_regenerate_gives_different_valid_layouts():
    b = "7 marla, 2 storey, 3 bedrooms, study, lounge, kitchen, porch"
    sigs = set()
    for vi in range(3):
        r = solve(b, 30, 55, authority="LDA", variant_index=vi, explore_alternatives=False)
        assert r.get("success")
        sigs.add(r["variant"]["signature"])
    assert len(sigs) == 3


@pytest.fixture(scope="module")
def dha():
    r = solve("10 Marla DHA house, 2 storey, 4 bedrooms with attached baths, drawing room, lounge, kitchen, "
              "dirty kitchen, car porch for 2 cars, servant quarter", 35, 65, storeys=2, authority="DHA_LAHORE")
    assert r.get("success")
    return r


def test_door_graphics_follow_the_engine_door(dha):
    dm = DrawingModelGenerator().compile_floor_model(dha, floor_idx=0, is_furnishing=True)
    eng = dha["floors"][0]["doors"]
    assert len(dm["doors"]) == len(eng)
    for d, e in zip(dm["doors"], eng):
        if e.get("kind") in ("arch", "gate"):
            assert d["leaves"] == []
            continue
        lf = d["leaves"][0]
        hinge_at = e["s"] if e.get("hinge", "s") == "s" else e["e"]
        if e["orient"] == "h":
            assert lf["hinge"] == [hinge_at, e["coord"]]
            assert (lf["tip"][1] - e["coord"]) * e["into"] > 0          # leaf open into the room it swings into
            assert lf["tip"][0] == hinge_at                            # perpendicular to the wall
        else:
            assert lf["hinge"] == [e["coord"], hinge_at]
            assert (lf["tip"][0] - e["coord"]) * e["into"] > 0
        assert abs(lf["theta2"] - lf["theta1"] - 90.0) < 1e-6


def test_cars_drawn_nose_to_street(dha):
    dm = DrawingModelGenerator().compile_floor_model(dha, floor_idx=0, is_furnishing=True)
    cars = [f for f in dm["furniture"] if str(f.get("type", "")).startswith("car")]
    assert len(cars) == 2
    assert all(int(c["rotation_deg"]) % 360 == 180 for c in cars)


def test_render_plan_with_doors_and_cars(dha, tmp_path):
    from generation.drawing_renderer import render_drawing_model_to_cad_sheet
    dm = DrawingModelGenerator().compile_floor_model(dha, floor_idx=0, is_furnishing=True)
    out = tmp_path / "gf.png"
    render_drawing_model_to_cad_sheet(dm, str(out), is_furnishing=True)
    assert out.exists() and out.stat().st_size > 50_000


def test_driveway_from_gate_to_porch(dha):
    gf = dha["floors"][0]["rooms"]
    porch = next(r for r in gf if r["name"] == "CAR PORCH")
    drive = next(r for r in gf if r["name"] == "DRIVEWAY")
    assert drive["category"] == "outdoor" and drive["y_ft"] == 0.0 and drive.get("gate")
    assert drive["x_ft"] == porch["x_ft"] and drive["w_ft"] == porch["w_ft"]
    assert abs(drive["y_ft"] + drive["l_ft"] - porch["y_ft"]) < 0.05
    dm = DrawingModelGenerator().compile_floor_model(dha, floor_idx=0, is_furnishing=True)
    assert dm["gates"] and dm["gates"][0]["kind"] == "sliding"


def test_front_path_when_no_car():
    r = solve("10 marla plot, I want a house with only 1 bedroom, kitchen and living room", 35, 65, authority="LDA")
    gf = r["floors"][0]["rooms"]
    ver = next(x for x in gf if x["name"] == "VERANDAH")
    path = next(x for x in gf if x["name"] == "FRONT PATH")
    assert path["w_ft"] == 4.0 and ver["x_ft"] <= path["x_ft"] and path["x_ft"] + 4.0 <= ver["x_ft"] + ver["w_ft"]
