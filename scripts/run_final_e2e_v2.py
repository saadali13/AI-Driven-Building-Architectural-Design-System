"""
scripts/run_final_e2e_v2.py: Comprehensive final end-to-end synthesis.
=======================================================================
Executes the canonical DHA 10 Marla villa brief (offline typology solver, 0 Gemini calls):
1. Generates complete 3-level layout (Ground, First, Roof Mumty) passing all G2 gates.
2. Renders 2D CAD floor plans for all 3 levels into output/preview/final_e2e_v2/
3. Renders Front Elevations & 3D axonometric views for:
   - Modern Box-Frame
   - Modern Minimal White
   - Spanish Revival Villa
4. Generates data-driven BOQ JSON & layout JSON.
5. Emits strict data-only markdown tables for each rendered sheet (zero prose).
"""

import json
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

OUT_DIR = os.path.join(PROJECT_ROOT, "output", "preview", "final_e2e_v2")
os.makedirs(OUT_DIR, exist_ok=True)

# Enforce offline typology engine
os.environ["ARCHAI_DESIGN_ENGINE"] = "typology"
os.environ.pop("GEMINI_API_KEY", None)

from generation.typology_solver import generate_typology_layout
from generation.drawing_model import DrawingModelGenerator
from generation.drawing_renderer import render_drawing_model_to_cad_sheet
from generation.recipe_renderer import render_recipe_elevation, render_recipe_3d
from generation.cost_data_engine import CostDataEngine


