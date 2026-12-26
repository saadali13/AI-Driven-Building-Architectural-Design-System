"""27 Dec 2026: road-level houses, roof extras, photo elevation, different designs each time, the new interview."""
import json
import os

import pytest

from generation.architect_interview import read_facts, turn
from generation.engineering_defaults import DEFAULT_PLINTH_HEIGHT_FT, get_building_section_profile

BRIEF = "10 marla house 35x65 in DHA Islamabad, 2 storey, 4 bedrooms, 2 car porch, drawing room, tv lounge, kitchen, modern"


@pytest.fixture(scope="module")
def layout():
    from generation.program_solver import solve
    r = solve(BRIEF, 35, 65, 2, "DHA_ISB_RWP", explore_alternatives=False)
    assert r["success"]
    return r


# ---- the house stands near the road ------------------------------------------------------------------------------
def test_a_maximum_plinth_is_a_ceiling_not_the_height():
    rule = {"value": 4.5, "citation": {"clause": "x"}}
    p = get_building_section_profile({"authority": "DHA_ISB_RWP", "rules": {"plinth_max_ft": rule}})
    assert p.plinth_height_ft == DEFAULT_PLINTH_HEIGHT_FT <= 0.5


def test_a_stated_minimum_plinth_is_kept_with_its_citation():
    rule = {"value": 1.5, "citation": {"clause": "28(a)", "page": 25, "rule_id": "R0125"}}
    p = get_building_section_profile({"authority": "DHA_LAHORE", "rules": {"plinth_min_ft": rule}})
    assert p.plinth_height_ft == 1.5 and "28(a)" in p.provenance["plinth_height_ft"]


# ---- roof: doors, stair, tank ------------------------------------------------------------------------------------
def test_mumty_door_opens_onto_roof(layout):
    from shapely.geometry import box
    from generation import roof_extras as rx
    d, (x0, y0, x1, y1) = rx.mumty_door(layout), rx.mumty_rect(layout)
    step = {"front": box(d["a0"], y0 - 3, d["a1"], y0), "back": box(d["a0"], y1, d["a1"], y1 + 3),
            "left": box(x0 - 3, d["a0"], x0, d["a1"]), "right": box(x1, d["a0"], x1 + 3, d["a1"])}[d["face"]]
    assert rx._slab(layout).intersection(step).area >= 0.9 * step.area


def test_spiral_stair_and_tank_are_on_the_roof_and_apart(layout):
    from shapely.geometry import box
    from generation import roof_extras as rx
    s = rx.spiral_stair(layout)
    assert s, "this roof has room for the stair"
    sq = box(s["x"] - s["r"], s["y"] - s["r"], s["x"] + s["r"], s["y"] + s["r"])
    assert rx._slab(layout).contains(sq) and not sq.intersects(box(*rx.mumty_rect(layout)))
    for tiled in (False, True):
        t = rx.tank_place(layout, tiled, 20.0, 8.5)
        assert t and not box(t["x0"], t["y0"], t["x1"], t["y1"]).intersects(sq)


def test_every_rear_terrace_door_is_under_a_roof(layout):
    from generation import roof_extras as rx
    covers = rx.terrace_covers(layout)
    for c in covers:
        assert c["x1"] > c["x0"] and c["y1"] > c["y0"] and c["level"] >= 1


def test_scene_carries_the_same_roof_things_and_shuts_outside_doors(layout):
    from generation import roof_extras as rx
    from generation.scene3d import build_scene
    sc = build_scene(layout, "modern_box_frame")
    assert len(sc["covers"]) == len(rx.terrace_covers(layout))
    assert sc["spiral"]["x"] == rx.spiral_stair(layout)["x"] and sc["tank"]
    ext = [lf for lf in sc["leaves"] if lf.get("ext")]
    assert ext and all(abs(lf["hinge"][0] - lf["tip"][0]) < 0.01 or abs(lf["hinge"][1] - lf["tip"][1]) < 0.01 for lf in ext)


def test_photo_elevation_is_drawn(layout, tmp_path):
    from PIL import Image
    from generation.elevation_photo import render
    from generation.front_compose import compose
    p = str(tmp_path / "e.png")
    render(layout, p, compose(layout, style="modern"), px_width=900)
    im = Image.open(p)
    assert im.width == 900 and len(im.convert("RGB").getcolors(1 << 24)) > 3000


# ---- different designs -------------------------------------------------------------------------------------------
def test_options_differ_and_the_picked_one_is_what_is_built(tmp_path, monkeypatch):
    from generation import variety as v
    monkeypatch.setattr(v, "_dir", lambda: str(tmp_path))
    r = v.options(BRIEF, 35, 65, 2, "DHA_ISB_RWP", "modern", owner=7, want=3)
    assert len(r["options"]) == 3 and len({o["key"] for o in r["options"]}) == 3
    assert len({o["front"]["id"] for o in r["options"]}) == 3
    lays = [v.take(o["option_id"], 7) for o in r["options"]]
    assert all(v.likeness(a, b) <= 0.7 for i, a in enumerate(lays) for b in lays[i + 1:])
    assert v.layout_key(lays[1]) == r["options"][1]["key"]
    assert v.take(r["options"][0]["option_id"], 8) is None, "another account cannot open it"
    assert v.take("../../etc/passwd", 7) is None
    # once built, the same layout is not offered first again
    key = v.brief_key(BRIEF, 35, 65)
    v.remember(7, key, lays[0])
    again = v.options(BRIEF, 35, 65, 2, "DHA_ISB_RWP", "modern", owner=7, want=3)
    assert v.layout_key(lays[0]) not in {o["key"] for o in again["options"]}


