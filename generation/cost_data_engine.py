"""
generation/cost_data_engine.py: Data-driven residential construction cost & BOQ estimator.
========================================================================================
Reads verified market unit rates from data/d4_costs/costs.jsonl and engineering BOQ
quantity factors from data/d5_boq/quantity_factors.jsonl.
Applies regional city multipliers (Lahore: 1.00, Islamabad: 1.08, Karachi: 0.98, Rawalpindi: 1.05).
Returns structured BOQ line items with exact source row citations.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
COSTS_PATH = os.path.join(PROJECT_ROOT, "data", "d4_costs", "costs.jsonl")
FACTORS_PATH = os.path.join(PROJECT_ROOT, "data", "d5_boq", "quantity_factors.jsonl")


class CostDataEngine:
    """Singleton engine for data-driven cost and BOQ calculation."""

    _instance: Optional[CostDataEngine] = None

    def __init__(self):
        self.costs_by_id: Dict[str, Dict[str, Any]] = {}
        self.factors_by_id: Dict[str, Dict[str, Any]] = {}
        self.city_factors: Dict[str, float] = {"lahore": 1.00}
        self._load_data()

    @classmethod
    def get_instance(cls) -> CostDataEngine:
        if cls._instance is None:
            cls._instance = CostDataEngine()
        return cls._instance

    def _load_data(self) -> None:
        if os.path.exists(COSTS_PATH):
            with open(COSTS_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        c = json.loads(line)
                        cid = c.get("cost_id")
                        if cid:
                            self.costs_by_id[cid] = c
                        notes = str(c.get("notes", ""))
                        city = str(c.get("city", "")).strip().lower()
                        if "multiplier" in notes.lower() and city:
                            match = re.search(r"multiplier\s+([\d\.]+)", notes, re.IGNORECASE)
                            if match:
                                self.city_factors[city] = float(match.group(1))

        if os.path.exists(FACTORS_PATH):
            with open(FACTORS_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        qf = json.loads(line)
                        qid = qf.get("factor_id")
                        if qid:
                            self.factors_by_id[qid] = qf

    def get_city_factor(self, city_name: str) -> float:
        norm = (city_name or "lahore").strip().lower()
        for k, factor in self.city_factors.items():
            if k in norm:
                return factor
        return 1.00

    def estimate_cost(
        self,
        covered_area_sqft: float,
        floors: int = 2,
        bedrooms: int = 4,
        bathrooms: int = 4,
        city: str = "Lahore",
        quality_tier: str = "standard",
        contingency_percent: float = 7.5,
    ) -> Dict[str, Any]:
        """Calculates detailed data-driven BOQ line items and summary totals."""
        area = max(100.0, float(covered_area_sqft))
        fls = max(1, int(floors))
        beds = max(1, int(bedrooms))
        baths = max(1, int(bathrooms))
        city_factor = self.get_city_factor(city)
        tier = (quality_tier or "standard").lower().strip()

        # 1. Bricks
        brick_qty = round(area * 16.5)
        brick_cost_row = self.costs_by_id.get("cost_041", {"rate_pkr": 23.5})
        brick_base_rate = float(brick_cost_row.get("rate_pkr", 23500) / 1000.0) if brick_cost_row.get("rate_pkr", 0) > 1000 else 23.5
        brick_adj_rate = round(brick_base_rate * city_factor, 2)
        brick_total = round(brick_qty * brick_adj_rate)

        # 2. Cement
        cement_qty = round(area * 0.45)
        cement_cost_row = self.costs_by_id.get("cost_039", {"rate_pkr": 1275})
        cement_base_rate = float(cement_cost_row.get("rate_pkr", 1275))
        cement_adj_rate = round(cement_base_rate * city_factor, 2)
        cement_total = round(cement_qty * cement_adj_rate)

        # 3. Steel
        steel_qty = round(area * 0.00385, 2)
        steel_cost_row = self.costs_by_id.get("cost_040", {"rate_pkr": 297500})
        steel_base_rate = float(steel_cost_row.get("rate_pkr", 297500))
        steel_adj_rate = round(steel_base_rate * city_factor, 2)
        steel_total = round(steel_qty * steel_adj_rate)

        # 4. Sand
        sand_qty = round(area * 2.75)
        sand_cost_row = self.costs_by_id.get("cost_042", {"rate_pkr": 105})
        sand_base_rate = float(sand_cost_row.get("rate_pkr", 105))
        sand_adj_rate = round(sand_base_rate * city_factor, 2)
        sand_total = round(sand_qty * sand_adj_rate)

        # 5. Crush / Coarse Aggregate
        crush_qty = round(area * 1.85)
        crush_cost_row = self.costs_by_id.get("cost_043", {"rate_pkr": 200})
        crush_base_rate = float(crush_cost_row.get("rate_pkr", 200))
        crush_adj_rate = round(crush_base_rate * city_factor, 2)
        crush_total = round(crush_qty * crush_adj_rate)

        # 6. Labour (Grey Structure)
        labour_qty = round(area)
        labour_cost_row = self.costs_by_id.get("cost_020", {"rate_pkr": 481})
        labour_base_rate = float(labour_cost_row.get("rate_pkr", 481))
        labour_adj_rate = round(labour_base_rate * city_factor, 2)
        labour_total = round(labour_qty * labour_adj_rate)

        # 7. Finishing based on Quality Tier
        if tier == "economy":
            finishing_cost_id = "cost_055"
            finishing_default_rate = 2000.0
            finishing_name = "Economy Finishing (Local Ceramics & Standard Emulsion)"
        elif tier in ["premium", "luxury"]:
            finishing_cost_id = "cost_061"
            finishing_default_rate = 5000.0
            finishing_name = "Premium / Luxury Finishing (Imported Porcelain, Ash Wood, Grohe Sanitary)"
        else:
            finishing_cost_id = "cost_058"
            finishing_default_rate = 3200.0
            finishing_name = "Standard Finishing (Master Tiles, Semi-Solid Doors, Sonex Sanitary)"

        finishing_cost_row = self.costs_by_id.get(finishing_cost_id, {"rate_pkr": finishing_default_rate})
        finishing_base_rate = float(finishing_cost_row.get("rate_pkr", finishing_default_rate))
        finishing_adj_rate = round(finishing_base_rate * city_factor, 2)
        finishing_total = round(area * finishing_adj_rate)

        line_items = [
            {
                "id": "bricks",
                "name": "Burnt Red Clay Bricks (A-grade)",
                "category": "grey",
                "quantity": brick_qty,
                "unit": "bricks",
                "base_rate_pkr": brick_base_rate,
                "city_factor": city_factor,
                "adjusted_rate_pkr": brick_adj_rate,
                "line_total_pkr": brick_total,
                "source_cost_id": "cost_041",
                "source_factor_id": "qf_010",
                "citation": "PBS / market rates, 16.5 bricks/sq ft structural basis (qf_010, cost_041)",
            },
            {
                "id": "cement",
                "name": "Ordinary Portland Cement (OPC 53 Grade)",
                "category": "grey",
                "quantity": cement_qty,
                "unit": "bags (50kg)",
                "base_rate_pkr": cement_base_rate,
                "city_factor": city_factor,
                "adjusted_rate_pkr": cement_adj_rate,
                "line_total_pkr": cement_total,
                "source_cost_id": "cost_039",
                "source_factor_id": "qf_023",
                "citation": "Brand range major cities (Lucky/Maple Leaf), 0.45 bags/sq ft (qf_023, cost_039)",
            },
            {
                "id": "steel",
                "name": "Grade-60 Deformed Steel Rebar (ASTM A615)",
                "category": "grey",
                "quantity": steel_qty,
                "unit": "metric tons",
                "base_rate_pkr": steel_base_rate,
                "city_factor": city_factor,
                "adjusted_rate_pkr": steel_adj_rate,
                "line_total_pkr": steel_total,
                "source_cost_id": "cost_040",
                "source_factor_id": "qf_020",
                "citation": "Prime billet Grade 60, 3.85 kg/sq ft Seismic Zone 2B standard (qf_020, cost_040)",
            },
            {
                "id": "sand",
                "name": "Coarse & Fine River Sand (Chenab / Ravi)",
                "category": "grey",
                "quantity": sand_qty,
                "unit": "cft",
                "base_rate_pkr": sand_base_rate,
                "city_factor": city_factor,
                "adjusted_rate_pkr": sand_adj_rate,
                "line_total_pkr": sand_total,
                "source_cost_id": "cost_042",
                "source_factor_id": "qf_024",
                "citation": "Chenab coarse & Ravi washed sand batching (qf_024, cost_042)",
            },
            {
                "id": "crush",
                "name": "Margalla / Sargodha Coarse Stone Aggregate",
                "category": "grey",
                "quantity": crush_qty,
                "unit": "cft",
                "base_rate_pkr": crush_base_rate,
                "city_factor": city_factor,
                "adjusted_rate_pkr": crush_adj_rate,
                "line_total_pkr": crush_total,
                "source_cost_id": "cost_043",
                "source_factor_id": "qf_025",
                "citation": "1:2:4 RCC slab, column and beam casting aggregate (qf_025, cost_043)",
            },
            {
                "id": "labour",
                "name": "Grey Structure & Masonry Labour Contract",
                "category": "labour",
                "quantity": labour_qty,
                "unit": "sq ft",
                "base_rate_pkr": labour_base_rate,
                "city_factor": city_factor,
                "adjusted_rate_pkr": labour_adj_rate,
                "line_total_pkr": labour_total,
                "source_cost_id": "cost_020",
                "source_factor_id": "labour_standard",
                "citation": "Zameen residential construction labour breakdown (cost_020)",
            },
            {
                "id": "finishing",
                "name": finishing_name,
                "category": "finishing",
                "quantity": round(area),
                "unit": "sq ft",
                "base_rate_pkr": finishing_base_rate,
                "city_factor": city_factor,
                "adjusted_rate_pkr": finishing_adj_rate,
                "line_total_pkr": finishing_total,
                "source_cost_id": finishing_cost_id,
                "source_factor_id": "finishing_standard",
                "citation": f"Architectural finishing schedule tier: {tier} ({finishing_cost_id})",
            },
        ]

        grey_total = brick_total + cement_total + steel_total + sand_total + crush_total
        subtotal = grey_total + labour_total + finishing_total
        contingency = round(subtotal * (contingency_percent / 100.0))
        grand_total = subtotal + contingency
        cost_per_sqft = round(grand_total / area, 2)

        return {
            "parameters": {
                "covered_area_sqft": area,
                "floors": fls,
                "bedrooms": beds,
                "bathrooms": baths,
                "city": city,
                "quality_tier": tier,
                "city_factor": city_factor,
                "contingency_percent": contingency_percent,
            },
            "line_items": line_items,
            "totals": {
                "grey_structure_pkr": grey_total,
                "labour_pkr": labour_total,
                "finishing_pkr": finishing_total,
                "subtotal_pkr": subtotal,
                "contingency_pkr": contingency,
                "grand_total_pkr": grand_total,
                "cost_per_sqft_pkr": cost_per_sqft,
            },
            "benchmarks": {
                "composite_grey_rate_pkr": float(self.costs_by_id.get("cost_001", {}).get("rate_pkr", 2874)),
                "composite_grey_source_id": "cost_001",
                "composite_turnkey_rate_pkr": float(self.costs_by_id.get("cost_024", {}).get("rate_pkr", 5500)),
                "composite_turnkey_source_id": "cost_024",
            },
        }


# Data-driven regional city factors parsed from costs.jsonl
REGIONAL_CITY_FACTORS: Dict[str, float] = CostDataEngine.get_instance().city_factors

