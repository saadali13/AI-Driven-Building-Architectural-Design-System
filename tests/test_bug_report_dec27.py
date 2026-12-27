"""The tester's bug report of 27 December 2026: one test per server-side fault, and single-storey houses."""
import ast
import json
import os
import re

import pytest

os.environ.setdefault("ARCHAI_LLM_OFF", "1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _solve(brief, **kw):
    from generation.gemini_cad_engine import read_brief
    from generation.program_solver import solve
    rb = read_brief(brief)
    return solve(brief, rb["plot"]["width_ft"], rb["plot"]["length_ft"], storeys=rb["storeys"], authority=rb["authority"] or "LDA",
                 style="modern", req=rb["requirements"], verify_options=False, **kw)


# ------------------------------------------------------------------ reading the brief
@pytest.mark.parametrize("text,code", [
    ("KDA Karachi", "SBCA"), ("PDA Peshawar", "PDA"), ("Quetta", "QDA"), ("DHA Karachi", "DHA_KARACHI"), ("Bahria Town Karachi", "SBCA"),
    ("DHA Islamabad", "DHA_ISB_RWP"), ("DHA Lahore", "DHA_LAHORE"), ("Bahria Town Rawalpindi", "BAHRIA_RWP_ISB"), ("CDA Islamabad", "CDA"),
    ("RDA Rawalpindi", "RDA"), ("LDA Lahore", "LDA"), ("Bahria Town Lahore, LDA rules", "LDA")])
def test_the_chosen_city_is_the_one_used(text, code):
    from generation.gemini_cad_engine import read_brief
    r = read_brief(f"10 marla house 35x65, 2 storey, 4 bedrooms, {text}")
    assert r["authority"] == code and r["authority_assumed"] is False
    assert (r["feasibility"] or {}).get("envelope")


def test_no_city_is_said_and_a_city_without_rules_carries_a_note():
    from generation.gemini_cad_engine import read_brief
    r = read_brief("10 marla house 35x65, victorian style, updated kitchen, 4 bedrooms")      # "ict", "pda" are only letters here
    assert r["authority"] is None and r["authority_assumed"] is True
    assert "official byelaw document" in read_brief("35x65 house KDA Karachi, 3 bedrooms")["authority_note"]
    assert read_brief("35x65 house LDA Lahore, 3 bedrooms")["authority_note"] is None


def test_four_cars_are_not_silently_three():
    from generation.brief_parser import parse_brief
    from generation.gemini_cad_engine import read_brief
    b = "1 kanal house 50x90 LDA Lahore, 5 bedrooms, 4-car porch"
    req = parse_brief(b)
    assert (req["cars"], req["cars_asked"]) == (3, 4)
    r = read_brief(b)
    assert "Parking for 4 cars: 3 under the porch, 1 on the driveway" in r["rooms_asked"]
    assert "of the 4" in r["understood_as"]


def test_review_lists_every_room_in_plain_words():
    from generation.gemini_cad_engine import read_brief
    rooms = read_brief("10 marla 35x65 LDA Lahore, 4 bedrooms, drawing room, dining, TV lounge, kitchen, store, no lawn, car porch")["rooms_asked"]
    assert {"4 bedrooms", "Drawing room", "Dining room", "TV lounge", "Kitchen", "Store", "Car porch for 1 car"} <= set(rooms)
    assert "Lawn" not in rooms and not re.search(r"[{}\"]", " ".join(rooms))


def test_attached_baths_of_the_bedrooms_are_not_the_drawing_rooms():
    from generation.brief_parser import parse_brief
    assert not parse_brief("35x65, 3 bedrooms, drawing room, TV lounge, kitchen, attached baths")["drawing_bath"]
    assert parse_brief("35x65, 3 bedrooms, drawing room with attached bath, kitchen")["drawing_bath"]


# ------------------------------------------------------------------ fit check, quota
def test_an_impossible_brief_is_answered_with_changes_that_work():
    from generation.architect_interview import check_fit
    r = check_fit("3 marla house 20x35, KDA Karachi, 3 storey, 8 bedrooms, 4-car porch")
    assert r["ok"] is False and r["changes"]
    c = r["changes"][0]
    assert c["label"] and c["bedrooms"] < 8 and c["cars"] == 0
    ok = _solve(f"3 marla house 20x35, KDA Karachi, {c['storeys']} storey, {c['bedrooms']} bedrooms, no car porch, no separate drawing room")
    assert ok["success"]


def test_a_brief_without_a_design_gives_the_quota_back(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    from store import accounts
    u = accounts.register("quota@example.com", "StrongPass99!", name="Q", role="homeowner")
    user = {"id": (u.get("user") or u)["id"], "role": "homeowner"}
    accounts.take_design_quota(user)
    used = lambda: accounts.profile(user["id"])["designs_today"]      # noqa: E731
    assert used() == 1
    accounts.give_back_design(user)
    assert used() == 0
    accounts.give_back_design(user)
    accounts.give_back_design(None)
    assert used() == 0


# ------------------------------------------------------------------ lists that must agree
def test_the_website_and_the_engine_share_one_list_of_plot_sizes():
    from generation.brief_parser import _STANDARD_PLOT_PRESETS
    src = open(os.path.join(ROOT, "frontend-v2", "src", "domain", "units.ts"), encoding="utf-8").read()
    web = {float(m): (float(w), float(ln)) for m, w, ln in re.findall(r"marla: ([\d.]+), widthFt: ([\d.]+), lengthFt: ([\d.]+)", src)}
    server = {m: (w, ln) for m, w, ln in _STANDARD_PLOT_PRESETS}
    assert len(web) == 8
    for m, size in web.items():
        assert server[m] == size, m


def _templates():
    tree = ast.parse(open(os.path.join(ROOT, "api_server.py"), encoding="utf-8").read())
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "ARCHITECTURAL_TEMPLATES")


@pytest.mark.parametrize("t", _templates(), ids=lambda t: t["id"])
def test_every_template_is_a_house_that_can_be_built(t):
    r = _solve(t["prompt"])
    assert r["success"], r.get("problems")
    beds = sum(1 for f in r["floors"] for x in f["rooms"] if x["category"] == "bedroom" and "SERVANT" not in x["name"])
    assert beds == t["bedrooms"] and r["storeys"] == t["floors"]
    assert "covered_area_sqft" not in t                    # measured on the drawings, never typed in


def test_untouched_templates_follow_the_built_in_list(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    from store import admin_api_b2 as b2
    old, new = {"id": "tpl_a", "name": "Old", "prompt": "x" * 30}, {"id": "tpl_a", "name": "New", "prompt": "y" * 30}
    edited = {"id": "tpl_b", "name": "Old b", "prompt": "x" * 30}
    was = b2.STATIC_TEMPLATES
    try:
        b2._SEEDED.clear()
        b2.STATIC_TEMPLATES = [old, edited]
        b2._seed_templates()
        with b2.connect() as con:
            con.execute("UPDATE admin_templates SET data=?, history=? WHERE id='tpl_b'",
                        (json.dumps(dict(edited, name="Mine")), json.dumps([{"action": "imported"}, {"action": "edit"}])))
        b2._SEEDED.clear()
        b2.STATIC_TEMPLATES = [new, dict(edited, name="Built-in changed"), {"id": "tpl_c", "name": "Added", "prompt": "z" * 30}]
        b2._seed_templates()
        with b2.connect() as con:
            names = {r["id"]: json.loads(r["data"])["name"] for r in con.execute("SELECT id, data FROM admin_templates").fetchall()}
        assert names == {"tpl_a": "New", "tpl_b": "Mine", "tpl_c": "Added"}
    finally:
        b2.STATIC_TEMPLATES = was
        b2._SEEDED.clear()


# ------------------------------------------------------------------ words
def test_improve_never_drops_a_room():
    from generation.prompt_assist import _drops_rooms, improve_prompt
    p = "10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, dining, kitchen, car porch, modern style"
    r = improve_prompt(p)
    assert r["options"]
    for o in r["options"]:
        assert not _drops_rooms(p, o["text"]), o
    assert not [c for c in r["clauses"] if c["status"] != "understood"]
    assert _drops_rooms(p, "10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, dining, kitchen, car porch, modern style")


def test_the_interview_asks_again_when_an_answer_is_noise():
    from generation.architect_interview import turn
    plot = {"id": "plot", "a": "35x65"}
    q = turn("", [plot])["question"]["id"]
    noise = {"id": q, "a": "asdf qwerty 12345"}
    r = turn("", [plot, noise])
    assert r["question"]["id"] == q and "could not read" in r["reflection"]
    assert turn("", [plot, noise, noise, noise])["question"]["id"] != q            # it does not ask for ever
    assert turn("", [plot, {"id": q, "a": "Lahore, near Swabi road"}])["question"]["id"] != q


def test_a_card_counts_storeys_without_the_roof():
    from store.projects import _storeys_of, _style_of
    assert _storeys_of({"floors": 3, "layout_json": {"storeys": 2}}) == 2
    assert _storeys_of({"floors": 3, "floors_detail": [{"label": "GROUND FLOOR"}, {"label": "FIRST FLOOR"}, {"label": "ROOF"}]}) == 2
    assert _style_of({"style": "modern", "front": {"style": "Modern Box-Frame"}}) == "Modern Box-Frame"


# ------------------------------------------------------------------ single-storey houses
@pytest.mark.parametrize("brief,beds", [
    ("3 marla house 20x35 LDA Lahore, single storey, 1 bedroom, TV lounge, kitchen, no car porch, no separate drawing room", 1),
    ("5 marla house 25x45 LDA Lahore, single storey, 2 bedrooms, TV lounge, kitchen, car porch", 2),
    ("7 marla house 30x55 LDA Lahore, single storey, 3 bedrooms, TV lounge, kitchen, car porch", 3),
    ("8 marla house 30x60 LDA Lahore, single storey, 3 bedrooms, drawing room, TV lounge, kitchen, attached baths, car porch", 3),
    ("8 marla house 30x60 DHA Lahore, single storey, 2 bedrooms, drawing room, TV lounge, kitchen, car porch", 2),
    ("10 marla house 35x65 LDA Lahore, single storey, 4 bedrooms, TV lounge, kitchen, car porch", 4),
    ("12 marla house 40x68 LDA Lahore, single storey, 4 bedrooms, drawing room, TV lounge, kitchen, attached baths, car porch", 4),
    ("2 kanal house 75x120 LDA Lahore, single storey, 6 bedrooms, drawing room, TV lounge, kitchen, attached baths, car porch", 6)])
def test_single_storey_houses_are_designed(brief, beds):
    r = _solve(brief)
    assert r["success"], r.get("problems")
    rooms = [x for f in r["floors"] for x in f["rooms"]]
    assert r["storeys"] == 1 and not [x for x in rooms if x["category"] == "stairs"]
    assert len([x for x in rooms if x["category"] == "bedroom"]) == beds
    assert r["validation"]["status"] == "PASS"


@pytest.mark.parametrize("style", ["modern stone and wood", "modern box frame", "spanish villa", "exposed brick", "pakistani classic", "minimal white"])
def test_a_single_storey_front_is_composed_in_every_style(style):
    from generation.front_compose import compose
    b = f"10 marla house 35x65 LDA Lahore, single storey, 3 bedrooms, drawing room, TV lounge, kitchen, car porch, {style} style"
    assert compose(_solve(b), brief=b, style=style)["boxes"]
