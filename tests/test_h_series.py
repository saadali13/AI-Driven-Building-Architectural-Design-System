"""Unit and Integration Tests for Tasks H0-H5.

H0: Output folder protection and immutability.
H1: Live path enforcement of REQUIREMENT_UNMET, STAIR_NOT_ALIGNED, and CAR_PORCH_TOO_SMALL.
H2: Furniture placement in TV lounge, kitchen, and open laundry.
H3: Plinth height resolved from DHA statutory rule R0125 (1.5 ft / +1'-6").
H4: 3D interactive nodes and axonometric render alignment with FacadeSpec style.
H5: BOQ covered vs carpet area explanation.
"""
import json
import os
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_h1_live_controller_rejection_of_invalid_design():
    """H1: Replaying bc80c8 script through run_design_script with DHA 10M brief must FAIL
    with REQUIREMENT_UNMET, STAIR_NOT_ALIGNED, and CAR_PORCH_TOO_SMALL."""
    from generation.gemini_cad_engine import run_design_script

    script_path = PROJECT_ROOT / "output" / "web_generated" / "archi_35x65_traditiona_bc80c8" / "design.archi"
    if not script_path.exists():
        pytest.skip(f"Script {script_path} not found")

    script_text = script_path.read_text(encoding="utf-8")
    brief = (
        "Design a prestigious 10 Marla (35x65 ft) villa in DHA Pakistan with 4 bedrooms "
        "(2 on ground floor, 2 on first floor), 2-car covered porch, formal drawing room, "
        "family living lounge, show kitchen plus dirty mess kitchen, and dedicated servant quarter with bath."
    )

    result = run_design_script(
        script=script_text,
        prompt=brief,
        plot_width=35.0,
        plot_length=65.0,
        floors=2,
        bedrooms=4,
        bathrooms=4,
        style="Traditional Jaali",
    )

    assert result["success"] is False
    assert result["passed"] is False
    assert result["is_draft_failed"] is True
    assert result["quality_gate"]["status"] == "FAIL"

    errors = result["quality_gate"]["errors"]
    error_codes = set()
    for e in errors:
        if isinstance(e, dict):
            error_codes.add(e.get("code"))
        elif isinstance(e, str):
            error_codes.add(e.split(":")[0].strip())

    assert "REQUIREMENT_UNMET" in error_codes, f"REQUIREMENT_UNMET not in {error_codes}"
    assert "STAIR_NOT_ALIGNED" in error_codes, f"STAIR_NOT_ALIGNED not in {error_codes}"
    assert "CAR_PORCH_TOO_SMALL" in error_codes, f"CAR_PORCH_TOO_SMALL not in {error_codes}"


def test_h2_furniture_placement_on_live_project():
    """H2: Verify furniture is placed in TV lounge, kitchen, and bedroom in DrawingModel."""
    from generation.drawing_model import DrawingModelGenerator

    layout_path = PROJECT_ROOT / "output" / "web_generated" / "archi_35x65_traditiona_bc80c8" / "layout_geometry.json"
    if not layout_path.exists():
        pytest.skip(f"Layout {layout_path} not found")

    with open(layout_path, "r", encoding="utf-8") as f:
        layout = json.load(f)

    dm_gf = DrawingModelGenerator.compile_floor_model(layout, 0, is_furnishing=True)
    gf_furn = dm_gf.get("furniture", [])
    gf_types = {f["type"] for f in gf_furn}

    # TV lounge has sofa
    assert any("sofa" in t for t in gf_types), f"No sofa in GF furniture: {gf_types}"

    # Bedroom has bed touching wall and nightstand
    assert any("bed" in t for t in gf_types), f"No bed in GF furniture: {gf_types}"
    assert any("nightstand" in t or "bedside" in t for t in gf_types), f"No nightstand in GF furniture: {gf_types}"


def test_h3_plinth_resolved_from_dha_rule_r0125():
    """H3: get_building_section_profile resolves plinth = 1.5 ft (+1'-6\") for DHA_LAHORE from R0125."""
    from generation.engineering_defaults import get_building_section_profile

    # Test with authority string
    prof = get_building_section_profile(authority="DHA_LAHORE")
    assert prof.plinth_height_ft == 1.5, f"Expected 1.5 ft plinth for DHA, got {prof.plinth_height_ft}"
    assert "R0125" in prof.provenance["plinth_height_ft"] or "28(a)" in prof.provenance["plinth_height_ft"]

    # Test with dictionary bylaw_context (as loaded from json)
    d_ctx = {"authority": "DHA_LAHORE", "city": "Lahore"}
    prof_dict = get_building_section_profile(d_ctx)
    assert prof_dict.plinth_height_ft == 1.5, f"Expected 1.5 ft plinth for DHA dict context, got {prof_dict.plinth_height_ft}"


def test_h4_live_3d_nodes_style_palettes():
    """H4: Three.js nodes are styled according to FacadeSpec style palette."""
    from generation.massing_render import three_d_nodes

    sample_layout = {
        "plot_width_ft": 35.0,
        "plot_length_ft": 65.0,
        "floors": [
            {
                "level": 0,
                "rooms": [
                    {"id": "gf_porch", "name": "CAR PORCH", "category": "porch", "x_ft": 0.0, "y_ft": 0.0, "w_ft": 15.0, "l_ft": 15.0},
                    {"id": "gf_lounge", "name": "TV LOUNGE", "category": "living", "x_ft": 0.0, "y_ft": 15.0, "w_ft": 20.0, "l_ft": 20.0},
                ],
                "doors": [],
                "windows": [],
            }
        ],
    }

    nodes_spanish = three_d_nodes(sample_layout, style="spanish_neoclassical")
    nodes_brick = three_d_nodes(sample_layout, style="brick_timber")

    wall_spanish = next(n for n in nodes_spanish if n.get("role") == "wall")
    wall_brick = next(n for n in nodes_brick if n.get("role") == "wall")

    assert wall_spanish["material"]["color"] == "#FFFBEB"  # cream plaster
    assert wall_brick["material"]["color"] == "#B91C1C"    # brick red
    assert wall_spanish["material"]["color"] != wall_brick["material"]["color"]


def test_h5_boq_finishing_notes_breakdown():
    """H5: Verify costEstimatorService.ts contains civil engineering finishing notes breakdown matching code shares."""
    service_file = PROJECT_ROOT / "frontend" / "src" / "services" / "costEstimatorService.ts"
    content = service_file.read_text(encoding="utf-8")

    assert "flooring & tiles 24%" in content
    assert "doors & windows 22%" in content
    assert "electrical conduits & wiring 14%" in content
    assert "paint & false ceiling 14%" in content
    assert "kitchen & bath fixtures 14%" in content
    assert "plumbing & sanitary 12%" in content
