"""Round 6: what real clients write, and the problems a sweep of 61 briefs showed (docs/adr/ADR-studio-007)."""
import pytest

from generation import layout_editor as le
from generation.architect_interview import turn
from generation.gemini_cad_engine import read_brief
from generation.plot_context import parse_plot_context, plot_size_from_shape
from generation.program_solver import solve
from generation.site_planner import merge_constraints, parse_site_constraints


@pytest.mark.parametrize("brief,want", [
    ("leave 15 feet front, 10 feet both sides", {"front": 15, "left": 10, "right": 10}),
    ("front 15 ft side 10 ft, rest lawn", {"front": 15, "left": 10, "right": 10}),
    ("keep 12.5 ft front and 7 ft sides open", {"front": 12.5, "left": 7, "right": 7}),
    ("plot front 35 ft side 65 ft", {}),
    ("irregular plot front 40 ft back 30 ft left 65 ft right 68 ft", {}),
    ("drawing room 15 ft front side, bedroom 14 ft back side", {}),
    ("10 ft lawn on the left side, front 40 ft road", {}),
])
def test_open_spaces_are_read_without_the_word_setback(brief, want):
    assert parse_site_constraints(brief, 50, 90)["setbacks"] == want


def _corridors(lay):
    return [r for f in lay["floors"] for r in f["rooms"] if "CORRIDOR" in r["name"] and max(r["w_ft"], r["l_ft"]) > 24]


def test_two_kanal_house_has_a_lobby_and_no_hotel_corridor():
    r = solve("2 kanal house 75x120 DHA Lahore 6 bedrooms double storey 3 car porch drawing room dining lounge kitchen", 75, 120, 2, "DHA_LAHORE")
    assert r["success"], r.get("problems")
    assert not _corridors(r)
    lobbies = [q for f in r["floors"] for q in f["rooms"] if q["name"] == "REAR LOBBY"]
    assert all(q["w_ft"] <= 20 for q in lobbies)
    assert next(q for q in r["floors"][0]["rooms"] if "PORCH" in q["name"])["cars"] == 3


def test_own_setbacks_and_a_smaller_house_on_a_big_plot():
    b = "1 kanal 50x90 build 10 marla house front setback 15 ft sides 10 ft single storey 2 bedrooms lounge kitchen porch LDA"
    r = solve(b, 50, 90, 1, "LDA")
    assert r["success"], r.get("problems")
    m = r["site_plan"]["measured"]
    assert m["front"] >= 14.7 and m["left"] >= 9.7 and m["right"] >= 9.7
    size = next(x for x in r["requirements_report"] if x["asked"].startswith("House size"))
    assert size["met"] and "setbacks allow" in size["where"][0]


def test_two_kanal_plot_ten_marla_house_after_the_question():
    b = "2 kanal plot 75x120 but build only 10 marla house, front setback 15 feet and sides 10 feet, front lawn, rest back lawn, 3 bedrooms double storey car porch lounge kitchen drawing room"
    q = solve(b, 75, 120, 2, "LDA")
    assert q["status"] == "NEEDS_USER_CHOICE"          # LDA asks 20 ft in front here: said, not silently changed
    r = solve(b, 75, 120, 2, "LDA", site_req=merge_constraints(q["site_constraints"], q["questions"][0]["options"][0]["patch"]))
    assert r["success"], r.get("problems")
    m = r["site_plan"]["measured"]
    assert m["front"] >= 19.7 and min(m["left"], m["right"]) >= 9.7 and m["rear"] > 30


@pytest.mark.parametrize("brief,w,l,st", [
    ("5 marla 25x45 LDA front setback 12 ft double storey 3 bedrooms lounge kitchen", 25, 45, 2),
    ("1 kanal 50x90 plot build 5 marla house with 2 bedrooms single storey, remaining back lawn, lounge kitchen", 50, 90, 1),
    ("3 marla 17x40 3 storey 3 bedrooms lounge kitchen", 17, 40, 3),
    ("10 marla 35x65 LDA single storey 1 bedroom lounge kitchen porch", 35, 65, 1),
])
def test_briefs_that_used_to_fail(brief, w, l, st):
    r = solve(brief, w, l, st, "LDA")
    assert r["success"], r.get("problems")


@pytest.mark.parametrize("words,side", [("link road on left side", "left"), ("left side road", "left"), ("side street on the left", "left"),
                                        ("right hand corner plot", "right"), ("road on the right side", "right")])
