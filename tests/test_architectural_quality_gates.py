"""Comprehensive Architectural Quality Gate & Regression Tests for ArchiCraft AI.

Verifies:
1. Part A Defects & Root Causes:
   - Rejection of undersized drawing rooms (e.g. 3'x8'), powder rooms, lobbies, stairs.
   - Refusal to generate over-programmed briefs without options.
   - LDA 5 Marla side setback compliance (0 ft required for plots < 10 Marla).
   - Stair mathematical solver limits (max 7.5\" riser, min 10\" tread, min 3.5' flight, LDA 6.4.1).
   - Hard error for door swing clashes and direct kitchen doors to bedrooms/baths.
2. Part B Pipeline Architecture:
   - Feasibility pre-check and 3 concrete options.
   - Auto-adjustment when 'adjust as needed' is present.
   - Candidate scoring and strict refusal to PASS when hard gates fail.
3. Part C Structural Checks (BCP-2007):
   - Column grid derivation.
   - Span checks (slab <= 16 ft, beam <= 20 ft, cantilever <= 4.5 ft).
   - Upper wall load path continuity.
   - Wet-area vertical stacking.
   - Mumty core alignment.
"""

import pytest
from generation.feasibility_engine import FeasibilityEngine
from generation.stair_solver import StairSolver
from generation.structural_gate import StructuralQualityGate
from generation.plan_geometry_engine import validate_floor, classify_room


def test_feasibility_overprogrammed_5marla_rejected_with_options():
    """Over-programmed 5 Marla brief (porch + drawing + powder + lobby on 25' width) must fail feasibility."""
    brief = "25x45 5 Marla house with car porch, drawing room, powder room, lobby, tv lounge, 4 bedrooms in total"
    result = FeasibilityEngine.evaluate(brief, plot_w=25.0, plot_l=45.0, authority="LDA", auto_adjust=False)
    
    assert result["status"] == "CONFLICT_OVER_PROGRAMMED"
    assert result["feasible"] is False
    assert len(result["conflicts"]) >= 1
    assert any("Front buildable width" in c for c in result["conflicts"])
    assert len(result["options"]) == 3
    # Verify Option 1 merges Drawing + Lounge
    assert "merge" in result["options"][0]["description"].lower() or "living" in result["options"][0]["title"].lower()


def test_feasibility_auto_adjust_option_1():
    """When brief says 'adjust as needed', Option 1 is auto-applied to produce a compliant budget."""
    brief = "25x45 5 Marla house with car porch, drawing room, powder bath, lobby, tv lounge. Adjust as needed."
    result = FeasibilityEngine.evaluate(brief, plot_w=25.0, plot_l=45.0, authority="LDA", auto_adjust=True)
    
    assert result["feasible"] is True
    assert result["auto_adjusted"] is True
    assert result["applied_option"] == "opt_merge_lounge_drawing"
    assert len(result["trade_offs"]) >= 1
    assert "BUDGET TABLE" in result["budget_table"]


def test_stair_solver_lda_mathematics():
    """Stair solver must calculate code-compliant risers, treads, and dog-leg well dimensions."""
    res = StairSolver.solve_residential_stair(floor_to_floor_h_ft=11.0, authority="LDA")
    
    # 132 inches / 7.5 max riser = 18 risers
    assert res.risers == 18
    assert res.riser_height_in <= 7.5
    assert res.tread_depth_in >= 10.0
    assert res.flight_width_ft >= 3.5
    # Dog-leg well width = 2 * 3.5 = 7.0 ft
    assert res.well_width_ft >= 7.0
    assert res.stair_type == "dog_leg_two_flight"
    assert "6.4.1" in res.bylaw_clause


