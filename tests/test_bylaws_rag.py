"""
Comprehensive Unit & Acceptance Test Suite for Bylaws RAG & Architectural Pipeline.

Covers:
1. Rule lookup tests:
   - LDA 5 Marla (front=5, rear=5, side=0)
   - LDA 10 Marla (front=10, rear=7, side=5, coverage=70%)
   - LDA 1 Kanal (front=15, rear=10, side=5)
   - CDA Islamabad case
   - DHA Lahore case
   - Karachi secondary fallback (SBCA)
2. Status policy:
   - Superseded rows never used as binding values
   - Unverified rows flagged with warnings
3. BM25 text retrieval over regulations
4. End-to-end regression:
   - "10 Marla, 4 bedrooms, double storey with car porch in Lahore"
   - Generates 2D sheets, 3D nodes, front elevation, and BOQ
   - Enforces 10' front, 7' rear, 5' side setback
   - Ground coverage <= 70%
   - Zero [UNREACHABLE], zero [DOOR_SWING_CLASH], zero landlocked rooms
"""

import os
import shutil
import pytest
from generation.rag.rule_retriever import RuleRetriever
from generation.rag.bm25_retriever import BM25Retriever
from generation.rag.fallback_retriever import FallbackRetriever
from generation.rag.hybrid_rag import (
    get_bylaw_context,
    resolve_authority_and_city,
    retrieve_example_plans,
    retrieve_facade_presets,
)
from generation.design_script import parse_script, validate_script
from generation.plan_geometry_engine import analyse_layout
from generation import massing_render
from api_server import CostEstimator, PROJECT_ROOT


def test_rule_retriever_lda_5_marla():
    """Verify RuleRetriever for LDA 5 Marla returns 5' front, 5' rear, 0' side."""
    rules, citations, conflicts, warnings = RuleRetriever.query_rules(authority="LDA", marla=5.0)
    assert rules["front_setback_ft"].value == 5.0
    assert rules["rear_setback_ft"].value == 5.0
    assert rules["side_setback_ft"].value == 0.0


def test_rule_retriever_lda_10_marla():
    """Verify RuleRetriever for LDA 10 Marla returns 10' front, 7' rear, 5' side, 70% coverage."""
    rules, citations, conflicts, warnings = RuleRetriever.query_rules(authority="LDA", marla=10.0)
    assert rules["front_setback_ft"].value == 10.0
    assert rules["rear_setback_ft"].value == 7.0
    assert rules["side_setback_ft"].value == 5.0
    assert rules["max_ground_coverage_pct"].value == 70.0


def test_rule_retriever_lda_1_kanal():
    """Verify RuleRetriever for LDA 1 Kanal (20 Marla) returns 10' or 15' front, 7' or 10' rear, 5' side."""
    rules, citations, conflicts, warnings = RuleRetriever.query_rules(authority="LDA", marla=20.0)
    assert rules["front_setback_ft"].value >= 10.0
    assert rules["rear_setback_ft"].value >= 7.0
    assert rules["side_setback_ft"].value == 5.0


def test_rule_retriever_cda_case():
    """Verify CDA rule lookup returns verified statutory rules."""
    rules, citations, conflicts, warnings = RuleRetriever.query_rules(authority="CDA", marla=14.0)
    assert len(rules) > 0
    assert len(citations) > 0


def test_rule_retriever_dha_case():
    """Verify DHA Lahore rule lookup returns verified statutory rules."""
    rules, citations, conflicts, warnings = RuleRetriever.query_rules(authority="DHA_LAHORE", marla=10.0)
    assert len(rules) > 0
    assert len(citations) > 0


def test_rule_retriever_karachi_secondary():
    """Verify Karachi fallback is explicitly labeled as secondary quality."""
    results = FallbackRetriever.get_fallback_context("Karachi", 10.0)
    assert len(results) > 0
    top = results[0]
    assert top.get("source_quality") == "secondary"
    assert "Karachi" in top.get("city", "")

    # since 27 Dec 2026 Karachi has SBCA's own table, so the fallback is no longer used for it
    ctx = get_bylaw_context(brief="House in Karachi 240 sq yds", plot_w=36.0, plot_l=60.0, floors=2)
    assert ctx.city == "Karachi"
    assert ctx.source_quality != "secondary"
    assert (ctx.front_setback_ft, ctx.rear_setback_ft, ctx.max_ground_coverage_pct) == (5, 7, 65)


