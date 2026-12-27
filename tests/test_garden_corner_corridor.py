"""Corridors only when needed, a way from inside the house to the rear lawn, and corner houses with two fronts."""
import pytest

from generation import garden_access
from generation.front_compose import compose
from generation.plan_elevation import corner_link_side
from generation.program_solver import concept_from_brief, solve

HOUSES = [("LDA", 25, 45, "3 bedrooms", "1-car porch"), ("LDA", 30, 55, "4 bedrooms", "1-car porch, drawing room"),
          ("LDA", 35, 65, "4 bedrooms", "1-car porch, drawing room"), ("LDA", 40, 68, "4 bedrooms", "2-car porch, drawing room"),
          ("DHA", 50, 90, "5 bedrooms", "2-car porch, drawing room, dining room"), ("QDA", 30, 60, "3 bedrooms", "1-car porch, drawing room")]


def _solve(auth, w, l_, beds, extra):
    return solve(f"{w}x{l_} ft house, 2 storeys, {beds} with attached baths, TV lounge, kitchen, {extra}, modern style", w, l_, None, auth,
                 style="modern box frame")


@pytest.mark.parametrize("auth,w,l_,beds,extra", HOUSES)
def test_no_corridor_and_a_door_to_the_rear_lawn(auth, w, l_, beds, extra):
    lay = _solve(auth, w, l_, beds, extra)
    assert lay.get("success"), lay.get("problems")
    assert lay["validation"]["status"] == "PASS"
    names = [r["name"] for f in lay["floors"] for r in f["rooms"]]
    assert not [n for n in names if "CORRIDOR" in n or n == "GALLERY"]
    room, _space = garden_access.present(lay)
    cat = next(r["category"] for r in lay["floors"][0]["rooms"] if r["id"] == room)
    assert cat != "bedroom", "the garden must be reachable without crossing a bedroom"
    assert any(a.startswith("Rear lawn:") for a in lay["assumptions"])


def test_corridor_plan_still_made_when_asked():
    brief = "35x65 ft house, 2 storeys, 4 bedrooms in a private bedroom wing, TV lounge, kitchen, drawing room, 1-car porch"
    assert concept_from_brief(brief) == "wing"
    lay = solve(brief, 35, 65, None, "LDA", style="modern box frame")
    assert lay.get("success") and lay["concept"]["id"] == "wing"


def test_garden_door_survives_an_edit():
    from generation.layout_editor import reanalyse
    lay = _solve(*HOUSES[1])
    assert garden_access.present(reanalyse(lay)) is not None


@pytest.mark.parametrize("side", ["left", "right"])
def test_corner_house_has_two_fronts(side):
    brief = (f"A 10 marla (35x65 ft) corner plot house, link road on the {side} side, 2 storeys, 4 bedrooms with attached baths, drawing room, "
             "TV lounge, kitchen, 1-car porch, modern stone and wood style, in LDA Lahore")
    lay = solve(brief, 35, 65, None, "LDA", style="modern stone and wood")
    assert lay.get("success") and corner_link_side(lay) == side
    gf = lay["floors"][0]["rooms"]
    porch = next(r for r in gf if r["category"] == "porch")
    drawing = next(r for r in gf if r["category"] == "drawing")
    # a room, not the car porch, stands at the junction of the two roads
    assert (drawing["x_ft"] < porch["x_ft"]) == (side == "left")
    boxes = [b for b in compose(lay, style="modern stone and wood")["boxes"] if b.get("side")]
    assert boxes and {b["side"] for b in boxes} == {side}
    assert all(0 <= b["x0"] <= b["x1"] <= 35 and 0 <= b["y0"] <= b["y1"] <= 65 for b in boxes)


def test_plain_plot_has_no_side_front():
    lay = _solve(*HOUSES[2])
    assert not [b for b in compose(lay, style="modern")["boxes"] if b.get("side")]
