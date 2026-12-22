# generation/core_planner.py
"""Deterministic Core-First Architectural Planner (C1-C3).

Places identical stair core across floors/roof and wet core before LLM script generation.
Computes fixed core geometry from StairSolver and bylaw requirements.
"""

from typing import Dict, Any, Optional
import math
from generation.stair_solver import StairSolver


def plan_fixed_cores(
    plot_w: float,
    plot_l: float,
    front_sb: float,
    rear_sb: float,
    side_sb: float = 0.0,
    authority: str = "LDA",
    porch_depth: Optional[float] = None,
    car_count: Optional[int] = None,
    has_porch: bool = True,
    side_setback_condition: str = "one_side",
    include_wet_core: bool = True,
) -> Dict[str, Any]:
    """C1: Deterministically computes fixed stair core and wet core rectangles before LLM.
    
    Requirements (Task I10):
    - x starts at buildable envelope edge (respecting side setback; one-side condition -> open side).
    - y computed from actual porch/drawing zone depth for the brief (not fixed 14 ft).
    - Core must lie fully inside buildable envelope and not overlap car porch.
    - Wet core aligns with bath stack it serves (or omitted if unused).
    
    Returns exact (x, y, w, l) for stair core and wet core.
    """
    stair_design = StairSolver.design_stair(authority=authority)
    stair_w = round(stair_design.stair_well_width_ft, 1)  # typically 7.0 ft
    stair_l = round(stair_design.stair_well_length_ft, 1)  # typically 12.0 - 13.5 ft

    # 1. Buildable envelope bounds
    # Side setback: if one-side condition, setback is on passage side, so open/party side is x=0
    # If setbacks on both sides, x starts at side_sb
    if side_sb > 0 and side_setback_condition in ("both", "both_sides"):
        stair_x = round(side_sb, 1)
        env_x_max = plot_w - side_sb
    else:
        stair_x = 0.0
        env_x_max = plot_w - (side_sb if side_sb > 0 else 0.0)

    env_y_min = front_sb
    env_y_max = plot_l - rear_sb

    # 2. Porch / front zone depth
    # Porch depth comes strictly from brief: car count x catalog car length + clearances (0 if no porch)
    if porch_depth is not None:
        p_depth = float(porch_depth)
    elif not has_porch or car_count == 0:
        p_depth = 0.0
    else:
        catalog_car_length = 15.0
        clearance = 1.0
        cars = int(car_count) if car_count is not None else 1
        p_depth = float(catalog_car_length + clearance) if cars > 0 else 0.0

    # Stair is placed directly behind the porch zone (zero overlap)
    stair_y = round(env_y_min + p_depth, 1)

    # Ensure stair lies fully inside buildable envelope
    if stair_y + stair_l > env_y_max:
        stair_y = round(max(env_y_min + p_depth, env_y_max - stair_l), 1)

    if stair_x + stair_w > env_x_max:
        stair_w = round(max(6.5, env_x_max - stair_x), 1)

    result: Dict[str, Any] = {
        "stair_core": {
            "name": "STAIRWELL",
            "category": "stair",
            "x_ft": stair_x,
            "y_ft": stair_y,
            "w_ft": stair_w,
            "l_ft": stair_l,
            "area_sqft": round(stair_w * stair_l, 1),
            "max_area_sqft": 140.0,
            "max_width_ft": 9.5,
        }
    }

    # 3. Wet core placement (compact vertical plumbing shaft / OTS)
    if include_wet_core:
        wet_w = min(6.0, round(env_x_max - stair_x, 1))
        wet_l = 8.0
        wet_x = stair_x
        wet_y = round(stair_y + stair_l + 1.0, 1)
        if wet_y + wet_l > env_y_max:
            wet_y = round(max(stair_y + stair_l, env_y_max - wet_l), 1)

        result["wet_core"] = {
            "name": "OTS",
            "category": "ots",
            "x_ft": wet_x,
            "y_ft": wet_y,
            "w_ft": wet_w,
            "l_ft": wet_l,
            "area_sqft": round(wet_w * wet_l, 1),
        }
    else:
        result["wet_core"] = None

    return result
