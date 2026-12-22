"""
generation/typology_solver.py
Deterministic Architectural Typology Layout Solver (Part C).
Generates compliant, fully-featured, geometrically valid 2D CAD floor plans
with ZERO LLM / Gemini API calls.

Supports:
- 5 Marla plots (25x45, 25x50 ft; 1-2 storeys; 2-3 bedrooms)
- 10 Marla plots (35x65, 35x70 ft; 1-3 storeys; 4-5 bedrooms)
- 1 Kanal plots (50x90 ft; 2-3 storeys; 5 bedrooms)
- Authorities: LDA, DHA_LAHORE, CDA, BAHRIA

Every parameter and selection rule in this module is labelled:
"reference-derived, unverified"
"""
from __future__ import annotations

import copy
import math
from typing import Any, Dict, List, Optional, Tuple

from generation.pakistan_rag import get_bylaw_context
from generation.plan_geometry_engine import analyse_layout, is_one_side_condition
from generation.stair_solver import StairSolver
from generation.brief_parser import parse_brief

TYPOLOGY_SOURCE = "reference-derived, unverified"

# ============================================================================
# C1. CANONICAL RESIDENTIAL ZONING TYPOLOGIES
# ============================================================================
TYPOLOGY_REGISTRY: Dict[str, Dict[str, Any]] = {
    "T1_STANDARD_SPINE": {
        "id": "T1_STANDARD_SPINE",
        "name": "Central Lounge Spine with Front Porch & Rear Sleeping",
        "description": "Front porch + drawing room | Middle family lounge + stair core + kitchen(s) | Rear bedrooms + attached baths.",
        "applicability": "Standard 5 Marla, 10 Marla, and 1 Kanal plots (frontage 25-40 ft, depth 45-75 ft).",
        "min_frontage_ft": 24.0,
        "max_frontage_ft": 42.0,
        "min_depth_ft": 40.0,
        "max_depth_ft": 80.0,
        "status": TYPOLOGY_SOURCE,
    },
    "T2_SIDE_CORRIDOR_SPINE": {
        "id": "T2_SIDE_CORRIDOR_SPINE",
        "name": "Side Passage Spine with Lateral Living",
        "description": "Side open passage/stair core with lateral room access for narrow urban plots.",
        "applicability": "Narrow frontage plots (frontage < 26 ft, e.g. 20x40, 20x50, 25x45 deep plots).",
        "min_frontage_ft": 18.0,
        "max_frontage_ft": 26.0,
        "min_depth_ft": 40.0,
        "max_depth_ft": 80.0,
        "status": TYPOLOGY_SOURCE,
    },
    "T3_CENTRAL_COURTYARD_OTS": {
        "id": "T3_CENTRAL_COURTYARD_OTS",
        "name": "Central Courtyard / Lightwell OTS Typology",
        "description": "Central open-to-sky courtyard providing perimeter ventilation to deep landlocked rooms.",
        "applicability": "Deep plots (depth / width > 2.0) or designs explicitly requiring traditional courtyard/OTS.",
        "min_frontage_ft": 22.0,
        "max_frontage_ft": 40.0,
        "min_depth_ft": 55.0,
        "max_depth_ft": 100.0,
        "status": TYPOLOGY_SOURCE,
    },
    "T4_FRONT_LIVING_REAR_SLEEPING": {
        "id": "T4_FRONT_LIVING_REAR_SLEEPING",
        "name": "Wide Frontage Lateral Pavilion",
        "description": "Wide frontage dual-wing plan with expansive front living/drawing and rear private suites.",
        "applicability": "Wide plots (frontage >= 42 ft, depth <= 65 ft, e.g. 1 Kanal wide frontage or square plots).",
        "min_frontage_ft": 42.0,
        "max_frontage_ft": 70.0,
        "min_depth_ft": 40.0,
        "max_depth_ft": 70.0,
        "status": TYPOLOGY_SOURCE,
    },
    "T5_CORNER_DUAL_ASPECT": {
        "id": "T5_CORNER_DUAL_ASPECT",
        "name": "Corner Plot Dual Aspect Villa",
        "description": "Dual frontage villa with primary road porch and secondary side garden / side street entry.",
        "applicability": "Corner plots with two road frontages or prominent side open aspect.",
        "min_frontage_ft": 30.0,
        "max_frontage_ft": 60.0,
        "min_depth_ft": 45.0,
        "max_depth_ft": 80.0,
        "status": TYPOLOGY_SOURCE,
    },
}


def select_typology(plot_w: float, plot_l: float, storeys: int = 2,
                    bedrooms: int = 4, cars: int = 2, brief: str = "") -> str:
    """Selects the best residential zoning typology based on plot geometry and requirements.
    Labelled: 'reference-derived, unverified'
    """
    b_lower = (brief or "").lower()
    ratio = plot_l / max(plot_w, 1.0)

    if "courtyard" in b_lower or ("ots" in b_lower and ratio >= 2.0):
        return "T3_CENTRAL_COURTYARD_OTS"
    if "corner" in b_lower:
        return "T5_CORNER_DUAL_ASPECT"
    if plot_w < 26.0:
        return "T2_SIDE_CORRIDOR_SPINE"
    if plot_w >= 42.0 and plot_l <= 65.0:
        return "T4_FRONT_LIVING_REAR_SLEEPING"
    return "T1_STANDARD_SPINE"