def generate_e2e_v2():
    brief = "Design a prestigious 10 Marla (35x65 ft) villa in DHA Lahore with 4 bedrooms, 4 bathrooms, 2 storeys, drawing room, TV lounge on each floor, kitchen, car porch, powder bath, rear lawn, OTS, attached baths, and contemporary facade."
    proj_id = "dha_10m"

    print("1. Generating layout via typology solver...")
    layout = generate_typology_layout(
        brief=brief,
        plot_w=35.0,
        plot_l=65.0,
        storeys=2,
        bedrooms=4,
        bathrooms=4,
        cars=2,
        authority="DHA_LAHORE",
        style="modern",
    )

    val = layout.get("validation", {})
    status = val.get("status")
    print(f"Validation Status: {status}")
    if status != "PASS":
        print(f"Errors: {val.get('errors')}")
        raise RuntimeError(f"Layout failed validation: {val.get('errors')}")

    # Save layout JSON
    layout_path = os.path.join(OUT_DIR, f"{proj_id}_layout.json")
    with open(layout_path, "w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2)
    print(f"Saved layout: {layout_path} ({os.path.getsize(layout_path)} bytes)")

    # 2. Render 2D CAD floor plans
    dmg = DrawingModelGenerator()
    sheets_info = [
        ("ground_floor", 0, "Ground Floor"),
        ("first_floor", 1, "First Floor"),
        ("roof_mumty", 2, "Roof Mumty / Terrace"),
    ]

    rendered_dm = {}
    for sheet_key, fl_idx, label in sheets_info:
        dm = dmg.compile_floor_model(layout, floor_idx=fl_idx, is_furnishing=True)
        rendered_dm[sheet_key] = dm
        png_path = os.path.join(OUT_DIR, f"{proj_id}_{sheet_key}.png")
        render_drawing_model_to_cad_sheet(dm, png_path, is_furnishing=True)
        print(f"Rendered {label}: {png_path} ({os.path.getsize(png_path)} bytes)")

    # 3. Render Front Elevations and 3D Axonometric views
    recipes = [
        ("modern_box_frame", "Modern Box Frame"),
        ("modern_minimal_white", "Modern Minimal White"),
        ("spanish_revival_villa", "Spanish Revival Villa"),
    ]

    for rec_key, rec_label in recipes:
        elev_path = render_recipe_elevation(layout, proj_id, rec_key, OUT_DIR, dpi=200)
        d3_path = render_recipe_3d(layout, proj_id, rec_key, OUT_DIR, dpi=160)
        print(f"Rendered {rec_label} Elevation: {elev_path} ({os.path.getsize(elev_path)} bytes)")
        print(f"Rendered {rec_label} 3D: {d3_path} ({os.path.getsize(d3_path)} bytes)")

    # 4. Generate data-driven BOQ
    cost_engine = CostDataEngine.get_instance()
    covered_area = float(layout.get("covered_area_sqft", 3200.0))
    boq = cost_engine.estimate_cost(
        covered_area_sqft=covered_area,
        floors=2,
        bedrooms=4,
        bathrooms=4,
        city="Lahore",
        quality_tier="standard",
    )
    boq_path = os.path.join(OUT_DIR, f"{proj_id}_boq.json")
    with open(boq_path, "w", encoding="utf-8") as f:
        json.dump(boq, f, indent=2)
    print(f"Saved BOQ: {boq_path} ({os.path.getsize(boq_path)} bytes)")

    # 5. Extract structured table data per sheet for IMAGE REPORTING RULE
    # room | size | furniture items placed (type + bbox) | doors (to which room) | windows (which wall)
    cad_tables = {}
    for sheet_key, fl_idx, label in sheets_info:
        fl = layout["floors"][fl_idx]
        dm = rendered_dm[sheet_key]

        # Map doors to rooms
        room_doors = {}
        for rm in fl.get("rooms", []):
            rid = rm.get("id", "")
            d_from = rm.get("door_from")
            if d_from:
                room_doors.setdefault(rid, []).append(f"from {d_from}")
                room_doors.setdefault(d_from, []).append(f"to {rid}")
            if rm.get("door"):
                d_info = rm["door"]
                room_doors.setdefault(rid, []).append(f"{d_info.get('wall')} wall ({d_info.get('width_ft', 3.0)}ft)")

        # Map windows to rooms
        room_windows = {}
        for rm in fl.get("rooms", []):
            rid = rm.get("id", "")
            for w in rm.get("windows", []):
                room_windows.setdefault(rid, []).append(f"{w.get('wall')} wall ({w.get('width_ft', 4.0)}ft)")

        # Map furniture to rooms
        room_furn = {}
        for it in dm.get("furniture", []):
            rid = it.get("room_id", "")
            itype = it.get("type", "item")
            x = it.get("x_ft", 0.0)
            y = it.get("y_ft", 0.0)
            w = it.get("w_ft", 0.0)
            l = it.get("l_ft", 0.0)
            bbox_str = f"[{x:.1f}, {y:.1f}, {x + w:.1f}, {y + l:.1f}]"
            room_furn.setdefault(rid, []).append(f"{itype} {bbox_str}")

        rows = []
        for rm in fl.get("rooms", []):
            rid = rm.get("id", "")
            r_label = rm.get("name", rm.get("label", rid))
            w = float(rm.get("w_ft", rm.get("w", 0)))
            l = float(rm.get("l_ft", rm.get("l", 0)))
            size_str = f"{w:.1f}' x {l:.1f}' ({w * l:.0f} sqft)" if (w > 0 and l > 0) else "Open / Setback Zone"
            f_items = "; ".join(room_furn.get(rid, [])) or "None"
            d_items = "; ".join(room_doors.get(rid, [])) or "None"
            w_items = "; ".join(room_windows.get(rid, [])) or "None"
            rows.append({
                "room": r_label,
                "size": size_str,
                "furniture": f_items,
                "doors": d_items,
                "windows": w_items,
            })
        cad_tables[sheet_key] = rows

    tables_path = os.path.join(OUT_DIR, f"{proj_id}_sheet_data_tables.json")
    with open(tables_path, "w", encoding="utf-8") as f:
        json.dump(cad_tables, f, indent=2)
    print(f"Saved sheet data tables: {tables_path}")

    print("\n--- Summary of Generated Files ---")
    for f in os.listdir(OUT_DIR):
        fp = os.path.join(OUT_DIR, f)
        print(f"  {f}: {os.path.getsize(fp):,} bytes")


if __name__ == "__main__":
    generate_e2e_v2()
