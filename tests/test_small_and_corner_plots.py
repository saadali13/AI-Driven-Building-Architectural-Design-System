"""3 marla and corner plots design (12 Dec fixes): no AI, the rule-based solver only."""
from __future__ import annotations

import dataclasses

from generation import program_solver as ps


def test_3_marla_without_car_designs_a_house():
    b = "3 marla house 20x34, 2 storey, 2 bedrooms, kitchen, lounge"
    prog = dataclasses.replace(ps.build_programme(b, 20, 34, 2), cars=0)
    r = ps.solve(b, 20, 34, 2, "LDA", prog_override=prog, explore_alternatives=False)
    assert r.get("success"), r.get("problems")


def test_3_marla_default_car_is_dropped_when_not_asked():
    b = "3 marla house 20x34, 2 storey, 2 bedrooms, kitchen, lounge"
    r = ps.solve(b, 20, 34, 2, "LDA", explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    assert any("car porch" in a for a in r.get("assumptions") or [])


def test_3_marla_asked_porch_gets_a_checked_option():
    b = "3 Marla house 20x34 with 3 bedrooms, open kitchen, drawing room, car porch"
    r = ps.solve(b, 20, 34, 2, "LDA")
    assert not r.get("success")
    alts = r.get("feasible_alternatives") or []
    assert alts and alts[0]["change"].startswith("No car porch")


def test_corner_rule_is_one_open_side_along_the_link_road():
    b = "5 marla corner plot house 2 storey 3 bedrooms, kitchen, car porch"
    site = ps.make_site(25, 45, "LDA", b, 2, site_req=ps.parse_site_constraints(b, 25, 45))
    assert not site.questions
    assert site.build_w >= 20.0
    assert any(p[1] >= 25.0 - 1e-6 for p in site.passages)        # the open strip is on the road (right) side


def test_5_marla_corner_designs_a_house():
    b = "5 marla corner plot house 2 storey 3 bedrooms, kitchen, car porch"
    r = ps.solve(b, 25, 45, 2, "LDA", explore_alternatives=False)
    assert r.get("success"), r.get("problems") or r.get("message")


def test_tapered_plot_size_and_shape_read_from_its_edges():
    from generation.plot_context import plot_size_from_shape, parse_plot_context
    b = "tapered plot 30 ft on the road, 40 ft at the back, 60 ft deep, 2 storey, 3 bedrooms"
    assert plot_size_from_shape(b) == (40.0, 60.0)
    shape = parse_plot_context(b, 40, 60).get("shape") or {}
    assert shape.get("kind") == "trapezoid"
    ys0 = sorted(x for x, y in shape["polygon"] if y == 0)
    assert ys0 == [5.0, 35.0]                         # 30 ft on the road, centred


def test_street_wall_only_along_the_road_edge_of_a_tapered_plot():
    from generation.front_compose import compose
    b = "tapered plot 30 ft on the road, 40 ft at the back, 60 ft deep, 2 storey, 3 bedrooms, kitchen, lounge, car porch"
    r = ps.solve(b, 40, 60, 2, "LDA", explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    lay = r if "floors" in r else r.get("layout")
    spec = compose(lay, "modern_box_frame")
    segs = spec["boundary"]["segments"]
    assert segs and min(a for a, _ in segs) >= 5.0 - 1e-6 and max(b_ for _, b_ in segs) <= 35.0 + 1e-6


def test_corner_10_marla_precheck_has_no_false_conflicts():
    from generation.feasibility_engine import FeasibilityEngine
    b = ("10 marla house 35x65, 2 storey, 4 bedrooms with attached baths, drawing room, TV lounge, kitchen, "
         "2-car porch, corner plot")
    r = FeasibilityEngine.evaluate(brief=b, plot_w=35, plot_l=65, storeys=2)
    assert not any("Coverage Deficit" in c or "cannot accommodate" in c for c in r.get("conflicts", []))
