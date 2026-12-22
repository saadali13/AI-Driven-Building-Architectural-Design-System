"""Round 3 real-user briefs: narrow 4 marla plots, 'no car', servant 'at the back', time budget."""
import time

from generation.brief_parser import parse_brief
from generation.program_solver import build_programme, solve

NO_CAR_4M = "4 marla house, 3 bedrooms, small kitchen, lounge, bike parking only no car"


def _rooms(layout, level):
    return [r for f in layout["floors"] if f.get("level") == level for r in f["rooms"]]


def test_no_car_is_read_as_no_porch():
    assert parse_brief(NO_CAR_4M, plot_w=22, plot_l=45).get("no_porch")
    assert build_programme(NO_CAR_4M, 22, 45, None).cars == 0
    assert build_programme("5 marla house, we don't have a car, 3 bedrooms", 25, 45, None).cars == 0


def test_4_marla_22ft_designs_with_kitchen_in_front_band():
    r = solve(NO_CAR_4M, 22, 45, None, max_evals=12, explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    assert r["validation"]["status"] == "PASS"
    gf = _rooms(r, 0)
    kitchen = next(x for x in gf if x["name"] == "KITCHEN")
    lounge = next(x for x in gf if x["name"].startswith("TV LOUNGE"))
    assert kitchen["y_ft"] < lounge["y_ft"]                     # kitchen sits in front of the lounge
    assert not any(x["name"] == "CAR PORCH" for x in gf)
    beds = sum(1 for f in r["floors"] for x in f["rooms"] if x["type"] == "bedroom")
    assert beds == 3


def test_4_marla_with_car_porch():
    r = solve("4 marla house double storey, 3 bedrooms attached baths, kitchen, lounge, car porch",
              22, 45, None, max_evals=12, explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    assert any(x["name"] == "CAR PORCH" for x in _rooms(r, 0))


def test_unbuildable_plot_always_gives_a_reason():
    # 18x45 with 3 bedrooms became buildable (lounge lit by a glazed door, 7 Dec); 15x30 with 4 bedrooms is not
    r = solve("3 marla double storey house with 4 bedrooms, kitchen, TV lounge, no car", 15, 30, None,
              max_evals=12, explore_alternatives=False)
    assert not r.get("success")
    assert r["problems"] and all(p.strip() for p in r["problems"])


def test_servant_at_the_back_means_ground_floor_rear():
    for b in ("servant room with bath at back", "servant quarter at the back", "servant quarter behind the kitchen"):
        assert build_programme("2 storey house 4 bedrooms, " + b, 40, 70, None).servant_gf_rear, b
    for b in ("servant room on roof at back", "servant room at back of first floor"):
        assert not build_programme("2 storey house 4 bedrooms, " + b, 40, 70, None).servant_gf_rear, b


def test_one_kanal_full_brief_is_designed_within_budget():
    b = ("1 kanal house 2 storey, 6 bedrooms with baths and dressing, formal drawing and dining, family lounge, "
         "kitchen with store, servant room with bath at back, 3 car porch, study, prayer room")
    t = time.monotonic()
    r = solve(b, 50, 90, None, max_evals=24, explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    assert time.monotonic() - t < 150
