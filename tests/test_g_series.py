import pytest
import re
import sys
import os
sys.path.insert(0, os.path.abspath("."))

import json
import sqlite3
import numpy as np
from PIL import Image

from generation.rag.hybrid_rag import get_bylaw_context
from generation.design_script import build_statutory_constraints_block
from generation.plan_geometry_engine import is_one_side_condition, clip_to_buildable_envelope
from generation.engineering_defaults import get_building_section_profile
from generation.stair_solver import StairSolver
from generation.facade_spec import FacadeSpec
from generation.massing_render import build_massing, three_d_nodes, render_3d_views


def test_g1_value_matches_cited_rule():
    """G1: For each cited rule in the prompt, printed value == rule.value (within 0.01 ft)."""
    ctx = get_bylaw_context("10 Marla DHA Lahore house", 35.0, 65.0, 2)
    assert ctx.authority == "DHA_LAHORE"

    # Even if caller passes rounded or mismatched defaults, statutory rules take precedence
    block = build_statutory_constraints_block(ctx, 35.0, 65.0, front_sb=10.0, rear_sb=7.0, side_sb=5.0)

    # R0093: front_setback_ft = 10.75 ft
    r0093 = ctx.rules["front_setback_ft"]
    assert abs(r0093.value - 10.75) < 0.01
    assert "Front Setback >= 10.75 ft" in block
    assert "Front Setback >= 10 ft" not in block

    # R0094: rear_setback_ft = 5.375 ft
    r0094 = ctx.rules["rear_setback_ft"]
    assert abs(r0094.value - 5.375) < 0.01
    assert "Rear Setback >= 5.375 ft" in block
    assert "Rear Setback >= 7 ft" not in block

    # R0095: side_setback_ft = 5.375 ft
    r0095 = ctx.rules["side_setback_ft"]
    assert abs(r0095.value - 5.375) < 0.01
    assert "Side Setback >= 5.375 ft" in block


def test_g2_condition_parsing():
    """G2: Test is_one_side_condition on 'none', 'zone', 'one side', 'both sides'."""
    assert is_one_side_condition("none") is False
    assert is_one_side_condition("residential zone") is False
    assert is_one_side_condition("zone A") is False
    assert is_one_side_condition("both sides") is False
    assert is_one_side_condition("2 sides mandatory") is False

    assert is_one_side_condition("one side") is True
    assert is_one_side_condition("single side") is True
    assert is_one_side_condition("either side") is True
    assert is_one_side_condition("clear spaces include boundary walls; side space one side") is True


def test_g3_heights_from_rules_and_stairs():
    """G3: Query SQLite for DHA and LDA height rules and verify StairSolver outputs."""
    conn = sqlite3.connect("data/db/archicraft.sqlite")
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # DHA_LAHORE Plinth: R0125 = 1.5 ft
    c.execute("SELECT rule_id, value, clause, pdf_page FROM rules WHERE authority='DHA_LAHORE' AND parameter='plinth_min_ft'")
    row = c.fetchone()
    assert row is not None
    assert row["rule_id"] == "R0125"
    assert abs(row["value"] - 1.5) < 0.01

    # DHA_LAHORE Clear Height: R0129 = 9.5 ft
    c.execute("SELECT rule_id, value, clause, pdf_page FROM rules WHERE authority='DHA_LAHORE' AND parameter='min_ceiling_height_ft'")
    row = c.fetchone()
    assert row is not None
    assert row["rule_id"] == "R0129"
    assert abs(row["value"] - 9.5) < 0.01

    # LDA Clear Height: R0069 = 9.5 ft
    c.execute("SELECT rule_id, value, clause, pdf_page FROM rules WHERE authority='LDA' AND parameter='min_storey_clear_height_ft'")
    row = c.fetchone()
    assert row is not None
    assert row["rule_id"] == "R0069"
    assert abs(row["value"] - 9.5) < 0.01

    # Verify building profile resolution
    dha_ctx = get_bylaw_context("10 Marla DHA Lahore house", 35.0, 65.0, 2)
    prof = get_building_section_profile(dha_ctx, authority="DHA_LAHORE")
    assert abs(prof.plinth_height_ft - 1.5) < 0.01
    assert abs(prof.floor_clear_height_ft - 9.5) < 0.01

    # StairSolver for 10.0 ft (120 in) floor-to-floor:
    stair = StairSolver.design_stair(floor_to_floor_h_ft=10.0, authority="DHA_LAHORE")
    assert stair.riser_count == 16
    assert abs(stair.riser_height_in - 7.5) < 0.01
    assert stair.riser_height_in <= 7.5
    assert stair.tread_depth_in >= 10.0
    assert stair.flight_width_ft >= 3.5


