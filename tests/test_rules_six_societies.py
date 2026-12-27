"""Karachi, DHA Karachi, Faisalabad, DHA Multan, DHA Gujranwala and DHA Quetta: read on the authority's own page, built to, and found."""
import os

import pytest

os.environ.setdefault("ARCHAI_LLM_OFF", "1")

from generation.gemini_cad_engine import brief_authority, read_brief  # noqa: E402
from generation.program_solver import solve  # noqa: E402
from generation.rag.hybrid_rag import get_bylaw_context  # noqa: E402
from generation.rag.retrieval_v2 import RAGv2, understand  # noqa: E402

SIX = {"KDA Karachi": "SBCA", "DHA Karachi": "DHA_KARACHI", "FDA Faisalabad": "FDA", "DHA Multan": "DHA_MULTAN",
       "DHA Gujranwala": "DHA_GUJRANWALA", "DHA Quetta": "DHA_QUETTA"}


@pytest.mark.parametrize("place,code", SIX.items())
def test_the_place_is_recognised_everywhere(place, code):
    assert brief_authority(f"10 marla house 35x65 in {place}")[0] == code
    assert understand(f"front setback in {place}")["authority"] == code


@pytest.mark.parametrize("place,w,l,front,rear,side,cover", [
    ("KDA Karachi", 25, 45, 3, 3, 0, 70),        # 125 sq yd
    ("KDA Karachi", 30, 60, 5, 7, 5, 65),        # 200 sq yd starts the next band
    ("DHA Karachi", 30, 60, 0, 0, 0, 90),        # 200 sq yd is still "up to 200"
    ("DHA Karachi", 50, 90, 10, 5, 5, 65),
    ("FDA Faisalabad", 35, 65, 10, 7, 5, 70),
    ("DHA Multan", 35, 65, 5, 3, 5, 75),
    ("DHA Quetta", 50, 90, 15, 5, 5, 68),
])
def test_the_printed_numbers_are_used(place, w, l, front, rear, side, cover):
    c = get_bylaw_context(f"{w}x{l} house in {place}", plot_w=w, plot_l=l, floors=2, authority=SIX[place])
    assert (c.front_setback_ft, c.rear_setback_ft, c.side_setback_ft, c.max_ground_coverage_pct) == (front, rear, side, cover)
    assert c.rules["front_setback_ft"].citation.status == "official_page_read"


@pytest.mark.parametrize("place", SIX)
def test_a_usual_10_marla_house_is_built_and_says_where_its_rules_come_from(place):
    b = f"10 marla house 35x65, {place}, 2 storey, 4 bedrooms, attached baths, drawing room, dining room, TV lounge, kitchen, 1-car porch"
    r = read_brief(b)
    d = solve(b, 35, 65, storeys=2, authority=r["authority"], style="modern", req=r["requirements"], verify_options=False)
    assert d["success"]
    items = d["rules_applied"]["items"]
    assert items and all(i["met"] is not False for i in items)
    front = next(i for i in items if i["parameter"] == "front_setback_ft")
    assert front["links"]["official"].startswith("https://") and front["page"] and not front["verified"]
    assert "own website" in front["status_label"]


def test_dining_beside_a_drawing_room_on_10_marla():
    """The most common brief of all failed before: the lounge had no place for a table."""
    b = "10 marla house 35x65, LDA Lahore, 2 storey, 4 bedrooms, attached baths, drawing room, dining room, TV lounge, kitchen, 2-car porch"
    r = read_brief(b)
    d = solve(b, 35, 65, storeys=2, authority="LDA", style="modern", req=r["requirements"], verify_options=False)
    assert d["success"]
    assert any("DINING" in x["name"] for x in d["floors"][0]["rooms"])
    assert any(f["type"].startswith("dining_table") for f in d["floors"][0]["furniture"])


def test_a_clause_number_is_never_lent_to_another_authority():
    r = read_brief("5 marla house 25x45, 2 storey, 7 bedrooms, drawing room, 2-car porch, KDA Karachi")
    assert "5.2.2" not in str(r["feasibility"])
    assert all(i["source_clause"] for i in r["rules_applied"])


def test_the_brief_page_gets_the_rules_with_their_source():
    items = {i["rule"]: i for i in read_brief("10 marla house 35x65, DHA Multan, 4 bedrooms")["rules_applied"]}
    assert items["Open space in front"]["value"] == "At least 5 ft"
    assert items["Open space at the side"]["value"] == "At least 5 ft on one side"
    assert "page 57" in items["Open space in front"]["source_clause"] and items["Open space in front"]["url"].startswith("https://")


def test_the_rules_search_answers_with_the_rule_the_engine_uses(tmp_path):
    rag = RAGv2.get_instance()
    if not any(d.get("parameter") == "house_rules" for d in rag.corpus):
        pytest.skip("data/rag_index is not built: python scripts/build_rag.py")
    from scripts.eval_rules_search import run
    res = run()
    assert sum(r["exact"] for r in res.values()) == sum(r["asked"] for r in res.values()) > 100
    assert all(r["card"] == r["live"] == r["cards_asked"] for r in res.values()), res


def test_the_live_search_knows_every_rule_of_the_table():
    """rag_db is in git: this fails when the rules table changed and scripts/build_rag.py was not run."""
    import json
    ids = {json.loads(x)["id"] for x in open("data/rag_db/docs.jsonl", encoding="utf-8")}
    rows = [json.loads(x) for x in open("data/rules/rules_table.jsonl", encoding="utf-8")]
    missing = [r["rule_id"] for r in rows if r["status"] != "reference_only_superseded" and r.get("value") not in (None, "") and f"rules:{r['rule_id']}" not in ids]
    assert not missing, missing[:5]
