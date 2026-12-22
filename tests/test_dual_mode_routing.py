import pytest
from generation.gemini_cad_engine import (
    classify_intent,
    extract_negative_constraints,
    apply_cache_busting,
)


def test_classify_intent_mode_a_incremental_edits():
    """Verify that modification requests route to Mode A (EDIT_CURRENT)."""
    assert classify_intent("add powder room in ground floor") == "EDIT_CURRENT"
    assert classify_intent("make bedroom 1 bigger") == "EDIT_CURRENT"
    assert classify_intent("shift kitchen to rear") == "EDIT_CURRENT"
    assert classify_intent("add balcony on first floor") == "EDIT_CURRENT"
    assert classify_intent("change front elevation windows") == "EDIT_CURRENT"
    assert classify_intent("expand car porch for 2 SUVs") == "EDIT_CURRENT"
    assert classify_intent("make dirty kitchen 10x12 ft") == "EDIT_CURRENT"
    assert classify_intent("") == "EDIT_CURRENT"


def test_classify_intent_mode_b_complete_regeneration():
    """Verify that full-reset directives route to Mode B (REGENERATE_COMPLETE)."""
    assert classify_intent("completely regenerate") == "REGENERATE_COMPLETE"
    assert classify_intent("completely regenerate the complete design") == "REGENERATE_COMPLETE"
    assert classify_intent("regenerate the complete design") == "REGENERATE_COMPLETE"
    assert classify_intent("regenerate the full layout") == "REGENERATE_COMPLETE"
    assert classify_intent("create a totally new layout") == "REGENERATE_COMPLETE"
    assert classify_intent("create a completely new plan") == "REGENERATE_COMPLETE"
    assert classify_intent("start over with a different design") == "REGENERATE_COMPLETE"
    assert classify_intent("regenerate from scratch") == "REGENERATE_COMPLETE"
    assert classify_intent("give me a brand new plan") == "REGENERATE_COMPLETE"


def test_classify_intent_explicit_mode_override():
    """Verify that explicit mode parameter takes precedence."""
    assert classify_intent("completely regenerate", explicit_mode="EDIT_CURRENT") == "EDIT_CURRENT"
    assert classify_intent("add powder room", explicit_mode="REGENERATE_COMPLETE") == "REGENERATE_COMPLETE"


def test_extract_negative_constraints():
    """Verify extraction of structural fingerprint from layout data and script."""
    dummy_layout = {
        "plot_width_ft": 35.0,
        "plot_length_ft": 65.0,
        "floors": [{
            "level": 0,
            "rooms": [
                {"name": "PORCH", "type": "porch", "x_ft": 0, "y_ft": 0},
                {"name": "STAIRCASE", "type": "stair", "x_ft": 25, "y_ft": 5},   # Front-Right
                {"name": "DRAWING ROOM", "type": "room", "x_ft": 0, "y_ft": 15}, # Front-Left
                {"name": "OTS", "category": "ots", "x_ft": 15, "y_ft": 55},      # Rear-Center
            ]
        }]
    }
    constraints = extract_negative_constraints(dummy_layout)
    assert "FORBIDDEN STAIR POSITION" in constraints
    assert "Front-Right" in constraints
    assert "FORBIDDEN OTS POSITION" in constraints
    assert "Rear-Center" in constraints
    assert "FORBIDDEN ZONING" in constraints
    assert "FORBIDDEN REPETITION" in constraints


def test_apply_cache_busting():
    """Verify that cache-busting query strings are properly appended to all image URLs."""
    design = {
        "images": {
            "ground": "/output/web_generated/proj_1/ground.png",
            "first": "/output/web_generated/proj_1/first.png",
            "rooftop": "/output/web_generated/proj_1/rooftop.png",
            "rooftop_slab_plan": "/output/web_generated/proj_1/rooftop_slab_plan.png",
            "elevation": "/output/web_generated/proj_1/elevation.png",
            "elevation_styles": {
                "modern_contemporary": "/output/web_generated/proj_1/modern.png",
                "classical_traditional": "/output/web_generated/proj_1/classical.png"
            },
            "view3d_front_right": "/output/web_generated/proj_1/v3d.png"
        },
        "front_elevation": {
            "image_url": "/output/web_generated/proj_1/elevation.png",
            "styles": {
                "modern_contemporary": "/output/web_generated/proj_1/modern.png"
            }
        },
        "three_d_model": {
            "views": {
                "view3d_front_right": "/output/web_generated/proj_1/v3d.png"
            }
        }
    }
    busted = apply_cache_busting(design, version=3)
    
    assert "version=v3&ts=" in busted["images"]["ground"]
    assert "version=v3&ts=" in busted["images"]["rooftop_slab_plan"]
    assert "version=v3&ts=" in busted["images"]["elevation"]
    assert "version=v3&ts=" in busted["images"]["elevation_styles"]["modern_contemporary"]
    assert "version=v3&ts=" in busted["front_elevation"]["image_url"]
    assert "version=v3&ts=" in busted["three_d_model"]["views"]["view3d_front_right"]