def test_g4_door_to_nowhere_suppression():
    """G4: Upper-floor exterior door must not exist without outdoor space of depth >= 2.8 ft and railing."""
    # Create a layout where upper floor has a door opening to nowhere (open space with no depth or no railing)
    layout = {
        "plot_width_ft": 35.0,
        "plot_length_ft": 65.0,
        "style": "modern_cantilever",
        "floors": [
            {
                "level": 0,
                "rooms": [
                    {"id": "gf_porch", "name": "CAR PORCH", "category": "porch", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 14.0, "l_ft": 15.0},
                    {"id": "gf_lounge", "name": "LOUNGE", "category": "living", "x_ft": 0.0, "y_ft": 15.0, "w_ft": 20.0, "l_ft": 20.0},
                ],
                "doors": [
                    {"id": "D0_01", "room_id": "gf_lounge", "from_id": "STREET", "orient": "h", "s": 4.0, "e": 7.5, "into": 1, "kind": "main"}
                ]
            },
            {
                "level": 1,
                "rooms": [
                    # Bedroom directly on the front wall with NO balcony outside
                    {"id": "ff_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 0.0, "y_ft": 10.0, "w_ft": 18.0, "l_ft": 15.0},
                ],
                "doors": [
                    # Floating door to nowhere
                    {"id": "D1_VOID", "room_id": "ff_bed", "from_id": "STREET", "orient": "h", "s": 5.0, "e": 8.5, "into": -1, "kind": "balcony"}
                ]
            }
        ]
    }
    spec = FacadeSpec.from_layout(layout)
    # The upper floor door to nowhere must be suppressed from front openings
    ff_doors = [o for o in spec.front_openings if o.level == 1 and "door" in o.kind]
    assert len(ff_doors) == 0


def test_g5_g6_3d_style_nodes_and_gates(tmp_path):
    """G5 & G6: Three.js nodes differ between styles and gates are present at elevation positions."""
    layout = {
        "plot_width_ft": 35.0,
        "plot_length_ft": 65.0,
        "style": "modern_cantilever",
        "floors": [
            {
                "level": 0,
                "rooms": [
                    {"id": "gf_porch", "name": "CAR PORCH", "category": "porch", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 14.0, "l_ft": 15.0},
                    {"id": "gf_lawn", "name": "FRONT LAWN", "category": "lawn", "x_ft": 14.0, "y_ft": 0.0, "w_ft": 21.0, "l_ft": 15.0},
                    {"id": "gf_lounge", "name": "TV LOUNGE", "category": "living", "x_ft": 0.0, "y_ft": 15.0, "w_ft": 20.0, "l_ft": 20.0},
                    {"id": "gf_stair", "name": "STAIR", "category": "stair", "x_ft": 20.0, "y_ft": 15.0, "w_ft": 7.0, "l_ft": 14.0},
                    {"id": "gf_bed", "name": "BEDROOM", "category": "bedroom", "x_ft": 0.0, "y_ft": 35.0, "w_ft": 16.0, "l_ft": 15.0},
                ],
                "doors": [
                    {"id": "D0_01", "room_id": "gf_lounge", "from_id": "STREET", "orient": "h", "s": 4.0, "e": 7.5, "into": 1, "kind": "main"}
                ]
            },
            {
                "level": 1,
                "rooms": [
                    {"id": "ff_front_balcony", "name": "FRONT BALCONY", "category": "outdoor", "x_ft": 0.0, "y_ft": 10.0, "w_ft": 18.0, "l_ft": 5.0},
                    {"id": "ff_bedroom", "name": "BEDROOM 3", "category": "bedroom", "x_ft": 0.0, "y_ft": 15.0, "w_ft": 18.0, "l_ft": 15.0},
                    {"id": "ff_stair", "name": "STAIR", "category": "stair", "x_ft": 20.0, "y_ft": 15.0, "w_ft": 7.0, "l_ft": 14.0},
                ],
                "doors": [
                    {"id": "D1_02", "room_id": "ff_bedroom", "from_id": "ff_front_balcony", "orient": "h", "s": 3.0, "e": 6.5, "into": 1, "kind": "balcony"}
                ]
            }
        ]
    }

    # 1. Gates in 3D (G6)
    spec = FacadeSpec.from_layout(layout)
    m = build_massing(layout, style="modern_cantilever")
    gates_main = [s for s in m["solids"] if s["role"] == "gate_main"]
    gates_wicket = [s for s in m["solids"] if s["role"] == "gate_wicket"]
    assert len(gates_main) > 0
    assert len(gates_wicket) > 0
    assert abs(gates_main[0]["x0"] - spec.boundary_wall.main_gate_x0) < 0.01
    assert abs(gates_wicket[0]["x0"] - spec.boundary_wall.wicket_gate_x0) < 0.01

    # 2. Styles in 3D Three.js nodes (G5)
    nodes_spanish = three_d_nodes(layout, style="spanish_neoclassical")
    nodes_brick = three_d_nodes(layout, style="brick_timber")
    nodes_jaali = three_d_nodes(layout, style="traditional_jaali")
    nodes_modern = three_d_nodes(layout, style="modern_cantilever")

    # Spanish has terracotta eave nodes and terracotta colors
    spanish_mesh_types = {n["mesh_type"] for n in nodes_spanish}
    assert "terracotta_eave" in spanish_mesh_types
    spanish_colors = {n["material"]["color"] for n in nodes_spanish}
    assert "#EA580C" in spanish_colors or "#C2410C" in spanish_colors

    # Brick & timber has timber louvers / metal canopy and brick colors
    brick_mesh_types = {n["mesh_type"] for n in nodes_brick}
    assert "timber_louver" in brick_mesh_types or "metal_canopy" in brick_mesh_types
    brick_colors = {n["material"]["color"] for n in nodes_brick}
    assert "#B91C1C" in brick_colors or "#991B1B" in brick_colors

    # Materials and colors differ across styles on key architectural components (walls, eaves, louvers)
    spanish_wall = next(n for n in nodes_spanish if n["role"] == "wall")
    brick_wall = next(n for n in nodes_brick if n["role"] == "wall")
    assert spanish_wall["material"]["color"] != brick_wall["material"]["color"]
    assert spanish_wall["material"]["color"] == "#FFFBEB"   # cream plaster
    assert brick_wall["material"]["color"] == "#B91C1C"     # brick red

    # 3. Pixel test on axonometric render (G5)
    out_dir = str(tmp_path / "g5_tests")
    os.makedirs(out_dir, exist_ok=True)
    sp_paths = render_3d_views(layout, "test_spanish", "spanish_neoclassical", out_dir)
    br_paths = render_3d_views(layout, "test_brick", "brick_timber", out_dir)

    sp_img = np.array(Image.open(sp_paths["front_right"]))
    br_img = np.array(Image.open(br_paths["front_right"]))

    # Fired-clay hue (generation.material_colours): red over green over blue, clearly warm
    r, g, b = (sp_img[:, :, k].astype(int) for k in range(3))
    sp_mask = (r > g + 25) & (g > b) & (r > b + 55) & (r > 90)
    assert np.sum(sp_mask) > 100, "Terracotta hue must be visible in Spanish 3D axonometric view"

    # Brick hue: a softer red, on whole walls
    r, g, b = (br_img[:, :, k].astype(int) for k in range(3))
    br_mask = (r > g + 25) & (r > b + 25) & (r > 70)
    assert np.sum(br_mask) > 100, "Brick hue must be visible in Brick & Timber 3D axonometric view"