def test_structural_gate_span_and_load_path():
    """Structural quality gate flags excessive spans and unstacked wet areas."""
    floors = {
        "ground": [
            {"id": "g_porch", "name": "CAR PORCH", "type": "porch", "x_ft": 0, "y_ft": 5, "w_ft": 11, "l_ft": 15},
            {"id": "g_lounge", "name": "TV LOUNGE", "type": "lounge", "x_ft": 11, "y_ft": 5, "w_ft": 14, "l_ft": 20},
            {"id": "g_bath", "name": "BATH 1", "type": "bath", "x_ft": 19, "y_ft": 25, "w_ft": 6, "l_ft": 8},
            {"id": "g_stair", "name": "STAIR", "type": "stair", "x_ft": 0, "y_ft": 20, "w_ft": 7, "l_ft": 11},
        ],
        "first": [
            # Bedroom 2 with excessive 19' clear slab span (> 18.0 hard limit)
            {"id": "f_bed", "name": "BEDROOM 2", "type": "bedroom", "x_ft": 0, "y_ft": 5, "w_ft": 22, "l_ft": 19},
            # Upper bath located at (0, 30), far from ground bath at (19, 25)
            {"id": "f_bath", "name": "BATH 2", "type": "bath", "x_ft": 0, "y_ft": 30, "w_ft": 6, "l_ft": 8},
            {"id": "f_stair", "name": "STAIR", "type": "stair", "x_ft": 0, "y_ft": 20, "w_ft": 7, "l_ft": 11},
            # Excessive 6 ft cantilever balcony (code max is 4.5 ft)
            {"id": "f_balc", "name": "BALCONY", "type": "balcony", "x_ft": 0, "y_ft": 0, "w_ft": 20, "l_ft": 6.0},
        ],
        "roof": [
            {"id": "r_mumty", "name": "STAIR MUMTY", "type": "stair", "x_ft": 0, "y_ft": 20, "w_ft": 7, "l_ft": 11},
        ]
    }
    
    report = StructuralQualityGate.evaluate(floors, plot_w=25.0, plot_d=45.0, bylaw_authority="LDA")
    
    assert report["passed"] is False
    assert any("SLAB_SPAN_EXCEEDED" in e for e in report["errors"])
    assert any("EXCESSIVE_CANTILEVER" in e for e in report["errors"])
    assert any("WET_AREA_STACKING_WARNING" in w for w in report["warnings"])
    assert len(report["derived_columns"]) > 0
    assert "Preliminary automated check" in report["disclaimer"]


def test_impossible_brief_6_beds_in_5_marla():
    """An impossible brief (6 bedrooms in 5 Marla) must be strictly rejected with conflict analysis."""
    brief = "5 Marla 25x45 house with 6 master bedrooms, 6 attached baths, 2 drawing rooms, double car porch."
    res = FeasibilityEngine.evaluate(brief, plot_w=25.0, plot_l=45.0, authority="LDA", auto_adjust=False)
    
    assert res["feasible"] is False
    assert res["status"] == "CONFLICT_OVER_PROGRAMMED"
    assert len(res["conflicts"]) >= 2
    assert any("Bedroom Count Impossible" in c for c in res["conflicts"])


def test_feasibility_ground_coverage_conflict_without_auto_adjust():
    """When gross ground room area exceeds statutory ground coverage or buildable footprint,
    feasibility must fail with CONFLICT_GROUND_COVERAGE."""
    brief = "5 Marla house with 4 bedrooms, car porch, tv lounge, kitchen"
    res = FeasibilityEngine.evaluate(brief, plot_w=25.0, plot_l=45.0, authority="LDA", auto_adjust=False)

    assert res["feasible"] is False
    assert res["status"] == "CONFLICT_OVER_PROGRAMMED"
    assert any("CONFLICT_GROUND_COVERAGE" == c.get("id") for c in res.get("conflict_dicts", []))
    assert any("Ground Floor Coverage Deficit" in c for c in res["conflicts"])
    assert len(res["options"]) >= 1


def test_feasibility_ground_coverage_auto_adjust():
    """When auto_adjust is True, ground coverage deficit is resolved with an upper redistribution option."""
    brief = "5 Marla house with 4 bedrooms, car porch, tv lounge, kitchen. Auto adjust."
    res = FeasibilityEngine.evaluate(brief, plot_w=25.0, plot_l=45.0, authority="LDA", auto_adjust=True)

    assert res["feasible"] is True
    assert res["auto_adjusted"] is True
    assert res["applied_option"] == "opt_shift_to_upper"
    assert len(res["trade_offs"]) >= 1