def test_coverage_with_an_open_porch_is_a_question_not_a_failure():
    from generation.rules_applied import report
    lay = {"plot_width_ft": 30, "plot_length_ft": 50, "storeys": 2, "authority": "LDA",
           "site_plan": {"measured": {"footprint_sqft": 1200}}, "bylaw_context": {"max_ground_coverage_pct": 75},
           "floors": [{"rooms": [{"category": "porch", "w_ft": 12, "l_ft": 18}]}]}
    it = next(i for i in report(lay)["items"] if i["parameter"] == "max_ground_coverage_pct")
    assert it["met"] is None and "porch" in it["design"]
    lay["floors"][0]["rooms"][0]["w_ft"] = 1
    assert next(i for i in report(lay)["items"] if i["parameter"] == "max_ground_coverage_pct")["met"] is False


# ---- the interview -----------------------------------------------------------------------------------------------
def _talk(brief, answers, limit=18):
    turns, asked = [], []
    for _ in range(limit):
        r = turn(brief, turns)
        if r["done"]:
            return r, asked
        q = r["question"]
        asked.append(q)
        a = answers.get(q["id"]) or ("Ground and first floor" if q["id"] == "storeys" else "") or (q["options"][0]["value"] if q["options"] else "ok")
        turns.append({"id": q["id"], "q": q["question"], "a": a})
    raise AssertionError("the interview does not end")


def test_interview_never_repeats_and_follows_the_answers():
    r, asked = _talk("", {"plot": "35x65", "place": "DHA Lahore", "family": "me, my wife, two sons and my mother",
                          "trouble": "it is dark and the kitchen smell comes into the lounge"})
    ids = [q["id"] for q in asked]
    assert len(ids) == len(set(ids))
    text = {q["id"]: q["question"] for q in asked}
    assert "your mother" in text["ground_bed"] and "dark" in text["courtyard"] and "kitchen smell" in text["cooking"]
    assert "35x65" in r["brief"] and "1 bedroom on ground floor" in r["brief"]


def test_a_different_family_gets_different_questions():
    _, a = _talk("10 marla 35x65 in DHA Lahore", {"family": "me, my wife, two sons and my mother"})
    _, b = _talk("10 marla 35x65 in DHA Lahore", {"family": "only my wife and me"})
    assert "ground_bed" in [q["id"] for q in a] and "ground_bed" not in [q["id"] for q in b]


def test_what_is_known_is_not_asked_and_conflicts_come_first():
    r = turn("5 marla 25x45 in LDA Lahore, 2 cars, drawing room, 3 bedrooms, 2 storey, for me my wife and two kids", [])
    assert r["question"]["id"] == "cars_fit" and "25 ft" in r["question"]["question"]


def test_roman_urdu_and_refusals():
    f = read_facts("10 marla ka plot 35x65 lahore mein, walidain sath rahenge, teen bachay, servant quarter nahi chahiye, no study", [])
    assert f["parents"] and f["kids"] == 3 and f["place"].startswith("Lahore") and f["study"] is False


def test_a_model_may_word_a_question_but_not_invent_a_figure():
    turns = [{"id": "family", "q": "Who?", "a": "me, my wife and two sons"}]
    bad = turn("10 marla 35x65 in DHA Lahore", turns, llm=lambda p: json.dumps(
        {"reflection": "Your front setback is 17 ft.", "topic": "storeys", "question": "With a 17 ft setback, how many floors?", "options": []}))
    assert "17" not in bad["question"]["question"] + bad["reflection"]
    good = turn("10 marla 35x65 in DHA Lahore", turns, llm=lambda p: json.dumps(
        {"reflection": "Two sons can share or have a room each.", "topic": "storeys", "question": "Do you want both floors built now?", "options": []}))
    assert good["question"]["question"] == "Do you want both floors built now?" and good["question"]["options"]
    broken = turn("10 marla 35x65 in DHA Lahore", turns, llm=lambda p: "not json")
    assert broken["question"]["question"]


def test_final_brief_is_read_back_the_same():
    from generation.brief_parser import parse_brief, read_site
    r, _ = _talk("", {"plot": "35x65", "place": "DHA Lahore", "family": "me, my wife, two sons and my mother", "cars": "Two cars"})
    s, p = read_site(r["brief"]), parse_brief(r["brief"])
    assert (s["width_ft"], s["length_ft"], s["storeys"]) == (35, 65, 2)
    assert p["cars"] == 2 and p["bedrooms"] == 4 and p["drawing_room"]


def test_old_env_switch_keeps_line_elevation(layout, tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_ELEVATION_PHOTO", "0")
    from generation.plan_elevation import render_plan_elevation
    p = str(tmp_path / "l.png")
    render_plan_elevation(layout, p, "modern_box_frame", dpi=95)
    assert os.path.getsize(p) > 5000
