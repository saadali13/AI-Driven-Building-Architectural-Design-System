"""
Architectural Furniture & Fixtures Catalog for 2D CAD Plan Drawings.
====================================================================
Provides deterministic, geometrically verified furniture blocks and fixture definitions
scaled proportionally to room dimensions according to residential architectural standards.

All dimension and clearance constants not directly originating from statutory bylaws
are explicitly labelled as: "engineering default, unverified".
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple
from shapely.geometry import box, Polygon, Point

ENGINEERING_DEFAULT_LABEL = "engineering default, unverified"

# -----------------------------------------------------------------------------
# 1. CATALOG DEFINITIONS (DIMENSIONS IN FEET)
# -----------------------------------------------------------------------------

FURNITURE_CATALOG: Dict[str, Dict[str, Any]] = {
    # --- BEDROOM ---
    "bed_single": {
        "name": "Single Bed",
        "category": "bedroom",
        "w_ft": 3.25,
        "l_ft": 6.50,
        "clearance_side_ft": 2.0,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "bed_queen": {
        "name": "Queen Bed",
        "category": "bedroom",
        "w_ft": 5.00,
        "l_ft": 6.50,
        "clearance_side_ft": 2.5,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "bed_king": {
        "name": "King Bed",
        "category": "bedroom",
        "w_ft": 6.50,
        "l_ft": 6.50,
        "clearance_side_ft": 2.5,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "bedside_table": {
        "name": "Bedside Nightstand",
        "category": "bedroom",
        "w_ft": 1.50,
        "l_ft": 1.50,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "wardrobe": {
        "name": "Built-in Wardrobe Closet",
        "category": "bedroom",
        "depth_ft": 2.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "dresser_tv": {
        "name": "Dresser / TV Console",
        "category": "bedroom",
        "w_ft": 4.50,
        "l_ft": 1.50,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "study_desk": {
        "name": "Study Writing Desk & Chair",
        "category": "bedroom",
        "w_ft": 3.50,
        "l_ft": 2.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },

    # --- BATHROOM FIXTURES ---
    "water_closet": {
        "name": "European Water Closet (WC)",
        "category": "sanitary",
        "w_ft": 1.33,
        "l_ft": 2.25,
        "clearance_front_ft": 2.0,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "wash_basin_vanity": {
        "name": "Vanity Wash Basin Counter",
        "category": "sanitary",
        "w_ft": 2.50,
        "l_ft": 1.75,
        "clearance_front_ft": 2.5,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "shower_tray": {
        "name": "Walk-in Shower with Glass Partition",
        "category": "sanitary",
        "w_ft": 3.25,
        "l_ft": 3.25,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "bathtub": {
        "name": "Soaking Bathtub",
        "category": "sanitary",
        "w_ft": 2.50,
        "l_ft": 5.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },

    # --- KITCHEN FIXTURES ---
    "kitchen_counter": {
        "name": "Kitchen Base Countertop",
        "category": "kitchen",
        "depth_ft": 2.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "kitchen_sink_double": {
        "name": "Double-Bowl Sink with Drainboard",
        "category": "kitchen",
        "w_ft": 3.25,
        "l_ft": 1.75,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "cooking_hob_4burner": {
        "name": "4-Burner Gas/Induction Hob",
        "category": "kitchen",
        "w_ft": 2.25,
        "l_ft": 1.75,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "refrigerator": {
        "name": "Double-Door Refrigerator",
        "category": "kitchen",
        "w_ft": 2.75,
        "l_ft": 2.50,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },

    # --- LIVING / DRAWING / LOUNGE ---
    "sofa_3seater": {
        "name": "3-Seater Sofa Couch",
        "category": "living",
        "w_ft": 6.75,
        "l_ft": 3.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "sofa_2seater": {
        "name": "2-Seater Love Seat",
        "category": "living",
        "w_ft": 4.75,
        "l_ft": 3.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "armchair": {
        "name": "Single Accent Armchair",
        "category": "living",
        "w_ft": 2.75,
        "l_ft": 2.75,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "coffee_table": {
        "name": "Central Coffee Table",
        "category": "living",
        "w_ft": 3.50,
        "l_ft": 2.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "tv_media_unit": {
        "name": "TV Entertainment Console",
        "category": "living",
        "w_ft": 6.00,
        "l_ft": 1.50,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "dining_table_6seat": {
        "name": "6-Seater Dining Table & Chairs",
        "category": "dining",
        "w_ft": 5.50,
        "l_ft": 3.25,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "dining_table_8seat": {
        "name": "8-Seater Dining Table & Chairs",
        "category": "dining",
        "w_ft": 7.50,
        "l_ft": 3.50,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },

    # --- VEHICLES (CAR PORCH) ---
    "car_sedan": {
        "name": "Full-size Executive Sedan (e.g. Corolla / Civic)",
        "category": "vehicle",
        "w_ft": 5.80,
        "l_ft": 15.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "car_suv": {
        "name": "Mid-size 4x4 SUV (e.g. Fortuner / Prado)",
        "category": "vehicle",
        "w_ft": 6.25,
        "l_ft": 16.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },

    "motorbike": {
        "name": "Motorbike (125 cc)",
        "category": "vehicle",
        "w_ft": 2.70,
        "l_ft": 6.60,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },

    # --- DINING & STUDY ADDITIONS ---
    "dining_table_4seat": {
        "name": "4-Seater Dining Table & Chairs",
        "category": "dining",
        "w_ft": 4.00,
        "l_ft": 3.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },

    # --- LAUNDRY FIXTURES ---
    "laundry_washer": {
        "name": "Automatic Washing Machine (Front Load)",
        "category": "laundry",
        "w_ft": 2.25,
        "l_ft": 2.25,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "laundry_dryer": {
        "name": "Automatic Clothes Dryer (Front Load)",
        "category": "laundry",
        "w_ft": 2.25,
        "l_ft": 2.25,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "laundry_sink": {
        "name": "Deep Utility Sink with Drainboard",
        "category": "laundry",
        "w_ft": 2.50,
        "l_ft": 2.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },

    # --- LIVING ACCENTS & LANDSCAPE ---
    "living_rug": {
        "name": "Living Area Patterned Rug",
        "category": "living",
        "w_ft": 8.00,
        "l_ft": 5.50,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "landscape_tree": {
        "name": "Canopy Shade Tree",
        "category": "landscape",
        "w_ft": 6.00,
        "l_ft": 6.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "landscape_shrub": {
        "name": "Garden Shrubbery",
        "category": "landscape",
        "w_ft": 3.00,
        "l_ft": 2.00,
        "source": ENGINEERING_DEFAULT_LABEL,
        "status": ENGINEERING_DEFAULT_LABEL,
    },
    "prayer_mat": {"name": "Prayer Mat (Musalla)", "category": "prayer", "w_ft": 2.25, "l_ft": 4.0,
                   "source": ENGINEERING_DEFAULT_LABEL, "status": ENGINEERING_DEFAULT_LABEL},
    "low_shelf": {"name": "Low Shelf (Quran / books)", "category": "prayer", "w_ft": 3.0, "l_ft": 1.0,
                  "source": ENGINEERING_DEFAULT_LABEL, "status": ENGINEERING_DEFAULT_LABEL},
    "storage_shelving": {"name": "Storage Shelving", "category": "store", "w_ft": 4.0, "l_ft": 1.5,
                         "source": ENGINEERING_DEFAULT_LABEL, "status": ENGINEERING_DEFAULT_LABEL},
    "treadmill": {"name": "Treadmill", "category": "gym", "w_ft": 3.0, "l_ft": 6.5,
                  "source": ENGINEERING_DEFAULT_LABEL, "status": ENGINEERING_DEFAULT_LABEL},
    "weight_bench": {"name": "Weight Bench", "category": "gym", "w_ft": 2.0, "l_ft": 5.0,
                     "source": ENGINEERING_DEFAULT_LABEL, "status": ENGINEERING_DEFAULT_LABEL},
    "dumbbell_rack": {"name": "Dumbbell Rack", "category": "gym", "w_ft": 4.0, "l_ft": 1.5,
                      "source": ENGINEERING_DEFAULT_LABEL, "status": ENGINEERING_DEFAULT_LABEL},
}


# -----------------------------------------------------------------------------
# 2. PROCEDURAL 2D DRAFTING GEOMETRY GENERATOR
# -----------------------------------------------------------------------------

def get_symbol_primitives(symbol_type: str, w_ft: float, l_ft: float) -> Dict[str, Any]:
    """Generates detailed 2D CAD drafting primitives (lines, arcs, rectangles)
    normalized to the item's local coordinate system (origin at center)."""
    hw = w_ft / 2.0
    hl = l_ft / 2.0
    primitives: Dict[str, Any] = {
        "outer_box": [-hw, -hl, hw, hl],
        "detail_lines": [],
        "detail_arcs": [],
        "detail_circles": [],
        "detail_rects": [],
    }

    st = symbol_type.lower()

    if "motorbike" in st:
        # two wheels, tank and seat on the centre line, handlebar across the front
        r = [[-0.18, -hl, 0.18, -hl + 1.9], [-0.18, hl - 1.9, 0.18, hl], [-0.36, -1.55, 0.36, 0.75], [-0.47, 0.45, 0.47, 1.85]]
        primitives["detail_rects"] = r
        primitives["detail_lines"] = [[[-hw, 1.55], [-0.3, 1.95], [0.3, 1.95], [hw, 1.55]]]
        return primitives
    if "bed" in st and "nightstand" not in st and "bedside" not in st and "sofa" not in st:
        # 1. Headboard thickness at rear wall (y = hl)
        head_d = 0.35
        primitives["detail_rects"].append([-hw, hl - head_d, hw, hl])
        # 2. Mattress perimeter inset (2 inches)
        inset = 0.16
        primitives["detail_rects"].append([-hw + inset, -hl + inset, hw - inset, hl - head_d])
        # 3. Pillows
        pw = min(1.8, (w_ft - 0.6) / 2.0) if w_ft > 4.5 else (w_ft - 0.6)
        ph = 1.1
        if w_ft > 4.5:
            primitives["detail_rects"].append([-hw + 0.3, hl - head_d - ph, -hw + 0.3 + pw, hl - head_d - 0.05])
            primitives["detail_rects"].append([hw - 0.3 - pw, hl - head_d - ph, hw - 0.3, hl - head_d - 0.05])
        else:
            primitives["detail_rects"].append([-pw / 2.0, hl - head_d - ph, pw / 2.0, hl - head_d - 0.05])
        # 4. Duvet fold line (at 40% length from bottom)
        fold_y = -hl + (l_ft - head_d) * 0.40
        primitives["detail_lines"].append([[-hw + inset, fold_y], [hw - inset, fold_y]])

    elif "nightstand" in st or "bedside" in st:
        # Outer nightstand with drawer line and bedside lamp circle
        primitives["detail_rects"].append([-hw + 0.1, -hl + 0.1, hw - 0.1, hl - 0.1])
        primitives["detail_lines"].append([[-hw + 0.1, 0.0], [hw - 0.1, 0.0]])
        # Lamp base circle & bulb center
        primitives["detail_circles"].append([0.0, 0.0, min(0.35, hw * 0.5)])
        primitives["detail_circles"].append([0.0, 0.0, 0.08])

    elif "wardrobe" in st or "closet" in st:
        # Outer wardrobe box
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Hanging rod centerline
        primitives["detail_lines"].append([[-hw + 0.2, 0.0], [hw - 0.2, 0.0]])
        # Door panels (every 2 ft)
        n_doors = max(2, int(round(w_ft / 2.0)))
        step_d = w_ft / n_doors
        for i in range(1, n_doors):
            dx = -hw + i * step_d
            primitives["detail_lines"].append([[dx, -hl], [dx, hl]])
        # Angled hanger ticks along rod
        for hx in [-hw * 0.5, 0.0, hw * 0.5]:
            primitives["detail_lines"].append([[hx - 0.25, -0.2], [hx + 0.25, 0.2]])

    elif "study_desk" in st or "desk" in st:
        # Outer desktop
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Computer monitor / display line on desk
        primitives["detail_lines"].append([[-hw * 0.45, hl - 0.35], [hw * 0.45, hl - 0.35]])
        # Keyboard tray outline
        primitives["detail_rects"].append([-hw * 0.3, hl - 0.9, hw * 0.3, hl - 0.45])
        # Drawer pedestal line
        primitives["detail_lines"].append([[-hw + 1.2, -hl], [-hw + 1.2, hl]])
        # Chair seat in front
        primitives["detail_rects"].append([-0.65, -hl - 0.65, 0.65, -hl - 0.05])
        primitives["detail_lines"].append([[-0.55, -hl - 0.65], [0.55, -hl - 0.65]])

    elif "dresser" in st or "media" in st or "tv" in st:
        # Media unit / dresser console
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Screen flat display panel
        primitives["detail_lines"].append([[-hw * 0.8, 0.0], [hw * 0.8, 0.0]])
        primitives["detail_rects"].append([-0.8, -0.2, 0.8, 0.2])

    elif "coffee_table" in st:
        # Beveled glass / wood top
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        inset = 0.18
        primitives["detail_rects"].append([-hw + inset, -hl + inset, hw - inset, hl - inset])
        # 4 Corner legs
        leg = 0.25
        primitives["detail_rects"].append([-hw, -hl, -hw + leg, -hl + leg])
        primitives["detail_rects"].append([hw - leg, -hl, hw, -hl + leg])
        primitives["detail_rects"].append([-hw, hl - leg, -hw + leg, hl])
        primitives["detail_rects"].append([hw - leg, hl - leg, hw, hl])

    elif "rug" in st:
        # Outer carpet boundary
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Decorative border
        inset = 0.35
        primitives["detail_rects"].append([-hw + inset, -hl + inset, hw - inset, hl - inset])
        # End fringe lines
        for fy in [-hl * 0.6, -hl * 0.2, hl * 0.2, hl * 0.6]:
            primitives["detail_lines"].append([[-hw - 0.15, fy], [-hw, fy]])
            primitives["detail_lines"].append([[hw, fy], [hw + 0.15, fy]])

    elif "sofa" in st or "armchair" in st:
        # Armrests (4 inches wide)
        arm_w = 0.35
        seat_back_d = 0.50
        primitives["detail_rects"].append([-hw, -hl, -hw + arm_w, hl])
        primitives["detail_rects"].append([hw - arm_w, -hl, hw, hl])
        primitives["detail_rects"].append([-hw + arm_w, hl - seat_back_d, hw - arm_w, hl])
        # Seat cushions division
        avail_w = w_ft - 2 * arm_w
        n_cushions = 3 if "3seater" in st else (2 if "2seater" in st else 1)
        c_w = avail_w / n_cushions
        for i in range(1, n_cushions):
            cx = -hw + arm_w + i * c_w
            primitives["detail_lines"].append([[cx, -hl], [cx, hl - seat_back_d]])

    elif "dining_table" in st:
        # Table top with an inner edge line (top board) and chairs drawn as seat + backrest
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        primitives["detail_lines"].extend([[[-hw + 0.2, -hl + 0.2], [hw - 0.2, -hl + 0.2]],
                                           [[hw - 0.2, -hl + 0.2], [hw - 0.2, hl - 0.2]],
                                           [[hw - 0.2, hl - 0.2], [-hw + 0.2, hl - 0.2]],
                                           [[-hw + 0.2, hl - 0.2], [-hw + 0.2, -hl + 0.2]]])
        ch, gap, back = 1.45, 0.05, 0.28
        n_side = 3 if "8seat" in st else 2    # 8 = 3 + 3 + 2 ends, 6 = 2 + 2 + 2 ends, 4 = 2 + 2
        step_w = w_ft / n_side
        for i in range(n_side):
            cx = -hw + i * step_w + step_w / 2.0
            for sgn in (1, -1):          # +1 = chairs above the table, -1 = below
                y_in = sgn * (hl + gap)
                y_out = sgn * (hl + gap + ch)
                y0, y1 = min(y_in, y_out), max(y_in, y_out)
                primitives["detail_rects"].append([cx - ch / 2, y0, cx + ch / 2, y1])           # seat
                yb0 = y1 - back if sgn > 0 else y0
                primitives["detail_rects"].append([cx - ch / 2, yb0, cx + ch / 2, yb0 + back])   # backrest
        if "6seat" in st or "8seat" in st:
            for sgn in (1, -1):          # end chairs
                x_in = sgn * (hw + gap)
                x_out = sgn * (hw + gap + ch)
                x0, x1 = min(x_in, x_out), max(x_in, x_out)
                primitives["detail_rects"].append([x0, -ch / 2, x1, ch / 2])
                xb0 = x1 - back if sgn > 0 else x0
                primitives["detail_rects"].append([xb0, -ch / 2, xb0 + back, ch / 2])

    elif "refrigerator" in st or "fridge" in st:
        # Outer casing
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Door thickness line
        primitives["detail_lines"].append([[-hw, -hl + 0.25], [hw, -hl + 0.25]])
        # Freezer compartment divider line
        primitives["detail_lines"].append([[-hw, hl - 0.85], [hw, hl - 0.85]])
        # Double door vertical split
        primitives["detail_lines"].append([[0.0, -hl + 0.25], [0.0, hl - 0.85]])
        # Handles
        primitives["detail_lines"].append([[-0.15, -hl + 0.4], [-0.15, -hl + 1.2]])
        primitives["detail_lines"].append([[0.15, -hl + 0.4], [0.15, -hl + 1.2]])

    elif "counter" in st:
        # Kitchen countertop with front edge bullnose & backsplash
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        primitives["detail_lines"].append([[-hw, -hl + 0.15], [hw, -hl + 0.15]])
        primitives["detail_lines"].append([[-hw, hl - 0.10], [hw, hl - 0.10]])

    elif "sink" in st:
        # Double bowl sink with drainer
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        bowl_w = (w_ft - 0.6) / 2.0
        primitives["detail_rects"].append([-hw + 0.2, -hl + 0.2, -hw + 0.2 + bowl_w, hl - 0.2])
        primitives["detail_rects"].append([hw - 0.2 - bowl_w, -hl + 0.2, hw - 0.2, hl - 0.2])
        # Tap circle and spout
        primitives["detail_circles"].append([0.0, hl - 0.25, 0.12])
        primitives["detail_lines"].append([[0.0, hl - 0.25], [0.0, hl - 0.55]])

    elif "hob" in st or "cook" in st:
        # 4 burner hob
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        bx = hw * 0.45
        by = hl * 0.45
        br = min(0.35, hw * 0.30)
        for px in [-bx, bx]:
            for py in [-by, by]:
                primitives["detail_circles"].append([px, py, br])
                primitives["detail_lines"].append([[px - br, py], [px + br, py]])
                primitives["detail_lines"].append([[px, py - br], [px, py + br]])

    elif "water_closet" in st or "wc" in st or "toilet" in st:
        # Cistern tank at rear (y = hl)
        tank_d = 0.65
        primitives["detail_rects"].append([-hw, hl - tank_d, hw, hl])
        # Bowl outer and inner circle
        bowl_r = min(hw - 0.05, (l_ft - tank_d) / 2.0)
        bowl_cy = -hl + bowl_r + 0.1
        primitives["detail_circles"].append([0.0, bowl_cy, bowl_r])
        primitives["detail_circles"].append([0.0, bowl_cy, bowl_r * 0.72])
        # Hinge line
        primitives["detail_lines"].append([[-hw * 0.5, hl - tank_d - 0.08], [hw * 0.5, hl - tank_d - 0.08]])

    elif "wash_basin" in st or "vanity" in st:
        # Basin vanity counter outer rect
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Inner sink oval
        sw = hw * 0.70
        sl = hl * 0.65
        primitives["detail_rects"].append([-sw, -sl, sw, sl])
        # Faucet tap circle and spout
        primitives["detail_circles"].append([0.0, hl - 0.25, 0.12])
        primitives["detail_lines"].append([[0.0, hl - 0.25], [0.0, hl - 0.55]])

    elif "shower" in st:
        # Tray border
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Diagonal water drain lines
        primitives["detail_lines"].append([[-hw, -hl], [hw, hl]])
        primitives["detail_lines"].append([[-hw, hl], [hw, -hl]])
        # Central circular drain
        primitives["detail_circles"].append([0.0, 0.0, 0.20])
        # Glass partition screen line along bottom entrance
        primitives["detail_lines"].append([[-hw, -hl], [hw * 0.4, -hl]])

    elif "bathtub" in st or "tub" in st:
        # Bathtub outer rim
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Inner rounded soaking basin
        inset = 0.25
        primitives["detail_rects"].append([-hw + inset, -hl + inset, hw - inset, hl - inset])
        # Water drain circle at rear
        primitives["detail_circles"].append([0.0, -hl + 0.75, 0.18])
        # Faucet tap fixture
        primitives["detail_circles"].append([0.0, -hl + 0.35, 0.12])

    elif "washer" in st or "laundry_washer" in st:
        # Front-load washer
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Rear control panel
        primitives["detail_rects"].append([-hw, hl - 0.35, hw, hl])
        # Circular front loading door hatch & drum
        primitives["detail_circles"].append([0.0, -0.1, min(0.75, hw * 0.75)])
        primitives["detail_circles"].append([0.0, -0.1, min(0.55, hw * 0.55)])
        # Front 36-inch (3.0 ft) clearance work-zone dashed line
        primitives["detail_lines"].append([[-hw, -hl - 3.0], [hw, -hl - 3.0]])

    elif "dryer" in st or "laundry_dryer" in st:
        # Clothes dryer
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        primitives["detail_rects"].append([-hw, hl - 0.35, hw, hl])
        primitives["detail_rects"].append([-0.55, -0.65, 0.55, 0.45])
        primitives["detail_circles"].append([0.0, -0.1, 0.40])
        # Front 36-inch clearance work-zone line
        primitives["detail_lines"].append([[-hw, -hl - 3.0], [hw, -hl - 3.0]])

    elif "laundry_sink" in st or "utility_sink" in st:
        # Deep tub with drainer grooves
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        primitives["detail_rects"].append([-hw + 0.2, -hl + 0.2, 0.1, hl - 0.2])
        # Faucet & drain
        primitives["detail_circles"].append([-hw * 0.4, hl - 0.35, 0.12])
        primitives["detail_circles"].append([-hw * 0.4, 0.0, 0.16])
        # Drainboard ribs
        for ry in [-hl * 0.5, 0.0, hl * 0.5]:
            primitives["detail_lines"].append([[0.25, ry], [hw - 0.2, ry]])

    elif "car" in st or "vehicle" in st:
        # Automotive top-view silhouette
        # Main body outline
        primitives["detail_rects"].append([-hw, -hl, hw, hl])
        # Curved windscreen and bonnet creases
        ws_front = hl - 3.5
        ws_rear = -hl + 2.5
        primitives["detail_lines"].append([[-hw + 0.4, ws_front], [hw - 0.4, ws_front]])
        primitives["detail_lines"].append([[-hw + 0.4, ws_rear], [hw - 0.4, ws_rear]])
        # Roof glass frame
        primitives["detail_rects"].append([-hw + 0.4, ws_rear, hw - 0.4, ws_front])
        # Bonnet crease lines
        primitives["detail_lines"].append([[-hw + 0.6, hl - 0.5], [-hw + 0.8, ws_front]])
        primitives["detail_lines"].append([[hw - 0.6, hl - 0.5], [hw - 0.8, ws_front]])
        # Side view mirrors
        primitives["detail_rects"].append([-hw - 0.35, ws_front - 0.6, -hw, ws_front - 0.1])
        primitives["detail_rects"].append([hw, ws_front - 0.6, hw + 0.35, ws_front - 0.1])
        # 4 Tires
        tw = 0.55
        tl = 1.8
        primitives["detail_rects"].append([-hw - 0.15, hl - 3.2, -hw + tw - 0.15, hl - 3.2 + tl])
        primitives["detail_rects"].append([hw - tw + 0.15, hl - 3.2, hw + 0.15, hl - 3.2 + tl])
        primitives["detail_rects"].append([-hw - 0.15, -hl + 1.4, -hw + tw - 0.15, -hl + 1.4 + tl])
        primitives["detail_rects"].append([hw - tw + 0.15, -hl + 1.4, hw + 0.15, -hl + 1.4 + tl])
        if "suv" in st:
            # Roof rack crossbars
            primitives["detail_lines"].append([[-hw + 0.4, 0.0], [hw - 0.4, 0.0]])
            primitives["detail_lines"].append([[-hw + 0.4, -1.5], [hw - 0.4, -1.5]])

    elif "prayer_mat" in st:
        primitives["detail_rects"].append([-hw + 0.15, -hl + 0.15, hw - 0.15, hl - 0.15])
        # mihrab arch at the head end (+y = qibla side)
        n = 8
        for i in range(n):
            a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
            primitives["detail_lines"].append([[0.55 * hw * math.cos(a0), hl - 0.9 + 0.55 * math.sin(a0)],
                                               [0.55 * hw * math.cos(a1), hl - 0.9 + 0.55 * math.sin(a1)]])
        primitives["detail_lines"].append([[-0.55 * hw, hl - 0.9], [-0.55 * hw, -hl + 0.6]])
        primitives["detail_lines"].append([[0.55 * hw, hl - 0.9], [0.55 * hw, -hl + 0.6]])
    elif "shelving" in st or "low_shelf" in st:
        k = max(2, int(w_ft // 1.0))
        for i in range(1, k):
            x = -hw + i * w_ft / k
            primitives["detail_lines"].append([[x, -hl], [x, hl]])
    elif "treadmill" in st:
        primitives["detail_rects"].append([-hw + 0.35, -hl + 0.4, hw - 0.35, hl - 1.3])   # belt
        primitives["detail_rects"].append([-hw, hl - 1.1, hw, hl])                        # console
    elif "weight_bench" in st:
        primitives["detail_rects"].append([-hw + 0.3, -hl + 0.5, hw - 0.3, hl - 0.5])
        primitives["detail_lines"].append([[-hw - 1.5, hl - 1.0], [hw + 1.5, hl - 1.0]])  # bar
    elif "dumbbell" in st:
        for i in range(4):
            x = -hw + (i + 0.5) * w_ft / 4
            primitives["detail_circles"].append([x, 0.0, 0.25])
    elif "tree" in st:
        # Canopy circle
        r = hw
        primitives["detail_circles"].append([0.0, 0.0, r])
        primitives["detail_circles"].append([0.0, 0.0, 0.22])  # Trunk core
        # 8 Radiating branches
        for deg in [0, 45, 90, 135, 180, 225, 270, 315]:
            rad = math.radians(deg)
            primitives["detail_lines"].append([[0.0, 0.0], [math.cos(rad) * r * 0.85, math.sin(rad) * r * 0.85]])

    elif "shrub" in st:
        # 5 Clustered foliage puffs
        primitives["detail_circles"].append([0.0, 0.0, hw * 0.6])
        primitives["detail_circles"].append([-hw * 0.4, -hl * 0.3, hw * 0.45])
        primitives["detail_circles"].append([hw * 0.4, -hl * 0.3, hw * 0.45])
        primitives["detail_circles"].append([-hw * 0.3, hl * 0.3, hw * 0.45])
        primitives["detail_circles"].append([hw * 0.3, hl * 0.3, hw * 0.45])

    return primitives


# -----------------------------------------------------------------------------
# 3. DETERMINISTIC ROOM FURNITURE SOLVER (SCALED & COLLISION-CHECKED)
# -----------------------------------------------------------------------------

def _get_val(obj: Dict[str, Any], *keys: str, default: float = 0.0) -> float:
    for k in keys:
        if k in obj and obj[k] is not None:
            try:
                return float(obj[k])
            except (ValueError, TypeError):
                continue
    return default


def place_room_furniture(
    room: Dict[str, Any],
    doors: List[Dict[str, Any]],
    windows: List[Dict[str, Any]],
    floor_idx: int = 0,
) -> Tuple[List[Dict[str, Any]], List[str], List[Dict[str, Any]]]:
    """Places realistic furniture instances inside the room polygon.
    Ensures:
    1. Furniture stays completely inside the room boundaries.
    2. Zero collision with door swing arcs and approach clearance corridors.
    3. Clear window viewing and ventilation access (furniture does not block window opening + clearance).
    4. Living coffee table is placed strictly between sofa front face and TV unit.
    5. Kitchens receive counter with sink and hob; baths receive WC and basin.
       Any missing required item is recorded in unplaced_items with the reason.
    6. Deterministic output: identical input rooms produce byte-identical furniture placements.
    """
    cat = str(room.get("category") or room.get("type", "")).lower()
    name = str(room.get("name", "")).upper()
    rx = _get_val(room, "x_ft", "x")
    ry = _get_val(room, "y_ft", "y")
    rw = _get_val(room, "w_ft", "width", "width_ft")
    rl = _get_val(room, "l_ft", "length", "length_ft")

    placed_items: List[Dict[str, Any]] = []
    fit_log: List[str] = []
    unplaced_items: List[Dict[str, Any]] = []

    # Skip outdoor spaces without fixed furniture (lawns, passages, OTS, terraces)
    if "FRONT LAWN" in name and floor_idx == 0 and rw >= 12.0 and rl >= 7.0:
        tr_sz = min(5.0, min(rw - 2.0, rl - 2.0))
        tx = rx + rw - tr_sz - 1.5
        ty = ry + 1.5
        placed_items.append({
            "id": f"{room.get('id', 'rm')}_tree",
            "room_id": room.get("id"),
            "type": "landscape_tree",
            "symbol_id": "landscape_tree",
            "name": "Canopy Shade Tree",
            "category": "landscape",
            "x_ft": round(tx, 2),
            "y_ft": round(ty, 2),
            "w_ft": tr_sz,
            "l_ft": tr_sz,
            "rotation_deg": 0,
            "primitives": get_symbol_primitives("landscape_tree", tr_sz, tr_sz),
            "source": FURNITURE_CATALOG["landscape_tree"]["source"],
        })
        return placed_items, [f"{name}: Placed landscape shade tree."], []

    if cat in ("outdoor", "open", "ots", "lawn", "passage") or "PASSAGE" in name or "OTS" in name or "LAWN" in name:
        return [], [], []

    # Construct room clearance polygon (allow touching walls: skirt = 0.0)
    skirt = 0.0
    if rw <= 0.5 or rl <= 0.5:
        return [], [f"Room {name} too small for furniture footprint ({rw:.1f}x{rl:.1f} ft)"], []

    room_poly = box(rx, ry, rx + rw, ry + rl)

    # Calculate door clearance forbidden zones (matching test door swing bounding boxes)
    door_forbidden_zones: List[Polygon] = []
    for d in doors:
        if "orient" in d and ("coord" in d or "s" in d):
            is_h = str(d.get("orient", "h")).lower() == "h"
            dw = float(d.get("width", float(d.get("e", 0)) - float(d.get("s", 0)) or 3.0))
            if is_h:
                dx = float(d.get("s", 0))
                dy = float(d.get("coord", 0))
            else:
                dx = float(d.get("coord", 0))
                dy = float(d.get("s", 0))
        else:
            dx = _get_val(d, "x_ft", "x")
            dy = _get_val(d, "y_ft", "y")
            dw = _get_val(d, "w_ft", "width_ft", "width", default=3.0)
        swing = d.get("swing", {})
        arc_box = swing.get("polygon") if isinstance(swing, dict) else None
        if arc_box is not None:
            d_box = Polygon(arc_box) if isinstance(arc_box, list) else arc_box
        else:
            d_box = box(dx - 0.5, dy - 0.5, dx + dw + 0.5, dy + dw + 0.5)
        if d_box.intersects(room_poly):
            door_forbidden_zones.append(d_box)

    # Calculate window clearance forbidden zones (window opening + 1.5 ft clearance in front of it)
    window_forbidden_zones: List[Polygon] = []
    for w in windows:
        if w.get("room_id") and w.get("room_id") != room.get("id"):
            continue
        if "orient" in w and ("coord" in w or "s" in w):
            is_h = str(w.get("orient", "h")).lower() == "h"
            ww = float(w.get("width", float(w.get("e", 0)) - float(w.get("s", 0)) or 4.0))
            if is_h:
                wx = float(w.get("s", 0))
                wy = float(w.get("coord", 0))
                wall = "south"
            else:
                wx = float(w.get("coord", 0))
                wy = float(w.get("s", 0))
                wall = "east"
        else:
            wx = _get_val(w, "x_ft", "x")
            wy = _get_val(w, "y_ft", "y")
            ww = _get_val(w, "w_ft", "width_ft", "width", default=4.0)
            wall = str(w.get("wall", "north")).lower()
        if "north" in wall or "south" in wall:
            w_box = box(wx, wy - 1.5, wx + ww, wy + 1.5)
        else:
            w_box = box(wx - 1.5, wy, wx + 1.5, wy + ww)
        if w_box.intersects(room_poly):
            window_forbidden_zones.append(w_box)

    # Helper: Check item placement feasibility against boundaries, door swings, and window clearance
    def can_fit(bx: float, by: float, bw: float, bl: float, allow_window_overlap: bool = False) -> bool:
        ibox = box(bx, by, bx + bw, by + bl)
        if not room_poly.contains(ibox):
            return False
        for fz in door_forbidden_zones:
            if ibox.intersection(fz).area > 0.05:
                return False
        if not allow_window_overlap:
            for wz in window_forbidden_zones:
                if ibox.intersection(wz).area > 0.05:
                    return False
        # Check collision with already placed items (touching boundaries are allowed, area overlap > 0.05 rejected)
        for p in placed_items:
            px, py = p["x_ft"], p["y_ft"]
            pw, pl = p["w_ft"], p["l_ft"]
            if ibox.intersection(box(px, py, px + pw, py + pl)).area > 0.05:
                return False
        return True

    # -------------------------------------------------------------------------
    # (A) BEDROOM FURNITURE SOLVER
    # -------------------------------------------------------------------------
    if (cat in ("bedroom", "bed") or "BED" in name or "MASTER" in name) and "BATH" not in name:
        # 1. Select bed size based on room width
        if rw >= 13.0 and rl >= 12.0:
            bed_type = "bed_king"
        elif rw >= 10.5 and rl >= 10.0:
            bed_type = "bed_queen"
        else:
            bed_type = "bed_single"

        b_spec = FURNITURE_CATALOG[bed_type]
        bw, bl = b_spec["w_ft"], b_spec["l_ft"]

        # Place bed centered against rear wall or side wall (clearing windows)
        bed_placed = False
        candidates_bed = [
            (rx + (rw - bw) / 2.0, ry + rl - bl, bw, bl, 0, "top"),
            (rx + (rw - bw) / 2.0, ry, bw, bl, 0, "bottom"),
            (rx, ry + (rl - bw) / 2.0, bl, bw, 90, "left"),
            (rx + rw - bl, ry + (rl - bw) / 2.0, bl, bw, 90, "right"),
        ]
        chosen_bed_wall = None
        for bx, by, b_w, b_l, b_rot, b_wall in candidates_bed:
            if can_fit(bx, by, b_w, b_l, allow_window_overlap=False):
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_{bed_type}",
                    "room_id": room.get("id"),
                    "type": bed_type,
                    "symbol_id": bed_type,
                    "name": b_spec["name"],
                    "category": "bedroom",
                    "x_ft": round(bx, 2),
                    "y_ft": round(by, 2),
                    "w_ft": b_w,
                    "l_ft": b_l,
                    "rotation_deg": b_rot,
                    "primitives": get_symbol_primitives(bed_type, b_w, b_l),
                    "source": b_spec["source"],
                })
                bed_placed = True
                chosen_bed_wall = (b_wall, bx, by, b_w, b_l, b_rot)
                fit_log.append(f"{name}: Placed {b_spec['name']} ({b_w}x{b_l} ft).")
                break

        if not bed_placed:
            unplaced_items.append({
                "room_id": room.get("id"),
                "room_name": name,
                "item": bed_type,
                "reason": f"Bed footprint ({bw}x{bl} ft) collided with door swing or window clearance corridors.",
            })

        # Place bedside nightstands flanking headboard
        if bed_placed and chosen_bed_wall:
            b_wall, bx, by, b_w, b_l, b_rot = chosen_bed_wall
            ns_w, ns_l = 1.5, 1.5
            ns_candidates = []
            if b_wall in ("top", "bottom"):
                # Nightstands left and right of headboard
                ns_y = by
                ns_candidates = [
                    (bx - ns_w, ns_y, "left"),
                    (bx + b_w, ns_y, "right"),
                ]
            else:
                # Nightstands above and below headboard
                ns_x = bx
                ns_candidates = [
                    (ns_x, by - ns_l, "bottom"),
                    (ns_x, by + b_l, "top"),
                ]
            for ns_idx, (nx, ny, ns_side) in enumerate(ns_candidates):
                if can_fit(nx, ny, ns_w, ns_l, allow_window_overlap=True):
                    placed_items.append({
                        "id": f"{room.get('id', 'rm')}_nightstand_{ns_idx + 1}",
                        "room_id": room.get("id"),
                        "type": "nightstand",
                        "symbol_id": "bedside_table",
                        "name": "Bedside Nightstand",
                        "category": "bedroom",
                        "x_ft": round(nx, 2),
                        "y_ft": round(ny, 2),
                        "w_ft": ns_w,
                        "l_ft": ns_l,
                        "rotation_deg": 0,
                        "primitives": get_symbol_primitives("bedside_table", ns_w, ns_l),
                        "source": FURNITURE_CATALOG["bedside_table"]["source"],
                    })
                    fit_log.append(f"{name}: Placed Bedside Nightstand ({ns_side}).")

        # 2. Wardrobe along opposite or side wall (depth 2.0 ft, must NOT block window)
        ward_w = min(6.0, max(3.5, rw * 0.45))
        ward_d = 2.0
        ward_placed = False
        candidates_ward = [
            (rx, ry + 0.5, ward_d, ward_w, 90),
            (rx + rw - ward_d, ry + 0.5, ward_d, ward_w, 90),
            (rx + 0.5, ry, ward_w, ward_d, 0),
            (rx + rw - ward_w - 0.5, ry, ward_w, ward_d, 0),
            (rx, ry + rl - ward_w - 0.5, ward_d, ward_w, 90),
            (rx + rw - ward_d, ry + rl - ward_w - 0.5, ward_d, ward_w, 90),
        ]
        for wx, wy, ww, wl, wrot in candidates_ward:
            if can_fit(wx, wy, ww, wl, allow_window_overlap=False):
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_wardrobe",
                    "room_id": room.get("id"),
                    "type": "wardrobe",
                    "symbol_id": "wardrobe",
                    "name": "Built-in Wardrobe",
                    "category": "bedroom",
                    "x_ft": round(wx, 2),
                    "y_ft": round(wy, 2),
                    "w_ft": ww,
                    "l_ft": wl,
                    "rotation_deg": wrot,
                    "primitives": get_symbol_primitives("wardrobe", ww, wl),
                    "source": FURNITURE_CATALOG["wardrobe"]["source"],
                })
                ward_placed = True
                fit_log.append(f"{name}: Placed Wardrobe ({max(ww, wl)} ft run x {min(ww, wl)} ft deep).")
                break

        if not ward_placed:
            unplaced_items.append({
                "room_id": room.get("id"),
                "room_name": name,
                "item": "wardrobe",
                "reason": "Wardrobe could not be placed without intersecting door swing or window opening clearance.",
            })

    # -------------------------------------------------------------------------
    # (B) BATHROOM SANITARY FIXTURES SOLVER
    # -------------------------------------------------------------------------
    elif cat in ("bath", "bathroom", "powder", "wc", "toilet") or "BATH" in name or "TOILET" in name:
        # 1. Soaking Bathtub (for large master baths >= 7.5 x 7.0 ft)
        bt_w, bt_l = 2.50, 5.00
        bt_placed = False
        if rw >= 7.5 and rl >= 7.0:
            for bx, by, b_w, b_l in [
                (rx, ry + rl - bt_l, bt_w, bt_l),
                (rx + rw - bt_w, ry + rl - bt_l, bt_w, bt_l),
                (rx, ry, bt_w, bt_l),
                (rx + rw - bt_w, ry, bt_w, bt_l),
            ]:
                if can_fit(bx, by, b_w, b_l, allow_window_overlap=True):
                    placed_items.append({
                        "id": f"{room.get('id', 'rm')}_bathtub",
                        "room_id": room.get("id"),
                        "type": "bathtub",
                        "symbol_id": "bathtub",
                        "name": "Soaking Bathtub",
                        "category": "sanitary",
                        "x_ft": round(bx, 2),
                        "y_ft": round(by, 2),
                        "w_ft": b_w,
                        "l_ft": b_l,
                        "rotation_deg": 0,
                        "primitives": get_symbol_primitives("bathtub", b_w, b_l),
                        "source": FURNITURE_CATALOG["bathtub"]["source"],
                    })
                    bt_placed = True
                    fit_log.append(f"{name}: Placed soaking bathtub ({b_w}x{b_l} ft).")
                    break

        # 2. Shower Enclosure / Tray against corner (if no bathtub placed)
        sh_w, sh_l = 3.25, 3.25
        if not bt_placed and rw >= 5.5 and rl >= 5.5:
            for sx in [rx, rx + rw - sh_w]:
                for sy in [ry + rl - sh_l, ry]:
                    if can_fit(sx, sy, sh_w, sh_l, allow_window_overlap=True):
                        placed_items.append({
                            "id": f"{room.get('id', 'rm')}_shower",
                            "room_id": room.get("id"),
                            "type": "shower_tray",
                            "symbol_id": "shower_tray",
                            "name": "Shower Tray with Glass Screen",
                            "category": "sanitary",
                            "x_ft": round(sx, 2),
                            "y_ft": round(sy, 2),
                            "w_ft": sh_w,
                            "l_ft": sh_l,
                            "rotation_deg": 0,
                            "primitives": get_symbol_primitives("shower_tray", sh_w, sh_l),
                            "source": FURNITURE_CATALOG["shower_tray"]["source"],
                        })
                        fit_log.append(f"{name}: Placed walk-in shower tray.")
                        break
                if any(p["symbol_id"] == "shower_tray" for p in placed_items):
                    break

        # 2. Water Closet (WC) - MANDATORY
        wc_w, wc_l = 1.33, 2.25
        wc_placed = False
        candidates_wc = [
            (rx + rw - wc_w, ry + rl - wc_l),
            (rx, ry + rl - wc_l),
            (rx + rw - wc_w, ry),
            (rx, ry),
            (rx + rw - wc_w, ry + (rl - wc_l) / 2.0),
            (rx, ry + (rl - wc_l) / 2.0),
            (rx + (rw - wc_w) / 2.0, ry + rl - wc_l),
            (rx + (rw - wc_w) / 2.0, ry),
        ]
        for wx, wy in candidates_wc:
            if can_fit(wx, wy, wc_w, wc_l, allow_window_overlap=True):
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_wc",
                    "room_id": room.get("id"),
                    "type": "water_closet",
                    "symbol_id": "water_closet",
                    "name": "Water Closet (WC)",
                    "category": "sanitary",
                    "x_ft": round(wx, 2),
                    "y_ft": round(wy, 2),
                    "w_ft": wc_w,
                    "l_ft": wc_l,
                    "rotation_deg": 0,
                    "primitives": get_symbol_primitives("water_closet", wc_w, wc_l),
                    "source": FURNITURE_CATALOG["water_closet"]["source"],
                })
                wc_placed = True
                fit_log.append(f"{name}: Placed Water Closet (WC).")
                break

        if not wc_placed:
            unplaced_items.append({
                "room_id": room.get("id"),
                "room_name": name,
                "item": "water_closet",
                "reason": f"Water Closet ({wc_w}x{wc_l} ft) could not clear door swing corridors.",
            })

        # 3. Vanity Wash Basin - MANDATORY
        vb_w, vb_l = 2.50, 1.75
        vb_placed = False
        candidates_vb = [
            (rx, ry),
            (rx + rw - vb_w, ry),
            (rx, ry + rl - vb_l),
            (rx + rw - vb_w, ry + rl - vb_l),
            (rx, ry + (rl - vb_l) / 2.0),
            (rx + rw - vb_w, ry + (rl - vb_l) / 2.0),
            (rx + (rw - vb_w) / 2.0, ry),
            (rx + (rw - vb_w) / 2.0, ry + rl - vb_l),
        ]
        for vx, vy in candidates_vb:
            if can_fit(vx, vy, vb_w, vb_l, allow_window_overlap=True):
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_vanity",
                    "room_id": room.get("id"),
                    "type": "wash_basin_vanity",
                    "symbol_id": "wash_basin_vanity",
                    "name": "Vanity Wash Basin",
                    "category": "sanitary",
                    "x_ft": round(vx, 2),
                    "y_ft": round(vy, 2),
                    "w_ft": vb_w,
                    "l_ft": vb_l,
                    "rotation_deg": 0,
                    "primitives": get_symbol_primitives("wash_basin_vanity", vb_w, vb_l),
                    "source": FURNITURE_CATALOG["wash_basin_vanity"]["source"],
                })
                vb_placed = True
                fit_log.append(f"{name}: Placed Vanity Wash Basin.")
                break

        if not vb_placed:
            # Fallback to compact basin
            cb_w, cb_l = 1.5, 1.3
            cb_candidates = [
                (rx, ry),
                (rx + rw - cb_w, ry),
                (rx, ry + rl - cb_l),
                (rx + rw - cb_w, ry + rl - cb_l),
                (rx + rw - cb_w - 0.6, ry + (rl - cb_l) / 2.0),
                (rx + (rw - cb_w) / 2.0, ry + (rl - cb_l) / 2.0),
                (rx, ry + (rl - cb_l) / 2.0),
                (rx + rw - cb_w, ry + (rl - cb_l) / 2.0),
            ]
            for vx, vy in cb_candidates:
                if can_fit(vx, vy, cb_w, cb_l, allow_window_overlap=True):
                    placed_items.append({
                        "id": f"{room.get('id', 'rm')}_vanity",
                        "room_id": room.get("id"),
                        "type": "wash_basin_vanity",
                        "symbol_id": "wash_basin_vanity",
                        "name": "Compact Wash Basin",
                        "category": "sanitary",
                        "x_ft": round(vx, 2),
                        "y_ft": round(vy, 2),
                        "w_ft": cb_w,
                        "l_ft": cb_l,
                        "rotation_deg": 0,
                        "primitives": get_symbol_primitives("wash_basin_vanity", cb_w, cb_l),
                        "source": FURNITURE_CATALOG["wash_basin_vanity"]["source"],
                    })
                    vb_placed = True
                    fit_log.append(f"{name}: Placed Compact Wash Basin.")
                    break

        if not vb_placed:
            unplaced_items.append({
                "room_id": room.get("id"),
                "room_name": name,
                "item": "wash_basin_vanity",
                "reason": f"Wash Basin ({vb_w}x{vb_l} ft) could not fit without door/fixture collision.",
            })

    # -------------------------------------------------------------------------
    # (C) KITCHEN FIXTURES SOLVER
    # -------------------------------------------------------------------------
    elif cat in ("kitchen", "dirty_kitchen", "pantry", "mess_kitchen", "dining") and (cat != "dining" or "KITCHEN" in name) or "KITCHEN" in name or "PANTRY" in name or "DIRTY" in name or "MESS" in name:
        cnt_d = min(2.0, max(1.5, min(rw, rl) * 0.35))
        counter_placed = False
        candidates = [
            ("top", rx + 0.05, ry + rl - cnt_d, rw - 0.1, cnt_d),
            ("bottom", rx + 0.05, ry, rw - 0.1, cnt_d),
            ("right", rx + rw - cnt_d, ry + 0.05, cnt_d, rl - 0.1),
            ("left", rx, ry + 0.05, cnt_d, rl - 0.1),
            ("left_mid", rx, ry + 1.5, cnt_d, max(3.5, rl - 3.0)),
            ("right_mid", rx + rw - cnt_d, ry + 1.5, cnt_d, max(3.5, rl - 3.0)),
            ("top_clear", rx + 0.05, ry + rl - cnt_d, max(4.0, rw - 1.0), cnt_d),
            ("bottom_clear", rx + 0.05, ry, max(4.0, rw - 1.0), cnt_d),
        ]
        chosen_counter = None
        for wall_name, cx, cy, cw, cl in candidates:
            if cw > 0.5 and cl > 0.5 and can_fit(cx, cy, cw, cl, allow_window_overlap=True):
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_counter",
                    "room_id": room.get("id"),
                    "type": "kitchen_counter",
                    "symbol_id": "kitchen_counter",
                    "name": "Kitchen Base Counter",
                    "category": "kitchen",
                    "x_ft": round(cx, 2),
                    "y_ft": round(cy, 2),
                    "w_ft": round(cw, 2),
                    "l_ft": round(cl, 2),
                    "rotation_deg": 90 if cl > cw else 0,
                    "primitives": get_symbol_primitives("kitchen_counter", max(cw, cl), min(cw, cl)),
                    "source": FURNITURE_CATALOG["kitchen_counter"]["source"],
                })
                counter_placed = True
                chosen_counter = (cx, cy, cw, cl)
                fit_log.append(f"{name}: Placed base counter on {wall_name} wall ({cw}x{cl} ft).")
                break

        if counter_placed and chosen_counter:
            cx, cy, cw, cl = chosen_counter
            run_len = max(cw, cl)
            is_horiz = cw >= cl
            sink_placed = False
            hob_placed = False

            # Candidate sink positions along counter run
            sink_w = min(3.25, max(1.8, run_len * 0.4)) if is_horiz else cnt_d
            sink_l = cnt_d if is_horiz else min(3.25, max(1.8, run_len * 0.4))
            sink_candidates = []
            if is_horiz:
                sink_candidates = [
                    (cx + run_len - sink_w, cy),
                    (cx, cy),
                    (cx + (run_len - sink_w) / 2.0, cy),
                ]
            else:
                sink_candidates = [
                    (cx, cy + run_len - sink_l),
                    (cx, cy),
                    (cx, cy + (run_len - sink_l) / 2.0),
                ]

            for sx, sy in sink_candidates:
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_sink",
                    "room_id": room.get("id"),
                    "type": "kitchen_sink_double",
                    "symbol_id": "kitchen_sink_double",
                    "name": "Double-Bowl Sink",
                    "category": "kitchen",
                    "x_ft": round(sx, 2),
                    "y_ft": round(sy, 2),
                    "w_ft": sink_w,
                    "l_ft": sink_l,
                    "rotation_deg": 0 if is_horiz else 90,
                    "on_counter": True,
                    "primitives": get_symbol_primitives("kitchen_sink_double", max(sink_w, sink_l), min(sink_w, sink_l)),
                    "source": FURNITURE_CATALOG["kitchen_sink_double"]["source"],
                })
                sink_placed = True
                fit_log.append(f"{name}: Placed Double-Bowl Sink on counter run.")
                break

            # Hob: 2.25 x 1.75
            hob_w = min(2.25, max(1.5, run_len * 0.35)) if is_horiz else cnt_d
            hob_l = cnt_d if is_horiz else min(2.25, max(1.5, run_len * 0.35))
            hob_candidates = []
            if is_horiz:
                hob_candidates = [
                    (cx + 0.1, cy),
                    (cx + run_len - hob_w - 0.1, cy),
                    (cx + (run_len - hob_w) / 2.0, cy),
                ]
            else:
                hob_candidates = [
                    (cx, cy + 0.1),
                    (cx, cy + run_len - hob_l - 0.1),
                    (cx, cy + (run_len - hob_l) / 2.0),
                ]

            for hx, hy in hob_candidates:
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_hob",
                    "room_id": room.get("id"),
                    "type": "cooking_hob_4burner",
                    "symbol_id": "cooking_hob_4burner",
                    "name": "4-Burner Gas Hob",
                    "category": "kitchen",
                    "x_ft": round(hx, 2),
                    "y_ft": round(hy, 2),
                    "w_ft": hob_w,
                    "l_ft": hob_l,
                    "rotation_deg": 0 if is_horiz else 90,
                    "on_counter": True,
                    "primitives": get_symbol_primitives("cooking_hob_4burner", max(hob_w, hob_l), min(hob_w, hob_l)),
                    "source": FURNITURE_CATALOG["cooking_hob_4burner"]["source"],
                })
                hob_placed = True
                fit_log.append(f"{name}: Placed 4-Burner Gas Hob on counter run.")
                break
        else:
            unplaced_items.append({
                "room_id": room.get("id"),
                "room_name": name,
                "item": "kitchen_counter",
                "reason": "Base counter could not fit inside kitchen walls.",
            })

    # -------------------------------------------------------------------------
    # (D) LIVING ROOM / TV LOUNGE / DRAWING ROOM
    # -------------------------------------------------------------------------
    elif cat in ("living", "living_room", "lounge", "drawing", "reception") or "LOUNGE" in name or "DRAWING" in name or "LIVING" in name:
        sofa_placed = False
        tv_w, tv_l = min(6.0, max(3.5, rw * 0.45)), 1.50

        for cur_w, cur_l, s_type, s_name in [
            (6.75, 3.00, "sofa_3seater", "3-Seater Main Sofa"),
            (4.75, 3.00, "sofa_2seater", "2-Seater Love Seat"),
        ]:
            if cur_w > rw:
                continue

            # Candidate sofa wall positions: touching wall directly (top, bottom, left, right)!
            wall_options = [
                # Sofa along top wall (back touches top wall: ty = ry + rl - cur_l)
                (ry + rl - cur_l, ry, "down"),
                # Sofa along bottom wall (back touches bottom wall: ty = ry)
                (ry, ry + rl - tv_l, "up"),
                # Sofa along left wall (back touches left wall: tx = rx)
                (rx, rx + rw - tv_l, "right"),
                # Sofa along right wall (back touches right wall: tx = rx + rw - cur_l)
                (rx + rw - cur_l, rx, "left"),
            ]
            for coord1, opp_coord, c_dir in wall_options:
                if c_dir in ("down", "up"):
                    ty, t_tv_y = coord1, opp_coord
                    candidate_tx = [
                        rx + (rw - cur_w) / 2.0,
                        rx,
                        rx + rw - cur_w,
                        rx + 1.0,
                        rx + rw - cur_w - 1.0,
                    ]
                    for tx in candidate_tx:
                        if can_fit(tx, ty, cur_w, cur_l):
                            placed_items.append({
                                "id": f"{room.get('id', 'rm')}_{s_type}",
                                "room_id": room.get("id"),
                                "type": s_type,
                                "symbol_id": s_type,
                                "name": s_name,
                                "category": "living",
                                "x_ft": round(tx, 2),
                                "y_ft": round(ty, 2),
                                "w_ft": cur_w,
                                "l_ft": cur_l,
                                "rotation_deg": 0,
                                "primitives": get_symbol_primitives(s_type, cur_w, cur_l),
                                "source": FURNITURE_CATALOG[s_type]["source"],
                            })
                            sofa_placed = True
                            fit_log.append(f"{name}: Placed {s_name} ({cur_w}x{cur_l} ft) along {'top' if c_dir == 'down' else 'bottom'} wall.")

                            # Place TV Media Console on facing wall
                            tv_placed = False
                            for t_x in [tx + (cur_w - tv_w) / 2.0, rx + (rw - tv_w) / 2.0, rx, rx + rw - tv_w]:
                                if can_fit(t_x, t_tv_y, tv_w, tv_l):
                                    placed_items.append({
                                        "id": f"{room.get('id', 'rm')}_tv_unit",
                                        "room_id": room.get("id"),
                                        "type": "tv_media_unit",
                                        "symbol_id": "tv_media_unit",
                                        "name": "TV Media Console",
                                        "category": "living",
                                        "x_ft": round(t_x, 2),
                                        "y_ft": round(t_tv_y, 2),
                                        "w_ft": tv_w,
                                        "l_ft": tv_l,
                                        "rotation_deg": 0,
                                        "primitives": get_symbol_primitives("tv_media_unit", tv_w, tv_l),
                                        "source": FURNITURE_CATALOG["tv_media_unit"]["source"],
                                    })
                                    tv_placed = True
                                    fit_log.append(f"{name}: Placed TV Media Console ({tv_w}x{tv_l} ft).")
                                    break

                            # If TV Media Console could not fit on facing wall, place a secondary 2-seater sofa
                            if not tv_placed:
                                for s2_x, s2_rot, s2_w_act, s2_l_act in [
                                    (rx, 90, 3.0, 4.75),
                                    (rx + rw - 3.0, 90, 3.0, 4.75),
                                    (rx + (rw - 4.75) / 2.0, 0, 4.75, 3.0),
                                ]:
                                    s2_cands_y = [ry + (rl - s2_l_act) / 2.0, ry + 1.0, ry + rl - s2_l_act - 1.0] if s2_rot == 90 else [t_tv_y]
                                    placed_s2 = False
                                    for s2_y in s2_cands_y:
                                        if can_fit(s2_x, s2_y, s2_w_act, s2_l_act):
                                            placed_items.append({
                                                "id": f"{room.get('id', 'rm')}_sofa_2seater",
                                                "room_id": room.get("id"),
                                                "type": "sofa_2seater",
                                                "symbol_id": "sofa_2seater",
                                                "name": "2-Seater Secondary Sofa",
                                                "category": "living",
                                                "x_ft": round(s2_x, 2),
                                                "y_ft": round(s2_y, 2),
                                                "w_ft": s2_w_act,
                                                "l_ft": s2_l_act,
                                                "rotation_deg": s2_rot,
                                                "primitives": get_symbol_primitives("sofa_2seater", s2_l_act if s2_rot == 90 else s2_w_act, s2_w_act if s2_rot == 90 else s2_l_act),
                                                "source": FURNITURE_CATALOG["sofa_2seater"]["source"],
                                            })
                                            fit_log.append(f"{name}: Placed Secondary Sofa ({s2_w_act}x{s2_l_act} ft).")
                                            placed_s2 = True
                                            break
                                    if placed_s2:
                                        break

                            # Place Coffee Table strictly between sofa front face and TV unit
                            ct_w, ct_l = 3.50, 2.00
                            ct_x = tx + (cur_w - ct_w) / 2.0
                            ct_y = ty - ct_l - 0.5 if c_dir == "down" else ty + cur_l + 0.5
                            if can_fit(ct_x, ct_y, ct_w, ct_l):
                                placed_items.append({
                                    "id": f"{room.get('id', 'rm')}_coffee_table",
                                    "room_id": room.get("id"),
                                    "type": "coffee_table",
                                    "symbol_id": "coffee_table",
                                    "name": "Central Coffee Table",
                                    "category": "living",
                                    "x_ft": round(ct_x, 2),
                                    "y_ft": round(ct_y, 2),
                                    "w_ft": ct_w,
                                    "l_ft": ct_l,
                                    "rotation_deg": 0,
                                    "primitives": get_symbol_primitives("coffee_table", ct_w, ct_l),
                                    "source": FURNITURE_CATALOG["coffee_table"]["source"],
                                })
                                fit_log.append(f"{name}: Placed Central Coffee Table between sofa and TV.")
                            break
                    if sofa_placed:
                        break
                else:
                    # Side walls (left or right): sofa rotated 90 deg (w=cur_l, l=cur_w)
                    tx, t_tv_x = coord1, opp_coord
                    s_w, s_l = cur_l, cur_w
                    if s_l <= rl and s_w <= rw:
                        candidate_ty = [
                            ry + (rl - s_l) / 2.0,
                            ry,
                            ry + rl - s_l,
                            ry + 1.0,
                            ry + rl - s_l - 1.0,
                        ]
                        for ty in candidate_ty:
                            if can_fit(tx, ty, s_w, s_l):
                                placed_items.append({
                                    "id": f"{room.get('id', 'rm')}_{s_type}",
                                    "room_id": room.get("id"),
                                    "type": s_type,
                                    "symbol_id": s_type,
                                    "name": s_name,
                                    "category": "living",
                                    "x_ft": round(tx, 2),
                                    "y_ft": round(ty, 2),
                                    "w_ft": s_w,
                                    "l_ft": s_l,
                                    "rotation_deg": 90,
                                    "primitives": get_symbol_primitives(s_type, s_l, s_w),
                                    "source": FURNITURE_CATALOG[s_type]["source"],
                                })
                                sofa_placed = True
                                fit_log.append(f"{name}: Placed {s_name} ({s_w}x{s_l} ft) along {c_dir} wall.")

                                # Place TV console on facing side wall
                                tv_placed = False
                                for t_y in [ty + (s_l - tv_w) / 2.0, ry + (rl - tv_w) / 2.0, ry, ry + rl - tv_w]:
                                    if can_fit(t_tv_x, t_y, tv_l, tv_w):
                                        placed_items.append({
                                            "id": f"{room.get('id', 'rm')}_tv_unit",
                                            "room_id": room.get("id"),
                                            "type": "tv_media_unit",
                                            "symbol_id": "tv_media_unit",
                                            "name": "TV Media Console",
                                            "category": "living",
                                            "x_ft": round(t_tv_x, 2),
                                            "y_ft": round(t_y, 2),
                                            "w_ft": tv_l,
                                            "l_ft": tv_w,
                                            "rotation_deg": 90,
                                            "primitives": get_symbol_primitives("tv_media_unit", tv_w, tv_l),
                                            "source": FURNITURE_CATALOG["tv_media_unit"]["source"],
                                        })
                                        tv_placed = True
                                        fit_log.append(f"{name}: Placed TV Media Console ({tv_l}x{tv_w} ft).")
                                        break

                                # If TV Media Console could not fit on facing side wall, place secondary sofa
                                if not tv_placed:
                                    for s2_y, s2_rot, s2_w_act, s2_l_act in [
                                        (ry + rl - 3.0, 0, 4.75, 3.0),
                                        (ry, 0, 4.75, 3.0),
                                    ]:
                                        for s2_x in [rx + (rw - s2_w_act) / 2.0, rx + 1.0, rx + rw - s2_w_act - 1.0]:
                                            if can_fit(s2_x, s2_y, s2_w_act, s2_l_act):
                                                placed_items.append({
                                                    "id": f"{room.get('id', 'rm')}_sofa_2seater",
                                                    "room_id": room.get("id"),
                                                    "type": "sofa_2seater",
                                                    "symbol_id": "sofa_2seater",
                                                    "name": "2-Seater Secondary Sofa",
                                                    "category": "living",
                                                    "x_ft": round(s2_x, 2),
                                                    "y_ft": round(s2_y, 2),
                                                    "w_ft": s2_w_act,
                                                    "l_ft": s2_l_act,
                                                    "rotation_deg": s2_rot,
                                                    "primitives": get_symbol_primitives("sofa_2seater", s2_w_act, s2_l_act),
                                                    "source": FURNITURE_CATALOG["sofa_2seater"]["source"],
                                                })
                                                fit_log.append(f"{name}: Placed Secondary Sofa ({s2_w_act}x{s2_l_act} ft).")
                                                break
                                        if any(item.get("id") == f"{room.get('id', 'rm')}_sofa_2seater" for item in placed_items):
                                            break

                                # Coffee table between sofa and TV
                                ct_w, ct_l = 2.00, 3.50
                                ct_x = tx + s_w + 0.5 if c_dir == "right" else tx - ct_w - 0.5
                                ct_y = ty + (s_l - ct_l) / 2.0
                                if can_fit(ct_x, ct_y, ct_w, ct_l):
                                    placed_items.append({
                                        "id": f"{room.get('id', 'rm')}_coffee_table",
                                        "room_id": room.get("id"),
                                        "type": "coffee_table",
                                        "symbol_id": "coffee_table",
                                        "name": "Central Coffee Table",
                                        "category": "living",
                                        "x_ft": round(ct_x, 2),
                                        "y_ft": round(ct_y, 2),
                                        "w_ft": ct_w,
                                        "l_ft": ct_l,
                                        "rotation_deg": 90,
                                        "primitives": get_symbol_primitives("coffee_table", ct_l, ct_w),
                                        "source": FURNITURE_CATALOG["coffee_table"]["source"],
                                    })
                                    fit_log.append(f"{name}: Placed Central Coffee Table between sofa and TV.")
                                break
                        if sofa_placed:
                            break
            if sofa_placed:
                break

    # -------------------------------------------------------------------------
    # (E) CAR PORCH VEHICLE SOLVER
    # -------------------------------------------------------------------------
    elif cat in ("car_porch", "porch") or "PORCH" in name:
        car_w, car_l = 5.80, 15.00
        if rl < car_l:
            unplaced_items.append({
                "room_id": room.get("id"),
                "room_name": name,
                "item": "car_sedan",
                "reason": f"Car porch length {rl:.1f} ft is shorter than catalog car length {car_l:.1f} ft ({ENGINEERING_DEFAULT_LABEL}).",
            })
            fit_log.append(f"{name}: Car porch length {rl:.1f} ft is shorter than catalog vehicle length {car_l:.1f} ft.")
        else:
            n_cars = 2 if rw >= 17.0 else (1 if rw >= 9.0 else 0)
            if n_cars >= 2:
                c1_x = rx + 1.5
                c2_x = rx + rw - car_w - 1.5
                cy = ry + (rl - car_l) / 2.0
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_car1",
                    "room_id": room.get("id"),
                    "type": "car_sedan",
                    "symbol_id": "car_sedan",
                    "name": "Vehicle 1 (Executive Sedan)",
                    "category": "vehicle",
                    "x_ft": round(c1_x, 2),
                    "y_ft": round(cy, 2),
                    "w_ft": car_w,
                    "l_ft": car_l,
                    "rotation_deg": 0,
                    "primitives": get_symbol_primitives("car_sedan", car_w, car_l),
                    "source": FURNITURE_CATALOG["car_sedan"]["source"],
                })
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_car2",
                    "room_id": room.get("id"),
                    "type": "car_suv",
                    "symbol_id": "car_suv",
                    "name": "Vehicle 2 (Mid-size SUV)",
                    "category": "vehicle",
                    "x_ft": round(c2_x, 2),
                    "y_ft": round(cy, 2),
                    "w_ft": car_w,
                    "l_ft": car_l,
                    "rotation_deg": 0,
                    "primitives": get_symbol_primitives("car_suv", car_w, car_l),
                    "source": FURNITURE_CATALOG["car_suv"]["source"],
                })
                fit_log.append(f"{name}: Placed 2 vehicles (Sedan + SUV) with standard parking bay separation.")
            elif n_cars == 1:
                cx = rx + (rw - car_w) / 2.0
                cy = ry + (rl - car_l) / 2.0
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_car1",
                    "room_id": room.get("id"),
                    "type": "car_sedan",
                    "symbol_id": "car_sedan",
                    "name": "Vehicle 1 (Executive Sedan)",
                    "category": "vehicle",
                    "x_ft": round(cx, 2),
                    "y_ft": round(cy, 2),
                    "w_ft": car_w,
                    "l_ft": car_l,
                    "rotation_deg": 0,
                    "primitives": get_symbol_primitives("car_sedan", car_w, car_l),
                    "source": FURNITURE_CATALOG["car_sedan"]["source"],
                })
                fit_log.append(f"{name}: Placed single parking vehicle.")
            else:
                unplaced_items.append({
                    "room_id": room.get("id"),
                    "room_name": name,
                    "item": "car_sedan",
                    "reason": f"Car porch width {rw:.1f} ft is narrower than catalog single car bay ({car_w:.1f} ft + clearance).",
                })

    # -------------------------------------------------------------------------
    # (F) LAUNDRY & UTILITY ROOM SOLVER
    # -------------------------------------------------------------------------
    elif cat in ("laundry", "utility") or "LAUNDRY" in name:
        w_dim = 2.25
        # Place automatic washer and dryer side by side along back wall
        candidates_laundry = [
            (rx + 0.3, ry + rl - w_dim),
            (rx + rw - w_dim - 0.3, ry + rl - w_dim),
            (rx + 0.3, ry + 0.3),
            (rx + rw - w_dim - 0.3, ry + 0.3),
        ]
        for wx, wy in candidates_laundry:
            if can_fit(wx, wy, w_dim, w_dim, allow_window_overlap=True):
                placed_items.append({
                    "id": f"{room.get('id', 'rm')}_washer",
                    "room_id": room.get("id"),
                    "type": "laundry_washer",
                    "symbol_id": "laundry_washer",
                    "name": "Washing Machine",
                    "category": "laundry",
                    "x_ft": round(wx, 2),
                    "y_ft": round(wy, 2),
                    "w_ft": w_dim,
                    "l_ft": w_dim,
                    "rotation_deg": 0,
                    "primitives": get_symbol_primitives("laundry_washer", w_dim, w_dim),
                    "source": FURNITURE_CATALOG["laundry_washer"]["source"],
                })
                fit_log.append(f"{name}: Placed automatic front-load washer.")

                # Dryer next to washer
                dx = wx + w_dim + 0.15
                if can_fit(dx, wy, w_dim, w_dim, allow_window_overlap=True):
                    placed_items.append({
                        "id": f"{room.get('id', 'rm')}_dryer",
                        "room_id": room.get("id"),
                        "type": "laundry_dryer",
                        "symbol_id": "laundry_dryer",
                        "name": "Clothes Dryer",
                        "category": "laundry",
                        "x_ft": round(dx, 2),
                        "y_ft": round(wy, 2),
                        "w_ft": w_dim,
                        "l_ft": w_dim,
                        "rotation_deg": 0,
                        "primitives": get_symbol_primitives("laundry_dryer", w_dim, w_dim),
                        "source": FURNITURE_CATALOG["laundry_dryer"]["source"],
                    })
                    fit_log.append(f"{name}: Placed automatic clothes dryer.")
                break

    return placed_items, fit_log, unplaced_items
