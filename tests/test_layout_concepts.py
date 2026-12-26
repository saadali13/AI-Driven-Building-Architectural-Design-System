"""Layout concepts: a new variation can be a different house shape (L-shape / courtyards), checked like any plan."""
from __future__ import annotations

from shapely.geometry import box
from shapely.ops import unary_union

from generation import program_solver as ps

B10 = "10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, kitchen, car porch"
B1K = "1 kanal house 50x90, 2 storey, 5 bedrooms, drawing room, dining, kitchen, car porch for 2 cars"


def _footprint(lay, level=0):
    rooms = [r for r in lay["floors"][level]["rooms"] if r.get("category") not in ("outdoor", "pool", "porch", "ots")]
    return unary_union([box(r["x_ft"], r["y_ft"], r["x_ft"] + r["w_ft"], r["y_ft"] + r["l_ft"]) for r in rooms])


def test_concept_words_in_the_brief():
    assert ps.concept_from_brief("10 marla L-shaped house") == "front_court"
    assert ps.concept_from_brief("1 kanal house with a central courtyard") == "rear_court"
    assert ps.concept_from_brief("courtyard house like a haveli") == "twin_court"
    assert ps.concept_from_brief("10 marla house, 4 bedrooms") is None


def test_variation_one_is_an_l_shaped_house_with_a_front_courtyard():
    r0 = ps.solve(B10, 35, 65, None, "LDA", variant_index=0, explore_alternatives=False)
    r1 = ps.solve(B10, 35, 65, None, "LDA", variant_index=1, explore_alternatives=False)
    assert r0["success"] and r1["success"]
    assert r0["concept"]["id"] in ("classic", "wing") and r1["concept"]["id"] == "front_court"
    court = next(x for x in r1["floors"][0]["rooms"] if x["name"] == "COURTYARD LAWN")
    assert court["w_ft"] >= 9.0 - 1e-6
    # a different shape, not a reshuffle: the footprints differ
    assert _footprint(r0).symmetric_difference(_footprint(r1)).area > 50
    # nothing is built above the courtyard on the first floor
    cbox = box(court["x_ft"], court["y_ft"], court["x_ft"] + court["w_ft"], court["y_ft"] + court["l_ft"])
    assert _footprint(r1, 1).intersection(cbox).area < 1.0
    assert not r1["validation"]["errors"]


def test_rear_courtyard_on_a_wide_plot():
    r = ps.solve(B1K, 50, 90, None, "LDA", prefer={"concept": "rear_court"}, explore_alternatives=False)
    assert r["success"] and r["concept"]["id"] == "rear_court"
    court = next(x for x in r["floors"][0]["rooms"] if x["name"] == "REAR COURTYARD LAWN")
    assert court["w_ft"] >= 10.0
    assert not r["validation"]["errors"]


def test_a_shape_that_does_not_fit_falls_back_to_a_classic_plan():
    r = ps.solve("5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, car porch", 25, 45, None, "LDA",
                 variant_index=3, explore_alternatives=False)
    assert r["success"]
    assert r["concept"]["id"] in ("classic", "twin_court")
    if r["concept"]["id"] == "classic":
        assert any("does not fit this plot" in a for a in r.get("assumptions", []))
