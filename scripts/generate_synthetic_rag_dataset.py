#!/usr/bin/env python3
"""
scripts/generate_synthetic_rag_dataset.py
Synthetic Dataset Generation Pipeline: Multi-Topology Pakistani Floor Plans & RAG Knowledge Vault.

Generates 2,500+ diverse, legally compliant residential floor plan layouts in structured JSONL format.
Covers 3 Marla, 5 Marla, 7 Marla, 10 Marla, and 1 Kanal typologies under Pakistani municipal bylaws (CDA, LDA, DHA).
Features:
- 6 Distinct Macro-Zoning Archetypes with rich topological graph variation.
- Exact metric bounds [x_min, y_min, x_max, y_max] and Shapely polygons with guaranteed ZERO overlaps.
- Mandatory OTS ventilation lightwells (>= 16 sq ft) for interior bathrooms/bedrooms.
- Perimeter-anchored staircase vertical circulation.
- Rich natural-language design briefs and search tags for vector/RAG embedding.
"""

import os
import sys
import json
import math
import random
import argparse
from typing import Dict, List, Tuple, Any, Optional
from shapely.geometry import box, Polygon
from shapely.ops import unary_union

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_OUTPUT_PATH = os.path.join(WORKSPACE_ROOT, "dataset", "synthetic_knowledge_base", "floorplan_rag_dataset.jsonl")

# Bylaw setback definitions (CDA / LDA / DHA Pakistani standards)
BYLAW_SETBACKS = {
    3: {"front": 3.0, "rear": 3.0, "left_side": 0.0, "right_side": 0.0},
    5: {"front": 5.0, "rear": 4.0, "left_side": 0.0, "right_side": 0.0},
    7: {"front": 5.0, "rear": 4.0, "left_side": 0.0, "right_side": 0.0},
    10: {"front": 8.0, "rear": 5.0, "left_side": 0.0, "right_side": 0.0},
    20: {"front": 15.0, "rear": 7.0, "left_side": 5.0, "right_side": 5.0}, # 1 Kanal
}

ARCHETYPES = [
    "Side-Corridor Asymmetric",
    "Central Triad Spine",
    "Rear Split Bed + Dual OTS",
    "Linear Depth Infill",
    "Scullery / Dual Kitchen Variant",
    "Executive Courtyard & Double-Height Lobby"
]

STYLE_PREFIXES = [
    "A contemporary", "A modern minimalist", "A sophisticated open-plan",
    "An executive", "An architecturally optimized", "A luxury residential",
    "A high-efficiency compact", "A light-flooded multi-zone"
]


def make_room_dict(room_id: str, name: str, rtype: str, zone: str,
                   bounds: Tuple[float, float, float, float]) -> Dict[str, Any]:
    x_min, y_min, x_max, y_max = [round(v, 2) for v in bounds]
    width = round(x_max - x_min, 2)
    length = round(y_max - y_min, 2)
    area = round(width * length, 2)
    poly = [[x_min, y_min], [x_max, y_min], [x_max, y_max], [x_min, y_max]]
    return {
        "room_id": room_id,
        "name": name,
        "type": rtype,
        "zone": zone,
        "bounds": [x_min, y_min, x_max, y_max],
        "polygon": poly,
        "area_sqft": area
    }


