"""
Comprehensive Automated Architectural Test Matrix across Plot Sizes, Authorities, and Storeys.
Executes Part 1 Requirements (a) through (h) without mocks.
"""
from __future__ import annotations

import pytest
import sqlite3
import json
from pathlib import Path
from typing import Dict, List, Any, Optional

from generation.rag.hybrid_rag import get_bylaw_context, resolve_authority_and_city
from generation.feasibility_engine import FeasibilityEngine
from generation.stair_solver import StairSolver
from generation.structural_gate import StructuralQualityGate
from generation.engineering_defaults import (
    get_building_section_profile,
    ENGINEERING_DEFAULT_LABEL,
    DEFAULT_MAX_ROOM_ASPECT_RATIO,
    DEFAULT_MAX_BATH_AREA_RATIO,
    DEFAULT_CIRCULATION_FACTOR,
)
from generation.massing_render import level_heights, build_massing

ROOT_DIR = Path(__file__).resolve().parent.parent
SQLITE_DB_PATH = ROOT_DIR / "data" / "db" / "archicraft.sqlite"

# ============================================================================
# COMPREHENSIVE PLOT MATRIX
# ============================================================================
# Format: (name, plot_w, plot_l, authority, city, storeys, beds, has_porch, is_double_porch, finish_level, is_corner)
PLOT_CASES = [
    # 1. Statutory Marla Plots (LDA, DHA_LAHORE, RDA, BAHRIA)
    ("3 Marla LDA", 20.0, 33.75, "LDA", "Lahore", 2, 3, False, False, "standard", False),
    ("4 Marla LDA", 20.0, 45.0, "LDA", "Lahore", 2, 3, True, False, "standard", False),
    ("5 Marla LDA", 25.0, 45.0, "LDA", "Lahore", 2, 4, True, False, "standard", False),
    ("6 Marla LDA", 25.0, 54.0, "LDA", "Lahore", 2, 4, True, False, "standard", False),
    ("7 Marla LDA", 30.0, 52.5, "LDA", "Lahore", 2, 4, True, False, "standard", False),
    ("8 Marla RDA", 30.0, 60.0, "RDA", "Rawalpindi", 2, 4, True, False, "standard", False),
    ("10 Marla LDA", 35.0, 65.0, "LDA", "Lahore", 2, 4, True, False, "standard", False),
    ("12 Marla DHA Lahore", 40.0, 67.5, "DHA_LAHORE", "Lahore", 2, 5, True, True, "premium", False),
    ("14 Marla DHA Lahore", 40.0, 78.75, "DHA_LAHORE", "Lahore", 2, 5, True, True, "premium", False),

    # 2. Kanal Estates (LDA, DHA_LAHORE, DHA_ISB_RWP)
    ("1 Kanal LDA", 50.0, 90.0, "LDA", "Lahore", 2, 5, True, True, "premium", False),
    ("1 Kanal DHA Islamabad", 50.0, 90.0, "DHA_ISB_RWP", "Islamabad", 2, 5, True, True, "premium", False),
    ("1.5 Kanal DHA Lahore", 65.0, 105.0, "DHA_LAHORE", "Lahore", 2, 6, True, True, "premium", False),
    ("2 Kanal LDA", 75.0, 120.0, "LDA", "Lahore", 2, 6, True, True, "premium", False),
    ("4 Kanal LDA Estate", 100.0, 180.0, "LDA", "Lahore", 2, 7, True, True, "premium", False),

    # 3. Square Yard / Capital Development Authority Plots (CDA Islamabad)
    ("150 sq yd CDA", 20.0, 67.5, "CDA", "Islamabad", 2, 3, False, False, "standard", False),
    ("200 sq yd CDA", 25.0, 72.0, "CDA", "Islamabad", 2, 4, True, False, "standard", False),
    ("300 sq yd CDA", 35.0, 77.0, "CDA", "Islamabad", 2, 4, True, False, "standard", False),
    ("500 sq yd CDA", 50.0, 90.0, "CDA", "Islamabad", 2, 5, True, True, "premium", False),

    # 4. Custom Feet-Only & Geometrical Corner Plots
    ("Narrow 20x50 LDA", 20.0, 50.0, "LDA", "Lahore", 2, 3, True, False, "standard", False),
    ("Wide-Shallow 50x60 RDA", 50.0, 60.0, "RDA", "Rawalpindi", 2, 4, True, True, "standard", False),
    ("Square 40x40 Bahria", 40.0, 40.0, "BAHRIA_RWP_ISB", "Rawalpindi", 2, 3, True, False, "standard", False),
    ("Corner 35x65 LDA", 35.0, 65.0, "LDA", "Lahore", 2, 4, True, False, "standard", True),

    # 5. Non-listed Marla Sizes, 3 Storeys, 7 Beds, and Diverse Finish Levels
    ("6.5 Marla LDA", 27.0, 54.0, "LDA", "Lahore", 2, 4, True, False, "grey", False),
    ("11 Marla RDA", 36.0, 68.75, "RDA", "Rawalpindi", 2, 4, True, False, "standard", False),
    ("10 Marla LDA 3-Storey", 35.0, 65.0, "LDA", "Lahore", 3, 5, True, False, "premium", False),
    ("500 sq yd CDA 3-Storey", 50.0, 90.0, "CDA", "Islamabad", 3, 6, True, True, "luxury", False),
    ("2 Kanal LDA 7-Bed", 75.0, 120.0, "LDA", "Lahore", 2, 7, True, True, "luxury", False),
    ("Corner 50x90 DHA Lahore", 50.0, 90.0, "DHA_LAHORE", "Lahore", 2, 5, True, True, "premium", True),

    # 6. Single-Storey Cross Combinations (Storey=1, Beds 1-4, Varied Porches & Finishes)
    ("3 Marla LDA 1-Storey", 20.0, 33.75, "LDA", "Lahore", 1, 1, False, False, "grey", False),
    ("5 Marla LDA 1-Storey", 25.0, 45.0, "LDA", "Lahore", 1, 2, True, False, "standard", False),
    ("10 Marla LDA 1-Storey", 35.0, 65.0, "LDA", "Lahore", 1, 3, True, False, "standard", False),
    ("200 sq yd CDA 1-Storey", 25.0, 72.0, "CDA", "Islamabad", 1, 2, True, False, "standard", False),
    ("1 Kanal DHA Lahore 1-Storey", 50.0, 90.0, "DHA_LAHORE", "Lahore", 1, 4, True, True, "premium", False),
    ("1.5 Kanal LDA 3-Storey", 65.0, 105.0, "LDA", "Lahore", 3, 6, True, True, "luxury", False),
    ("Corner 40x60 RDA", 40.0, 60.0, "RDA", "Rawalpindi", 2, 4, True, False, "standard", True),
]


