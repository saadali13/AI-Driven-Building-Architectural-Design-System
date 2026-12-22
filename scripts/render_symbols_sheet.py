"""
Renders a comprehensive 1:100 scale vector symbol library legend sheet
showcasing all 2D architectural CAD symbols for ArchiCraft AI CAD.
Saves output to: output/preview/symbols_v2.png
"""

import os
import sys
sys.path.insert(0, os.path.abspath("."))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon
import matplotlib.patheffects as pe

from generation.furniture_catalog import FURNITURE_CATALOG, get_symbol_primitives
from generation.drawing_renderer import INK_FURNITURE, INK_CUT_LINE, INK_DIMS, PAPER_WHITE

def render_symbols_sheet():
    os.makedirs("output/preview", exist_ok=True)
    out_path = "output/preview/symbols_v2.png"

    # Define symbol categories and instances to showcase
    categories = [
        {
            "category_name": "1. BEDROOM FURNITURE (NEUFERT ARCHITECTURAL STANDARDS)",
            "symbols": [
                ("bed_king", 6.5, 6.5, "King Size Bed (6'-6\" x 6'-6\")"),
                ("bed_queen", 5.0, 6.5, "Queen Bed (5'-0\" x 6'-6\")"),
                ("bed_single", 3.25, 6.5, "Single Bed (3'-3\" x 6'-6\")"),
                ("bedside_table", 1.5, 1.5, "Bedside Nightstand (1'-6\" x 1'-6\")"),
                ("wardrobe", 6.0, 2.0, "Built-in Wardrobe (6'-0\" x 2'-0\")"),
                ("study_desk", 4.0, 2.0, "Study Desk & Chair (4'-0\" x 2'-0\")"),
            ]
        },
        {
            "category_name": "2. LIVING & DINING CONVERSATION GROUPINGS",
            "symbols": [
                ("sofa_3seater", 6.75, 3.0, "3-Seater Sofa (6'-9\" x 3'-0\")"),
                ("sofa_2seater", 4.75, 3.0, "2-Seater Loveseat (4'-9\" x 3'-0\")"),
                ("armchair", 2.75, 2.75, "Single Armchair (2'-9\" x 2'-9\")"),
                ("coffee_table", 3.5, 2.0, "Coffee Table (3'-6\" x 2'-0\")"),
                ("tv_media_unit", 6.0, 1.5, "TV Media Console (6'-0\" x 1'-6\")"),
                ("living_rug", 7.5, 5.0, "Living Area Rug (7'-6\" x 5'-0\")"),
                ("dining_table_8seat", 7.5, 3.5, "8-Seat Dining Suite (7'-6\" x 3'-6\")"),
                ("dining_table_6seat", 5.5, 3.25, "6-Seat Dining Suite (5'-6\" x 3'-3\")"),
                ("dining_table_4seat", 4.0, 3.0, "4-Seat Dining Suite (4'-0\" x 3'-0\")"),
            ]
        },
        {
            "category_name": "3. KITCHEN APPLIANCES & PREPARATION UNITS",
            "symbols": [
                ("refrigerator", 2.75, 2.5, "French Door Refrigerator (2'-9\" x 2'-6\")"),
                ("cooking_hob_4burner", 2.25, 1.75, "4-Burner Cooktop Hob (2'-3\" x 1'-9\")"),
                ("kitchen_sink_double", 3.25, 1.75, "Double Bowl Sink (3'-3\" x 1'-9\")"),
            ]
        },
        {
            "category_name": "4. SANITARY & PLUMBING FIXTURES",
            "symbols": [
                ("water_closet", 1.33, 2.25, "European Water Closet (1'-4\" x 2'-3\")"),
                ("wash_basin_vanity", 2.5, 1.75, "Vanity Wash Basin (2'-6\" x 1'-9\")"),
                ("shower_tray", 3.25, 3.25, "Shower Tray + Glass Screen (3'-3\" x 3'-3\")"),
                ("bathtub", 2.5, 5.0, "Soaking Bathtub (2'-6\" x 5'-0\")"),
            ]
        },
        {
            "category_name": "5. LAUNDRY & UTILITY FIXTURES",
            "symbols": [
                ("laundry_washer", 2.25, 2.25, "Front-Load Washer (2'-3\" x 2'-3\")"),
                ("laundry_dryer", 2.25, 2.25, "Front-Load Dryer (2'-3\" x 2'-3\")"),
                ("laundry_sink", 2.5, 2.0, "Utility Tub Sink (2'-6\" x 2'-0\")"),
            ]
        },
        {
            "category_name": "6. VEHICLES & LANDSCAPE GRAPHICS",
            "symbols": [
                ("car_sedan", 5.8, 15.0, "Executive Sedan (5'-10\" x 15'-0\")"),
                ("car_suv", 6.25, 16.0, "Mid-size 4x4 SUV (6'-3\" x 16'-0\")"),
                ("landscape_tree", 6.0, 6.0, "Canopy Shade Tree (6'-0\" Dia)"),
                ("landscape_shrub", 3.0, 2.0, "Garden Shrubbery (3'-0\" x 2'-0\")"),
            ]
        },
    ]

    # Canvas dimensions: 24 x 36 inches at 200 DPI
    fig, ax = plt.subplots(figsize=(24, 34), dpi=150)
    fig.patch.set_facecolor(PAPER_WHITE)
    ax.set_facecolor(PAPER_WHITE)

    # Sheet Title Block
    ax.text(12.0, 32.5, "ARCHICRAFT AI — 1:100 VECTOR ARCHITECTURAL SYMBOL LIBRARY",
            ha="center", va="center", fontsize=20, fontweight="bold", color=INK_CUT_LINE)
    ax.text(12.0, 31.8, "Parametric CAD Vector Symbols | Standard Scale Neufert Drafting Primitives | 2026 CAD Standard",
            ha="center", va="center", fontsize=12, color=INK_DIMS)

    ax.plot([1.0, 23.0], [31.2, 31.2], color=INK_CUT_LINE, linewidth=1.5)

    # Render items systematically in rows
    cur_y = 30.2
    for cat_data in categories:
        cat_name = cat_data["category_name"]
        symbols = cat_data["symbols"]

        # Category header band
        ax.add_patch(Rectangle((1.0, cur_y - 0.4), 22.0, 0.6, facecolor="#F1F5F9", edgecolor="#CBD5E1", linewidth=0.8))
        ax.text(1.5, cur_y - 0.1, cat_name, ha="left", va="center", fontsize=11, fontweight="bold", color=INK_CUT_LINE)
        cur_y -= 1.2

        # Grid placement
        col_x = 2.0
        max_h_in_row = 0.0

        for sym_id, w_ft, l_ft, label in symbols:
            # Map feet to diagram inches (scale factor ~ 0.5 in per ft for vehicles, 0.7 for furniture)
            is_veh = "car" in sym_id
            sf = 0.35 if is_veh else 0.65
            dw = w_ft * sf
            dl = l_ft * sf

            if col_x + dw > 22.5:
                # Wrap row
                col_x = 2.0
                cur_y -= (max_h_in_row + 1.8)
                max_h_in_row = 0.0

            cx = col_x + dw / 2.0
            cy = cur_y - dl / 2.0

            # Draw outer box
            ax.add_patch(Rectangle((col_x, cur_y - dl), dw, dl, facecolor="#FFFFFF", edgecolor=INK_FURNITURE,
                                   linewidth=1.0, zorder=3))

            # Fetch primitives and draw scaled details
            prims = get_symbol_primitives(sym_id, w_ft, l_ft)
            for r_box in prims.get("detail_rects", []):
                rx1, ry1, rx2, ry2 = r_box
                ax.add_patch(Rectangle((cx + rx1 * sf, cy + ry1 * sf), (rx2 - rx1) * sf, (ry2 - ry1) * sf,
                                       facecolor="#F8FAFC", edgecolor=INK_FURNITURE, linewidth=0.7, zorder=4))

            for ln in prims.get("detail_lines", []):
                if len(ln) == 2:
                    ax.plot([cx + ln[0][0] * sf, cx + ln[1][0] * sf],
                            [cy + ln[0][1] * sf, cy + ln[1][1] * sf],
                            color=INK_FURNITURE, linewidth=0.7, zorder=4)

            for circ in prims.get("detail_circles", []):
                if len(circ) == 3:
                    ax.add_patch(Circle((cx + circ[0] * sf, cy + circ[1] * sf), circ[2] * sf,
                                        facecolor="#FFFFFF", edgecolor=INK_FURNITURE, linewidth=0.7, zorder=4))

            # Label below item
            ax.text(cx, cur_y - dl - 0.35, label, ha="center", va="top",
                    fontsize=8.5, fontweight="bold", color=INK_CUT_LINE, zorder=5)

            col_x += (dw + 1.4)
            if dl > max_h_in_row:
                max_h_in_row = dl

        cur_y -= (max_h_in_row + 2.0)

    # Footer note
    ax.plot([1.0, 23.0], [0.8, 0.8], color=INK_CUT_LINE, linewidth=1.0)
    ax.text(12.0, 0.4, "All dimensions and clearances: Neufert Architects' Data & Architectural Graphic Standards. Engineering defaults, unverified.",
            ha="center", va="center", fontsize=9, color=INK_DIMS)

    ax.set_xlim(0.0, 24.0)
    ax.set_ylim(0.0, 33.5)
    ax.set_aspect("equal")
    ax.axis("off")

    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight", facecolor=PAPER_WHITE)
    plt.close(fig)
    print(f"Rendered symbols legend sheet to {out_path} ({os.path.getsize(out_path)} bytes)")

if __name__ == "__main__":
    render_symbols_sheet()