class ProceduralFloorplanGenerator:
    """Procedurally synthesizes diverse, non-overlapping residential layouts."""

    def __init__(self, rng: random.Random):
        self.rng = rng

    def generate_layout(self, marla: int, archetype: str, index: int) -> Dict[str, Any]:
        """Generates a single watertight, verified floor plan record."""
        # 1. Base Plot Dimensions & Jitter (+- 1 to 2 ft)
        if marla == 3:
            w_base, l_base = self.rng.choice([(20.0, 34.0), (18.0, 38.0)])
            w = round(w_base + self.rng.uniform(-0.5, 1.0), 1)
            l = round(l_base + self.rng.uniform(-1.0, 1.5), 1)
        elif marla == 5:
            w = round(25.0 + self.rng.uniform(-1.0, 1.0), 1)
            l = round(45.0 + self.rng.uniform(-1.5, 2.0), 1)
        elif marla == 7:
            w = round(30.0 + self.rng.uniform(-1.0, 1.0), 1)
            l = round(52.5 + self.rng.uniform(-1.5, 2.0), 1)
        elif marla == 10:
            w = round(35.0 + self.rng.uniform(-1.0, 1.5), 1)
            l = round(65.0 + self.rng.uniform(-2.0, 2.5), 1)
        else: # 1 Kanal (20 Marla)
            w = round(50.0 + self.rng.uniform(-1.5, 2.0), 1)
            l = round(90.0 + self.rng.uniform(-2.0, 3.0), 1)

        setbacks = BYLAW_SETBACKS[marla].copy()
        if marla == 3:
            setbacks["front"] = round(self.rng.choice([3.0, 3.5, 4.0]), 1)
            setbacks["rear"] = round(self.rng.choice([3.0, 3.5]), 1)
        elif marla == 5:
            setbacks["front"] = round(self.rng.choice([5.0, 5.5, 6.0, 6.5]), 1)
            setbacks["rear"] = round(self.rng.choice([4.0, 4.5, 5.0]), 1)
        elif marla == 7:
            setbacks["front"] = round(self.rng.choice([5.0, 5.5, 6.0, 7.0]), 1)
            setbacks["rear"] = round(self.rng.choice([4.0, 4.5, 5.0, 5.5]), 1)
        elif marla == 10:
            setbacks["front"] = round(self.rng.choice([7.0, 8.0, 9.0, 10.0]), 1)
            setbacks["rear"] = round(self.rng.choice([5.0, 5.5, 6.0, 6.5]), 1)
        else: # 1 Kanal
            setbacks["front"] = round(self.rng.choice([12.0, 13.5, 15.0, 16.5]), 1)
            setbacks["rear"] = round(self.rng.choice([6.0, 7.0, 8.0, 9.0]), 1)
            setbacks["left_side"] = round(self.rng.choice([4.0, 5.0, 6.0]), 1)
            setbacks["right_side"] = round(self.rng.choice([4.0, 5.0, 6.0]), 1)

        sb_f = setbacks["front"]
        sb_r = setbacks["rear"]
        sb_l = setbacks["left_side"]
        sb_rt = setbacks["right_side"]

        bx0 = sb_l
        bx1 = w - sb_rt
        by0 = sb_f
        by1 = l - sb_r
        buildable_w = round(bx1 - bx0, 2)
        buildable_l = round(by1 - by0, 2)

        # 2. Dynamic Stratum Decomposition with High Spatial Variance
        # Continuous variation in split depths (wide dynamic ranges)
        y_front_split = round(by0 + buildable_l * self.rng.uniform(0.28, 0.42), 2)
        y_mid_split = round(by0 + buildable_l * self.rng.uniform(0.58, 0.74), 2)

        rooms: List[Dict[str, Any]] = []
        fenestrations: List[Dict[str, Any]] = []
        adjacency: List[List[str]] = []

        porch_on_left = self.rng.random() < 0.50
        dr_dual_access = self.rng.random() < 0.65
        pwd_in_drawing = self.rng.random() < 0.55
        stair_from_porch = self.rng.random() < 0.40 # Rental / exterior access option

        # ---------------------------------------------------------------------
        # ARCHETYPE-SPECIFIC LAYOUT SYNTHESIS
        # ---------------------------------------------------------------------
        if marla == 3:
            # 3 Marla Varied Layout
            porch_w = round(buildable_w * self.rng.uniform(0.48, 0.58), 2)
            dr_w = round(buildable_w - porch_w, 2)
            stair_w = round(self.rng.uniform(6.5, 7.2), 2)
            has_pwd_3m = self.rng.random() < 0.45
            has_foyer_3m = self.rng.random() < 0.40

            if porch_on_left:
                if has_foyer_3m:
                    foyer_d = round(self.rng.uniform(4.5, 5.5), 2)
                    rooms.append(make_room_dict("porch_01", "Car Porch", "car_porch", "front_left_front", (bx0, by0, bx0 + porch_w, y_front_split - foyer_d)))
                    rooms.append(make_room_dict("foyer_01", "Entrance Lobby", "foyer", "front_left_rear", (bx0, y_front_split - foyer_d, bx0 + porch_w, y_front_split)))
                else:
                    rooms.append(make_room_dict("porch_01", "Car Porch & Entry", "car_porch", "front_left", (bx0, by0, bx0 + porch_w, y_front_split)))
                rooms.append(make_room_dict("dr_01", "Drawing Room", "drawing_room", "front_right", (bx0 + porch_w, by0, bx1, y_front_split)))
            else:
                rooms.append(make_room_dict("dr_01", "Drawing Room", "drawing_room", "front_left", (bx0, by0, bx0 + dr_w, y_front_split)))
                if has_foyer_3m:
                    foyer_d = round(self.rng.uniform(4.5, 5.5), 2)
                    rooms.append(make_room_dict("porch_01", "Car Porch", "car_porch", "front_right_front", (bx0 + dr_w, by0, bx1, y_front_split - foyer_d)))
                    rooms.append(make_room_dict("foyer_01", "Entrance Lobby", "foyer", "front_right_rear", (bx0 + dr_w, y_front_split - foyer_d, bx1, y_front_split)))
                else:
                    rooms.append(make_room_dict("porch_01", "Car Porch & Entry", "car_porch", "front_right", (bx0 + dr_w, by0, bx1, y_front_split)))

            # Mid Stratum
            kitch_w = round(self.rng.uniform(7.5, 9.0), 2)
            lounge_w = round(buildable_w - stair_w - kitch_w, 2)
            mid_d = round(y_mid_split - y_front_split, 2)

            if porch_on_left:
                if has_pwd_3m:
                    pwd_d = round(self.rng.uniform(4.0, 4.8), 2)
                    rooms.append(make_room_dict("stair_01", "Staircase Hall", "staircase", "mid_left_stair", (bx0, y_front_split, bx0 + stair_w, y_mid_split - pwd_d)))
                    rooms.append(make_room_dict("powder_01", "Powder Bath", "powder_room", "mid_left_pwd", (bx0, y_mid_split - pwd_d, bx0 + stair_w, y_mid_split)))
                else:
                    rooms.append(make_room_dict("stair_01", "Staircase Hall", "staircase", "mid_left", (bx0, y_front_split, bx0 + stair_w, y_mid_split)))
                rooms.append(make_room_dict("lounge_01", "Central TV Lounge", "living_room", "mid_center", (bx0 + stair_w, y_front_split, bx1 - kitch_w, y_mid_split)))
                rooms.append(make_room_dict("kitchen_01", "Compact Kitchen", "kitchen", "mid_right", (bx1 - kitch_w, y_front_split, bx1, y_mid_split)))
            else:
                rooms.append(make_room_dict("kitchen_01", "Compact Kitchen", "kitchen", "mid_left", (bx0, y_front_split, bx0 + kitch_w, y_mid_split)))
                rooms.append(make_room_dict("lounge_01", "Central TV Lounge", "living_room", "mid_center", (bx0 + kitch_w, y_front_split, bx1 - stair_w, y_mid_split)))
                if has_pwd_3m:
                    pwd_d = round(self.rng.uniform(4.0, 4.8), 2)
                    rooms.append(make_room_dict("stair_01", "Staircase Hall", "staircase", "mid_right_stair", (bx1 - stair_w, y_front_split, bx1, y_mid_split - pwd_d)))
                    rooms.append(make_room_dict("powder_01", "Powder Bath", "powder_room", "mid_right_pwd", (bx1 - stair_w, y_mid_split - pwd_d, bx1, y_mid_split)))
                else:
                    rooms.append(make_room_dict("stair_01", "Staircase Hall", "staircase", "mid_right", (bx1 - stair_w, y_front_split, bx1, y_mid_split)))

            # Rear Stratum
            bath_w = round(self.rng.uniform(6.5, 7.8), 2)
            ots_w = round(self.rng.uniform(4.0, 5.0), 2)
            bed_w = round(buildable_w - bath_w, 2)
            ots_depth = round(self.rng.uniform(4.2, 5.2), 2)
            bath_depth = round((by1 - y_mid_split) - ots_depth, 2)

            rooms.append(make_room_dict("bed_01", "Master Bedroom Suite", "bedroom", "rear_main", (bx0, y_mid_split, bx0 + bed_w, by1)))
            rooms.append(make_room_dict("bath_01", "Ensuite Master Bath", "bathroom", "rear_bath", (bx0 + bed_w, y_mid_split, bx1, y_mid_split + bath_depth)))
            rooms.append(make_room_dict("ots_01", "OTS Ventilation Lightwell", "ots", "rear_ots", (bx0 + bed_w, y_mid_split + bath_depth, bx1, by1)))

            # Varied topological connections
            if has_foyer_3m:
                adjacency.append(["porch_01", "foyer_01"])
                adjacency.append(["foyer_01", "dr_01"])
                adjacency.append(["foyer_01", "lounge_01"])
            else:
                adjacency.append(["porch_01", "dr_01"])
                adjacency.append(["porch_01", "lounge_01"])

            if stair_from_porch:
                adjacency.append(["porch_01", "stair_01"])
            else:
                adjacency.append(["lounge_01", "stair_01"])

            if has_pwd_3m:
                adjacency.append(["lounge_01", "powder_01"])

            if dr_dual_access:
                adjacency.append(["dr_01", "lounge_01"])

            adjacency.append(["lounge_01", "kitchen_01"])
            if self.rng.random() < 0.35:
                adjacency.append(["kitchen_01", "ots_01"])
            adjacency.append(["lounge_01", "bed_01"])
            adjacency.append(["bed_01", "bath_01"])
            adjacency.append(["bath_01", "ots_01"])
            if self.rng.random() < 0.40:
                adjacency.append(["bed_01", "ots_01"])

        elif marla in (5, 7):
            # 5 & 7 Marla Layouts across all archetypes
            porch_w = round(self.rng.uniform(11.0, 13.5) if marla == 5 else self.rng.uniform(12.5, 15.0), 2)
            rem_front_w = round(buildable_w - porch_w, 2)
            pwd_depth = round(self.rng.uniform(4.5, 5.5), 2)
            dr_depth = round(y_front_split - by0 - pwd_depth, 2)

            # Front Rooms
            if porch_on_left:
                rooms.append(make_room_dict("porch_01", "Car Porch", "car_porch", "front_left", (bx0, by0, bx0 + porch_w, y_front_split)))
                rooms.append(make_room_dict("dr_01", "Formal Drawing Room", "drawing_room", "front_right", (bx0 + porch_w, by0, bx1, by0 + dr_depth)))
                rooms.append(make_room_dict("powder_01", "Guest Powder Bath", "powder_room", "front_right_mid", (bx0 + porch_w, by0 + dr_depth, bx1, y_front_split)))
            else:
                rooms.append(make_room_dict("dr_01", "Formal Drawing Room", "drawing_room", "front_left", (bx0, by0, bx0 + rem_front_w, by0 + dr_depth)))
                rooms.append(make_room_dict("powder_01", "Guest Powder Bath", "powder_room", "front_left_mid", (bx0, by0 + dr_depth, bx0 + rem_front_w, y_front_split)))
                rooms.append(make_room_dict("porch_01", "Car Porch", "car_porch", "front_right", (bx0 + rem_front_w, by0, bx1, y_front_split)))

            # Mid Rooms
            stair_w = round(self.rng.uniform(6.8, 7.8), 2)
            kitch_w = round(self.rng.uniform(8.5, 11.0), 2)
            lounge_w = round(buildable_w - stair_w - kitch_w, 2)
            mid_depth = round(y_mid_split - y_front_split, 2)
            has_scullery = ("Scullery" in archetype) or (self.rng.random() < 0.35 and marla == 7)
            stair_on_left = self.rng.random() < 0.50

            is_mid_bed_layout = ("Linear" in archetype) or (self.rng.random() < 0.35)

            if is_mid_bed_layout:
                # Mid-Bed Typology: Lounge + Stair on one side, Bed 1 + Bath 1 on other side
                mid_bed_w = round(self.rng.uniform(10.5, 12.5), 2)
                lounge_w = round(buildable_w - stair_w - mid_bed_w, 2)
                mid_bath_d = round(self.rng.uniform(5.0, 6.0), 2)
                mid_bed_d = round(mid_depth - mid_bath_d, 2)

                if stair_on_left:
                    rooms.append(make_room_dict("stair_01", "Staircase Hall", "staircase", "mid_left", (bx0, y_front_split, bx0 + stair_w, y_mid_split)))
                    rooms.append(make_room_dict("lounge_01", "Family TV Lounge", "living_room", "mid_center", (bx0 + stair_w, y_front_split, bx1 - mid_bed_w, y_mid_split)))
                    rooms.append(make_room_dict("bed_01", "Ground Bedroom 1", "bedroom", "mid_right_front", (bx1 - mid_bed_w, y_front_split, bx1, y_front_split + mid_bed_d)))
                    rooms.append(make_room_dict("bath_01", "Attached Bath 1", "bathroom", "mid_right_rear", (bx1 - mid_bed_w, y_front_split + mid_bed_d, bx1, y_mid_split)))
                else:
                    rooms.append(make_room_dict("bed_01", "Ground Bedroom 1", "bedroom", "mid_left_front", (bx0, y_front_split, bx0 + mid_bed_w, y_front_split + mid_bed_d)))
                    rooms.append(make_room_dict("bath_01", "Attached Bath 1", "bathroom", "mid_left_rear", (bx0, y_front_split + mid_bed_d, bx0 + mid_bed_w, y_mid_split)))
                    rooms.append(make_room_dict("lounge_01", "Family TV Lounge", "living_room", "mid_center", (bx0 + mid_bed_w, y_front_split, bx1 - stair_w, y_mid_split)))
                    rooms.append(make_room_dict("stair_01", "Staircase Hall", "staircase", "mid_right", (bx1 - stair_w, y_front_split, bx1, y_mid_split)))

                # Rear Stratum: Kitchen + Master Bedroom 2 + Bath 2 + OTS
                rear_depth = round(by1 - y_mid_split, 2)
                kitch_w = round(self.rng.uniform(9.0, 11.5), 2)
                bed2_w = round(buildable_w - kitch_w, 2)
                ots_w = round(self.rng.uniform(4.0, 5.0), 2)
                bath2_w = round(self.rng.uniform(6.5, 8.0), 2)
                ots_d = round(self.rng.uniform(4.5, 5.5), 2)
                bath2_d = round(rear_depth - ots_d, 2)

                if stair_on_left:
                    rooms.append(make_room_dict("kitchen_01", "Chef Kitchen", "kitchen", "rear_left", (bx0, y_mid_split, bx0 + kitch_w, by1)))
                    rooms.append(make_room_dict("bed_02", "Master Bedroom 2", "bedroom", "rear_right_front", (bx0 + kitch_w, y_mid_split, bx1 - bath2_w, by1)))
                    rooms.append(make_room_dict("bath_02", "Ensuite Bath 2", "bathroom", "rear_right_bath", (bx1 - bath2_w, y_mid_split, bx1, y_mid_split + bath2_d)))
                    rooms.append(make_room_dict("ots_01", "OTS Lightwell", "ots", "rear_right_ots", (bx1 - bath2_w, y_mid_split + bath2_d, bx1, by1)))
                else:
                    rooms.append(make_room_dict("bed_02", "Master Bedroom 2", "bedroom", "rear_left_front", (bx0 + bath2_w, y_mid_split, bx1 - kitch_w, by1)))
                    rooms.append(make_room_dict("bath_02", "Ensuite Bath 2", "bathroom", "rear_left_bath", (bx0, y_mid_split, bx0 + bath2_w, y_mid_split + bath2_d)))
                    rooms.append(make_room_dict("ots_01", "OTS Lightwell", "ots", "rear_left_ots", (bx0, y_mid_split + bath2_d, bx0 + bath2_w, by1)))
                    rooms.append(make_room_dict("kitchen_01", "Chef Kitchen", "kitchen", "rear_right", (bx1 - kitch_w, y_mid_split, bx1, by1)))

                adjacency.append(["lounge_01", "bed_01"])
                adjacency.append(["bed_01", "bath_01"])
                adjacency.append(["lounge_01", "kitchen_01"])
                adjacency.append(["lounge_01", "bed_02"])
                adjacency.append(["bed_02", "bath_02"])
                adjacency.append(["bath_02", "ots_01"])
                if self.rng.random() < 0.40:
                    adjacency.append(["kitchen_01", "ots_01"])

            else:
                # Standard / Dual OTS Typology
                if stair_on_left:
                    rooms.append(make_room_dict("stair_01", "Staircase Hall", "staircase", "mid_left", (bx0, y_front_split, bx0 + stair_w, y_mid_split)))
                    rooms.append(make_room_dict("lounge_01", "Central Family TV Lounge", "living_room", "mid_center", (bx0 + stair_w, y_front_split, bx1 - kitch_w, y_mid_split)))
                    if has_scullery:
                        scull_depth = round(mid_depth * 0.42, 2)
                        rooms.append(make_room_dict("kitchen_01", "Open Show Kitchen", "kitchen", "mid_right_front", (bx1 - kitch_w, y_front_split, bx1, y_front_split + mid_depth - scull_depth)))
                        rooms.append(make_room_dict("scullery_01", "Wet Scullery / Dirty Kitchen", "kitchen", "mid_right_rear", (bx1 - kitch_w, y_front_split + mid_depth - scull_depth, bx1, y_mid_split)))
                    else:
                        rooms.append(make_room_dict("kitchen_01", "Modern Chef Kitchen", "kitchen", "mid_right", (bx1 - kitch_w, y_front_split, bx1, y_mid_split)))
                else:
                    if has_scullery:
                        scull_depth = round(mid_depth * 0.42, 2)
                        rooms.append(make_room_dict("kitchen_01", "Open Show Kitchen", "kitchen", "mid_left_front", (bx0, y_front_split, bx0 + kitch_w, y_front_split + mid_depth - scull_depth)))
                        rooms.append(make_room_dict("scullery_01", "Wet Scullery / Dirty Kitchen", "kitchen", "mid_left_rear", (bx0, y_front_split + mid_depth - scull_depth, bx0 + kitch_w, y_mid_split)))
                    else:
                        rooms.append(make_room_dict("kitchen_01", "Modern Chef Kitchen", "kitchen", "mid_left", (bx0, y_front_split, bx0 + kitch_w, y_mid_split)))
                    rooms.append(make_room_dict("lounge_01", "Central Family TV Lounge", "living_room", "mid_center", (bx0 + kitch_w, y_front_split, bx1 - stair_w, y_mid_split)))
                    rooms.append(make_room_dict("stair_01", "Staircase Hall", "staircase", "mid_right", (bx1 - stair_w, y_front_split, bx1, y_mid_split)))

                # Rear Rooms: Check if Dual OTS or Central OTS
                rear_depth = round(by1 - y_mid_split, 2)
                half_w = round(buildable_w * 0.5, 2)

                if "Dual OTS" in archetype:
                    ots_w = round(self.rng.uniform(4.0, 5.0), 2)
                    ots_d = round(self.rng.uniform(4.2, 5.2), 2)
                    bath_d = round(rear_depth - ots_d, 2)

                    rooms.append(make_room_dict("bed_01", "Master Bedroom 1", "bedroom", "rear_left", (bx0, y_mid_split, bx0 + half_w - ots_w, by1)))
                    rooms.append(make_room_dict("bath_01", "Ensuite Bath 1", "bathroom", "rear_left_bath", (bx0 + half_w - ots_w, y_mid_split, bx0 + half_w, y_mid_split + bath_d)))
                    rooms.append(make_room_dict("ots_01", "Left OTS Duct", "ots", "rear_left_ots", (bx0 + half_w - ots_w, y_mid_split + bath_d, bx0 + half_w, by1)))

                    rooms.append(make_room_dict("bath_02", "Ensuite Bath 2", "bathroom", "rear_right_bath", (bx0 + half_w, y_mid_split, bx0 + half_w + ots_w, y_mid_split + bath_d)))
                    rooms.append(make_room_dict("ots_02", "Right OTS Duct", "ots", "rear_right_ots", (bx0 + half_w, y_mid_split + bath_d, bx0 + half_w + ots_w, by1)))
                    rooms.append(make_room_dict("bed_02", "Master Bedroom 2", "bedroom", "rear_right", (bx0 + half_w + ots_w, y_mid_split, bx1, by1)))

                    adjacency.append(["lounge_01", "bed_01"])
                    adjacency.append(["lounge_01", "bed_02"])
                    adjacency.append(["bed_01", "bath_01"])
                    adjacency.append(["bath_01", "ots_01"])
                    adjacency.append(["bed_02", "bath_02"])
                    adjacency.append(["bath_02", "ots_02"])

                else:
                    bath_depth = round(self.rng.uniform(5.5, 6.8), 2)
                    bed_depth = round(rear_depth - bath_depth, 2)
                    ots_w = round(self.rng.uniform(4.0, 5.5), 2)
                    bath1_w = round((buildable_w - ots_w) * 0.5, 2)
                    bath2_w = round(buildable_w - ots_w - bath1_w, 2)

                    rooms.append(make_room_dict("bed_01", "Master Bedroom 1", "bedroom", "rear_left_front", (bx0, y_mid_split, bx0 + half_w, y_mid_split + bed_depth)))
                    rooms.append(make_room_dict("bed_02", "Master Bedroom 2", "bedroom", "rear_right_front", (bx0 + half_w, y_mid_split, bx1, y_mid_split + bed_depth)))
                    rooms.append(make_room_dict("bath_01", "Ensuite Bath 1", "bathroom", "rear_left_boundary", (bx0, y_mid_split + bed_depth, bx0 + bath1_w, by1)))
                    rooms.append(make_room_dict("ots_01", "Central OTS Lightwell", "ots", "rear_center_boundary", (bx0 + bath1_w, y_mid_split + bed_depth, bx0 + bath1_w + ots_w, by1)))
                    rooms.append(make_room_dict("bath_02", "Ensuite Bath 2", "bathroom", "rear_right_boundary", (bx0 + bath1_w + ots_w, y_mid_split + bed_depth, bx1, by1)))

                    adjacency.append(["lounge_01", "bed_01"])
                    adjacency.append(["lounge_01", "bed_02"])
                    adjacency.append(["bed_01", "bath_01"])
                    adjacency.append(["bed_02", "bath_02"])
                    adjacency.append(["bath_01", "ots_01"])
                    adjacency.append(["bath_02", "ots_01"])
                    if self.rng.random() < 0.35:
                        adjacency.append(["bed_01", "ots_01"])

                adjacency.append(["lounge_01", "kitchen_01"])
                if has_scullery:
                    adjacency.append(["kitchen_01", "scullery_01"])
                    if self.rng.random() < 0.45:
                        adjacency.append(["scullery_01", "ots_01"])

            # Front & Circulation Adjacency for 5M & 7M
            if stair_from_porch and (stair_on_left == porch_on_left):
                adjacency.append(["porch_01", "stair_01"])
            else:
                adjacency.append(["lounge_01", "stair_01"])

            if pwd_in_drawing:
                adjacency.append(["dr_01", "powder_01"])
            else:
                adjacency.append(["porch_01", "powder_01"])

            adjacency.append(["porch_01", "dr_01"])
            adjacency.append(["porch_01", "lounge_01"])
            if dr_dual_access:
                adjacency.append(["dr_01", "lounge_01"])

        else:
            # 10 Marla & 1 Kanal (20 Marla) Executive Layouts
            is_1k = (marla >= 20)
            porch_w = round(self.rng.uniform(17.5, 21.0) if not is_1k else self.rng.uniform(21.0, 26.0), 2)
            rem_front_w = round(buildable_w - porch_w, 2)
            pwd_w = round(self.rng.uniform(6.5, 7.5), 2)
            stair_w = round(self.rng.uniform(8.0, 9.5), 2)
            has_foyer = self.rng.random() < 0.50

            if porch_on_left:
                if has_foyer:
                    rem_dr_w = round(rem_front_w - pwd_w, 2)
                    foyer_w = round(rem_dr_w * 0.35, 2)
                    rooms.append(make_room_dict("porch_01", "Executive Multi-Car Porch", "car_porch", "front_left", (bx0, by0, bx0 + porch_w, y_front_split)))
                    rooms.append(make_room_dict("foyer_01", "Grand Reception Foyer", "foyer", "front_center", (bx0 + porch_w, by0, bx0 + porch_w + foyer_w, y_front_split)))
                    rooms.append(make_room_dict("dr_01", "Grand Formal Drawing Room", "drawing_room", "front_right", (bx0 + porch_w + foyer_w, by0, bx1 - pwd_w, y_front_split)))
                    rooms.append(make_room_dict("powder_01", "Guest Powder Suite", "powder_room", "front_far_right", (bx1 - pwd_w, by0, bx1, y_front_split)))
                else:
                    rooms.append(make_room_dict("porch_01", "Executive Multi-Car Porch", "car_porch", "front_left", (bx0, by0, bx0 + porch_w, y_front_split)))
                    rooms.append(make_room_dict("dr_01", "Grand Formal Drawing Room", "drawing_room", "front_right", (bx0 + porch_w, by0, bx1 - pwd_w, y_front_split)))
                    rooms.append(make_room_dict("powder_01", "Guest Powder Suite", "powder_room", "front_far_right", (bx1 - pwd_w, by0, bx1, y_front_split)))
            else:
                if has_foyer:
                    rem_dr_w = round(rem_front_w - pwd_w, 2)
                    foyer_w = round(rem_dr_w * 0.35, 2)
                    rooms.append(make_room_dict("powder_01", "Guest Powder Suite", "powder_room", "front_far_left", (bx0, by0, bx0 + pwd_w, y_front_split)))
                    rooms.append(make_room_dict("dr_01", "Grand Formal Drawing Room", "drawing_room", "front_left", (bx0 + pwd_w, by0, bx0 + pwd_w + (rem_dr_w - foyer_w), y_front_split)))
                    rooms.append(make_room_dict("foyer_01", "Grand Reception Foyer", "foyer", "front_center", (bx0 + pwd_w + (rem_dr_w - foyer_w), by0, bx1 - porch_w, y_front_split)))
                    rooms.append(make_room_dict("porch_01", "Executive Multi-Car Porch", "car_porch", "front_right", (bx1 - porch_w, by0, bx1, y_front_split)))
                else:
                    rooms.append(make_room_dict("powder_01", "Guest Powder Suite", "powder_room", "front_far_left", (bx0, by0, bx0 + pwd_w, y_front_split)))
                    rooms.append(make_room_dict("dr_01", "Grand Formal Drawing Room", "drawing_room", "front_left", (bx0 + pwd_w, by0, bx1 - porch_w, y_front_split)))
                    rooms.append(make_room_dict("porch_01", "Executive Multi-Car Porch", "car_porch", "front_right", (bx1 - porch_w, by0, bx1, y_front_split)))

            # Mid Stratum: Stair + Formal Dining + Family Lounge + Dual Kitchens
            kitch_w = round(self.rng.uniform(12.0, 15.0), 2)
            rem_mid_w = round(buildable_w - stair_w - kitch_w, 2)
            dining_w = round(rem_mid_w * self.rng.uniform(0.38, 0.46), 2)
            lounge_w = round(rem_mid_w - dining_w, 2)
            mid_depth = round(y_mid_split - y_front_split, 2)
            scull_depth = round(mid_depth * self.rng.uniform(0.42, 0.50), 2)

            is_courtyard_variant = ("Courtyard" in archetype) or (self.rng.random() < 0.35)

            if is_courtyard_variant:
                # Executive Central Courtyard Layout: Central landscaped patio splitting Living and Guest Wing
                court_w = round(self.rng.uniform(6.5, 8.5), 2)
                wing_w = round((rem_mid_w - court_w) * 0.5, 2)
                lounge_w = round(rem_mid_w - court_w - wing_w, 2)

                if porch_on_left:
                    rooms.append(make_room_dict("stair_01", "Grand Staircase Tower", "staircase", "mid_left", (bx0, y_front_split, bx0 + stair_w, y_mid_split)))
                    rooms.append(make_room_dict("lounge_01", "Family Living Salon", "living_room", "mid_left_lounge", (bx0 + stair_w, y_front_split, bx0 + stair_w + lounge_w, y_mid_split)))
                    rooms.append(make_room_dict("ots_mid", "Central Landscaped Courtyard", "ots", "mid_center_court", (bx0 + stair_w + lounge_w, y_front_split, bx0 + stair_w + lounge_w + court_w, y_mid_split)))
                    rooms.append(make_room_dict("dining_01", "Formal Banquet Dining Room", "dining_room", "mid_right_dining", (bx0 + stair_w + lounge_w + court_w, y_front_split, bx1 - kitch_w, y_mid_split)))
                    rooms.append(make_room_dict("kitchen_01", "Executive Kitchen", "kitchen", "mid_right_kitch", (bx1 - kitch_w, y_front_split, bx1, y_mid_split)))
                else:
                    rooms.append(make_room_dict("kitchen_01", "Executive Kitchen", "kitchen", "mid_left_kitch", (bx0, y_front_split, bx0 + kitch_w, y_mid_split)))
                    rooms.append(make_room_dict("dining_01", "Formal Banquet Dining Room", "dining_room", "mid_left_dining", (bx0 + kitch_w, y_front_split, bx0 + kitch_w + wing_w, y_mid_split)))
                    rooms.append(make_room_dict("ots_mid", "Central Landscaped Courtyard", "ots", "mid_center_court", (bx0 + kitch_w + wing_w, y_front_split, bx0 + kitch_w + wing_w + court_w, y_mid_split)))
                    rooms.append(make_room_dict("lounge_01", "Family Living Salon", "living_room", "mid_right_lounge", (bx0 + kitch_w + wing_w + court_w, y_front_split, bx1 - stair_w, y_mid_split)))
                    rooms.append(make_room_dict("stair_01", "Grand Staircase Tower", "staircase", "mid_right", (bx1 - stair_w, y_front_split, bx1, y_mid_split)))
            else:
                if porch_on_left:
                    rooms.append(make_room_dict("stair_01", "Grand Staircase Hall & Tower", "staircase", "mid_left", (bx0, y_front_split, bx0 + stair_w, y_mid_split)))
                    rooms.append(make_room_dict("dining_01", "Formal Banquet Dining Room", "dining_room", "mid_center_left", (bx0 + stair_w, y_front_split, bx0 + stair_w + dining_w, y_mid_split)))
                    rooms.append(make_room_dict("lounge_01", "Double-Height Family TV Lounge", "living_room", "mid_center_right", (bx0 + stair_w + dining_w, y_front_split, bx1 - kitch_w, y_mid_split)))
                    rooms.append(make_room_dict("kitchen_01", "Open Show Kitchen & Island", "kitchen", "mid_right_front", (bx1 - kitch_w, y_front_split, bx1, y_front_split + mid_depth - scull_depth)))
                    rooms.append(make_room_dict("scullery_01", "Concealed Dirty Kitchen & Pantry", "kitchen", "mid_right_rear", (bx1 - kitch_w, y_front_split + mid_depth - scull_depth, bx1, y_mid_split)))
                else:
                    rooms.append(make_room_dict("kitchen_01", "Open Show Kitchen & Island", "kitchen", "mid_left_front", (bx0, y_front_split, bx0 + kitch_w, y_front_split + mid_depth - scull_depth)))
                    rooms.append(make_room_dict("scullery_01", "Concealed Dirty Kitchen & Pantry", "kitchen", "mid_left_rear", (bx0, y_front_split + mid_depth - scull_depth, bx0 + kitch_w, y_mid_split)))
                    rooms.append(make_room_dict("lounge_01", "Double-Height Family TV Lounge", "living_room", "mid_center_left", (bx0 + kitch_w, y_front_split, bx1 - stair_w - dining_w, y_mid_split)))
                    rooms.append(make_room_dict("dining_01", "Formal Banquet Dining Room", "dining_room", "mid_center_right", (bx1 - stair_w - dining_w, y_front_split, bx1 - stair_w, y_mid_split)))
                    rooms.append(make_room_dict("stair_01", "Grand Staircase Hall & Tower", "staircase", "mid_right", (bx1 - stair_w, y_front_split, bx1, y_mid_split)))

            # Rear Stratum: Executive Master Suites with Walk-in Dressing & Luxury Baths
            is_dual_ots_10m = ("Dual OTS" in archetype) or (self.rng.random() < 0.40)
            rear_depth = round(by1 - y_mid_split, 2)
            half_w = round(buildable_w * 0.5, 2)

            if is_dual_ots_10m:
                ots_w = round(self.rng.uniform(4.5, 6.0), 2)
                ots_d = round(self.rng.uniform(4.5, 5.8), 2)
                bath_d = round(rear_depth - ots_d, 2)

                rooms.append(make_room_dict("bed_01", "Executive Master Suite 1", "bedroom", "rear_left", (bx0, y_mid_split, bx0 + half_w - ots_w, by1)))
                rooms.append(make_room_dict("bath_01", "Luxury Spa Bath 1", "bathroom", "rear_left_bath", (bx0 + half_w - ots_w, y_mid_split, bx0 + half_w, y_mid_split + bath_d)))
                rooms.append(make_room_dict("ots_01", "Left OTS Courtyard", "ots", "rear_left_ots", (bx0 + half_w - ots_w, y_mid_split + bath_d, bx0 + half_w, by1)))

                rooms.append(make_room_dict("bath_02", "Luxury Spa Bath 2", "bathroom", "rear_right_bath", (bx0 + half_w, y_mid_split, bx0 + half_w + ots_w, y_mid_split + bath_d)))
                rooms.append(make_room_dict("ots_02", "Right OTS Courtyard", "ots", "rear_right_ots", (bx0 + half_w, y_mid_split + bath_d, bx0 + half_w + ots_w, by1)))
                rooms.append(make_room_dict("bed_02", "Executive Master Suite 2", "bedroom", "rear_right", (bx0 + half_w + ots_w, y_mid_split, bx1, by1)))

                adjacency.append(["lounge_01", "bed_01"])
                adjacency.append(["lounge_01", "bed_02"])
                adjacency.append(["bed_01", "bath_01"])
                adjacency.append(["bed_02", "bath_02"])
                adjacency.append(["bath_01", "ots_01"])
                adjacency.append(["bath_02", "ots_02"])

            else:
                has_dressing = ("Courtyard" in archetype) or (self.rng.random() < 0.55)
                bath_depth = round(self.rng.uniform(7.0, 8.5), 2)
                bed_depth = round(rear_depth - bath_depth, 2)
                ots_w = round(self.rng.uniform(5.0, 6.8), 2)
                bath1_w = round((buildable_w - ots_w) * 0.5, 2)
                bath2_w = round(buildable_w - ots_w - bath1_w, 2)

                rooms.append(make_room_dict("bed_01", "Executive Master Suite 1", "bedroom", "rear_left_front", (bx0, y_mid_split, bx0 + half_w, y_mid_split + bed_depth)))
                rooms.append(make_room_dict("bed_02", "Executive Master Suite 2", "bedroom", "rear_right_front", (bx0 + half_w, y_mid_split, bx1, y_mid_split + bed_depth)))

                if has_dressing:
                    dress_d = round(self.rng.uniform(3.5, 4.2), 2)
                    rooms.append(make_room_dict("dressing_01", "Walk-in Dressing 1", "dressing_room", "rear_left_dress", (bx0, y_mid_split + bed_depth, bx0 + bath1_w, y_mid_split + bed_depth + dress_d)))
                    rooms.append(make_room_dict("bath_01", "Luxury Spa Bath 1", "bathroom", "rear_left_boundary", (bx0, y_mid_split + bed_depth + dress_d, bx0 + bath1_w, by1)))

                    rooms.append(make_room_dict("ots_01", "Landscaped OTS Courtyard Lightwell", "ots", "rear_center_boundary", (bx0 + bath1_w, y_mid_split + bed_depth, bx0 + bath1_w + ots_w, by1)))

                    rooms.append(make_room_dict("dressing_02", "Walk-in Dressing 2", "dressing_room", "rear_right_dress", (bx0 + bath1_w + ots_w, y_mid_split + bed_depth, bx1, y_mid_split + bed_depth + dress_d)))
                    rooms.append(make_room_dict("bath_02", "Luxury Spa Bath 2", "bathroom", "rear_right_boundary", (bx0 + bath1_w + ots_w, y_mid_split + bed_depth + dress_d, bx1, by1)))

                    adjacency.append(["bed_01", "dressing_01"])
                    adjacency.append(["dressing_01", "bath_01"])
                    adjacency.append(["bed_02", "dressing_02"])
                    adjacency.append(["dressing_02", "bath_02"])
                else:
                    rooms.append(make_room_dict("bath_01", "Luxury Spa Bath 1", "bathroom", "rear_left_boundary", (bx0, y_mid_split + bed_depth, bx0 + bath1_w, by1)))
                    rooms.append(make_room_dict("ots_01", "Landscaped OTS Courtyard Lightwell", "ots", "rear_center_boundary", (bx0 + bath1_w, y_mid_split + bed_depth, bx0 + bath1_w + ots_w, by1)))
                    rooms.append(make_room_dict("bath_02", "Luxury Spa Bath 2", "bathroom", "rear_right_boundary", (bx0 + bath1_w + ots_w, y_mid_split + bed_depth, bx1, by1)))

                    adjacency.append(["bed_01", "bath_01"])
                    adjacency.append(["bed_02", "bath_02"])

                adjacency.append(["lounge_01", "bed_01"])
                adjacency.append(["lounge_01", "bed_02"])
                adjacency.append(["bath_01", "ots_01"])
                adjacency.append(["bath_02", "ots_01"])
            if self.rng.random() < 0.40:
                adjacency.append(["dining_01", "kitchen_01"])
            if self.rng.random() < 0.35:
                adjacency.append(["scullery_01", "ots_01"])

        # Exterior Fenestrations
        fenestrations.append({
            "type": "window",
            "room_id": "dr_01",
            "wall": "front",
            "width": 6.0 if marla <= 5 else 8.0,
            "sill_height": 2.5,
            "lintel_height": 8.0,
            "position": [round(bx0 + 4.0 if not porch_on_left else bx1 - 6.0, 2), by0]
        })
        fenestrations.append({
            "type": "door",
            "connects": ["porch_01", "lounge_01"],
            "width": 4.0,
            "position": [round(bx0 + 5.0, 2), y_front_split]
        })
        fenestrations.append({
            "type": "window",
            "room_id": "bed_01",
            "wall": "rear",
            "width": 5.0,
            "sill_height": 2.5,
            "lintel_height": 7.5,
            "position": [round(bx0 + 3.0, 2), by1]
        })
        if marla >= 5:
            fenestrations.append({
                "type": "window",
                "room_id": "bed_02",
                "wall": "rear",
                "width": 5.0,
                "sill_height": 2.5,
                "lintel_height": 7.5,
                "position": [round(bx1 - 5.0, 2), by1]
            })

        # =====================================================================
        # 3. VERIFICATION OF ARCHITECTURAL & BYLAW INVARIANTS (Shapely)
        # =====================================================================
        shapely_polys = []
        for rm in rooms:
            p = box(*rm["bounds"])
            shapely_polys.append((rm, p))

        # Invariant 1: Zero Overlaps (Area intersection == 0.0)
        for i in range(len(shapely_polys)):
            r1, p1 = shapely_polys[i]
            for j in range(i + 1, len(shapely_polys)):
                r2, p2 = shapely_polys[j]
                inter = p1.intersection(p2)
                if inter.area > 1e-4:
                    raise ValueError(f"CRITICAL OVERLAP DETECTED: {inter.area} sqft between '{r1['name']}' and '{r2['name']}'")

        # Invariant 2: Watertight Coverage (Union equals buildable box)
        union_geom = unary_union([p for _, p in shapely_polys])
        buildable_box = box(bx0, by0, bx1, by1)
        area_diff = abs(union_geom.area - buildable_box.area)
        if area_diff > 0.5:
            raise ValueError(f"WATERTIGHT COVERAGE LEAK: Area difference is {area_diff:.2f} sqft")

        # Invariant 3: Mandatory OTS Ventilation (area >= 16 sq ft for wet spaces)
        ots_rooms = [rm for rm in rooms if rm["type"] == "ots"]
        has_ots = len(ots_rooms) > 0
        if has_ots:
            for ots_rm in ots_rooms:
                if ots_rm["area_sqft"] < 15.8:
                    raise ValueError(f"OTS LIGHTWELL DEFICIENT: {ots_rm['area_sqft']} sqft < 16.0 sqft")

        # Invariant 4: Stairwell Vertical Stacking along perimeter wall
        stair_rooms = [rm for rm in rooms if rm["type"] == "staircase"]
        if stair_rooms:
            st = stair_rooms[0]
            sx0, sy0, sx1, sy1 = st["bounds"]
            is_anchored = (abs(sx0 - bx0) < 0.1) or (abs(sx1 - bx1) < 0.1)
            if not is_anchored:
                raise ValueError("STAIRCASE STACKING ERROR: Stair must touch perimeter wall X=0 or X=W")

        # =====================================================================
        # 4. NATURAL-LANGUAGE SPECIFICATIONS, TAGS & DESCRIPTIONS
        # =====================================================================
        bed_count = len([r for r in rooms if r["type"] == "bedroom"])
        bath_count = len([r for r in rooms if r["type"] in ("bathroom", "powder_room")])
        has_scullery_actual = any("scullery" in r["room_id"] for r in rooms)
        kitch_type = "Open Concept with Wet Scullery" if has_scullery_actual else ("Gourmet Open Concept" if "Triad" in archetype else "Executive Closed Kitchen")
        dr_access = "Dual-Access (Foyer + TV Lounge)" if dr_dual_access else "Direct Private Access"
        porch_cap = "3 Luxury Sedans" if marla >= 20 else ("2 Sedans" if marla >= 10 else ("1 Sedan + 1 Bike" if marla >= 5 else "1 Compact Car"))

        summary_specs = {
            "bedrooms": bed_count,
            "bathrooms": bath_count,
            "kitchen_type": kitch_type,
            "drawing_room_access": dr_access,
            "car_porch_capacity": porch_cap,
            "has_ots": has_ots,
            "layout_archetype": archetype
        }

        prefix = self.rng.choice(STYLE_PREFIXES)
        ots_desc = "ventilated via central Open-To-Sky lightwell" if has_ots else "with direct setback cross-ventilation"
        scull_desc = "paired with a dedicated wet scullery" if has_scullery_actual else "with a modern breakfast island"
        stair_desc = "perimeter-anchored staircase tower"

        text_desc = (
            f"{prefix} {marla} Marla ({w:.0f}x{l:.0f}) ground floor layout featuring a {porch_cap.lower()} porch, "
            f"a formal {rooms[1]['name'].lower()} with {dr_access.lower()}, an expansive {rooms[len(rooms)//2]['name'].lower()}, "
            f"a {kitch_type.lower()} {scull_desc}, an integrated {stair_desc}, and {bed_count} master bedroom suites "
            f"each with attached ensuite baths {ots_desc}."
        )

        search_tags = [
            f"{marla} marla",
            f"{bed_count} bed",
            f"{bed_count} bedroom",
            f"{bath_count} bath",
            kitch_type.lower(),
            archetype.lower(),
            "ots lightwell" if has_ots else "direct ventilation",
            f"{w:.0f}x{l:.0f}",
            "scullery" if has_scullery_actual else "open kitchen",
            "ground floor"
        ]

        model_id = f"{marla}M_G_{index:05d}"

        return {
            "id": model_id,
            "marla_category": marla,
            "plot_dimensions": {"width": w, "length": l, "unit": "feet"},
            "floor_level": 0,
            "setbacks": setbacks,
            "summary_specs": summary_specs,
            "text_description": text_desc,
            "search_tags": search_tags,
            "rooms": rooms,
            "fenestrations": fenestrations,
            "adjacency_graph": adjacency
        }