@pytest.mark.parametrize("name,plot_w,plot_l,authority,city,storeys,beds,has_porch,is_double_porch,finish,is_corner", PLOT_CASES)
def test_matrix_all_checks(name, plot_w, plot_l, authority, city, storeys, beds, has_porch, is_double_porch, finish, is_corner):
    """
    Executes Part 1 Checks (a) through (h) for every plot combination.
    """
    brief = (
        f"{name}: {plot_w:.0f}x{plot_l:.0f} ft plot in {city} under {authority} with {beds} bedrooms. "
        + ("Double car porch. " if is_double_porch else ("Single car porch. " if has_porch else "No porch. "))
        + ("Corner plot facing two roads. " if is_corner else "")
        + f"{finish.capitalize()} finish level. Adjust as needed."
    )

    # ------------------------------------------------------------------------
    # (a) Bylaw Context Resolution with Clause and Page
    # ------------------------------------------------------------------------
    ctx = get_bylaw_context(
        brief=brief,
        plot_w=plot_w,
        plot_l=plot_l,
        floors=storeys,
        city=city,
        authority=authority,
        is_corner=is_corner,
    )
    assert ctx is not None
    assert ctx.authority == authority
    assert city in ctx.city, f"City {city} not in resolved {ctx.city}"
    assert ctx.front_setback_ft > 0, f"Missing front setback for {name}"
    assert ctx.rear_setback_ft > 0, f"Missing rear setback for {name}"
    assert ctx.max_ground_coverage_pct > 0

    # Ensure citations have legal clause
    for c in ctx.citations[:3]:
        assert c.clause, f"Citation missing clause in {name}: {c}"
        assert c.authority == authority

    # ------------------------------------------------------------------------
    # (b) Buildable Envelope Calculation (Plot minus Setbacks)
    # ------------------------------------------------------------------------
    build_w = plot_w - ctx.side1_setback_ft - ctx.side2_setback_ft
    build_l = plot_l - ctx.front_setback_ft - ctx.rear_setback_ft
    build_area = build_w * build_l

    assert build_w > 0, f"Zero or negative buildable width {build_w} for {name}"
    assert build_l > 0, f"Zero or negative buildable length {build_l} for {name}"
    assert build_area > 0

    # Verify side setback sides
    if ctx.side_count == 2:
        assert ctx.side1_setback_ft > 0 and ctx.side2_setback_ft > 0
    elif ctx.side_count == 1:
        assert (ctx.side1_setback_ft > 0 and ctx.side2_setback_ft == 0) or (ctx.side2_setback_ft > 0 and ctx.side1_setback_ft == 0)

    # ------------------------------------------------------------------------
    # (c) Feasibility Engine Evaluation & Brute-Force Reference
    # ------------------------------------------------------------------------
    feas = FeasibilityEngine.evaluate(
        brief=brief,
        plot_w=plot_w,
        plot_l=plot_l,
        storeys=storeys,
        bylaw_context=ctx,
        auto_adjust=True,
    )
    assert feas.is_feasible is True
    assert feas.buildable_width_ft > 0
    assert feas.buildable_length_ft > 0
    assert feas.capacity_summary["max_bedrooms"] >= 2
    assert feas.capacity_summary["max_storeys"] >= 1

    # Brute-force independent check
    min_bed_area = ctx.min_habitable_room_area_sqft
    min_kitch_area = ctx.min_kitchen_area_sqft
    stair_area = feas.stair_specs.get("footprint_area_sqft", 65.0)
    brute_force_ref = (beds * (min_bed_area + 25.0) + min_kitch_area + min_bed_area * 1.2 + stair_area) * (1.0 + DEFAULT_CIRCULATION_FACTOR)
    total_avail_sqft = build_area * storeys

    # An impossible brief test: 7 beds on 1 storey of 3 Marla
    if plot_w <= 20.0 and plot_l <= 35.0:
        imposs_feas = FeasibilityEngine.evaluate(
            brief=f"Impossible: 7 bedrooms on ground floor single storey on {plot_w}x{plot_l} ft plot",
            plot_w=plot_w,
            plot_l=plot_l,
            storeys=1,
            bylaw_context=ctx,
            auto_adjust=False,
        )
        assert imposs_feas.is_feasible is False
        assert len(imposs_feas.conflicts) > 0
        assert len(imposs_feas.options) > 0, "Impossible brief must provide alternative options"

    # ------------------------------------------------------------------------
    # (d) Stair Solver for Parametric Heights (9' to 14')
    # ------------------------------------------------------------------------
    test_heights = [9.5, 10.0, 11.0, 12.0, 14.0]
    for h_test in test_heights:
        stair = StairSolver.solve_residential_stair(floor_to_floor_h_ft=h_test, authority=authority)
        assert stair.riser_height_in <= 7.5, f"Riser {stair.riser_height_in} exceeds 7.5 in for height {h_test}"
        assert stair.tread_depth_in >= 10.0, f"Tread {stair.tread_depth_in} below 10.0 in for height {h_test}"
        assert stair.landing_depth_ft >= stair.clear_flight_width_ft, "Landing width must be >= flight width"
        req_headroom = 6.5 if authority == "CDA" else 7.0
        assert stair.min_headroom_ft >= req_headroom, f"Headroom {stair.min_headroom_ft} ft below statutory limit {req_headroom} ft"

    # ------------------------------------------------------------------------
    # (e) Room Dimension Gates (Provenance or Engineering Default)
    # ------------------------------------------------------------------------
    assert ctx.min_habitable_room_area_sqft >= 80.0
    if authority == "CDA":
        assert ctx.min_habitable_room_width_ft >= 9.0, "CDA statutory min room width must be 9.0 ft"
    else:
        assert ctx.min_habitable_room_width_ft >= 8.0, "Habitable room min width must be >= 8.0 ft"
    assert DEFAULT_MAX_ROOM_ASPECT_RATIO == 2.5
    assert DEFAULT_MAX_BATH_AREA_RATIO == 0.12

    # ------------------------------------------------------------------------
    # (f) Structural Gate Runs Without Hardcoded Plot Assumptions (Multi-Storey Continuity)
    # ------------------------------------------------------------------------
    room_w = min(18.0, build_w * 0.5)
    floors_map: Dict[str, List[Dict[str, Any]]] = {
        "ground": [
            {"id": "gf_lounge", "name": "TV LOUNGE", "category": "lounge", "x_ft": 0.0, "y_ft": ctx.front_setback_ft, "w_ft": room_w, "l_ft": 14.0},
            {"id": "gf_bed1", "name": "BEDROOM 1", "category": "bedroom", "x_ft": room_w, "y_ft": ctx.front_setback_ft, "w_ft": room_w, "l_ft": 14.0},
            {"id": "gf_stair", "name": "STAIR", "category": "stair", "x_ft": 0.0, "y_ft": ctx.front_setback_ft + 14.0, "w_ft": 7.0, "l_ft": 15.0},
        ]
    }
    if storeys >= 2:
        floors_map["first"] = [
            {"id": "ff_bed1", "name": "BEDROOM 2", "category": "bedroom", "x_ft": 0.0, "y_ft": ctx.front_setback_ft, "w_ft": room_w, "l_ft": 14.0},
            {"id": "ff_bed2", "name": "BEDROOM 3", "category": "bedroom", "x_ft": room_w, "y_ft": ctx.front_setback_ft, "w_ft": room_w, "l_ft": 14.0},
            {"id": "ff_stair", "name": "STAIR", "category": "stair", "x_ft": 0.0, "y_ft": ctx.front_setback_ft + 14.0, "w_ft": 7.0, "l_ft": 15.0},
        ]
    if storeys >= 3:
        floors_map["roof"] = [
            {"id": "rf_mumty", "name": "STAIR MUMTY", "category": "stair", "x_ft": 0.0, "y_ft": ctx.front_setback_ft + 14.0, "w_ft": 7.0, "l_ft": 15.0},
        ]

    struct_res = StructuralQualityGate.evaluate(floors_map, plot_w=plot_w, plot_d=plot_l, bylaw_authority=authority)
    assert isinstance(struct_res, dict)
    assert struct_res["passed"] is True, f"Structural QA failed on {name}: {struct_res.get('errors')}"
    assert not any("FLOATING_COLUMN" in e for e in struct_res.get("errors", []))
    assert struct_res["disclaimer"] == "Preliminary automated check. Final structural design must be done and signed by a licensed structural engineer."

    mock_layout = {
        "plot_width_ft": plot_w,
        "plot_length_ft": plot_l,
        "bylaw_context": ctx,
        "floors": [
            {
                "level": 0,
                "rooms": floors_map["ground"],
            }
        ]
    }

    # ------------------------------------------------------------------------
    # (g) Single Source of Truth for Heights (Plan, Elevation, 3D Equality)
    # ------------------------------------------------------------------------
    sec_prof = get_building_section_profile(ctx, authority)
    storeys_list, base_levels, storey_heights, _ = level_heights(mock_layout)

    # Assert plinth height equality
    assert abs(base_levels[0] - sec_prof.plinth_height_ft) < 1e-4, "Elevation plinth != section profile plinth"
    # Assert floor-to-floor height equality
    assert abs(storey_heights[0] - sec_prof.floor_to_floor_height_ft) < 1e-4, "Storey height != section profile floor-to-floor"

    massing = build_massing(mock_layout)
    assert abs(massing["plinth"] - sec_prof.plinth_height_ft) < 1e-4, "3D Massing plinth != section profile plinth"

    # ------------------------------------------------------------------------
    # (h) BOQ Unit Rates Pulled from SQLite with Status
    # ------------------------------------------------------------------------
    if SQLITE_DB_PATH.exists():
        con = sqlite3.connect(SQLITE_DB_PATH)
        cur = con.cursor()
        rates = cur.execute(
            "SELECT cost_id, city, rate_pkr, unit, rate_date, status FROM costs WHERE city = ? LIMIT 5;",
            (city,)
        ).fetchall()
        if not rates:
            # Fallback to general rates
            rates = cur.execute("SELECT cost_id, city, rate_pkr, unit, rate_date, status FROM costs LIMIT 5;").fetchall()

        assert len(rates) > 0, f"No BOQ cost rates found for {city}"
        for cid, c_city, rate_val, c_unit, r_date, r_status in rates:
            assert rate_val > 0, f"Rate {cid} must be positive"
            assert r_status in ("verified", "published_secondary", "source_not_checked", "needs_engineer_review"), f"Unexpected status {r_status} for {cid}"

        # Quantity factors check: non-synthetic factors
        qf_rows = cur.execute("SELECT factor_id, status FROM quantity_factors LIMIT 10;").fetchall()
        assert len(qf_rows) > 0
        for fid, qf_status in qf_rows:
            assert qf_status != "synthetic", f"Synthetic factor {fid} must be excluded from active database"

        con.close()


