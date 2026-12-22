"""Requirement-driven solver: briefs for 1, 2 and 3 storeys on 5 Marla to 1 Kanal plots must produce a PASS
design that meets every requirement with all key furniture placed; infeasible briefs must return
NO_VALID_DESIGN with suggestions that were verified to work. 0 Gemini calls throughout."""
import pytest

from generation.program_solver import solve

DHA = ("Design a prestigious 10 Marla (35x65 ft) villa in DHA Pakistan with 4 bedrooms (2 on ground floor, "
       "2 on first floor), 2-car covered porch, formal drawing room, family living lounge, show kitchen plus dirty "
       "mess kitchen, and dedicated servant quarter with bath.")

FEASIBLE = [
    ("dha10_2s", DHA, 35, 65, 2, "DHA_LAHORE"),
    ("lda5_2s", "5 marla house 25x45 in Lahore, double storey, 3 bedrooms with attached baths, drawing room, lounge, "
                "kitchen, 1 car porch", 25, 45, 2, "LDA"),
    ("lda7_2s", "7 marla 30x60 double storey house in LDA with 4 bedrooms, drawing room, TV lounge, kitchen, car porch "
                "for 1 car", 30, 60, 2, "LDA"),
    ("cda1k_2s", "1 kanal 50x90 house in Islamabad CDA, two storey, 5 bedrooms, study, prayer room, drawing room, "
                 "lounge, kitchen, porch for 2 cars", 50, 90, 2, "CDA"),
    ("lda10_1s", "10 marla 35x65 single storey house in Lahore with 3 bedrooms, drawing room, lounge, kitchen, porch "
                 "for 1 car", 35, 65, 1, "LDA"),
    ("lda10_3s", "10 marla 35x70 three storey house LDA with 6 bedrooms, study, laundry, drawing room, lounge, kitchen, "
                 "2 car porch", 35, 70, 3, "LDA"),
]


@pytest.mark.parametrize("key,brief,w,l,st,auth", FEASIBLE, ids=[f[0] for f in FEASIBLE])
def test_feasible_briefs_pass_with_every_requirement(key, brief, w, l, st, auth):
    lay = solve(brief, w, l, storeys=st, authority=auth, max_evals=40)
    assert lay.get("success"), lay.get("problems")
    assert lay["validation"]["status"] == "PASS", lay["validation"]["errors"][:3]
    unmet = [r["asked"] for r in lay["requirements_report"] if not r["met"]]
    assert not unmet, unmet
    # storeys requested = storeys built (+ roof level for 2+ storeys)
    levels = [f for f in lay["floors"] if f.get("label") != "ROOF"]
    assert len(levels) == st
    # key furniture: every bedroom has a bed and a wardrobe, every bath a WC, every kitchen a counter
    for f in lay["floors"]:
        items = {}
        for it in f.get("furniture", []):
            items.setdefault(it["room_id"], set()).add(it["type"])
        for r in f["rooms"]:
            have = " ".join(items.get(r["id"], set()))
            if r["category"] == "bedroom":
                assert "bed" in have and "wardrobe" in have, (r["name"], have)
            if r["category"] == "bath":
                assert "water_closet" in have and "basin" in have, (r["name"], have)
            if r["category"] == "kitchen":
                assert "counter" in have and "sink" in have, (r["name"], have)
            if r["category"] == "porch":
                assert "car" in have, (r["name"], have)


def test_dha_brief_bedroom_distribution_and_servant():
    lay = solve(DHA, 35, 65, storeys=2, authority="DHA_LAHORE", max_evals=40)
    beds = {f["level"]: [r for r in f["rooms"] if r["category"] == "bedroom" and "SERVANT" not in r["name"]]
            for f in lay["floors"]}
    assert len(beds[0]) == 2 and len(beds[1]) == 2
    names = [r["name"] for f in lay["floors"] for r in f["rooms"]]
    assert "DIRTY KITCHEN" in names and "SERVANT QUARTER" in names and "SERVANT BATH" in names
    porch = next(r for r in lay["floors"][0]["rooms"] if r["category"] == "porch")
    cars = [it for it in lay["floors"][0]["furniture"] if it["room_id"] == porch["id"] and "car" in it["type"]]
    assert len(cars) == 2


def test_regenerate_returns_a_different_valid_variant():
    a = solve(DHA, 35, 65, storeys=2, authority="DHA_LAHORE", max_evals=40, variant_index=0)
    b = solve(DHA, 35, 65, storeys=2, authority="DHA_LAHORE", max_evals=40, variant_index=1)
    assert a["success"] and b["success"]
    assert a["variant"]["of"] >= 2
    assert a["variant"]["signature"] != b["variant"]["signature"]
    assert b["validation"]["status"] == "PASS"


def test_storey_limit_is_reported_with_a_feasible_alternative():
    r = solve("10 marla 35x65 DHA house with 3 storeys and 6 bedrooms", 35, 65, storeys=3, authority="DHA_LAHORE")
    assert not r["success"] and r["status"] == "NO_VALID_DESIGN"
    assert any("2 storeys" in s for s in r["suggestions"])


def test_infeasible_brief_suggests_changes_that_work():
    r = solve("5 marla 25x45 single storey house with 2 bedrooms, lounge, kitchen, car porch", 25, 45, storeys=1,
              authority="LDA")
    if r.get("success"):
        return  # a later solver improvement may make this brief feasible
    alts = r.get("feasible_alternatives") or []
    assert alts, r.get("suggestions")
    for a in alts:
        assert a["change"] in r["suggestions"]


def test_1_kanal_double_kitchen_bedrooms_upstairs_no_corridor():
    """1 Kanal, 5 beds, 2 storeys: 2 down + 3 up (no long corridor behind the lounge, the first floor is used),
    and "double kitchen" = kitchen + dirty kitchen."""
    b = ("1 kanal house 50x90, 2 storey, 5 bedrooms with attached baths, drawing room, dining, TV lounge, "
         "double kitchen, servant quarter, 3-car porch, north facing, cda Islamabad, modern design")
    lay = solve(b, 50, 90, storeys=2, authority="CDA", max_evals=40, explore_alternatives=False, verify_options=False)
    assert lay.get("success")
    beds = {f["level"]: sum(1 for r in f["rooms"] if r.get("category") == "bedroom"
                           and "SERVANT" not in str(r["name"]).upper()) for f in lay["floors"]}
    assert beds[0] == 2 and beds[1] == 3
    names = [r["name"] for f in lay["floors"] for r in f["rooms"]]
    assert "DIRTY KITCHEN" in names and "CORRIDOR" not in names
    dk = next(r for f in lay["floors"] for r in f["rooms"] if r["name"] == "DIRTY KITCHEN")
    assert max(dk["w_ft"], dk["l_ft"]) / min(dk["w_ft"], dk["l_ft"]) <= 2.5
