"""Peshawar, DHA Peshawar and Quetta follow their own documents (27 December 2026)."""
import os
import subprocess
import sys

import pytest

os.environ.setdefault("ARCHAI_LLM_OFF", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ctx(brief, w, l_, st=2):
    from generation.rag.hybrid_rag import get_bylaw_context
    return get_bylaw_context(f"{w}x{l_} house {brief}", w, l_, st)


def test_every_quote_is_on_its_page():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "data", "rules", "validate_rules.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-500:]


# front, rear, side, one or two sides, coverage, floor area ratio, read from the tables by eye
@pytest.mark.parametrize("brief,w,l_,want", [
    ("PDA Peshawar", 25, 45, (0, 10, 0, 0, 75, 1.5)), ("PDA Peshawar", 35, 65, (10, 10, 5, 1, 65, 1.25)),
    ("PDA Peshawar", 50, 90, (10, 10, 5, 1, 62, 1.2)), ("PDA Peshawar", 75, 120, (20, 15, 5, 2, 55, 1.1)),
    ("PDA Peshawar", 100, 130, (30, 15, 8, 2, 30, 0.6)), ("PDA Peshawar outside approved scheme", 75, 120, (10, 5, 5, 1, 62.5, 1.25)),
    ("PDA Peshawar outside approved scheme", 25, 45, (0, 0, 0, 0, 85, 1.5)),
    ("DHA Peshawar", 25, 45, (5, 3, 0, 0, 85, None)), ("DHA Peshawar", 30, 60, (7, 3, 3, 1, 75, None)),
    ("DHA Peshawar", 35, 65, (10, 5, 5, 1, 70, None)), ("DHA Peshawar", 50, 90, (15, 7, 5, 2, 68, None)),
    ("DHA Peshawar", 75, 90, (18, 10, 6, 2, 65, None)), ("DHA Peshawar", 75, 120, (20, 12, 8, 2, 60, None)),
    ("Quetta", 25, 45, (0, 0, 0, 0, 90, 2)), ("Quetta", 30, 55, (7, 5, 0, 0, 65, 1.8)), ("Quetta", 30, 70, (10, 10, 5, 1, 70, 1.25)),
    ("Quetta", 50, 90, (10, 10, 5, 1, 70, 1.15)), ("Quetta", 75, 120, (15, 10, 5, 2, 70, 1.25)), ("Quetta", 100, 130, (20, 15, 10, 2, 60, 1.25))])
def test_the_numbers_of_the_table(brief, w, l_, want):
    c = _ctx(brief, w, l_)
    assert c.source_quality == "primary" and c.max_storeys == 2
    assert (c.front_setback_ft, c.rear_setback_ft, c.side_setback_ft, c.side_count, c.max_ground_coverage_pct, c.max_far) == want


def test_a_shared_plot_size_is_in_the_smaller_band_and_a_marla_is_the_documents_own():
    from generation.rag.rule_retriever import RuleRetriever
    rules, _, conflicts, _ = RuleRetriever.query_rules("PDA", 20.0, scope="approved_scheme")
    assert rules["front_setback_ft"].value == 10 and not conflicts
    assert RuleRetriever.query_rules("DHA_PESHAWAR", 6.0)[0]["front_setback_ft"].value == 5
    assert RuleRetriever.get_authority_marla_sqft("PDA") == 272.25


def test_three_marla_in_peshawar_keeps_a_fifth_of_the_plot_open_at_the_back():
    assert _ctx("PDA Peshawar", 20, 34).rear_setback_ft == pytest.approx(6.8)


def test_the_note_is_gone_for_peshawar_and_stays_for_karachi():
    from generation.gemini_cad_engine import read_brief
    assert read_brief("35x65 house PDA Peshawar, 3 bedrooms")["authority_note"] is None
    assert read_brief("35x65 house DHA Peshawar, 3 bedrooms")["authority_note"] is None
    assert "QDA" in read_brief("35x65 house Quetta, 3 bedrooms")["authority_note"]
    assert "official copy" in read_brief("35x65 house Bahria Town Karachi, 3 bedrooms")["authority_note"]


@pytest.mark.parametrize("place", ["PDA Peshawar", "PDA Peshawar outside approved scheme", "DHA Peshawar", "QDA Quetta"])
@pytest.mark.parametrize("w,l_,beds", [(25, 45, 3), (35, 65, 4), (50, 90, 5)])
def test_a_design_meets_every_rule_and_names_its_source(place, w, l_, beds):
    from generation.gemini_cad_engine import read_brief
    from generation.program_solver import solve
    b = f"{w}x{l_} house {place}, 2 storey, {beds} bedrooms, car porch, kitchen, tv lounge, drawing room"
    r = read_brief(b)
    lay = solve(b, w, l_, storeys=2, authority=r["authority"], style="modern", req=r["requirements"], verify_options=False)
    assert lay.get("success"), lay.get("reason") or lay.get("error")
    items = lay["rules_applied"]["items"]
    assert not [i for i in items if i["met"] is False]
    assert all(i["verified"] and i["quote"] and i["page"] and i["links"].get("official") for i in items)
    assert lay["site_plan"]["measured"]["rear"] >= 3.0          # the back rooms always have light


def test_three_storeys_are_refused_where_the_height_limit_leaves_two():
    c = _ctx("Quetta", 25, 45, 3)
    assert c.max_storeys == 2 and any("30 ft height limit" in w for w in c.warnings)


def test_a_design_can_move_to_peshawar():
    from generation.layout_editor import brief_for
    assert brief_for("10 marla house 35x65 in LDA Lahore, 4 bedrooms", "PDA").endswith("PDA Peshawar")
    t = brief_for("10 marla house 35x65 in Quetta, 4 bedrooms", "LDA")
    assert "Quetta" not in t and t.endswith("LDA Lahore")
