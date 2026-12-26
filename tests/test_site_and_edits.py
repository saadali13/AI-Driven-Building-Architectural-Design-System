"""Client site instructions (setbacks, house size, position, lawns) and in-place edits of a checked plan."""
import pytest

from generation.program_solver import solve
from generation.site_planner import parse_site_constraints, plan_site
from generation import layout_editor as le

KANAL = ("Plot size 1 kanal but design a house in 10 Marla but middle of the plot or center of the plot and front "
         "lawn is 1 Marla and set back is 10 feet in all side and rear lawn is remaining space of plot and also "
         "design 2 story house with beautiful Spanish design")
DHA = ("Design a prestigious 10 Marla (35x65 ft) villa in DHA Pakistan with 4 bedrooms (2 on ground floor, "
       "2 on first floor) with attached baths, drawing room, TV lounge, kitchen and dirty kitchen, car porch "
       "for 2 cars and a servant quarter")
BYLAW = {"front": 10.0, "rear": 7.0, "side": 5.0, "one_side": True, "authority": "LDA"}


def test_parse_site_instructions():
    c = parse_site_constraints(KANAL, 50, 90)
    assert c["setbacks"] == {"front": 10.0, "rear": 10.0, "left": 10.0, "right": 10.0}
    assert c["footprint_sqft"] == 2250.0
    assert c["placement"] == "centre"
    assert c["front_lawn_ft"] == pytest.approx(4.5)
    assert not c["not_understood"]


def test_larger_client_setback_is_accepted():
    c = parse_site_constraints("2 storey house, side setbacks 8 ft, rear setback 12 ft", 50, 90)
    p = plan_site(c, 50, 90, BYLAW)
    assert p["ok"]
    assert p["left_sb"] == 8 and p["right_sb"] == 8 and p["rear_sb"] == 12


def test_setback_below_bylaw_is_asked():
    c = parse_site_constraints("house with front setback 3 ft", 35, 65)
    p = plan_site(c, 35, 65, BYLAW)
    assert not p["ok"]
    q = p["questions"][0]
    assert q["id"] == "front_setback_below_bylaw" and q["options"][0]["patch"] == {"setbacks": {"front": 10.0}}


def test_conflicting_brief_asks_with_checked_options():
    r = solve(KANAL, 50, 90, authority="LDA")
    assert r["status"] == "NEEDS_USER_CHOICE"
    ids = {q["id"] for q in r["questions"]}
    assert {"front_lawn_vs_setback", "house_too_big_for_setbacks"} <= ids
    for q in r["questions"]:
        assert q["options"], q["id"]
        assert all(o.get("verified") for o in q["options"])


def test_chosen_options_give_a_house_that_meets_them():
    c = parse_site_constraints(KANAL, 50, 90)
    c["front_lawn_ft"] = 10.0
    c["setbacks"].update(left=5.0, right=5.0)
    r = solve(KANAL, 50, 90, authority="LDA", site_req=c)
    assert r.get("success"), r.get("problems")
    m = r["site_plan"]["measured"]
    assert m["left"] == pytest.approx(5.0) and m["right"] == pytest.approx(5.0)      # centred
    assert m["front"] >= 10.0 - 1e-6 and m["rear"] >= 10.0 - 1e-6
    assert m["footprint_sqft"] >= 2250 * 0.85
    assert all(row["met"] for row in r["requirements_report"])


@pytest.fixture(scope="module")
def dha():
    lay = solve(DHA, 35, 65, storeys=2, authority="DHA_LAHORE")
    assert lay.get("success")
    return lay


def _names(lay, lv=0):
    return {r["name"] for f in lay["floors"] if f["level"] == lv for r in f["rooms"]}


def test_remove_dirty_kitchen_keeps_layout(dha):
    r = le.edit(dha, "delete the dirty kitchen and main kitchen cover the dirty kitchen area and keep same layout")
    assert r["status"] == "APPLIED"
    lay = r["layout"]
    assert lay["validation"]["status"] == "PASS"
    assert "DIRTY KITCHEN" not in _names(lay)
    old_k = next(x for x in dha["floors"][0]["rooms"] if x["name"] == "KITCHEN")
    new_k = next(x for x in lay["floors"][0]["rooms"] if x["name"] == "KITCHEN")
    assert new_k["w_ft"] * new_k["l_ft"] > old_k["w_ft"] * old_k["l_ft"]
    # every other room keeps its place and size
    keep = {x["id"]: (x["x_ft"], x["y_ft"], x["w_ft"], x["l_ft"]) for x in dha["floors"][0]["rooms"]
            if x["name"] not in ("KITCHEN", "DIRTY KITCHEN")}
    for x in lay["floors"][0]["rooms"]:
        if x["id"] in keep:
            assert keep[x["id"]] == (x["x_ft"], x["y_ft"], x["w_ft"], x["l_ft"])


def test_open_kitchen(dha):
    r = le.edit(dha, "make the kitchen open")
    assert r["status"] == "APPLIED" and r["layout"]["validation"]["status"] == "PASS"
    k = next(x for x in r["layout"]["floors"][0]["rooms"] if "KITCHEN" in x["name"] and "DIRTY" not in x["name"])
    assert k.get("open_plan")
    assert any(d["room_id"] == k["id"] and d["kind"] == "arch" and d["width"] >= 4.0 for d in r["layout"]["floors"][0]["doors"])


def test_resize_asks_and_every_option_is_valid(dha):
    r = le.edit(dha, "increase the size of bedroom 1")
    assert r["status"] == "NEEDS_USER_CHOICE"
    opts = r["questions"][0]["options"]
    assert opts
    old = next(x for x in dha["floors"][0]["rooms"] if x["name"] == "BEDROOM 1")
    for o in opts:
        assert o["layout"]["validation"]["status"] == "PASS"
        b1 = next(x for x in o["layout"]["floors"][0]["rooms"] if x["name"] == "BEDROOM 1")
        assert b1["w_ft"] * b1["l_ft"] > old["w_ft"] * old["l_ft"]


def test_swap_keeps_sizes(dha):
    r = le.edit(dha, "swap bedroom 1 with bedroom 2 but keep their old size")
    assert r["status"] == "APPLIED"
    a = {x["name"]: (x["x_ft"], x["y_ft"], x["w_ft"], x["l_ft"]) for x in dha["floors"][0]["rooms"]}
    b = {x["name"]: (x["x_ft"], x["y_ft"], x["w_ft"], x["l_ft"]) for x in r["layout"]["floors"][0]["rooms"]}
    assert b["BEDROOM 1"] == a["BEDROOM 2"] and b["BEDROOM 2"] == a["BEDROOM 1"]


def test_impossible_swap_is_explained_not_applied(dha):
    r = le.edit(dha, "swap bedroom 1 with drawing room")
    assert r["status"] == "NEEDS_USER_CHOICE"
    assert "attached bath" in r["questions"][0]["question"]


def test_new_design_is_different_and_valid(dha):
    r = le.edit(dha, "I want a completely new design")
    assert r["status"] == "APPLIED"
    assert r["layout"]["variant"]["signature"] != dha["variant"]["signature"]
    assert r["layout"]["validation"]["status"] == "PASS"


def test_adding_a_room_redesigns_with_it(dha):
    r = le.edit(dha, "add a study room")
    assert r["status"] == "APPLIED"
    assert any("STUDY" in q["name"] for f in r["layout"]["floors"] for q in f["rooms"])


def test_not_an_edit_falls_through(dha):
    assert le.edit(dha, "how are you today")["status"] == "NOT_AN_EDIT"