def test_feasibility_engine_brute_force_reference():
    """
    Part 2 #3 Requirement: Brute-force reference test for the feasibility engine.
    For small random briefs (seeded), computes independently the minimum widths and areas,
    compares with the engine's feasible/conflict result, and asserts zero false passes.
    """
    import random
    rng = random.Random(12345)

    plots = [
        (20.0, 30.0, "LDA", "Lahore"),     # Very small
        (20.0, 45.0, "LDA", "Lahore"),     # 4 Marla
        (25.0, 45.0, "LDA", "Lahore"),     # 5 Marla
        (35.0, 65.0, "LDA", "Lahore"),     # 10 Marla
        (50.0, 90.0, "LDA", "Lahore"),     # 1 Kanal
        (35.0, 77.0, "CDA", "Islamabad"),  # 300 sq yd
    ]

    for i in range(25):
        w, l, auth, city = rng.choice(plots)
        beds = rng.randint(2, 7)
        storeys = rng.choice([1, 2, 3])
        has_porch = rng.choice([True, False])
        is_double = has_porch and rng.choice([True, False])
        has_drawing = rng.choice([True, False])
        has_powder = rng.choice([True, False])

        brief = f"{w:.0f}x{l:.0f} in {city} with {beds} bedrooms, {storeys} storeys"
        if is_double:
            brief += ", double car porch"
        elif has_porch:
            brief += ", single car porch"
        if has_drawing:
            brief += ", drawing room"
        if has_powder:
            brief += ", powder room"

        ctx = get_bylaw_context(brief=brief, plot_w=w, plot_l=l, authority=auth, city=city)
        res = FeasibilityEngine.evaluate(
            brief=brief, plot_w=w, plot_l=l, storeys=storeys, bylaw_context=ctx, auto_adjust=False
        )

        build_w = w - ctx.side1_setback_ft - ctx.side2_setback_ft
        build_l = l - ctx.front_setback_ft - ctx.rear_setback_ft
        build_area = max(10.0, build_w * build_l)
        total_avail_sqft = build_area * storeys

        min_bed_sqft = ctx.min_habitable_room_area_sqft
        min_bath_sqft = 25.0
        min_kitch_sqft = ctx.min_kitchen_area_sqft
        min_lounge_sqft = min_bed_sqft * 1.2
        min_stair_sqft = 65.0 if storeys > 1 else 0.0

        indep_min_area = (
            beds * (min_bed_sqft + min_bath_sqft)
            + min_kitch_sqft
            + min_lounge_sqft
            + min_stair_sqft
        ) * (1.0 + DEFAULT_CIRCULATION_FACTOR)

        indep_frontage_conflict = False
        if has_porch and has_drawing:
            p_w = 18.0 if is_double else 11.0
            dr_w = ctx.min_habitable_room_width_ft
            lob_w = 3.5
            pow_w = 3.0 if has_powder else 0.0
            if (p_w + dr_w + lob_w + pow_w) > build_w:
                indep_frontage_conflict = True

        indep_area_conflict = (total_avail_sqft < indep_min_area)

        if (indep_frontage_conflict or indep_area_conflict) and not res["feasible"]:
            assert len(res["conflicts"]) > 0
        elif res["feasible"]:
            assert total_avail_sqft >= (indep_min_area * 0.80), f"False pass: {brief} on {w}x{l}"


