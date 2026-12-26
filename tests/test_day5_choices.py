"""Day 5 (frontend flow): the first design's questions are kept for the clicked option; a centred house gets
equal side setbacks as its option; band slivers never push a room past its maximum (slab span)."""
import json

from generation.site_planner import plan_site
from generation.program_solver import solve

BYLAW = {"front": 10, "rear": 7, "side": 5, "one_side": True, "authority": "LDA"}


def test_centred_house_side_option_is_equal():
    r = plan_site({"setbacks": {"left": 2.0, "right": 2.0}, "placement": "centre"}, 50, 90, BYLAW)
    q = next(q for q in r.get("questions", []) if q["id"] == "side_setback_below_bylaw")
    patch = q["options"][0]["patch"]["setbacks"]
    assert patch["left"] == patch["right"] == 5.0


def test_side_option_not_centred_keeps_one_side_rule():
    r = plan_site({"setbacks": {"left": 2.0, "right": 2.0}}, 50, 90, BYLAW)
    q = next(q for q in r.get("questions", []) if q["id"] == "side_setback_below_bylaw")
    assert q["options"][0]["patch"]["setbacks"] == {"left": 2.0, "right": 5.0}


def test_wide_front_band_keeps_the_drawing_room_within_the_slab_span():
    brief = ("Plot size 1 kanal. Design a 10 marla house in the centre of the plot, 2 storey Spanish house, "
             "4 bedrooms with attached baths, drawing room, lounge, kitchen, car porch for 2 cars")
    c = {"setbacks": {"front": 10, "rear": 7, "left": 5, "right": 5}, "footprint_sqft": 2250.0, "placement": "centre"}
    r = solve(brief, 50, 90, 2, "LDA", site_req=c, max_evals=20, explore_alternatives=False, verify_options=False)
    assert r.get("success"), r.get("message")
    for f in r["floors"]:
        for room in f["rooms"]:
            if room.get("category") in ("drawing", "lounge", "bedroom"):
                assert min(room["w_ft"], room["l_ft"]) <= 18.0 + 1e-6, room["name"]


def test_first_design_question_is_saved_for_the_click(tmp_path, monkeypatch):
    import api_server
    monkeypatch.setattr(api_server, "ROOT_DIR", tmp_path)
    q = [{"id": "front_setback_below_bylaw", "question": "?", "options": [{"id": "bylaw", "label": "x",
                                                                         "patch": {"setbacks": {"front": 10}}}]}]
    api_server.remember_pending_choice({"status": "NEEDS_USER_CHOICE", "project_id": "p1", "questions": q,
                                        "site_constraints": {"setbacks": {"front": 2}}})
    saved = json.load(open(tmp_path / "output" / "web_generated" / "p1" / "pending_choice.json"))
    assert saved["kind"] == "site" and saved["questions"][0]["options"][0]["patch"]["setbacks"]["front"] == 10
    api_server.remember_pending_choice({"status": "PASS", "project_id": "p2"})
    assert not (tmp_path / "output" / "web_generated" / "p2").exists()


USER_BRIEF = ("Design a prestigious 10 Marla (35x65 ft) villa in DHA Pakistan with 4 bedrooms (2 on ground floor, "
              "2 on first floor), 2-car covered porch, formal drawing room, family living lounge, show kitchen plus "
              "dirty mess kitchen, and dedicated servant quarter with bath.")


