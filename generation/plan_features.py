"""
ArchiCraft AI Studio — Plan Features Extractor.
Extracts structured architectural features from reference Pakistani plans (data/plans, data/plan_cards).
Used by:
- Part C: Typology Layout Solver (typology classification & selection)
- Part B: Professional Retrieval Layer (similar_plans structured distance)
"""

import os
import json
import glob
from typing import Any, Dict, List, Optional, Tuple


def extract_plan_features_from_card(card: Dict[str, Any]) -> Dict[str, Any]:
    """Extracts canonical architectural features from a single plan_cards entry."""
    pid = card.get("plan_id", "")
    w = card.get("plot_width_ft")
    l = card.get("plot_depth_ft")
    marla = card.get("plot_marla")
    floors = len(card.get("floors_present", ["ground"]))

    counts = card.get("counts", {})
    beds = counts.get("bedrooms", 0)
    baths = counts.get("bathrooms", 0)
    porch_count = counts.get("car_porch", 0)

    # Zoning per floor (front, middle, rear)
    zoning: Dict[str, List[str]] = {"front": [], "middle": [], "rear": []}
    stair_pos = "middle_left"
    porch_cars = 1

    for r in card.get("rooms", []):
        rtype = r.get("type", "")
        zone = r.get("zone", [])
        band = zone[0] if zone else "middle"
        if band in zoning and rtype:
            zoning[band].append(rtype)

        if "stair" in rtype:
            side = zone[1] if len(zone) > 1 else "left"
            stair_pos = f"{band}_{side}"

        if "porch" in rtype:
            cw = r.get("clear_w") or 0.0
            if cw >= 16.0:
                porch_cars = 2
            elif cw >= 9.0:
                porch_cars = 1

    return {
        "plan_id": pid,
        "house_id": card.get("house_id", ""),
        "floor": card.get("floor", "ground"),
        "plot_width_ft": w,
        "plot_depth_ft": l,
        "plot_marla": marla,
        "storeys": floors,
        "bedroom_count": beds,
        "bathroom_count": baths,
        "porch_cars": porch_cars if porch_count > 0 else 0,
        "stair_position": stair_pos,
        "zoning": zoning,
        "text_summary": card.get("text", ""),
        "source": card.get("source", "civilengineerspk.com reference"),
    }


def extract_all_plan_features(
    cards_path: str = "data/plan_cards/plan_cards.jsonl",
    out_path: Optional[str] = "output/audit/plan_features.json",
) -> List[Dict[str, Any]]:
    """Loads all plan cards, extracts canonical features, and saves audit JSON."""
    features_list: List[Dict[str, Any]] = []

    if os.path.exists(cards_path):
        with open(cards_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    c = json.loads(line)
                    feat = extract_plan_features_from_card(c)
                    features_list.append(feat)
                except Exception:
                    continue

    if out_path:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f_out:
            json.dump(features_list, f_out, indent=2)

    return features_list


if __name__ == "__main__":
    feats = extract_all_plan_features()
    print(f"Extracted {len(feats)} plan features to output/audit/plan_features.json.")
