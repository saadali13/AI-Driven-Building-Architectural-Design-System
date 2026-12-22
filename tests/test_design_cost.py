"""Cost of the design from its own measured quantities and sourced prices (generation/design_cost.py)."""
import pytest

from generation.program_solver import solve
from generation.design_cost import estimate, measure
from generation import layout_editor as le

DHA = ("10 Marla DHA house, 2 storey, 4 bedrooms with attached baths, drawing room, lounge, kitchen, "
       "dirty kitchen, car porch for 2 cars, servant quarter")


@pytest.fixture(scope="module")
def dha():
    r = solve(DHA, 35, 65, storeys=2, authority="DHA_LAHORE")
    assert r.get("success")
    return r


def test_quantities_are_measured_from_the_plan(dha):
    q = measure(dha)
    n_win = sum(1 for f in dha["floors"] for w in f.get("windows") or [] if w.get("kind") != "ventilator")
    assert q["windows"] == n_win
    assert q["fixtures"]["water_closet"] == sum(1 for f in dha["floors"] for it in f["furniture"]
                                               if it["type"].startswith("water_closet"))
    assert q["brick_masonry_cft"] > 0 and q["slab_concrete_cft"] > 0 and q["stair_concrete_cft"] > 0
    assert 1500 < q["covered_sqft"] < 3500


def test_every_priced_line_cites_a_source(dha):
    e = estimate(dha, tier="standard")
    for b in e["boq"]:
        if b["amount_pkr"] is not None:
            assert b["rate_source"].startswith("cost_"), b
        else:
            assert "no verified unit price" in b["rate_source"]
    s = e["summary"]
    assert s["grand_total_pkr"] == (s["grey_structure_materials_pkr"] + s["labour_pkr"] + s["finishing_pkr"]
                                    + s["contingency_pkr"])
    assert e["cross_check"]["market_turnkey_total_pkr"]


def test_tiers_order(dha):
    t = [estimate(dha, tier=k)["summary"]["grand_total_pkr"] for k in ("economy", "standard", "premium")]
    assert t[0] < t[1] < t[2]


def test_cost_follows_an_edit(dha):
    before = estimate(dha)["quantities"]
    r = le.edit(dha, "delete the dirty kitchen and main kitchen cover the dirty kitchen area")
    assert r["status"] == "APPLIED"
    after = estimate(r["layout"])["quantities"]
    assert after["brick_masonry_cft"] < before["brick_masonry_cft"]      # one wall fewer