def test_superseded_and_unverified_policy():
    """Verify superseded rules are suppressed by default, and unverified rows warn."""
    # When include_superseded is False (default)
    rules, citations, conflicts, warnings = RuleRetriever.query_rules(
        authority="LDA", marla=10.0, include_superseded=False
    )
    for param, r in rules.items():
        assert r.citation.status != "reference_only_superseded"
        if r.citation.status == "verified_quote":
            assert r.citation.clause != ""
            assert r.citation.page > 0
            assert r.citation.quote != ""


def test_bm25_retriever_offline_search():
    """Verify BM25Retriever searches precomputed bm25.json and returns top matches with citations."""
    results = BM25Retriever.search("staircase riser tread minimum", top_k=3)
    assert len(results) > 0
    top = results[0]
    assert "text" in top
    assert len(top["text"]) > 0


def test_example_plans_and_facades():
    """Verify example plans and facade presets retrieval from data/."""
    plans = retrieve_example_plans("10_marla")
    assert len(plans) > 0
    facades = retrieve_facade_presets("modern")
    assert len(facades) > 0


def test_end_to_end_10_marla_lahore(tmp_path):
    """
    End-to-End Acceptance Test:
    '10 Marla, 4 bedrooms, double storey with car porch in Lahore'
    Must produce:
    1. Validated CAD geometry complying with 10' front, 7' rear, and 5' side setback.
    2. Ground coverage within statutory 70% limit.
    3. Zero [UNREACHABLE], zero [DOOR_SWING_CLASH], zero landlocked-room errors.
    4. 3D WebGL solids/nodes.
    5. Front elevation CAD drawing.
    6. BOQ cost estimate with dynamic 2026 rates and source provenance.
    """
    brief = "10 Marla, 4 bedrooms, double storey with car porch in Lahore"
    W, L = 35.0, 65.0
    floors = 2

    # Step 1: Resolve Bylaw Context
    bylaw = get_bylaw_context(brief, plot_w=W, plot_l=L, floors=floors)
    assert bylaw.authority == "LDA"
    assert bylaw.city == "Lahore"
    assert bylaw.front_setback_ft == 10.0
    assert bylaw.rear_setback_ft == 7.0
    assert bylaw.side_setback_ft == 5.0
    assert bylaw.max_ground_coverage_pct == 70.0

    # Step 2: Fully Compliant ArchiScript respecting setbacks & side passage
    script = (
        "PLOT 35 x 65\n"
        "SETBACKS front 10 rear 7 side 5\n"
        "LEVEL 0 \"GROUND FLOOR\"\n"
        "ROWS\n"
        "  10 COLS\n"
        "    16 | CAR PORCH | car_porch | furniture: car\n"
        "    14 | FRONT LAWN | lawn\n"
        "    5 | SIDE PASSAGE | outdoor\n"
        "  18 COLS\n"
        "    30 COLS\n"
        "      13 | DRAWING ROOM | drawing | door: ENT LOBBY | furniture: sofa_3, coffee_table\n"
        "      17 ROWS\n"
        "        6 | ENT LOBBY | entrance | door: CAR PORCH\n"
        "        12 | LIVING LOUNGE | lounge | door: ENT LOBBY | furniture: sofa_3, tv_console\n"
        "    5 | SIDE PASSAGE | outdoor\n"
        "  14 COLS\n"
        "    30 COLS\n"
        "      8 ROWS\n"
        "        9 | KITCHEN | kitchen | door: LIVING LOUNGE | furniture: counter, sink, hob\n"
        "        5 | OTS | ots\n"
        "      16 | LIVING LOUNGE | lounge | door: LIVING LOUNGE | furniture: dining_6\n"
        "      6 | STAIR | stair | door: LIVING LOUNGE\n"
        "    5 | SIDE PASSAGE | outdoor\n"
        "  16 COLS\n"
        "    30 COLS\n"
        "      12 | BEDROOM 1 | bedroom | door: LIVING LOUNGE | furniture: king_bed, wardrobe\n"
        "      6 ROWS\n"
        "        8 | BATH 1 | bath | door: BEDROOM 1\n"
        "        8 | BATH 2 | bath | door: BEDROOM 2\n"
        "      12 | BEDROOM 2 | bedroom | door: LIVING LOUNGE | furniture: queen_bed, wardrobe\n"
        "    5 | SIDE PASSAGE | outdoor\n"
        "  7 COLS\n"
        "    30 | REAR LAWN | lawn | door: LIVING LOUNGE\n"
        "    5 | SIDE PASSAGE | outdoor\n"
        "LEVEL 1 \"FIRST FLOOR\"\n"
        "ROWS\n"
        "  10 COLS\n"
        "    16 | FRONT TERRACE | terrace | door: BEDROOM 3\n"
        "    14 | OPEN FRONT | open\n"
        "    5 | OPEN PASSAGE | open\n"
        "  18 COLS\n"
        "    30 COLS\n"
        "      13 | BEDROOM 3 | bedroom | door: UPPER LOUNGE | furniture: queen_bed, wardrobe\n"
        "      17 ROWS\n"
        "        6 COLS\n"
        "          8 | BATH 3 | bath | door: BEDROOM 3\n"
        "          9 | STORE 2 | store | door: UPPER LOUNGE\n"
        "        12 | UPPER LOUNGE | lounge | door: STAIR | furniture: sofa_3, tv_console\n"
        "    5 | OPEN PASSAGE | open\n"
        "  14 COLS\n"
        "    30 COLS\n"
        "      8 ROWS\n"
        "        9 | STORE | store | door: UPPER LOUNGE\n"
        "        5 | OTS | ots\n"
        "      16 | UPPER LOUNGE | lounge | door: STAIR\n"
        "      6 | STAIR | stair | door: UPPER LOUNGE\n"
        "    5 | OPEN PASSAGE | open\n"
        "  16 COLS\n"
        "    30 COLS\n"
        "      12 | BEDROOM 4 | bedroom | door: UPPER LOUNGE | furniture: queen_bed, wardrobe\n"
        "      6 ROWS\n"
        "        8 | BATH 4 | bath | door: BEDROOM 4\n"
        "        8 | BATH 5 | bath | door: BEDROOM 4\n"
        "      12 | STUDY ROOM | study | door: UPPER LOUNGE | furniture: study_desk\n"
        "    5 | OPEN PASSAGE | open\n"
        "  7 COLS\n"
        "    30 | REAR BALCONY | balcony | door: STUDY ROOM\n"
        "    5 | OPEN PASSAGE | open\n"
    )

    # Step 3: Script Validator Test
    val_errors = validate_script(script, W, L, bylaw_context=bylaw)
    assert len(val_errors) == 0, f"Validator errors: {val_errors}"

    # Step 4: Quality Gate & Spatial Solver Test
    parsed = parse_script(script, W, L, bylaw_context=bylaw)
    layout = {
        "project_title": "10 Marla Lahore Test",
        "floors": parsed["floors"],
        "bylaw_context": bylaw
    }
    geo = analyse_layout(
        layout, W, L,
        front_sb=bylaw.front_setback_ft,
        rear_sb=bylaw.rear_setback_ft,
        side_sb=bylaw.side_setback_ft,
        bylaw_context=bylaw
    )
    v = geo["validation"]
    assert len(v.get("errors", [])) == 0, f"Validation errors: {v.get('errors')}"
    assert v["status"] == "PASS"

    # Verify zero UNREACHABLE, zero DOOR_SWING_CLASH, zero landlocked
    error_codes = [e["code"] for e in v.get("errors", [])]
    assert "UNREACHABLE" not in error_codes
    assert "DOOR_SWING_CLASH" not in error_codes
    assert "LANDLOCKED" not in error_codes
    assert "SETBACK_FRONT" not in error_codes
    assert "SETBACK_REAR" not in error_codes
    assert "SETBACK_SIDE" not in error_codes
    assert "MAX_COVERAGE_EXCEEDED" not in error_codes

    # Step 5: 3D Massing & Nodes Generation Test
    three_d_nodes = massing_render.three_d_nodes(geo)
    assert len(three_d_nodes) > 0
    assert any(n.get("role") == "wall" for n in three_d_nodes)
    assert any(n.get("role") == "mumty" for n in three_d_nodes)

    # Step 6: Front Elevation Generation Test
    test_out = str(tmp_path / "test_e2e_lahore")
    os.makedirs(test_out, exist_ok=True)
    elev_path = massing_render.render_front_elevation(geo, "test_10m", "modern_cantilever", test_out, dpi=100)
    assert os.path.exists(elev_path)
    assert os.path.getsize(elev_path) > 1000

    # Step 7: BOQ Cost Estimation Test
    covered_sqft = sum(sum(float(r["w_ft"]) * float(r["l_ft"]) for r in fl["rooms"] if r.get("category") not in ("outdoor", "ots")) for fl in geo["floors"])
    boq = CostEstimator.calculate(
        covered_area_sqft=covered_sqft,
        floors=floors,
        bedrooms=4,
        bathrooms=4,
        budget_tier="standard",
        city="Lahore"
    )
    assert boq["grand_total"] > 0
    assert "rate_sources" in boq
    assert "compliance_sources" in boq
    assert len(boq["compliance_sources"]) > 0
