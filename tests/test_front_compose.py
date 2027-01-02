"""One street-front spec drives the elevation, 3D views, walkthrough and cost; the style and composition follow the
brief, the plan and the plot width."""
import json
from pathlib import Path

import pytest

from generation.front_compose import choose_style, brief_features, compose, consistency, summary
from generation.style_recipes import STYLE_RECIPES

FIX = Path(__file__).resolve().parent / "fixtures" / "front_plan_25x45.json"


@pytest.fixture(scope="module")
def plan():
    if not FIX.exists():
        pytest.skip("fixture plan missing")
    return json.loads(FIX.read_text())


@pytest.mark.parametrize("brief,key", [
    ("10 marla Spanish style house with red tiles", "spanish_revival_villa"),
    ("pakistani classic front please", "classical_pakistani_classic"),
    ("modern house, wooden cladding", "modern_stone_wood_contemporary"),
    ("simple minimal white house", "modern_minimal_white"),
    ("haveli style home", "traditional_haveli"),
    ("5 marla house 2 storey", "modern_box_frame"),
])
def test_style_comes_from_the_brief(brief, key):
    assert choose_style(brief)[0] == key


def test_brief_words_become_features():
    f = brief_features("glass railing, wooden cladding, a pergola on the roof and stone")
    assert {"glass_railing", "wood_cladding", "pergola", "stone"} <= set(f)


def test_all_styles_and_variations_are_consistent(plan):
    for key in STYLE_RECIPES:
        for v in ("v1", "v2", "v3", "v4", "v5"):
            r = consistency(plan, compose(plan, key, v))
            assert r["passed"], (key, v, [c for c in r["checks"] if not c["ok"]])


def test_variations_differ_in_form_not_only_colour(plan):
    comps = {tuple(sorted({b["kind"] for b in compose(plan, "modern_box_frame", v)["boxes"]})) for v in
             ("v1", "v2", "v3", "v4", "v5")}
    assert len(comps) >= 3


def test_narrow_plot_gets_vertical_emphasis(plan):
    sp = compose(plan, "modern_box_frame", "v1")
    assert sp["plot_class"] == "narrow" and any(b["kind"] in ("glass_slot", "fin", "jaali") for b in sp["boxes"])


def test_cladding_asked_wraps_around_windows_never_over_them(plan):
    sp = compose(plan, "modern_stone_wood_contemporary", "v1", brief="modern front with wooden cladding")
    clad = [b for b in sp["boxes"] if b["kind"] == "cladding"]
    assert clad
    from generation.plan_elevation import build_front_view
    ops = build_front_view(plan)["openings"]
    for b in clad:
        for o in ops:
            overlap_x = min(b["x1"], o["x1"]) - max(b["x0"], o["x0"])
            overlap_z = min(b["z1"], o["z1"]) - max(b["z0"], o["z0"])
            assert overlap_x <= 0.05 or overlap_z <= 0.05, ("cladding covers opening", o["id"])


def test_pilasters_stand_on_walls(plan):
    from generation.plan_elevation import build_front_view
    faces = build_front_view(plan)["faces"]
    for b in compose(plan, "classical_pakistani_classic", "v1")["boxes"]:
        if b["kind"] == "pilaster":
            assert any(f["x0"] <= b["x0"] + 0.05 and f["x1"] >= b["x1"] - 0.05 and abs(f["y"] - b["y1"]) < 0.05
                       for f in faces), "pilaster not on a wall face"


def test_summary_explains_the_front(plan):
    s = summary(compose(plan, brief="5 marla modern house with a pergola"))
    assert s["style"] and s["gate"] and s["colours"]["accent"]
    assert any("pergola" in w for w in s["why"]) or any("pergola" in n for n in s["not_possible"])


def test_cost_counts_the_chosen_front(plan):
    from generation.design_cost import estimate
    plain = estimate(plan)
    sp = compose(plan, "spanish_revival_villa", "v1")
    fr = estimate(plan, front=sp)
    s = fr["summary"]
    assert s["front_works_allowance_pkr"] > 0
    assert s["grand_total_with_front_works_pkr"] == s["grand_total_pkr"] + s["front_works_allowance_pkr"]
    items = [b for b in fr["boq"] if b["group"].startswith("Front works")]
    assert any("gate" in b["item"].lower() for b in items) and any("tiles" in b["item"].lower() for b in items)
    assert all("unverified" in b["rate_source"] for b in items)          # allowances are labelled, never sourced
    assert plain["summary"]["grand_total_pkr"] > 0


# ---- 2 January 2027: the front of a 3-storey house and the two styles that came out plain ------------------------
@pytest.fixture(scope="module")
def tall_plan():
    p = Path(__file__).resolve().parent / "fixtures" / "front_plan_75x120_3storey.json"
    return json.loads(p.read_text())


def _kinds(sp):
    return [b["kind"] for b in sp["boxes"] if not b.get("side")]


def test_pakistani_classic_has_its_portico_on_three_storeys(tall_plan):
    """The second-floor balcony stands over another balcony; the front must find it and carry columns and a pediment."""
    sp = compose(tall_plan, "classical_pakistani_classic", "v1")
    cols = [b for b in sp["boxes"] if b["kind"] == "round_column"]
    assert len(cols) >= 3
    assert all(b["z1"] - b["z0"] > sp["heights"]["ftf"] * 1.4 for b in cols), "columns run through two floors"
    assert "entablature" in _kinds(sp) and any(b["kind"] == "pediment" and b["x1"] - b["x0"] > 12 for b in sp["boxes"])


@pytest.mark.parametrize("brief", ["modern minimal white style", "minimalist white house", "minimal white design, simple"])
@pytest.mark.parametrize("v", ["v1", "v2", "v3", "v4", "v5"])
def test_minimal_white_is_designed_and_stays_white(tall_plan, plan, brief, v):
    for p in (plan, tall_plan):
        sp = compose(p, brief=f"5 marla house, {brief}", variation=v)
        assert sp["recipe_key"] == "modern_minimal_white"
        assert "window_box" in _kinds(sp) and ("canopy" in _kinds(sp) or "blade" in _kinds(sp))
        assert not {b["material"] for b in sp["boxes"]} & {"stone", "wood", "brick"}, "white planes only"
        for c in (sp["colours"]["ground"], sp["colours"]["upper"]):
            assert min(int(c[i:i + 2], 16) for i in (1, 3, 5)) > 0xB0, ("a dark wall on a white house", v, c)


def test_stone_still_comes_on_a_white_house_when_asked(tall_plan):
    sp = compose(tall_plan, brief="minimal white house with stone cladding")
    assert any(b["material"] == "stone" for b in sp["boxes"])


def test_nothing_of_the_new_fronts_closes_a_door(tall_plan, plan):
    from generation.plan_elevation import build_front_view
    for p in (plan, tall_plan):
        ops = [o for o in build_front_view(p)["openings"] if o["kind"] in ("main_door", "balcony_door")]
        for key in ("classical_pakistani_classic", "modern_minimal_white"):
            for v in ("v1", "v2", "v3", "v4", "v5"):
                for b in compose(p, key, v)["boxes"]:
                    for o in ops:
                        if b.get("side") or abs(b["y1"] - o["y"]) > 0.35 or b["kind"] in ("arcade", "groove", "light"):
                            continue
                        ox = min(b["x1"], o["x1"]) - max(b["x0"], o["x0"])
                        oz = min(b["z1"], o["z1"]) - max(b["z0"], o["z0"])
                        assert ox <= 0.15 or oz <= 0.15, (key, v, b["kind"], o["id"])