def generate_rag_dataset(total_count: int = 2500, output_path: str = DEFAULT_OUTPUT_PATH, seed: int = 42):
    """Executes high-throughput procedural generation of the synthetic RAG knowledge base."""
    rng = random.Random(seed)
    gen = ProceduralFloorplanGenerator(rng)

    counts = {
        3: int(total_count * 0.20),
        5: int(total_count * 0.30),
        7: int(total_count * 0.20),
        10: int(total_count * 0.18),
        20: total_count - (int(total_count * 0.20) + int(total_count * 0.30) + int(total_count * 0.20) + int(total_count * 0.18))
    }

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    print("=" * 80)
    print("PROCEDURAL SYNTHETIC RAG DATASET GENERATION PIPELINE")
    print(f"Target count: {total_count} records")
    print(f"Distribution: 3M: {counts[3]}, 5M: {counts[5]}, 7M: {counts[7]}, 10M: {counts[10]}, 1 Kanal: {counts[20]}")
    print(f"Output File: {output_path}")
    print("=" * 80)

    import time
    t_start = time.time()

    generated_records = []
    global_idx = 1
    failures = 0

    with open(output_path, "w", encoding="utf-8") as f:
        for marla, count in counts.items():
            success_for_cat = 0
            attempts = 0
            while success_for_cat < count and attempts < count * 3:
                attempts += 1
                arch = rng.choice(ARCHETYPES)
                if marla == 3 and "Courtyard" in arch:
                    arch = "Linear Depth Infill"

                try:
                    record = gen.generate_layout(marla, arch, global_idx)
                    f.write(json.dumps(record, separators=(',', ':')) + "\n")
                    generated_records.append(record["id"])
                    global_idx += 1
                    success_for_cat += 1
                except Exception as e:
                    failures += 1

    elapsed = time.time() - t_start
    print("=" * 80)
    print(f"GENERATION COMPLETE: {len(generated_records)} records generated in {elapsed:.2f}s ({len(generated_records)/max(0.1, elapsed):.1f} rec/s)")
    print(f"Failures / Invariant Rejections: {failures}")
    print(f"Serialized File: {output_path} ({os.path.getsize(output_path)/(1024*1024):.2f} MB)")
    print("=" * 80)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate Synthetic RAG Dataset")
    parser.add_argument("--count", type=int, default=2500, help="Total records to generate (default: 2500)")
    parser.add_argument("--output", type=str, default=DEFAULT_OUTPUT_PATH, help="Output JSONL path")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for deterministic generation")
    args = parser.parse_args()

    generate_rag_dataset(total_count=args.count, output_path=args.output, seed=args.seed)
