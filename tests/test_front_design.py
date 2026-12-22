"""Street front: gates + wicket gate, two-tone walls with one accent, landscaping, 5 variations, recessed balcony."""
import json
from pathlib import Path

import pytest

from generation import front_design as fd
from generation.style_recipes import STYLE_RECIPES


def test_every_style_has_five_distinct_variations():
    for key in STYLE_RECIPES:
        vs = fd.variations(key)
        assert [v.id for v in vs] == ["v1", "v2", "v3", "v4", "v5"]
        for v in vs:
            assert v.gate_type in fd.GATE_TYPES
            assert abs(fd._lum(v.wall_base) - fd._lum(v.wall_upper)) >= 0.05, (key, v.id)   # two-tone
            for wall in (v.wall_base, v.wall_upper):                                       # accent reads on both
                assert abs(fd._lum(v.accent) - fd._lum(wall)) >= 0.18 or v.accent == "#1F2937", (key, v.id)
        assert len({(v.wall_base, v.wall_upper, v.accent, v.gate_type, v.balcony) for v in vs}) == 5
        assert vs[4].balcony == "recessed" and vs[0].wicket_gate


def test_style_families_get_their_own_gates():
    assert fd.variations("spanish_mission")[0].gate_type == "arched_iron"
    assert fd.variations("classical_neoclassical")[0].gate_type == "spear_iron"
    assert fd.variations("traditional_haveli")[0].gate_type == "timber_panel"
    assert fd.variations("modern_box_frame")[0].gate_type == "horizontal_slat"
    assert fd.variations("modern_brick_and_steel_industrial")[0].gate_type == "perforated"


def test_catalog_covers_all_styles():
    cat = fd.catalog()
    assert len(cat) == len(STYLE_RECIPES) and all(len(c["variations"]) == 5 for c in cat)


@pytest.fixture(scope="module")
def plan():
    p = Path(__file__).resolve().parent / "fixtures" / "front_plan_25x45.json"
    if p.exists():
        return json.loads(p.read_text())
    pytest.skip("fixture plan missing")


@pytest.mark.parametrize("key,var", [("modern_box_frame", "v1"), ("spanish_mission", "v2"),
                                     ("classical_neoclassical", "v3"), ("traditional_haveli", "v4"),
                                     ("modern_stone_wood_contemporary", "v5")])
def test_elevation_draws_the_chosen_front(plan, tmp_path, key, var):
    from generation.plan_elevation import render_plan_elevation
    m = render_plan_elevation(plan, str(tmp_path / "e.png"), key, dpi=40, variation=var)
    assert (tmp_path / "e.png").stat().st_size > 5000
    assert m["front"]["id"] == var and m["front"]["gate_type"] == fd.get_variation(key, var).gate_type
    assert m["faces"] and m["porches"], "the house geometry still comes from the plan"


def test_recessed_balcony_uses_the_plans_terrace(plan, tmp_path):
    from generation.plan_elevation import render_plan_elevation
    m = render_plan_elevation(plan, str(tmp_path / "r.png"), "modern_box_frame", dpi=40, variation="v5")
    has_terrace = any(p["kind"] == "terrace" for p in m["parapets"])
    assert any("Recessed balcony" in n if has_terrace else "does not apply" in n for n in m["front_notes"])
    # the same plan with the balcony open: identical geometry
    o = render_plan_elevation(plan, str(tmp_path / "o.png"), "modern_box_frame", dpi=40, variation="v5", balcony="open")
    assert o["faces"] == m["faces"] and o["openings"] == m["openings"] and o["front"]["balcony"] == "open"


def test_thumbnail_is_small_and_fast(plan, tmp_path):
    import time
    from generation.plan_elevation import render_plan_elevation
    t = time.time()
    render_plan_elevation(plan, str(tmp_path / "t.png"), "spanish_mission", dpi=45, variation="v1",
                          show_tags=False, thumbnail=True)
    assert time.time() - t < 3.0 and (tmp_path / "t.png").stat().st_size < 120_000


def test_lawn_wish_is_understood_and_sizes_are_never_dropped():
    from generation.site_planner import parse_site_constraints as p
    c = p("I want a small lawn in front.", 35, 65)
    assert c["lawn_wish"] == ["front"] and not c["not_understood"]
    c = p("garden at the back please", 35, 65)
    assert c["lawn_wish"] == ["rear"]
    c = p("keep a 1 marla lawn in front", 35, 65)   # a size we cannot read stays flagged, never silently dropped
    assert c["lawn_wish"] == [] and c["not_understood"]
