"""
scripts/run_final_e2e.py: End-to-end offline generation and rendering verification.
Executes the DHA 10 Marla villa brief using ARCHAI_DESIGN_ENGINE=typology (0 live Gemini calls).
Renders 2D ground floor plan, 2D first floor plan, and front elevation into output/preview/final_e2e/.
"""

import json
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

OUT_DIR = os.path.join(PROJECT_ROOT, "output", "preview", "final_e2e")
os.makedirs(OUT_DIR, exist_ok=True)

# Enforce offline typology engine
os.environ["ARCHAI_DESIGN_ENGINE"] = "typology"
os.environ.pop("GEMINI_API_KEY", None)

from generation.typology_solver import generate_typology_layout
from generation.drawing_model import DrawingModelGenerator
from generation.drawing_renderer import render_drawing_model_to_cad_sheet
from generation.recipe_renderer import render_recipe_elevation


def run_e2e():
    print("Executing DHA 10 Marla villa E2E generation...")
    brief_str = "Design a prestigious 10 Marla (35x65 ft) villa in DHA Pakistan with 4 bedrooms (2 ground, 2 upper), drawing room, TV lounge on each floor, kitchen on each floor, car porch, powder bath, rear lawn, OTS, attached baths, and modern contemporary facade."
    plan = generate_typology_layout(
        brief=brief_str,
        plot_w=35.0,
        plot_l=65.0,
        storeys=2,
        bedrooms=4,
        bathrooms=4,
        cars=2,
        authority="DHA_LAHORE",
        style="modern",
    )
    proj_id = "dha_10m_final_e2e"

    # Validation check
    val = plan.get("validation", {})
    print(f"Validation Status: {val.get('status')} (Errors: {len(val.get('errors', []))}, Warnings: {len(val.get('warnings', []))})")
    assert val.get("status") == "PASS", f"E2E design failed validation: {val.get('errors')}"

    # Save plan
    plan_path = os.path.join(OUT_DIR, f"{proj_id}_layout.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)
    print(f"Saved layout geometry to {plan_path}")

    dmg = DrawingModelGenerator()

    # Render Ground Floor
    gf_img_path = os.path.join(OUT_DIR, f"{proj_id}_ground_floor.png")
    dm_gf = dmg.compile_floor_model(plan, floor_idx=0, is_furnishing=True)
    render_drawing_model_to_cad_sheet(dm_gf, gf_img_path, is_furnishing=True)
    print(f"Rendered Ground Floor Plan: {gf_img_path} ({os.path.getsize(gf_img_path)} bytes)")

    # Render First Floor
    ff_img_path = os.path.join(OUT_DIR, f"{proj_id}_first_floor.png")
    dm_ff = dmg.compile_floor_model(plan, floor_idx=1, is_furnishing=True)
    render_drawing_model_to_cad_sheet(dm_ff, ff_img_path, is_furnishing=True)
    print(f"Rendered First Floor Plan: {ff_img_path} ({os.path.getsize(ff_img_path)} bytes)")

    # Render Modern Contemporary Elevation
    elev_img_path = render_recipe_elevation(
        layout=plan,
        project_id=proj_id,
        recipe_key="modern_box_frame",
        out_dir=OUT_DIR,
        dpi=220,
    )
    print(f"Rendered Elevation: {elev_img_path} ({os.path.getsize(elev_img_path)} bytes)")

    print("Final E2E run successfully completed!")


if __name__ == "__main__":
    run_e2e()
