"""
Renders all 14 Canonical Style Recipes on a verified Part C PASS layout
into output/preview/recipes_v2/ with Elevation, 3D axonometric view,
side-by-side presentation composites, and a master contact sheet.
Verifies geometric consistency (|delta x| <= 0.25 ft).
"""

import json
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from generation.typology_solver import generate_typology_layout
from generation.recipe_renderer import render_14_recipes_gallery
from generation.facade_spec import FacadeSpec
from generation.style_recipes import list_all_recipes

def main():
    out_dir = os.path.join(PROJECT_ROOT, "output", "preview", "recipes")
    os.makedirs(out_dir, exist_ok=True)

    # 1. Generate verified Part C PASS layout (DHA 10 Marla 35x65 villa)
    brief = "Prestigious 10 Marla (35x65 ft) villa in DHA Lahore with 4 bedrooms, 4 baths, modern style"
    layout = generate_typology_layout(brief, 35.0, 65.0, storeys=2, bedrooms=4, bathrooms=4, cars=2, authority="DHA_LAHORE")
    assert layout.get("validation", {}).get("status") == "PASS", "Layout did not pass validation!"
    print(f"Generated verified Part C layout for {brief}")

    # 2. Render all 14 style recipes and master contact sheet
    project_id = "dha_10m_v2"
    result = render_14_recipes_gallery(layout, project_id, out_dir)

    print("\n--- Geometric Consistency Checks ---")
    all_recs = list_all_recipes()
    max_delta_x = 0.0

    # Collect front-facing windows from 2D plan
    plan_front_windows = []
    for fl_idx, fl in enumerate(layout.get("floors", [])):
        if fl.get("roof"):
            continue
        lvl = int(fl.get("level", fl_idx))
        for w in fl.get("windows", []):
            if w.get("orient") == "h" and int(w.get("into", 1)) > 0:
                plan_front_windows.append((lvl, float(w["s"]), float(w["e"])))

    for rec in all_recs:
        spec = FacadeSpec.from_layout(layout, style=rec.style, sub_style=rec.sub_style, project_id=project_id)
        spec_windows = [o for o in spec.front_openings if o.kind in ("window", "ventilator")]
        assert len(spec_windows) == len(plan_front_windows), f"Window count mismatch on {rec.sub_style}"
        for (p_lvl, ps, pe), sw in zip(plan_front_windows, spec_windows):
            dx0 = abs(sw.x0 - ps)
            dx1 = abs(sw.x1 - pe)
            max_delta_x = max(max_delta_x, dx0, dx1)
            assert dx0 <= 0.25, f"Tolerance exceeded on {rec.sub_style} x0: {dx0:.3f} > 0.25"
            assert dx1 <= 0.25, f"Tolerance exceeded on {rec.sub_style} x1: {dx1:.3f} > 0.25"

    print(f"All 14 style recipes verified consistent against 2D plan! Max |delta x| = {max_delta_x:.4f} ft <= 0.25 ft.")
    print(f"Master contact sheet: {result['contact_sheet_path']} ({os.path.getsize(result['contact_sheet_path'])} bytes)")

if __name__ == "__main__":
    main()