# ============================================================================
# C2. DETERMINISTIC TYPOLOGY LAYOUT SOLVER
# ============================================================================
def generate_typology_layout(
    brief: str,
    plot_w: float,
    plot_l: float,
    storeys: int = 2,
    bedrooms: int = 4,
    bathrooms: int = 4,
    cars: int = 2,
    authority: str = "LDA",
    style: str = "modern",
    typology_id: Optional[str] = None,
) -> Dict[str, Any]:
    req = parse_brief(brief, plot_w=plot_w, plot_l=plot_l, floors=storeys, bedrooms=bedrooms, bathrooms=bathrooms)
    
    target_beds = int(req.get("bedrooms_stated") or bedrooms or (2 if storeys == 1 else (3 if plot_w <= 30.0 else 4)))
    target_baths = int(req.get("bathrooms_stated") or bathrooms or target_beds)
    has_porch = not req.get("no_porch", False)
    car_count = 0 if not has_porch else int(req.get("cars") or cars or 1)
    has_drawing = req.get("drawing_room", True)
    has_dirty_k = bool(req.get("dirty_kitchen", False))

    bylaw_ctx = get_bylaw_context(brief, plot_w, plot_l, storeys, authority=authority)
    front_sb = float(bylaw_ctx.front_setback_ft)
    rear_sb = float(bylaw_ctx.rear_setback_ft)
    raw_side_sb = float(bylaw_ctx.side_setback_ft)

    bylaw_rules = getattr(bylaw_ctx, "rules", {}) if hasattr(bylaw_ctx, "rules") else (bylaw_ctx.get("rules", {}) if isinstance(bylaw_ctx, dict) else {})
    r_side = bylaw_rules.get("side_setback_ft")
    cond_text = str(getattr(r_side, "condition", "") or getattr(r_side, "condition_text", "") or "").lower()
    is_one_side = is_one_side_condition(cond_text)

    if raw_side_sb <= 0.1:
        side_sb = 0.0
        both_sides = False
        one_side = False
        side_w = 0.0
    elif is_one_side:
        side_sb = max(3.0, raw_side_sb)
        both_sides = False
        one_side = True
        side_w = side_sb
    else:
        side_sb = max(4.0, raw_side_sb)
        both_sides = True
        one_side = False
        side_w = side_sb

    if both_sides:
        x_min = side_w
        x_max = round(plot_w - side_w, 3)
    elif one_side:
        x_min = 0.0
        x_max = round(plot_w - side_w, 3)
    else:
        x_min = 0.0
        x_max = plot_w

    build_w = round(x_max - x_min, 3)
    y_front = round(front_sb, 3)
    max_build_depth = round(plot_l - rear_sb - y_front, 3)

    covered_depth = min(48.0, max_build_depth)
    if build_w < 26.0 and covered_depth > 44.0:
        covered_depth = min(44.0, max_build_depth)
    
    if max_build_depth <= 38.0:
        d_front = max(13.2, round(covered_depth * 0.38, 1))
        rem_depth = round(covered_depth - d_front, 3)
        d_mid = round(rem_depth * 0.50, 1)
        d_rear = round(rem_depth - d_mid, 3)
    else:
        d_front = max(15.2, round(covered_depth * 0.33, 1))
        rem_depth = round(covered_depth - d_front, 3)
        d_mid = min(16.0, max(14.0, round(rem_depth * 0.50, 1)))
        d_rear = round(covered_depth - d_front - d_mid, 3)

    covered_end_y = round(y_front + covered_depth, 3)
    actual_rear_sb = round(plot_l - covered_end_y, 3)

    y_mid_start = round(y_front + d_front, 3)
    y_rear_start = round(y_mid_start + d_mid, 3)

    # Stair sizing
    if build_w >= 55.0:
        stair_w = 8.5
        stair_l = 15.0
    elif build_w <= 26.0:
        stair_w = 7.0
        stair_l = min(16.0, d_mid)
    elif build_w <= 32.0:
        stair_w = 7.5
        stair_l = min(16.0, d_mid)
    else:
        stair_w = 8.0
        stair_l = min(16.0, d_mid)

    stair_x = round(x_max - stair_w, 3)
    stair_y = y_mid_start

    has_stair_store = (d_mid - stair_l) >= 2.0
    stair_store_l = round(d_mid - stair_l, 3) if has_stair_store else 0.0
    if not has_stair_store:
        # If stair length was adjusted, keep within 140 sq ft max area limit
        max_allowed_stair_l = round(139.0 / stair_w, 1)
        stair_l = min(d_mid, max_allowed_stair_l)

    # Service & Lounge allocation
    if build_w >= 55.0:
        service_w = 13.5
    elif build_w < 26.0:
        service_w = 6.0
    else:
        service_w = min(9.5, max(7.0, round(build_w * 0.20, 1)))

    lounge_x = round(x_min + service_w, 3)
    lounge_w = round(stair_x - lounge_x, 3)

    if has_dirty_k and d_mid >= 14.0:
        kit_l = round(d_mid * 0.45, 1)
        dirty_l = round(d_mid * 0.30, 1)
        ots_l = round(d_mid - kit_l - dirty_l, 3)
    else:
        kit_l = round(min(10.5, max(6.5, d_mid * 0.65)), 1)
        ots_l = round(d_mid - kit_l, 3)
        dirty_l = 0.0

    # Front band
    if has_porch:
        porch_w = min(18.0, max(10.0, round(service_w + 4.5, 1)))
        porch_x = x_min
        rem_f_w = round(build_w - porch_w, 3)
    else:
        porch_w = 0.0
        porch_x = x_min
        rem_f_w = build_w

    has_dining = rem_f_w >= 24.0
    if has_dining:
        drawing_w = round(rem_f_w * 0.58, 1)
        dining_w = round(rem_f_w - drawing_w, 3)
        drawing_x = round(x_min + porch_w, 3)
        dining_x = round(drawing_x + drawing_w, 3)
    else:
        drawing_w = rem_f_w
        drawing_x = round(x_min + porch_w, 3)
        dining_w = 0.0
        dining_x = 0.0

    # Ground floor bedroom count:
    # 2 bedrooms in rear ONLY if build_w >= 39.0
    is_single_storey = (storeys == 1)
    if is_single_storey:
        gf_beds = 1 if build_w < 39.0 else target_beds
    elif storeys == 3:
        gf_beds = 1
    elif build_w < 39.0:
        gf_beds = 1
    else:
        gf_beds = 2

    min_bed1_w = round(service_w + 4.5, 3)
    min_bed2_w = round(stair_w + 4.5, 3)

    # Rear band layout
    if gf_beds <= 1:
        # 1 Master suite in rear
        bed1_w = min(18.0, max(min_bed1_w, round(build_w * 0.52, 1)))
        bath_w = min(6.0, max(5.0, round((build_w - bed1_w) * 0.45, 1)))
        ots_w = round(build_w - bed1_w - bath_w, 3)

        bath_l = round(min(8.5, max(6.0, d_rear * 0.50)), 1)
        dress_l = round(d_rear - bath_l, 3)
        if is_single_storey and dress_l < 5.0:
            dress_l = 5.0
            bath_l = round(d_rear - dress_l, 3)
    else:
        # 2 Bedrooms in rear: Bed 1 | Bath 1 | OTS | Bath 2 | Bed 2
        bath_w = 5.0 if build_w < 44.0 else 5.5
        ots_w_target = max(4.8, round(build_w * 0.12, 1))
        avail_for_beds = round(build_w - 2 * bath_w - ots_w_target, 3)
        
        bed1_w = min(17.0, max(min_bed1_w, round(avail_for_beds / 2.0, 3)))
        bed2_w = min(17.0, max(min_bed2_w, round(avail_for_beds - bed1_w, 3)))
        ots_w = round(build_w - bed1_w - bed2_w - 2 * bath_w, 3)
        if ots_w < 4.5:
            ots_w = 4.5
            avail_for_beds = round(build_w - 2 * bath_w - ots_w, 3)
            bed1_w = round(avail_for_beds / 2.0, 3)
            bed2_w = round(avail_for_beds - bed1_w, 3)

        bath1_x = round(x_min + bed1_w, 3)
        ots_x = round(bath1_x + bath_w, 3)
        bath2_x = round(ots_x + ots_w, 3)
        bed2_x = round(bath2_x + bath_w, 3)

        bath_l = round(min(8.5, max(6.5, d_rear * 0.50)), 1)
        dress_l = round(d_rear - bath_l, 3)

    # --- GROUND FLOOR ---
    gf_rooms: List[Dict[str, Any]] = [
        {"id": "gf_front_lawn", "name": "FRONT LAWN", "category": "outdoor",
         "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 0},
    ]
    if both_sides:
        gf_rooms.append(
            {"id": "gf_side_passage_left", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
             "x_ft": 0.0, "y_ft": y_front, "w_ft": side_w, "l_ft": covered_depth, "level": 0}
        )
    if both_sides or one_side:
        gf_rooms.append(
            {"id": "gf_side_passage_right", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
             "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": covered_depth, "level": 0}
        )

    if has_porch:
        gf_rooms.append(
            {"id": "gf_car_porch", "name": "CAR PORCH", "category": "porch",
             "x_ft": porch_x, "y_ft": y_front, "w_ft": porch_w, "l_ft": d_front, "level": 0, "gate": True,
             "door": {"wall": "north", "offset_ft": round(porch_w / 2.0, 2), "width_ft": 3.5, "swing": "out"}}
        )

    door_host = "gf_car_porch" if has_porch else "gf_front_lawn"

    if is_single_storey and target_beds >= 2 and build_w < 39.0:
        # On single-storey narrow house: if drawing_w >= 22.0, split into drawing room + bed 2
        # Otherwise bed 2 takes full drawing_w
        if drawing_w >= 21.0:
            bed2_w_act = 12.0
            drawing_w_act = round(drawing_w - bed2_w_act, 3)
            gf_rooms.append(
                {"id": "gf_drawing_room", "name": "DRAWING ROOM", "category": "drawing",
                 "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w_act, "l_ft": d_front, "level": 0,
                 "door_from": door_host, "door": {"wall": "west" if has_porch else "south", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}}
            )
            gf_rooms.append(
                {"id": "gf_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
                 "x_ft": round(drawing_x + drawing_w_act, 3), "y_ft": y_front, "w_ft": bed2_w_act, "l_ft": d_front, "level": 0,
                 "door_from": "gf_tv_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}}
            )
        else:
            gf_rooms.append(
                {"id": "gf_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
                 "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": d_front, "level": 0,
                 "door_from": door_host, "door": {"wall": "west" if has_porch else "south", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}}
            )
    elif has_drawing and drawing_w >= 9.0:
        gf_rooms.append(
            {"id": "gf_drawing_room", "name": "DRAWING ROOM", "category": "drawing",
             "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": d_front, "level": 0,
             "door_from": door_host, "door": {"wall": "west" if has_porch else "south", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}}
        )
        if has_dining:
            gf_rooms.append(
                {"id": "gf_dining_room", "name": "DINING ROOM", "category": "dining",
                 "x_ft": dining_x, "y_ft": y_front, "w_ft": dining_w, "l_ft": d_front, "level": 0,
                 "door_from": "gf_drawing_room", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}}
            )

    # Middle band
    gf_rooms.append(
        {"id": "gf_kitchen", "name": "KITCHEN", "category": "kitchen",
         "x_ft": x_min, "y_ft": y_mid_start, "w_ft": service_w, "l_ft": kit_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}}
    )
    if has_dirty_k and dirty_l > 0:
        gf_rooms.append(
            {"id": "gf_dirty_kitchen", "name": "DIRTY KITCHEN", "category": "kitchen",
             "x_ft": x_min, "y_ft": round(y_mid_start + kit_l, 3), "w_ft": service_w, "l_ft": dirty_l, "level": 0,
             "door_from": "gf_kitchen", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 2.8, "swing": "in"}}
        )
        gf_rooms.append(
            {"id": "gf_ots", "name": "OTS", "category": "ots",
             "x_ft": x_min, "y_ft": round(y_mid_start + kit_l + dirty_l, 3), "w_ft": service_w, "l_ft": ots_l, "level": 0}
        )
    else:
        gf_rooms.append(
            {"id": "gf_ots", "name": "OTS", "category": "ots",
             "x_ft": x_min, "y_ft": round(y_mid_start + kit_l, 3), "w_ft": service_w, "l_ft": ots_l, "level": 0}
        )

    door_host_lounge = "gf_car_porch" if has_porch else "gf_front_lawn"
    gf_rooms.extend([
        {"id": "gf_tv_lounge", "name": "TV LOUNGE", "category": "lounge",
         "x_ft": lounge_x, "y_ft": y_mid_start, "w_ft": lounge_w, "l_ft": d_mid, "level": 0,
         "door_from": door_host_lounge, "door": {"wall": "south", "offset_ft": 0.5, "width_ft": 3.5, "swing": "in"}},
        {"id": "gf_stair", "name": "STAIRWELL", "category": "stair",
         "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
    ])
    if has_stair_store:
        gf_rooms.append(
            {"id": "gf_store", "name": "STORE", "category": "store",
             "x_ft": stair_x, "y_ft": round(stair_y + stair_l, 3), "w_ft": stair_w, "l_ft": stair_store_l, "level": 0,
             "door_from": "gf_tv_lounge", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}}
        )

    # Rear band
    if gf_beds <= 1:
        if is_single_storey and target_beds >= 2 and build_w < 39.0:
            # On single storey: Bath 1 from lounge (for bed 2 / guests), Bath 2 attached to Bed 1
            gf_rooms.extend([
                {"id": "gf_bedroom_1", "name": "BEDROOM 1", "category": "bedroom",
                 "x_ft": x_min, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 0,
                 "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": round(service_w + 0.8, 2), "width_ft": 3.0, "swing": "in"}},
                {"id": "gf_bath_1", "name": "BATH 1", "category": "bath",
                 "x_ft": round(x_min + bed1_w, 3), "y_ft": y_rear_start, "w_ft": bath_w, "l_ft": bath_l, "level": 0,
                 "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                {"id": "gf_bath_2", "name": "BATH 2", "category": "bath",
                 "x_ft": round(x_min + bed1_w, 3), "y_ft": round(y_rear_start + bath_l, 3), "w_ft": bath_w, "l_ft": dress_l, "level": 0,
                 "door_from": "gf_bedroom_1", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                {"id": "gf_ots_rear", "name": "OTS", "category": "ots",
                 "x_ft": round(x_min + bed1_w + bath_w, 3), "y_ft": y_rear_start, "w_ft": ots_w, "l_ft": d_rear, "level": 0},
            ])
        else:
            gf_rooms.extend([
                {"id": "gf_bedroom_1", "name": "BEDROOM 1", "category": "bedroom",
                 "x_ft": x_min, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 0,
                 "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": round(service_w + 0.8, 2), "width_ft": 3.0, "swing": "in"}},
                {"id": "gf_bath_1", "name": "BATH 1", "category": "bath",
                 "x_ft": round(x_min + bed1_w, 3), "y_ft": y_rear_start, "w_ft": bath_w, "l_ft": bath_l, "level": 0,
                 "door_from": "gf_bedroom_1", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                {"id": "gf_dressing", "name": "DRESSING", "category": "dressing",
                 "x_ft": round(x_min + bed1_w, 3), "y_ft": round(y_rear_start + bath_l, 3), "w_ft": bath_w, "l_ft": dress_l, "level": 0,
                 "door_from": "gf_bedroom_1", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                {"id": "gf_ots_rear", "name": "OTS", "category": "ots",
                 "x_ft": round(x_min + bed1_w + bath_w, 3), "y_ft": y_rear_start, "w_ft": ots_w, "l_ft": d_rear, "level": 0},
            ])
    else:
        gf_rooms.extend([
            {"id": "gf_bedroom_1", "name": "BEDROOM 1", "category": "bedroom",
             "x_ft": x_min, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 0,
             "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": round(service_w + 0.8, 2), "width_ft": 3.0, "swing": "in"}},
            {"id": "gf_bath_1", "name": "BATH 1", "category": "bath",
             "x_ft": bath1_x, "y_ft": y_rear_start, "w_ft": bath_w, "l_ft": bath_l, "level": 0,
             "door_from": "gf_bedroom_1", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
            {"id": "gf_dressing_1", "name": "DRESSING", "category": "dressing",
             "x_ft": bath1_x, "y_ft": round(y_rear_start + bath_l, 3), "w_ft": bath_w, "l_ft": dress_l, "level": 0,
             "door_from": "gf_bedroom_1", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
            {"id": "gf_ots_rear", "name": "OTS", "category": "ots",
             "x_ft": ots_x, "y_ft": y_rear_start, "w_ft": ots_w, "l_ft": d_rear, "level": 0},
            {"id": "gf_bath_2", "name": "BATH 2", "category": "bath",
             "x_ft": bath2_x, "y_ft": y_rear_start, "w_ft": bath_w, "l_ft": bath_l, "level": 0,
             "door_from": "gf_bedroom_2", "door": {"wall": "east", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
            {"id": "gf_dressing_2", "name": "DRESSING", "category": "dressing",
             "x_ft": bath2_x, "y_ft": round(y_rear_start + bath_l, 3), "w_ft": bath_w, "l_ft": dress_l, "level": 0,
             "door_from": "gf_bedroom_2", "door": {"wall": "east", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
            {"id": "gf_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
             "x_ft": bed2_x, "y_ft": y_rear_start, "w_ft": bed2_w, "l_ft": d_rear, "level": 0,
             "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": 0.5, "width_ft": 3.0, "swing": "in"}},
        ])

    gf_rooms.append(
        {"id": "gf_rear_lawn", "name": "REAR LAWN", "category": "outdoor",
         "x_ft": 0.0, "y_ft": covered_end_y, "w_ft": plot_w, "l_ft": actual_rear_sb, "level": 0}
    )
    floors = [{"level": 0, "label": "GROUND FLOOR", "rooms": gf_rooms}]

    # --- FIRST FLOOR ---
    if storeys >= 2:
        ff_rooms: List[Dict[str, Any]] = [
            {"id": "ff_open_front", "name": "OPEN", "category": "outdoor", "type": "open",
             "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 1},
        ]
        if both_sides:
            ff_rooms.append(
                {"id": "ff_side_passage_left", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": 0.0, "y_ft": y_front, "w_ft": side_w, "l_ft": covered_depth, "level": 1}
            )
        if both_sides or one_side:
            ff_rooms.append(
                {"id": "ff_side_passage_right", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": covered_depth, "level": 1}
            )

        balcony_l = 5.0
        bed3_l = round(d_front - balcony_l, 3)
        bed3_w = porch_w

        # Bedroom 3 over porch
        ff_rooms.extend([
            {"id": "ff_front_balcony", "name": "FRONT BALCONY", "category": "outdoor",
             "x_ft": porch_x, "y_ft": y_front, "w_ft": bed3_w, "l_ft": balcony_l, "level": 1,
             "door_from": "ff_bedroom_3", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "ff_bedroom_3", "name": "BEDROOM 3", "category": "bedroom",
             "x_ft": porch_x, "y_ft": round(y_front + balcony_l, 3), "w_ft": bed3_w, "l_ft": bed3_l, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        ])

        # On 2-storey when gf_beds == 1 and target_beds == 4 (e.g. 12M or 10M villa):
        has_bed2_over_drawing = (gf_beds == 1 and target_beds == 4 and drawing_w >= 14.0)

        if has_bed2_over_drawing:
            bath_w_f = 5.0
            if drawing_w >= 19.0:
                bath2_w_f = 5.0
                bed2_w_f = min(15.0, round(drawing_w - bath_w_f - bath2_w_f, 3))
                ff_terrace_side_w = round(drawing_w - bath_w_f - bath2_w_f - bed2_w_f, 3)

                ff_rooms.extend([
                    {"id": "ff_front_terrace", "name": "FRONT TERRACE", "category": "outdoor",
                     "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": balcony_l, "level": 1},
                    {"id": "ff_bath_3", "name": "BATH 3", "category": "bath",
                     "x_ft": drawing_x, "y_ft": round(y_front + balcony_l, 3), "w_ft": bath_w_f, "l_ft": bed3_l, "level": 1,
                     "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
                     "x_ft": round(drawing_x + bath_w_f, 3), "y_ft": round(y_front + balcony_l, 3), "w_ft": bed2_w_f, "l_ft": bed3_l, "level": 1,
                     "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
                    {"id": "ff_bath_2", "name": "BATH 2", "category": "bath",
                     "x_ft": round(drawing_x + bath_w_f + bed2_w_f, 3), "y_ft": round(y_front + balcony_l, 3), "w_ft": bath2_w_f, "l_ft": bed3_l, "level": 1,
                     "door_from": "ff_bedroom_2", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
                ])
                if ff_terrace_side_w > 0.5:
                    ff_rooms.append({
                        "id": "ff_terrace_side", "name": "FRONT TERRACE", "category": "outdoor",
                        "x_ft": round(drawing_x + bath_w_f + bed2_w_f + bath2_w_f, 3), "y_ft": round(y_front + balcony_l, 3),
                        "w_ft": ff_terrace_side_w, "l_ft": bed3_l, "level": 1
                    })
            else:
                bed2_w_f = round(drawing_w - bath_w_f, 3)
                ff_rooms.extend([
                    {"id": "ff_front_terrace", "name": "FRONT TERRACE", "category": "outdoor",
                     "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": balcony_l, "level": 1},
                    {"id": "ff_bath_3", "name": "BATH 3", "category": "bath",
                     "x_ft": drawing_x, "y_ft": round(y_front + balcony_l, 3), "w_ft": bath_w_f, "l_ft": bed3_l, "level": 1,
                     "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
                     "x_ft": round(drawing_x + bath_w_f, 3), "y_ft": round(y_front + balcony_l, 3), "w_ft": bed2_w_f, "l_ft": bed3_l, "level": 1,
                     "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
                ])
        elif drawing_w >= 8.0:
            bath3_w = min(6.5, max(4.5, round(drawing_w * 0.45, 1)))
            dress3_w = min(5.5, max(4.0, round((drawing_w - bath3_w) * 0.70, 1))) if drawing_w >= 12.0 else 0.0
            ff_front_terrace_w = round(drawing_w - bath3_w - dress3_w, 3)

            if dress3_w > 0:
                ff_rooms.extend([
                    {"id": "ff_dressing", "name": "DRESSING", "category": "dressing",
                     "x_ft": drawing_x, "y_ft": round(y_front + balcony_l, 3), "w_ft": dress3_w, "l_ft": bed3_l, "level": 1,
                     "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_bath_3", "name": "BATH 3", "category": "bath",
                     "x_ft": round(drawing_x + dress3_w, 3), "y_ft": round(y_front + balcony_l, 3), "w_ft": bath3_w, "l_ft": bed3_l, "level": 1,
                     "door_from": "ff_dressing", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_front_terrace", "name": "FRONT TERRACE", "category": "outdoor",
                     "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": balcony_l, "level": 1,
                     "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
                ])
                if ff_front_terrace_w > 0.5:
                    ff_rooms.append({
                        "id": "ff_terrace_side", "name": "FRONT TERRACE", "category": "outdoor",
                        "x_ft": round(drawing_x + dress3_w + bath3_w, 3), "y_ft": round(y_front + balcony_l, 3),
                        "w_ft": ff_front_terrace_w, "l_ft": bed3_l, "level": 1
                    })
            else:
                ff_rooms.extend([
                    {"id": "ff_bath_3", "name": "BATH 3", "category": "bath",
                     "x_ft": drawing_x, "y_ft": round(y_front + balcony_l, 3), "w_ft": bath3_w, "l_ft": bed3_l, "level": 1,
                     "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_front_terrace", "name": "FRONT TERRACE", "category": "outdoor",
                     "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": balcony_l, "level": 1,
                     "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
                ])
                if ff_front_terrace_w > 0.5:
                    ff_rooms.append({
                        "id": "ff_terrace_side", "name": "FRONT TERRACE", "category": "outdoor",
                        "x_ft": round(drawing_x + bath3_w, 3), "y_ft": round(y_front + balcony_l, 3),
                        "w_ft": ff_front_terrace_w, "l_ft": bed3_l, "level": 1
                    })
        else:
            ff_rooms.append(
                {"id": "ff_front_terrace", "name": "FRONT TERRACE", "category": "outdoor",
                 "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": d_front, "level": 1,
                 "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}}
            )

        if has_dining:
            ff_rooms.append(
                {"id": "ff_terrace_dining", "name": "FRONT TERRACE", "category": "outdoor",
                 "x_ft": dining_x, "y_ft": y_front, "w_ft": dining_w, "l_ft": d_front, "level": 1}
            )

        # Middle band upper
        ff_rooms.extend([
            {"id": "ff_study_room", "name": "STUDY ROOM", "category": "study",
             "x_ft": x_min, "y_ft": y_mid_start, "w_ft": service_w, "l_ft": kit_l, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_ots", "name": "OTS", "category": "ots",
             "x_ft": x_min, "y_ft": round(y_mid_start + kit_l, 3), "w_ft": service_w, "l_ft": ots_l, "level": 1},
            {"id": "ff_upper_lounge", "name": "UPPER LOUNGE", "category": "lounge",
             "x_ft": lounge_x, "y_ft": y_mid_start, "w_ft": lounge_w, "l_ft": d_mid, "level": 1,
             "door_from": "ff_stair"},
            {"id": "ff_stair", "name": "STAIRWELL", "category": "stair",
             "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        ])
        if has_stair_store:
            ff_rooms.append(
                {"id": "ff_store", "name": "STORE", "category": "store",
                 "x_ft": stair_x, "y_ft": round(stair_y + stair_l, 3), "w_ft": stair_w, "l_ft": stair_store_l, "level": 1,
                 "door_from": "ff_upper_lounge", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}}
            )

        # Rear band upper
        if gf_beds <= 1:
            bed_id_rear = "ff_bedroom_2" if (target_beds == 3 or has_bed2_over_drawing) else "ff_bedroom_4"
            if has_bed2_over_drawing:
                bed_id_rear = "ff_bedroom_4"
                bath_id_rear = "ff_bath_4"
            else:
                bath_id_rear = "ff_bath_2" if target_beds == 3 else "ff_bath_4"

            ff_rooms.extend([
                {"id": bed_id_rear, "name": f"BEDROOM {bed_id_rear[-1]}", "category": "bedroom",
                 "x_ft": x_min, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 1,
                 "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": round(service_w + 0.8, 2), "width_ft": 3.0, "swing": "in"}},
                {"id": bath_id_rear, "name": f"BATH {bath_id_rear[-1]}", "category": "bath",
                 "x_ft": round(x_min + bed1_w, 3), "y_ft": y_rear_start, "w_ft": bath_w, "l_ft": bath_l, "level": 1,
                 "door_from": bed_id_rear, "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                {"id": "ff_dressing", "name": "DRESSING", "category": "dressing",
                 "x_ft": round(x_min + bed1_w, 3), "y_ft": round(y_rear_start + bath_l, 3), "w_ft": bath_w, "l_ft": dress_l, "level": 1,
                 "door_from": bed_id_rear, "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                {"id": "ff_ots_rear", "name": "OTS", "category": "ots",
                 "x_ft": round(x_min + bed1_w + bath_w, 3), "y_ft": y_rear_start, "w_ft": ots_w, "l_ft": d_rear, "level": 1},
            ])
        else:
            if target_beds == 4:
                # 4 beds total: GF has Bed 1 & Bed 2. FF has Bed 3 (front) and Bed 4 (rear left).
                ff_rooms.extend([
                    {"id": "ff_bedroom_4", "name": "BEDROOM 4", "category": "bedroom",
                     "x_ft": x_min, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 1,
                     "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": round(service_w + 0.8, 2), "width_ft": 3.0, "swing": "in"}},
                    {"id": "ff_bath_4", "name": "BATH 4", "category": "bath",
                     "x_ft": bath1_x, "y_ft": y_rear_start, "w_ft": bath_w, "l_ft": bath_l, "level": 1,
                     "door_from": "ff_bedroom_4", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_dressing_1", "name": "DRESSING", "category": "dressing",
                     "x_ft": bath1_x, "y_ft": round(y_rear_start + bath_l, 3), "w_ft": bath_w, "l_ft": dress_l, "level": 1,
                     "door_from": "ff_bedroom_4", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_ots_rear", "name": "OTS", "category": "ots",
                     "x_ft": ots_x, "y_ft": y_rear_start, "w_ft": ots_w, "l_ft": d_rear, "level": 1},
                    {"id": "ff_rear_open_right", "name": "OPEN", "category": "outdoor", "type": "open",
                     "x_ft": bath2_x, "y_ft": y_rear_start, "w_ft": round(bath_w + bed2_w, 3), "l_ft": d_rear, "level": 1},
                ])
            else:
                ff_rooms.extend([
                    {"id": "ff_bedroom_4", "name": "BEDROOM 4", "category": "bedroom",
                     "x_ft": x_min, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 1,
                     "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": round(service_w + 0.8, 2), "width_ft": 3.0, "swing": "in"}},
                    {"id": "ff_bath_4", "name": "BATH 4", "category": "bath",
                     "x_ft": bath1_x, "y_ft": y_rear_start, "w_ft": bath_w, "l_ft": bath_l, "level": 1,
                     "door_from": "ff_bedroom_4", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_dressing_1", "name": "DRESSING", "category": "dressing",
                     "x_ft": bath1_x, "y_ft": round(y_rear_start + bath_l, 3), "w_ft": bath_w, "l_ft": dress_l, "level": 1,
                     "door_from": "ff_bedroom_4", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_ots_rear", "name": "OTS", "category": "ots",
                     "x_ft": ots_x, "y_ft": y_rear_start, "w_ft": ots_w, "l_ft": d_rear, "level": 1},
                    {"id": "ff_bath_5", "name": "BATH 5", "category": "bath",
                     "x_ft": bath2_x, "y_ft": y_rear_start, "w_ft": bath_w, "l_ft": bath_l, "level": 1,
                     "door_from": "ff_bedroom_5", "door": {"wall": "east", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_dressing_2", "name": "DRESSING", "category": "dressing",
                     "x_ft": bath2_x, "y_ft": round(y_rear_start + bath_l, 3), "w_ft": bath_w, "l_ft": dress_l, "level": 1,
                     "door_from": "ff_bedroom_5", "door": {"wall": "east", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                    {"id": "ff_bedroom_5", "name": "BEDROOM 5", "category": "bedroom",
                     "x_ft": bed2_x, "y_ft": y_rear_start, "w_ft": bed2_w, "l_ft": d_rear, "level": 1,
                     "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": 0.5, "width_ft": 3.0, "swing": "in"}},
                ])

        ff_rooms.append(
            {"id": "ff_rear_open", "name": "REAR OPEN", "category": "outdoor", "type": "open",
             "x_ft": 0.0, "y_ft": covered_end_y, "w_ft": plot_w, "l_ft": actual_rear_sb, "level": 1}
        )
        floors.append({"level": 1, "label": "FIRST FLOOR", "rooms": ff_rooms})

    # --- SECOND FLOOR (if storeys >= 3) ---
    if storeys >= 3:
        sf_rooms = copy.deepcopy(ff_rooms)
        for r in sf_rooms:
            r["id"] = r["id"].replace("ff_", "sf_")
            r["level"] = 2
            if "door_from" in r:
                r["door_from"] = r["door_from"].replace("ff_", "sf_")
            if r.get("category") == "outdoor":
                r["type"] = "open"
                if any(k in str(r.get("name", "")).upper() for k in ("TERRACE", "BALCONY")):
                    r["name"] = "OPEN"
        floors.append({"level": 2, "label": "SECOND FLOOR", "rooms": sf_rooms})

    # --- ROOF MUMTY ---
    if storeys >= 2:
        roof_lvl = storeys
        rf_rooms: List[Dict[str, Any]] = [
            {"id": "rf_open_front", "name": "OPEN", "category": "outdoor", "type": "open",
             "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": roof_lvl},
        ]
        if both_sides:
            rf_rooms.append(
                {"id": "rf_side_passage_left", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": 0.0, "y_ft": y_front, "w_ft": side_w, "l_ft": covered_depth, "level": roof_lvl}
            )
        if both_sides or one_side:
            rf_rooms.append(
                {"id": "rf_side_passage_right", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": covered_depth, "level": roof_lvl}
            )

        rf_rooms.extend([
            {"id": "rf_roof_open_front", "name": "ROOF OPEN", "category": "outdoor", "type": "open",
             "x_ft": x_min, "y_ft": y_front, "w_ft": build_w, "l_ft": d_front, "level": roof_lvl},
            {"id": "rf_stair_mumty", "name": "STAIR MUMTY", "category": "stair",
             "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": roof_lvl},
            {"id": "rf_ots", "name": "OTS", "category": "ots",
             "x_ft": x_min, "y_ft": round(y_mid_start + kit_l, 3) if not (has_dirty_k and dirty_l > 0) else round(y_mid_start + kit_l + dirty_l, 3),
             "w_ft": service_w, "l_ft": ots_l, "level": roof_lvl},
        ])

        rf_rooms.append(
            {"id": "rf_roof_service_mid", "name": "ROOF OPEN", "category": "outdoor", "type": "open",
             "x_ft": x_min, "y_ft": y_mid_start, "w_ft": service_w, "l_ft": round(d_mid - ots_l, 3), "level": roof_lvl}
        )
        rf_rooms.append(
            {"id": "rf_roof_open_mid", "name": "ROOF OPEN", "category": "outdoor", "type": "open",
             "x_ft": round(x_min + service_w, 3), "y_ft": y_mid_start,
             "w_ft": round(stair_x - x_min - service_w, 3), "l_ft": d_mid, "level": roof_lvl,
             "door_from": "rf_stair_mumty", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}}
        )

        if has_stair_store:
            rf_rooms.append(
                {"id": "rf_store", "name": "STORE", "category": "store",
                 "x_ft": stair_x, "y_ft": round(stair_y + stair_l, 3), "w_ft": stair_w, "l_ft": stair_store_l, "level": roof_lvl,
                 "door_from": "rf_roof_open_mid", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}}
            )

        rf_rooms.extend([
            {"id": "rf_roof_open_rear", "name": "ROOF OPEN", "category": "outdoor", "type": "open",
             "x_ft": x_min, "y_ft": y_rear_start, "w_ft": build_w, "l_ft": d_rear, "level": roof_lvl},
            {"id": "rf_rear_open", "name": "REAR OPEN", "category": "outdoor", "type": "open",
             "x_ft": 0.0, "y_ft": covered_end_y, "w_ft": plot_w, "l_ft": actual_rear_sb, "level": roof_lvl},
        ])
        floors.append({"level": roof_lvl, "label": "ROOF MUMTY", "rooms": rf_rooms})

    raw_layout = {
        "project_title": f"{int(plot_w)}' x {int(plot_l)}' - Parametric Typology",
        "plot_width_ft": plot_w,
        "plot_length_ft": plot_l,
        "storeys": storeys,
        "front_setback_ft": front_sb,
        "rear_setback_ft": rear_sb,
        "side_setback_ft": side_sb,
        "authority": authority,
        "style": style,
        "typology_id": typology_id or "parametric_universal",
        "brief": brief,
        "design_rationale": f"Parametric universal typology for {plot_w}x{plot_l} plot under {authority} bylaws ({storeys} storeys).",
        "floors": floors,
        "source": TYPOLOGY_SOURCE,
    }

    layout_with_analysis = analyse_layout(
        raw_layout,
        plot_w=plot_w,
        plot_l=plot_l,
        front_sb=front_sb,
        rear_sb=rear_sb,
        side_sb=side_sb,
        bedrooms=target_beds,
        bathrooms=target_baths,
        bylaw_context=bylaw_ctx,
    )

    return layout_with_analysis


# ============================================================================
# HELPER: 5 MARLA TYPOLOGY BUILDER
# ============================================================================
def _build_5m_layout(
    plot_w: float, plot_l: float, y_front: float, y_rear: float, build_depth: float,
    storeys: int, target_beds: int, cars: int, rear_sb: float
) -> List[Dict[str, Any]]:
    d_front = 15.0
    d_mid = 11.5
    d_rear = round(build_depth - d_front - d_mid, 3)

    y_mid_start = round(y_front + d_front, 3)
    y_rear_start = round(y_mid_start + d_mid, 3)

    porch_w = 11.0
    drawing_w = round(plot_w - porch_w, 3)  # 14.0 ft

    kit_w = 7.5
    stair_w = 7.5
    lounge_w = round(plot_w - kit_w - stair_w, 3)  # 10.0 ft
    stair_l = d_mid

    kit_l = 7.5
    kit_ots_l = round(d_mid - kit_l, 3)  # 4.0 ft

    bed1_w = 14.0
    bath1_w = 5.5
    rear_ots_w = round(plot_w - bed1_w - bath1_w, 3)  # 5.5 ft

    gf_rooms: List[Dict[str, Any]] = [
        {"id": "gf_front_lawn", "name": "FRONT LAWN", "category": "outdoor",
         "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 0},
        {"id": "gf_car_porch", "name": "CAR PORCH", "category": "porch",
         "x_ft": 0.0, "y_ft": y_front, "w_ft": porch_w, "l_ft": d_front, "level": 0, "gate": True,
         "door": {"wall": "north", "offset_ft": 5.5, "width_ft": 3.5, "swing": "out"}},
    ]

    if storeys == 1:
        gf_rooms.extend([
            {"id": "gf_ots_front", "name": "OTS", "category": "ots",
             "x_ft": porch_w, "y_ft": y_front, "w_ft": 8.0, "l_ft": 4.5, "level": 0},
            {"id": "gf_bath_2", "name": "BATH 2", "category": "bath",
             "x_ft": round(porch_w + 8.0, 3), "y_ft": y_front, "w_ft": 6.0, "l_ft": 4.5, "level": 0,
             "door_from": "gf_bedroom_2", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
            {"id": "gf_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
             "x_ft": porch_w, "y_ft": round(y_front + 4.5, 3), "w_ft": drawing_w, "l_ft": 10.5, "level": 0,
             "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        ])
    else:
        gf_rooms.append(
            {"id": "gf_drawing_room", "name": "DRAWING ROOM", "category": "drawing",
             "x_ft": porch_w, "y_ft": y_front, "w_ft": drawing_w, "l_ft": d_front, "level": 0,
             "door_from": "gf_car_porch", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}}
        )

    gf_rooms.extend([
        {"id": "gf_kitchen", "name": "KITCHEN", "category": "kitchen",
         "x_ft": 0.0, "y_ft": y_mid_start, "w_ft": kit_w, "l_ft": kit_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_ots_kit", "name": "OTS", "category": "ots",
         "x_ft": 0.0, "y_ft": round(y_mid_start + kit_l, 3), "w_ft": kit_w, "l_ft": kit_ots_l, "level": 0},
        {"id": "gf_tv_lounge", "name": "TV LOUNGE", "category": "lounge",
         "x_ft": kit_w, "y_ft": y_mid_start, "w_ft": lounge_w, "l_ft": d_mid, "level": 0,
         "door_from": "gf_car_porch", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 3.5, "swing": "in"}},
        {"id": "gf_stair", "name": "STAIRWELL", "category": "stair",
         "x_ft": round(plot_w - stair_w, 3), "y_ft": y_mid_start, "w_ft": stair_w, "l_ft": stair_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_bedroom_1", "name": "BEDROOM 1", "category": "bedroom",
         "x_ft": 0.0, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": 2.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_bath_1", "name": "BATH 1", "category": "bath",
         "x_ft": bed1_w, "y_ft": y_rear_start, "w_ft": bath1_w, "l_ft": d_rear, "level": 0,
         "door_from": "gf_bedroom_1", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
        {"id": "gf_ots_rear", "name": "OTS", "category": "ots",
         "x_ft": round(bed1_w + bath1_w, 3), "y_ft": y_rear_start, "w_ft": rear_ots_w, "l_ft": d_rear, "level": 0},
        {"id": "gf_rear_lawn", "name": "REAR LAWN", "category": "outdoor",
         "x_ft": 0.0, "y_ft": y_rear, "w_ft": plot_w, "l_ft": rear_sb, "level": 0},
    ])

    floors = [{"level": 0, "label": "GROUND FLOOR", "rooms": gf_rooms}]

    if storeys >= 2:
        ff_rooms: List[Dict[str, Any]] = [
            {"id": "ff_open_front", "name": "OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 1},
            {"id": "ff_front_balcony", "name": "FRONT BALCONY", "category": "outdoor",
             "x_ft": 0.0, "y_ft": y_front, "w_ft": porch_w, "l_ft": round(d_front - 8.0, 3), "level": 1,
             "door_from": "ff_bedroom_2", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "ff_bath_2", "name": "BATH 2", "category": "bath",
             "x_ft": 0.0, "y_ft": round(y_front + d_front - 8.0, 3), "w_ft": 6.0, "l_ft": 8.0, "level": 1,
             "door_from": "ff_dressing", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
            {"id": "ff_dressing", "name": "DRESSING", "category": "dressing",
             "x_ft": 6.0, "y_ft": round(y_front + d_front - 8.0, 3), "w_ft": 5.0, "l_ft": 8.0, "level": 1,
             "door_from": "ff_bedroom_2", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
            {"id": "ff_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
             "x_ft": porch_w, "y_ft": y_front, "w_ft": drawing_w, "l_ft": d_front, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_study_room", "name": "STUDY ROOM", "category": "study",
             "x_ft": 0.0, "y_ft": y_mid_start, "w_ft": kit_w, "l_ft": kit_l, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_ots_kit", "name": "OTS", "category": "ots",
             "x_ft": 0.0, "y_ft": round(y_mid_start + kit_l, 3), "w_ft": kit_w, "l_ft": kit_ots_l, "level": 1},
            {"id": "ff_upper_lounge", "name": "UPPER LOUNGE", "category": "lounge",
             "x_ft": kit_w, "y_ft": y_mid_start, "w_ft": lounge_w, "l_ft": d_mid, "level": 1,
             "door_from": "ff_stair", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.5, "swing": "in"}},
            {"id": "ff_stair", "name": "STAIRWELL", "category": "stair",
             "x_ft": round(plot_w - stair_w, 3), "y_ft": y_mid_start, "w_ft": stair_w, "l_ft": stair_l, "level": 1},
            {"id": "ff_bedroom_3", "name": "BEDROOM 3", "category": "bedroom",
             "x_ft": 0.0, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": 2.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_bath_3", "name": "BATH 3", "category": "bath",
             "x_ft": bed1_w, "y_ft": y_rear_start, "w_ft": bath1_w, "l_ft": d_rear, "level": 1,
             "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
            {"id": "ff_ots_rear", "name": "OTS", "category": "ots",
             "x_ft": round(bed1_w + bath1_w, 3), "y_ft": y_rear_start, "w_ft": rear_ots_w, "l_ft": d_rear, "level": 1},
            {"id": "ff_rear_open", "name": "REAR OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": y_rear, "w_ft": plot_w, "l_ft": rear_sb, "level": 1},
        ]
        floors.append({"level": 1, "label": "FIRST FLOOR", "rooms": ff_rooms})

        # Roof Mumty
        rf_rooms: List[Dict[str, Any]] = [
            {"id": "rf_open_front", "name": "OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 2},
            {"id": "rf_roof_terrace_front", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": 0.0, "y_ft": y_front, "w_ft": plot_w, "l_ft": d_front, "level": 2},
            {"id": "rf_roof_terrace_mid", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": 0.0, "y_ft": y_mid_start, "w_ft": round(plot_w - stair_w, 3), "l_ft": d_mid, "level": 2,
             "door_from": "rf_stair_mumty", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "rf_stair_mumty", "name": "STAIR MUMTY", "category": "stair",
             "x_ft": round(plot_w - stair_w, 3), "y_ft": y_mid_start, "w_ft": stair_w, "l_ft": stair_l, "level": 2},
            {"id": "rf_roof_terrace_rear", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": 0.0, "y_ft": y_rear_start, "w_ft": round(bed1_w + bath1_w, 3), "l_ft": d_rear, "level": 2},
            {"id": "rf_ots_rear", "name": "OTS", "category": "ots",
             "x_ft": round(bed1_w + bath1_w, 3), "y_ft": y_rear_start, "w_ft": rear_ots_w, "l_ft": d_rear, "level": 2},
            {"id": "rf_rear_open", "name": "REAR OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": y_rear, "w_ft": plot_w, "l_ft": rear_sb, "level": 2},
        ]
        floors.append({"level": 2, "label": "ROOF MUMTY", "rooms": rf_rooms})

    return floors


# ============================================================================
# HELPER: 10 MARLA TYPOLOGY BUILDER
# ============================================================================
def _build_10m_layout(
    plot_w: float, plot_l: float, y_front: float, y_rear: float, build_depth: float,
    x_min: float, x_max: float, build_w: float, side_w: float,
    storeys: int, target_beds: int, cars: int, rear_sb: float, b_lower: str,
    one_side: bool
) -> List[Dict[str, Any]]:
    d_front = 16.0
    d_mid = 17.5
    d_rear = round(build_depth - d_front - d_mid, 3)

    y_mid_start = round(y_front + d_front, 3)
    y_rear_start = round(y_mid_start + d_mid, 3)

    stair_w = 8.0
    stair_l = d_mid
    stair_x = round(x_max - stair_w, 3)
    stair_y = y_mid_start

    porch_w = round(min(20.0, max(18.0, build_w * 0.60)), 3)
    drawing_w = round(build_w - porch_w, 3)
    porch_x = x_min
    drawing_x = round(x_min + porch_w, 3)

    has_dirty = "dirty" in b_lower or "mess" in b_lower or plot_w >= 35.0
    left_service_w = 9.0
    lounge_w = round(build_w - left_service_w - stair_w, 3)
    lounge_x = round(x_min + left_service_w, 3)

    kitchen_l = 7.0
    ots_l = 5.5
    dirty_l = round(d_mid - kitchen_l - ots_l, 3)  # 5.0 ft

    bath_stack_w = 11.0
    bath_l = round(min(8.0, max(7.0, d_rear * 0.48)), 3)
    remaining_bed_w = round(build_w - bath_stack_w, 3)
    bed1_w = round(remaining_bed_w / 2.0, 3)
    bed2_w = round(remaining_bed_w - bed1_w, 3)

    bed1_x = x_min
    bath1_x = round(x_min + bed1_w, 3)
    bath2_x = round(bath1_x + 5.5, 3)
    bed2_x = round(bath2_x + 5.5, 3)
    rear_lounge_ext_l = round(d_rear - bath_l, 3)

    gf_rooms: List[Dict[str, Any]] = [
        {"id": "gf_front_lawn", "name": "FRONT LAWN", "category": "outdoor",
         "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 0},
    ]

    if side_w > 0.1:
        gf_rooms.append(
            {"id": "gf_side_passage", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
             "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": build_depth, "level": 0}
        )

    gf_rooms.extend([
        {"id": "gf_car_porch", "name": "CAR PORCH", "category": "porch",
         "x_ft": porch_x, "y_ft": y_front, "w_ft": porch_w, "l_ft": d_front, "level": 0, "gate": True,
         "door": {"wall": "north", "offset_ft": round(porch_w / 2.0, 2), "width_ft": 3.5, "swing": "out"}},
        {"id": "gf_drawing_room", "name": "DRAWING ROOM", "category": "drawing",
         "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": d_front, "level": 0,
         "door_from": "gf_car_porch", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_kitchen", "name": "KITCHEN", "category": "kitchen",
         "x_ft": x_min, "y_ft": y_mid_start, "w_ft": left_service_w, "l_ft": kitchen_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_dirty_kitchen", "name": "DIRTY KITCHEN", "category": "kitchen",
         "x_ft": x_min, "y_ft": round(y_mid_start + kitchen_l, 3), "w_ft": left_service_w, "l_ft": dirty_l, "level": 0,
         "door_from": "gf_kitchen", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 2.8, "swing": "in"}},
        {"id": "gf_ots", "name": "OTS", "category": "ots",
         "x_ft": x_min, "y_ft": round(y_mid_start + kitchen_l + dirty_l, 3), "w_ft": left_service_w, "l_ft": ots_l, "level": 0},
        {"id": "gf_tv_lounge", "name": "TV LOUNGE", "category": "lounge",
         "x_ft": lounge_x, "y_ft": y_mid_start, "w_ft": lounge_w, "l_ft": d_mid, "level": 0,
         "door_from": "gf_car_porch", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 3.5, "swing": "in"}},
        {"id": "gf_stair", "name": "STAIRWELL", "category": "stair",
         "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_bedroom_1", "name": "BEDROOM 1", "category": "bedroom",
         "x_ft": bed1_x, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_bath_1", "name": "BATH 1", "category": "bath",
         "x_ft": bath1_x, "y_ft": round(y_rear - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 0,
         "door_from": "gf_bedroom_1", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
        {"id": "gf_bath_2", "name": "BATH 2", "category": "bath",
         "x_ft": bath2_x, "y_ft": round(y_rear - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 0,
         "door_from": "gf_bedroom_2", "door": {"wall": "east", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
    ])
    if rear_lounge_ext_l > 0.5:
        gf_rooms.append({
            "id": "gf_lounge_lobby", "name": "LOBBY", "category": "circulation",
            "x_ft": bath1_x, "y_ft": y_rear_start, "w_ft": bath_stack_w, "l_ft": rear_lounge_ext_l, "level": 0,
            "door_from": "gf_tv_lounge", "door": {"wall": "north", "offset_ft": round(bath_stack_w / 2.0, 2), "width_ft": 3.5, "swing": "in"}
        })
    gf_rooms.extend([
        {"id": "gf_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
         "x_ft": bed2_x, "y_ft": y_rear_start, "w_ft": bed2_w, "l_ft": d_rear, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": round(bed2_w - 4.0, 2), "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_rear_lawn", "name": "REAR LAWN", "category": "outdoor",
         "x_ft": 0.0, "y_ft": y_rear, "w_ft": plot_w, "l_ft": rear_sb, "level": 0},
    ])
    floors = [{"level": 0, "label": "GROUND FLOOR", "rooms": gf_rooms}]

    if storeys >= 2:
        bath3_w = min(8.0, drawing_w / 2.0)
        dress3_w = round(drawing_w - bath3_w, 3)

        ff_rooms: List[Dict[str, Any]] = [
            {"id": "ff_open_front", "name": "OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 1},
        ]
        if side_w > 0.1:
            ff_rooms.append(
                {"id": "ff_side_passage", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": build_depth, "level": 1}
            )

        ff_rooms.extend([
            {"id": "ff_front_balcony", "name": "FRONT BALCONY", "category": "outdoor",
             "x_ft": porch_x, "y_ft": y_front, "w_ft": porch_w, "l_ft": 5.0, "level": 1,
             "door_from": "ff_bedroom_3", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "ff_bedroom_3", "name": "BEDROOM 3", "category": "bedroom",
             "x_ft": porch_x, "y_ft": round(y_front + 5.0, 3), "w_ft": porch_w, "l_ft": round(d_front - 5.0, 3), "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_dressing", "name": "DRESSING", "category": "dressing",
             "x_ft": drawing_x, "y_ft": y_front, "w_ft": dress3_w, "l_ft": round(d_front / 2.0, 3), "level": 1,
             "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
            {"id": "ff_bath_3", "name": "BATH 3", "category": "bath",
             "x_ft": round(drawing_x + dress3_w, 3), "y_ft": y_front, "w_ft": bath3_w, "l_ft": round(d_front / 2.0, 3), "level": 1,
             "door_from": "ff_dressing", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
            {"id": "ff_front_terrace", "name": "FRONT TERRACE", "category": "outdoor",
             "x_ft": drawing_x, "y_ft": round(y_front + d_front / 2.0, 3), "w_ft": drawing_w, "l_ft": round(d_front / 2.0, 3), "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "ff_study_room", "name": "STUDY ROOM", "category": "study",
             "x_ft": x_min, "y_ft": y_mid_start, "w_ft": left_service_w, "l_ft": round(kitchen_l + dirty_l, 3), "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_ots", "name": "OTS", "category": "ots",
             "x_ft": x_min, "y_ft": round(y_mid_start + kitchen_l + dirty_l, 3), "w_ft": left_service_w, "l_ft": ots_l, "level": 1},
            {"id": "ff_upper_lounge", "name": "UPPER LOUNGE", "category": "lounge",
             "x_ft": lounge_x, "y_ft": y_mid_start, "w_ft": lounge_w, "l_ft": d_mid, "level": 1},
            {"id": "ff_stair", "name": "STAIRWELL", "category": "stair",
             "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_bedroom_4", "name": "BEDROOM 4", "category": "bedroom",
             "x_ft": bed1_x, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_bath_4", "name": "BATH 4", "category": "bath",
             "x_ft": bath1_x, "y_ft": round(y_rear - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 1,
             "door_from": "ff_bedroom_4", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
        ])
        if rear_lounge_ext_l > 0.5:
            ff_rooms.append({
                "id": "ff_upper_lobby", "name": "LOBBY", "category": "circulation",
                "x_ft": bath1_x, "y_ft": y_rear_start, "w_ft": bath_stack_w, "l_ft": rear_lounge_ext_l, "level": 1,
                "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": round(bath_stack_w / 2.0, 2), "width_ft": 3.5, "swing": "in"}
            })

        if target_beds >= 5:
            ff_rooms.extend([
                {"id": "ff_bath_5", "name": "BATH 5", "category": "bath",
                 "x_ft": bath2_x, "y_ft": round(y_rear - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 1,
                 "door_from": "ff_bedroom_5", "door": {"wall": "east", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
                {"id": "ff_bedroom_5", "name": "BEDROOM 5", "category": "bedroom",
                 "x_ft": bed2_x, "y_ft": y_rear_start, "w_ft": bed2_w, "l_ft": d_rear, "level": 1,
                 "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": round(bed2_w - 4.0, 2), "width_ft": 3.0, "swing": "in"}},
            ])
        else:
            ff_rooms.extend([
                {"id": "ff_laundry", "name": "LAUNDRY", "category": "outdoor",
                 "x_ft": bath2_x, "y_ft": round(y_rear - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 1,
                 "door_from": "ff_bedroom_4", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "out"}},
                {"id": "ff_rear_terrace", "name": "REAR TERRACE", "category": "outdoor",
                 "x_ft": bed2_x, "y_ft": y_rear_start, "w_ft": bed2_w, "l_ft": d_rear, "level": 1,
                 "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": round(bed2_w - 4.0, 2), "width_ft": 3.0, "swing": "out"}},
            ])

        ff_rooms.append(
            {"id": "ff_rear_open", "name": "REAR OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": y_rear, "w_ft": plot_w, "l_ft": rear_sb, "level": 1}
        )
        floors.append({"level": 1, "label": "FIRST FLOOR", "rooms": ff_rooms})

        # Roof Mumty
        rf_rooms: List[Dict[str, Any]] = [
            {"id": "rf_open_front", "name": "OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 2},
        ]
        if side_w > 0.1:
            rf_rooms.append(
                {"id": "rf_side_passage", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": build_depth, "level": 2}
            )

        rf_rooms.extend([
            {"id": "rf_roof_terrace_front", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": x_min, "y_ft": y_front, "w_ft": build_w, "l_ft": d_front, "level": 2},
            {"id": "rf_servant_quarter", "name": "SERVANT QUARTER", "category": "bedroom",
             "x_ft": x_min, "y_ft": y_mid_start, "w_ft": left_service_w, "l_ft": round(d_mid - ots_l, 3), "level": 2,
             "requested": ["single"], "door_from": "rf_roof_terrace_front",
             "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 2.8, "swing": "in"}},
            {"id": "rf_ots", "name": "OTS", "category": "ots",
             "x_ft": x_min, "y_ft": round(y_mid_start + d_mid - ots_l, 3), "w_ft": left_service_w, "l_ft": ots_l, "level": 2},
            {"id": "rf_servant_bath", "name": "SERVANT BATH", "category": "bath",
             "x_ft": round(x_min + left_service_w, 3), "y_ft": y_mid_start, "w_ft": 5.0, "l_ft": 5.5, "level": 2,
             "door_from": "rf_servant_quarter", "door": {"wall": "west", "offset_ft": 0.5, "width_ft": 2.4, "swing": "in"}},
            {"id": "rf_roof_terrace_mid", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": round(x_min + left_service_w, 3), "y_ft": round(y_mid_start + 5.5, 3),
             "w_ft": round(stair_x - x_min - left_service_w, 3), "l_ft": round(d_mid - 5.5, 3), "level": 2,
             "door_from": "rf_stair_mumty", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "rf_roof_terrace_mid_top", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": round(x_min + left_service_w + 5.0, 3), "y_ft": y_mid_start,
             "w_ft": round(stair_x - x_min - left_service_w - 5.0, 3), "l_ft": 5.5, "level": 2},
            {"id": "rf_stair_mumty", "name": "STAIR MUMTY", "category": "stair",
             "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": 2},
            {"id": "rf_roof_terrace_rear", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": bed1_x, "y_ft": y_rear_start, "w_ft": round(bed1_w + bath_stack_w, 3), "l_ft": d_rear, "level": 2},
            {"id": "rf_open_rear_terrace", "name": "OPEN", "category": "outdoor",
             "x_ft": bed2_x, "y_ft": y_rear_start, "w_ft": bed2_w, "l_ft": d_rear, "level": 2},
            {"id": "rf_rear_open", "name": "REAR OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": y_rear, "w_ft": plot_w, "l_ft": rear_sb, "level": 2},
        ])
        floors.append({"level": 2, "label": "ROOF MUMTY", "rooms": rf_rooms})

    return floors


# ============================================================================
# HELPER: 1 KANAL ESTATE TYPOLOGY BUILDER
# ============================================================================
def _build_1k_layout(
    plot_w: float, plot_l: float, y_front: float, y_rear: float, build_depth: float,
    x_min: float, x_max: float, build_w: float, side_w: float,
    storeys: int, target_beds: int, cars: int, rear_sb: float,
    both_sides: bool, one_side: bool
) -> List[Dict[str, Any]]:
    d_front = 18.0
    d_mid = 15.0
    d_rear = 16.0

    y_mid_start = round(y_front + d_front, 3)
    y_rear_start = round(y_mid_start + d_mid, 3)
    covered_end_y = round(y_rear_start + d_rear, 3)
    actual_rear_sb = round(plot_l - covered_end_y, 3)

    stair_w = 8.0
    stair_l = d_mid
    stair_x = round(x_max - stair_w, 3)
    stair_y = y_mid_start

    porch_w = 20.0
    drawing_w = round(build_w - porch_w, 3)
    porch_x = x_min
    drawing_x = round(x_min + porch_w, 3)

    service_w = 10.0
    kitchen_l = 6.0
    dirty_l = 5.0
    ots_l = round(d_mid - kitchen_l - dirty_l, 3)  # 4.0 ft OTS courtyard

    lounge_w = round(build_w - service_w - stair_w, 3)
    lounge_x = round(x_min + service_w, 3)

    bath_stack_w = 11.0
    bath_l = 7.5
    remaining_bed_w = round(build_w - bath_stack_w, 3)
    bed1_w = round(remaining_bed_w / 2.0, 3)
    bed2_w = round(remaining_bed_w - bed1_w, 3)

    bed1_x = x_min
    bath1_x = round(x_min + bed1_w, 3)
    bath2_x = round(bath1_x + 5.5, 3)
    bed2_x = round(bath2_x + 5.5, 3)
    rear_lobby_l = round(d_rear - bath_l, 3)  # 8.5 ft

    gf_rooms: List[Dict[str, Any]] = [
        {"id": "gf_front_lawn", "name": "FRONT LAWN", "category": "outdoor",
         "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 0},
    ]

    if both_sides:
        gf_rooms.append(
            {"id": "gf_side_passage_left", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
             "x_ft": 0.0, "y_ft": y_front, "w_ft": side_w, "l_ft": round(covered_end_y - y_front, 3), "level": 0}
        )
    if both_sides or one_side:
        gf_rooms.append(
            {"id": "gf_side_passage_right", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
             "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": round(covered_end_y - y_front, 3), "level": 0}
        )

    gf_rooms.extend([
        {"id": "gf_car_porch", "name": "CAR PORCH", "category": "porch",
         "x_ft": porch_x, "y_ft": y_front, "w_ft": porch_w, "l_ft": d_front, "level": 0, "gate": True,
         "door": {"wall": "north", "offset_ft": 10.0, "width_ft": 3.5, "swing": "out"}},
        {"id": "gf_drawing_room", "name": "DRAWING ROOM", "category": "drawing",
         "x_ft": drawing_x, "y_ft": y_front, "w_ft": drawing_w, "l_ft": d_front, "level": 0,
         "door_from": "gf_car_porch", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_kitchen", "name": "KITCHEN", "category": "kitchen",
         "x_ft": x_min, "y_ft": y_mid_start, "w_ft": service_w, "l_ft": kitchen_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_dirty_kitchen", "name": "DIRTY KITCHEN", "category": "kitchen",
         "x_ft": x_min, "y_ft": round(y_mid_start + kitchen_l, 3), "w_ft": service_w, "l_ft": dirty_l, "level": 0,
         "door_from": "gf_kitchen", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 2.8, "swing": "in"}},
        {"id": "gf_ots", "name": "OTS", "category": "ots",
         "x_ft": x_min, "y_ft": round(y_mid_start + kitchen_l + dirty_l, 3), "w_ft": service_w, "l_ft": ots_l, "level": 0},
        {"id": "gf_tv_lounge", "name": "TV LOUNGE", "category": "lounge",
         "x_ft": lounge_x, "y_ft": y_mid_start, "w_ft": lounge_w, "l_ft": d_mid, "level": 0,
         "door_from": "gf_car_porch", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 3.5, "swing": "in"}},
        {"id": "gf_stair", "name": "STAIRWELL", "category": "stair",
         "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_bedroom_1", "name": "BEDROOM 1", "category": "bedroom",
         "x_ft": bed1_x, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_bath_1", "name": "BATH 1", "category": "bath",
         "x_ft": bath1_x, "y_ft": round(covered_end_y - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 0,
         "door_from": "gf_bedroom_1", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
        {"id": "gf_bath_2", "name": "BATH 2", "category": "bath",
         "x_ft": bath2_x, "y_ft": round(covered_end_y - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 0,
         "door_from": "gf_bedroom_2", "door": {"wall": "east", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
        {"id": "gf_lounge_lobby", "name": "LOBBY", "category": "circulation",
         "x_ft": bath1_x, "y_ft": y_rear_start, "w_ft": bath_stack_w, "l_ft": rear_lobby_l, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "north", "offset_ft": round(bath_stack_w / 2.0, 2), "width_ft": 3.5, "swing": "in"}},
        {"id": "gf_bedroom_2", "name": "BEDROOM 2", "category": "bedroom",
         "x_ft": bed2_x, "y_ft": y_rear_start, "w_ft": bed2_w, "l_ft": d_rear, "level": 0,
         "door_from": "gf_tv_lounge", "door": {"wall": "south", "offset_ft": round(bed2_w - 4.0, 2), "width_ft": 3.0, "swing": "in"}},
        {"id": "gf_rear_lawn", "name": "REAR LAWN", "category": "outdoor",
         "x_ft": 0.0, "y_ft": covered_end_y, "w_ft": plot_w, "l_ft": actual_rear_sb, "level": 0},
    ])
    floors = [{"level": 0, "label": "GROUND FLOOR", "rooms": gf_rooms}]

    if storeys >= 2:
        dress3_w = 8.0
        bath3_w = 8.0
        side_extra_w = round(drawing_w - dress3_w - bath3_w, 3)

        ff_rooms: List[Dict[str, Any]] = [
            {"id": "ff_open_front", "name": "OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 1},
        ]
        if both_sides:
            ff_rooms.append(
                {"id": "ff_side_passage_left", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": 0.0, "y_ft": y_front, "w_ft": side_w, "l_ft": round(covered_end_y - y_front, 3), "level": 1}
            )
        if both_sides or one_side:
            ff_rooms.append(
                {"id": "ff_side_passage_right", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": round(covered_end_y - y_front, 3), "level": 1}
            )

        ff_rooms.extend([
            {"id": "ff_front_balcony", "name": "FRONT BALCONY", "category": "outdoor",
             "x_ft": porch_x, "y_ft": y_front, "w_ft": porch_w, "l_ft": 5.0, "level": 1,
             "door_from": "ff_bedroom_3", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "ff_bedroom_3", "name": "BEDROOM 3", "category": "bedroom",
             "x_ft": porch_x, "y_ft": round(y_front + 5.0, 3), "w_ft": porch_w, "l_ft": round(d_front - 5.0, 3), "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_dressing", "name": "DRESSING", "category": "dressing",
             "x_ft": drawing_x, "y_ft": y_front, "w_ft": dress3_w, "l_ft": 8.0, "level": 1,
             "door_from": "ff_bedroom_3", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
            {"id": "ff_bath_3", "name": "BATH 3", "category": "bath",
             "x_ft": round(drawing_x + dress3_w, 3), "y_ft": y_front, "w_ft": bath3_w, "l_ft": 8.0, "level": 1,
             "door_from": "ff_dressing", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.5, "swing": "in"}},
        ])

        if side_extra_w > 0.5:
            ff_rooms.append({
                "id": "ff_front_terrace_side", "name": "FRONT TERRACE", "category": "outdoor",
                "x_ft": round(drawing_x + dress3_w + bath3_w, 3), "y_ft": y_front,
                "w_ft": side_extra_w, "l_ft": 8.0, "level": 1
            })

        ff_rooms.extend([
            {"id": "ff_front_terrace", "name": "FRONT TERRACE", "category": "outdoor",
             "x_ft": drawing_x, "y_ft": round(y_front + 8.0, 3), "w_ft": drawing_w, "l_ft": round(d_front - 8.0, 3), "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "ff_study_room", "name": "STUDY ROOM", "category": "study",
             "x_ft": x_min, "y_ft": y_mid_start, "w_ft": service_w, "l_ft": round(kitchen_l + dirty_l, 3), "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_ots", "name": "OTS", "category": "ots",
             "x_ft": x_min, "y_ft": round(y_mid_start + kitchen_l + dirty_l, 3), "w_ft": service_w, "l_ft": ots_l, "level": 1},
            {"id": "ff_upper_lounge", "name": "UPPER LOUNGE", "category": "lounge",
             "x_ft": lounge_x, "y_ft": y_mid_start, "w_ft": lounge_w, "l_ft": d_mid, "level": 1},
            {"id": "ff_stair", "name": "STAIRWELL", "category": "stair",
             "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_bedroom_4", "name": "BEDROOM 4", "category": "bedroom",
             "x_ft": bed1_x, "y_ft": y_rear_start, "w_ft": bed1_w, "l_ft": d_rear, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": 1.0, "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_bath_4", "name": "BATH 4", "category": "bath",
             "x_ft": bath1_x, "y_ft": round(covered_end_y - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 1,
             "door_from": "ff_bedroom_4", "door": {"wall": "west", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
            {"id": "ff_bath_5", "name": "BATH 5", "category": "bath",
             "x_ft": bath2_x, "y_ft": round(covered_end_y - bath_l, 3), "w_ft": 5.5, "l_ft": bath_l, "level": 1,
             "door_from": "ff_bedroom_5", "door": {"wall": "east", "offset_ft": 0.8, "width_ft": 2.5, "swing": "in"}},
            {"id": "ff_upper_lobby", "name": "LOBBY", "category": "circulation",
             "x_ft": bath1_x, "y_ft": y_rear_start, "w_ft": bath_stack_w, "l_ft": rear_lobby_l, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "north", "offset_ft": round(bath_stack_w / 2.0, 2), "width_ft": 3.5, "swing": "in"}},
            {"id": "ff_bedroom_5", "name": "BEDROOM 5", "category": "bedroom",
             "x_ft": bed2_x, "y_ft": y_rear_start, "w_ft": bed2_w, "l_ft": d_rear, "level": 1,
             "door_from": "ff_upper_lounge", "door": {"wall": "south", "offset_ft": round(bed2_w - 4.0, 2), "width_ft": 3.0, "swing": "in"}},
            {"id": "ff_rear_open", "name": "REAR OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": covered_end_y, "w_ft": plot_w, "l_ft": actual_rear_sb, "level": 1},
        ])
        floors.append({"level": 1, "label": "FIRST FLOOR", "rooms": ff_rooms})

        # Roof Mumty
        # Servant quarter (10.0 x 9.0 ft = 90 sq ft >= 9.0 ft min width, <= 130 max area)
        # Sits over ground kitchen.
        # Servant bath (5.5 x 5.0 ft = 27.5 sq ft >= 24 min area, <= 35 max area)
        # Sits over lounge next to servant quarter.
        # OTS courtyard (10.0 x 6.0 ft) remains open to sky.
        rf_rooms: List[Dict[str, Any]] = [
            {"id": "rf_open_front", "name": "OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": 0.0, "w_ft": plot_w, "l_ft": y_front, "level": 2},
        ]
        if both_sides:
            rf_rooms.append(
                {"id": "rf_side_passage_left", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": 0.0, "y_ft": y_front, "w_ft": side_w, "l_ft": round(covered_end_y - y_front, 3), "level": 2}
            )
        if both_sides or one_side:
            rf_rooms.append(
                {"id": "rf_side_passage_right", "name": "SIDE PASSAGE", "category": "outdoor", "type": "side_passage",
                 "x_ft": x_max, "y_ft": y_front, "w_ft": side_w, "l_ft": round(covered_end_y - y_front, 3), "level": 2}
            )

        rf_rooms.extend([
            {"id": "rf_roof_open_front", "name": "OPEN", "category": "outdoor", "type": "open",
             "x_ft": x_min, "y_ft": y_front, "w_ft": build_w, "l_ft": d_front, "level": 2},
            {"id": "rf_servant_quarter", "name": "SERVANT QUARTER", "category": "bedroom",
             "x_ft": x_min, "y_ft": y_mid_start, "w_ft": service_w, "l_ft": 9.0, "level": 2,
             "requested": ["single"], "door_from": "rf_roof_terrace_mid_main",
             "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 2.8, "swing": "in"}},
            {"id": "rf_servant_bath", "name": "SERVANT BATH", "category": "bath",
             "x_ft": round(x_min + service_w, 3), "y_ft": y_mid_start, "w_ft": 5.5, "l_ft": 5.0, "level": 2,
             "door_from": "rf_servant_quarter", "door": {"wall": "west", "offset_ft": 1.0, "width_ft": 2.4, "swing": "in"}},
            {"id": "rf_ots", "name": "OTS", "category": "ots",
             "x_ft": x_min, "y_ft": round(y_mid_start + 9.0, 3), "w_ft": service_w, "l_ft": round(d_mid - 9.0, 3), "level": 2},
            {"id": "rf_roof_terrace_mid", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": round(x_min + service_w + 5.5, 3), "y_ft": y_mid_start,
             "w_ft": round(stair_x - x_min - service_w - 5.5, 3), "l_ft": 5.0, "level": 2},
            {"id": "rf_roof_terrace_mid_main", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": round(x_min + service_w, 3), "y_ft": round(y_mid_start + 5.0, 3),
             "w_ft": round(stair_x - x_min - service_w, 3), "l_ft": round(d_mid - 5.0, 3), "level": 2,
             "door_from": "rf_stair_mumty", "door": {"wall": "east", "offset_ft": 1.0, "width_ft": 3.0, "swing": "out"}},
            {"id": "rf_stair_mumty", "name": "STAIR MUMTY", "category": "stair",
             "x_ft": stair_x, "y_ft": stair_y, "w_ft": stair_w, "l_ft": stair_l, "level": 2},
            {"id": "rf_roof_terrace_rear", "name": "ROOF TERRACE", "category": "outdoor",
             "x_ft": x_min, "y_ft": y_rear_start, "w_ft": build_w, "l_ft": d_rear, "level": 2},
            {"id": "rf_rear_open", "name": "REAR OPEN", "category": "outdoor",
             "x_ft": 0.0, "y_ft": covered_end_y, "w_ft": plot_w, "l_ft": actual_rear_sb, "level": 2},
        ])
        floors.append({"level": 2, "label": "ROOF MUMTY", "rooms": rf_rooms})

    return floors