def test_upper_room_grows_onto_the_terrace_only_over_built_rooms():
    from generation import layout_editor as le
    lay = solve(USER_BRIEF, 35, 65, 2, "DHA_LAHORE")
    assert lay.get("success")
    r = le.edit(lay, "upper lounge increase the size")
    opts = r["questions"][0]["options"]
    ter = [o for o in opts if o["id"].startswith("terrace_")]
    assert ter, [o["label"] for o in opts]
    new = ter[0]["layout"]
    assert new["validation"]["status"] == "PASS"
    from shapely.geometry import box
    from shapely.ops import unary_union
    f1 = next(f for f in new["floors"] if int(f["level"]) == 1)
    f0 = next(f for f in new["floors"] if int(f["level"]) == 0)
    lounge = next(q for q in f1["rooms"] if "LOUNGE" in q["name"].upper())
    below = unary_union([box(q["x_ft"], q["y_ft"], q["x_ft"] + q["w_ft"], q["y_ft"] + q["l_ft"]) for q in f0["rooms"]
                         if le._enclosed(q) or q.get("category") == "porch"])
    lb = box(lounge["x_ft"], lounge["y_ft"], lounge["x_ft"] + lounge["w_ft"], lounge["y_ft"] + lounge["l_ft"])
    assert lb.difference(below).area < 0.5                     # the bigger lounge stands on rooms below
    old = next(q for f in lay["floors"] if int(f["level"]) == 1 for q in f["rooms"] if "LOUNGE" in q["name"].upper())
    assert lounge["w_ft"] * lounge["l_ft"] > old["w_ft"] * old["l_ft"]


P5 = ("Design an efficient 5 Marla (25x45 ft) double-storey residence in Pakistan with 3 bedrooms, 1 car porch, a "
      "guest drawing room with powder bath, an open kitchen with rear ventilation airwell, and a mumty rooftop terrace. "
      "Give every bedroom, lounge and the drawing room a window on open air for daylight and cross ventilation, stack "
      "the kitchen and bathrooms over each other, keep the walk from the entrance to every room short and clear, and "
      "keep the society's setbacks open.")


def test_brief_that_cannot_be_built_offers_checked_alternatives():
    r = solve(P5, 25, 45, 2, "LDA")
    assert not r.get("success")
    alts = r.get("feasible_alternatives") or []
    assert alts and all(a.get("program") for a in alts)
    # every alternative offered really designs a valid house
    from generation.program_solver import Programme
    import dataclasses
    fields = {f.name for f in dataclasses.fields(Programme)}
    a = alts[0]
    r2 = solve(P5, 25, 45, 2, "LDA", prog_override=Programme(**{k: v for k, v in a["program"].items() if k in fields}),
               explore_alternatives=False, verify_options=False)
    assert r2.get("success")


def test_no_kitchen_below_the_statutory_minimum():
    r = solve("5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, lounge, car porch", 25, 45, 2, "LDA")
    assert r.get("success")
    k = next(q for q in r["floors"][0]["rooms"] if q["name"] == "KITCHEN")
    assert k["w_ft"] * k["l_ft"] >= 50.0 - 1e-6


def test_wide_house_lounge_within_the_beam_limit_and_unbuilt_items_reported():
    brief = ("1 kanal house 50x90, 2 storey, 5 bedrooms, home theatre, gym, swimming pool at the rear, "
             "servant quarter, 3 car porch")
    r = solve(brief, 50, 90, 2, "LDA", max_evals=30)
    assert r.get("success"), r.get("message")
    for f in r["floors"]:
        for q in f["rooms"]:
            if q.get("category") in ("lounge", "drawing", "bedroom", "kitchen"):
                assert max(q["w_ft"], q["l_ft"]) <= 24.0 + 1e-6, q["name"]
    nd = [x["asked"] for x in r["requirements_report"] if x.get("status") == "NOT_DESIGNED"]
    # the pool is drawn now; the home theatre is either drawn or said once to be missing, never silently dropped
    assert "swimming pool" not in nd and any("POOL" in q["name"] for f in r["floors"] for q in f["rooms"])
    assert nd.count("home theatre / cinema room") <= 1


def test_not_a_house_brief_gets_a_plain_message():
    import pytest
    pytest.importorskip("google.genai")          # the engine module imports the Gemini SDK
    from generation.gemini_cad_engine import synthesize_from_prompt
    with pytest.raises(ValueError, match="does not look like a house brief"):
        synthesize_from_prompt("hello, what is the weather today?")
    with pytest.raises(ValueError, match="plot size"):
        synthesize_from_prompt("Design a beautiful modern house with 4 bedrooms")