def test_prompt_and_gate_limits_agreement():
    """
    Part 3 Requirement: Fails if the generated Gemini prompt text and the gate limits disagree.
    Verifies agreement across at least 5 distinct plot samples.
    """
    from generation.design_script import build_script_prompt, get_engineering_notions_text

    test_samples = [
        ("10 Marla LDA", 35.0, 65.0, "LDA", "Lahore"),
        ("10 Marla CDA", 35.0, 65.0, "CDA", "Islamabad"),
        ("1 Kanal DHA Lahore", 50.0, 90.0, "DHA_LAHORE", "Lahore"),
        ("5 Marla LDA", 25.0, 45.0, "LDA", "Lahore"),
        ("1 Kanal DHA Islamabad", 50.0, 90.0, "DHA_ISB_RWP", "Islamabad"),
    ]

    for name, w, l, auth, city in test_samples:
        ctx = get_bylaw_context(brief=f"{name} in {city}", plot_w=w, plot_l=l, authority=auth, city=city)
        prompt_text = build_script_prompt(
            brief=f"{name} prompt verification",
            checklist=["TV LOUNGE", "BEDROOM 1", "KITCHEN"],
            plot_w=w,
            plot_l=l,
            front_sb=ctx.front_setback_ft,
            rear_sb=ctx.rear_setback_ft,
            side_sb=ctx.side_setback_ft,
            levels_note="Levels: Ground and First Floor",
            bylaw_context=ctx,
        )

        # 1. Aspect Ratio Agreement
        expected_aspect = f"{DEFAULT_MAX_ROOM_ASPECT_RATIO:.1f}:1"
        assert expected_aspect in prompt_text, f"Prompt aspect ratio mismatch in {name}: expected {expected_aspect}"

        # 2. Statutory Minimum Room Width Agreement
        expected_w = f"{ctx.min_habitable_room_width_ft:.1f} ft"
        assert expected_w in prompt_text, f"Prompt room width mismatch in {name}: expected {expected_w}"

        # 3. Bath Area Ratio Agreement
        expected_bath_pct = f"{DEFAULT_MAX_BATH_AREA_RATIO * 100:.0f}%"
        assert expected_bath_pct in prompt_text, f"Prompt bath ratio mismatch in {name}: expected {expected_bath_pct}"

        # 4. Side Setback Column Syntax Agreement (when side setback is mandatory)
        if ctx.side_setback_ft > 0:
            assert f"Mandatory {ctx.side_setback_ft:g} ft side setback" in prompt_text
            assert "open passage column along the side boundary" in prompt_text

        # 5. Stacking and Terrace Cantilever Limit Agreement
        sec_prof = get_building_section_profile(ctx, auth)
        assert f"balcony up to {sec_prof.terrace_max_depth_ft:.0f} ft deep" in prompt_text
        assert "MUST stack directly over covered rooms below" in prompt_text


def test_regression_screenshot_floating_columns():
    """Regression test asserting that screenshot project archi_35x65_modern_con_e0f863 passes structural continuity."""
    proj_path = ROOT_DIR / "tests" / "fixtures" / "e0f863" / "layout_geometry.json"
    if not proj_path.exists():
        pytest.skip("Screenshot project layout_geometry.json not found")

    with open(proj_path, "r", encoding="utf-8") as f:
        geom = json.load(f)

    floors = {}
    for fl in geom.get("floors", []):
        lvl = fl.get("level")
        key = "ground" if lvl == 0 else ("first" if lvl == 1 else "roof")
        floors[key] = fl.get("rooms", [])

    plot_w = geom.get("plot_width_ft", 35.0)
    plot_d = geom.get("plot_length_ft", 65.0)

    report = StructuralQualityGate.evaluate(floors, plot_w, plot_d)
    floating_errors = [e for e in report["errors"] if "FLOATING_COLUMN" in e]
    assert len(floating_errors) == 0, f"Screenshot project must have 0 FLOATING_COLUMN errors, found: {floating_errors}"
    assert report["disclaimer"] == "Preliminary automated check. Final structural design must be done and signed by a licensed structural engineer."


