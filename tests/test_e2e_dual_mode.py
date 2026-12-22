import json
import pytest
from unittest.mock import patch, MagicMock
from generation.gemini_cad_engine import (
    classify_intent,
    extract_negative_constraints,
    apply_cache_busting,
    apply_incremental_edit_with_repair,
    generate_fresh_design_with_repair,
)

BASE_SCRIPT_20x45 = """PLOT 20 x 45
SETBACKS front 0 rear 0
LEVEL 0 "GROUND FLOOR"
ROWS
  15 COLS
    10 | PORCH | porch | door: STREET | gate
    10 | DRAWING ROOM | drawing | door: PORCH
  18 COLS
    14 | TV LOUNGE | lounge | door: PORCH
    6 | STAIRCASE | stair | door: TV LOUNGE
  12 COLS
    13 | MASTER BEDROOM | bedroom | door: TV LOUNGE
    7 | BATH | bath | door: MASTER BEDROOM
"""


def test_dual_mode_intent_routing_classification():
    """Verify intent routing correctly splits Mode A and Mode B requests."""
    # Mode A: Targeted Incremental Edits
    assert classify_intent("add powder room in ground floor") == "EDIT_CURRENT"
    assert classify_intent("make bedroom 1 bigger") == "EDIT_CURRENT"
    assert classify_intent("shift kitchen to rear") == "EDIT_CURRENT"
    assert classify_intent("add balcony on first floor") == "EDIT_CURRENT"
    assert classify_intent("change front elevation windows to aluminium") == "EDIT_CURRENT"
    assert classify_intent("expand car porch for 2 SUVs") == "EDIT_CURRENT"

    # Mode B: Complete Full-Stack Regeneration
    assert classify_intent("completely regenerate the complete design") == "REGENERATE_COMPLETE"
    assert classify_intent("create a totally new layout") == "REGENERATE_COMPLETE"
    assert classify_intent("start over with a different design") == "REGENERATE_COMPLETE"
    assert classify_intent("regenerate from scratch") == "REGENERATE_COMPLETE"
    assert classify_intent("give me a brand new plan") == "REGENERATE_COMPLETE"
    assert classify_intent("full reset") == "REGENERATE_COMPLETE"


def test_classify_intent_explicit_mode_priority():
    """Verify that explicit mode flag overrides message keywords."""
    assert classify_intent("completely regenerate", explicit_mode="EDIT_CURRENT") == "EDIT_CURRENT"
    assert classify_intent("add powder room", explicit_mode="REGENERATE_COMPLETE") == "REGENERATE_COMPLETE"


def test_negative_constraints_extraction():
    """Verify that structural features are extracted as negative constraints."""
    layout = {
        "plot_width_ft": 20.0,
        "plot_length_ft": 45.0,
        "floors": [{
            "rooms": [
                {"name": "PORCH", "type": "porch", "x_ft": 0, "y_ft": 0},
                {"name": "DRAWING ROOM", "type": "drawing", "x_ft": 10, "y_ft": 0},
                {"name": "TV LOUNGE", "type": "lounge", "x_ft": 0, "y_ft": 15},
                {"name": "STAIRCASE", "type": "stair", "x_ft": 14, "y_ft": 15},
                {"name": "MASTER BEDROOM", "type": "bedroom", "x_ft": 0, "y_ft": 33},
                {"name": "BATH", "type": "bath", "x_ft": 13, "y_ft": 33},
            ]
        }]
    }
    neg = extract_negative_constraints(layout, BASE_SCRIPT_20x45)
    assert "FORBIDDEN STAIR POSITION" in neg
    assert "FORBIDDEN REPETITION" in neg


def test_cache_busting_urls():
    """Verify query strings are appended to images for fresh rendering."""
    raw = {
        "images": {
            "ground": "/output/web_generated/p1/ground.png",
            "rooftop_slab_plan": "/output/web_generated/p1/roof.png",
            "elevation": "/output/web_generated/p1/elev.png",
            "view3d_front_right": "/output/web_generated/p1/3d.png",
            "elevation_styles": {
                "modern_contemporary": "/output/web_generated/p1/elev_modern.png"
            }
        },
        "front_elevation": {"image_url": "/output/web_generated/p1/elev.png"},
        "three_d_model": {"views": {"view3d_front_right": "/output/web_generated/p1/3d.png"}}
    }
    busted = apply_cache_busting(raw, version=2)
    assert "version=v2&ts=" in busted["images"]["ground"]
    assert "version=v2&ts=" in busted["images"]["rooftop_slab_plan"]
    assert "version=v2&ts=" in busted["images"]["elevation"]
    assert "version=v2&ts=" in busted["images"]["elevation_styles"]["modern_contemporary"]
    assert "version=v2&ts=" in busted["front_elevation"]["image_url"]
    assert "version=v2&ts=" in busted["three_d_model"]["views"]["view3d_front_right"]


@patch("generation.gemini_cad_engine.converse_design_script")
def test_apply_incremental_edit_with_repair(mock_converse):
    """Test Mode A pipeline preserves baseline and bumps version with cache busting."""
    mock_converse.return_value = {
        "success": True,
        "change_applied": True,
        "design_script": BASE_SCRIPT_20x45 + "  # powder room added\n",
        "images": {
            "ground": "/output/web_generated/p1/ground.png",
            "rooftop_slab_plan": "/output/web_generated/p1/roof.png"
        }
    }
    res = apply_incremental_edit_with_repair(
        script=BASE_SCRIPT_20x45,
        message="add powder room in ground floor",
        base_version=1
    )
    assert res["version"] == 2
    assert "version=v2&ts=" in res["images"]["ground"]
    mock_converse.assert_called_once()


@patch("generation.gemini_cad_engine.synthesize_design")
def test_generate_fresh_design_with_repair(mock_synth):
    """Test Mode B pipeline applies negative constraints, rebuilds design, and busts cache."""
    mock_synth.return_value = {
        "success": True,
        "project_id": "test_divergent",
        "design_script": "PLOT 20 x 45\nLEVEL 0\nROWS\n  45 | OPEN_STUDIO\n",
        "images": {
            "ground": "/output/web_generated/p2/ground.png",
            "rooftop_slab_plan": "/output/web_generated/p2/roof.png",
            "elevation": "/output/web_generated/p2/elev.png"
        }
    }
    res = generate_fresh_design_with_repair(
        prompt="Modern 20x45 house",
        previous_script=BASE_SCRIPT_20x45,
        version=3
    )
    assert res["version"] == 3
    assert res["design_source"] == "ai_script_regeneration"
    assert "version=v3&ts=" in res["images"]["ground"]
    assert "version=v3&ts=" in res["images"]["rooftop_slab_plan"]
    mock_synth.assert_called_once()
    # Check that negative constraints were injected into the divergent prompt
    call_kwargs = mock_synth.call_args[1]
    prompt_used = call_kwargs["prompt"]
    assert "FORCED ARCHITECTURAL DIVERGENCE DIRECTIVE" in prompt_used
    assert "FORBIDDEN STAIR POSITION" in prompt_used