def test_corner_side_is_read(words, side):
    assert parse_plot_context(f"corner plot 7 marla 30x55 {words}", 30, 55)["corner_road"] == side


def test_corner_house_keeps_the_link_side_open():
    r = solve("corner plot 7 marla 30x55 link road on left side 3 bedrooms double storey porch drawing lounge kitchen", 30, 55, 2, "LDA")
    assert r["success"] and r["site_plan"]["measured"]["left"] >= 4.7


@pytest.mark.parametrize("brief", [
    "irregular plot front 30 back 45 left 60 right 62 5 marla 3 bedrooms double storey porch lounge kitchen",
    "irregular plot front 40 ft back 30 ft left 65 ft right 68 ft LDA double storey 4 bedrooms drawing room lounge kitchen car porch",
    "triangular plot front 80 ft left 100 ft right 110 ft 3 bedrooms double storey porch lounge kitchen drawing",
])
def test_uneven_plots(brief):
    w, l = plot_size_from_shape(brief)
    r = solve(brief, w, l, 2, "LDA")
    assert r["success"], r.get("problems")
    from shapely.geometry import Polygon, box
    plot = Polygon(parse_plot_context(brief, w, l)["shape"]["polygon"]).buffer(0.05)
    for q in r["floors"][0]["rooms"]:
        if q["category"] not in ("outdoor", "lawn", "open"):
            assert plot.contains(box(q["x_ft"], q["y_ft"], q["x_ft"] + q["w_ft"], q["y_ft"] + q["l_ft"])), q["name"]


def test_l_shaped_plot():
    s = parse_plot_context("l shaped plot 50x90 with 20x30 cut at back right", 50, 90)["shape"]
    assert s["kind"] == "L-shaped" and (30.0, 60.0) in s["polygon"]
    assert parse_plot_context("l shaped house 35x65", 35, 65)["shape"] is None


# ---- society switch
@pytest.mark.parametrize("msg,code", [("switch from LDA to CDA", "CDA"), ("applied cda rules", "CDA"), ("follow RDA instead of LDA", "RDA")])
def test_the_new_society_is_the_one_he_wants(msg, code):
    assert le.authority_request(msg) == code


def test_unnamed_society_is_asked():
    r = solve("5 marla 25x45 3 bedrooms double storey car porch lounge kitchen LDA", 25, 45, 2, "LDA")
    q = le.edit(r, "apply another society rules")
    assert q["status"] == "NEEDS_USER_CHOICE" and q["questions"][0]["id"] == "which_society"


def test_easier_rules_keep_the_layout_and_harder_rules_ask():
    r = solve("1 kanal 50x90 CDA 4 bedrooms double storey 2 car porch drawing lounge kitchen", 50, 90, 2, "CDA")
    q = le.change_authority(r, "LDA")                  # LDA asks for less here
    assert q["status"] == "APPLIED" and "Same layout kept" in q["summary"]
    s = solve("5 marla 25x45 3 bedrooms double storey car porch lounge kitchen LDA", 25, 45, 2, "LDA")
    same = le.change_authority(s, "CDA")
    assert same["status"] == "APPLIED" and "same setbacks" in same["summary"]
    hard = le.change_authority(s, "BAHRIA_RWP_ISB")
    assert hard["status"] == "NEEDS_USER_CHOICE"
    assert "breaks" in hard["questions"][0]["question"] and len(hard["questions"][0]["options"]) >= 2


# ---- interview
def _t(i, a):
    return {"id": i, "q": "", "a": a}


@pytest.mark.parametrize("sides,n", [("front 35, back 42, left 65, right 68", 4), ("triangle, front 80, left 100, right 110", 3), ("50x90 with 20x30 missing at back right", 6)])
def test_interview_keeps_the_real_plot_shape_up_to_the_design(sides, n):
    ts = [_t("plot_shape", "35x65, irregular plot, the sides are not equal"), _t("plot_sides", sides)]
    r = turn("10 marla plot in LDA Lahore, two kids", ts, finish=True)
    assert len(r["plot"]["outline"]) == n
    assert len(read_brief(r["brief"])["plot"]["outline"]) == n


def test_interview_asks_which_side_the_corner_road_is():
    assert turn("35x65 corner plot LDA Lahore", [])["question"]["id"] == "corner_road"
    r = turn("35x65 corner plot LDA Lahore", [_t("corner_road", "link road on the left side")], finish=True)
    assert r["plot"]["road_side"] == "left" and read_brief(r["brief"])["plot"]["road_side"] == "left"
