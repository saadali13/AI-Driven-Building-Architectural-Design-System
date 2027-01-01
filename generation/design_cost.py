"""
generation/design_cost.py - construction cost of THIS design, from its own measured quantities.

1. Quantities are measured from the checked layout (the same geometry as the 2D plans, elevation and 3D):
   brick walls (openings deducted), RCC slabs, stairs, plinth, foundations, plaster / paint, floor finishes
   by room use, doors / windows / fixtures, boundary wall, driveway.
2. Materials follow from the quantities by standard mix ratios (labelled: engineering default, unverified).
3. Prices come only from data/d4_costs/costs.jsonl rows (each cited by cost_id, source and date).  Items
   without a verified unit price are listed with their quantity and marked "no verified unit price"; the
   finishing package is priced by the sourced finishing rate per sq ft of covered area instead.
4. Cross-check: the same house at the sourced market turnkey rate for the city and tier.
No synthetic / test data is read.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

from shapely.geometry import Polygon

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COSTS_PATH = os.path.join(PROJECT_ROOT, "data", "d4_costs", "costs.jsonl")
UNVERIFIED = "engineering default, unverified"

# standard consumption ratios (textbook / PWD practice) - engineering defaults, unverified
RATIO = {
    "bricks_per_cft": 13.5,               # 9" x 4.5" x 3" bricks with 3/8" joints
    "mortar_dry_cft_per_cft_brick": 0.30 * 1.27,   # 30 % mortar, wet -> dry 1.27
    "masonry_mix": (1, 6),                # cement : sand
    "concrete_dry_factor": 1.54,          # wet -> dry volume
    "slab_mix": (1, 2, 4),                # cement : sand : crush
    "slab_steel_kg_per_cft": 4.9,         # ~1 % steel by volume (490 lb/cft x 1 %), in kg
    "plaster_thickness_ft": 0.5 / 12,     # 1/2"
    "plaster_dry_factor": 1.27,
    "plaster_mix": (1, 4),
    "cement_bag_cft": 1.25,
    "foundation_w_ft": 2.0,               # strip footing under ground floor walls
    "foundation_d_ft": 3.0,
    "pcc_mix": (1, 4, 8),
    "pcc_thickness_ft": 0.33,             # 4" PCC under floors
    "contingency_pct": 5.0,
}
CITY_OF_AUTH = {"DHA_LAHORE": "Lahore", "LDA": "Lahore", "DHA": "Lahore", "CDA": "Islamabad",
                "RDA": "Rawalpindi", "KDA": "Karachi", "SBCA": "Karachi", "DHA_KARACHI": "Karachi",
                "FDA": "Faisalabad", "MDA": "Multan", "PDA": "Peshawar", "DHA_PESHAWAR": "Peshawar", "QDA": "Quetta", "DHA_QUETTA": "Quetta", "DHA_MULTAN": "Multan",
                "DHA_GUJRANWALA": "Gujranwala", "DHA_ISLAMABAD": "Islamabad"}


def _knowledge_overlay(kind, rows):
    """Regulation / cost changes approved in the admin console (store.knowledge), laid over the source rows.
    Never fails a design: on any problem the source rows are used unchanged."""
    try:
        from store import knowledge as _k
        return _k.overlay_rules(rows) if kind == "rule" else _k.overlay_costs(rows)
    except Exception:
        return rows


def _load_costs() -> List[Dict[str, Any]]:
    rows = []
    if os.path.exists(COSTS_PATH):
        with open(COSTS_PATH, "r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    if "synthetic" in str(r.get("status", "")).lower():
                        continue
                    rows.append(r)
    return _knowledge_overlay("cost", rows)


def _pick(rows, item_words: Tuple[str, ...], unit_words: Tuple[str, ...], city: str, tier: Optional[str] = None,
          category: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Best sourced row: the item words, the unit, the city (else national), the tier (else any)."""
    cands = [r for r in rows if all(w in r["item_en"].lower() for w in item_words)
             and any(u in r["unit"].lower() for u in unit_words)
             and (category is None or r["category"] == category)]
    if not cands:
        return None

    # a price a verified contractor proposed and an administrator approved: used first in its own city, never elsewhere
    cands = [r for r in cands if not r.get("contractor_approved") or str(r.get("city", "")).lower() == city.lower()]
    if not cands:
        return None

    def score(r):
        c = str(r.get("city", "")).lower()
        s = 10 if r.get("contractor_approved") and (not tier or str(r.get("quality_tier", "")).lower() in (tier, "varies", "unknown")) else 0
        if c == city.lower():
            s += 4
        elif "pakistan" in c:
            s += 2
        if tier and str(r.get("quality_tier", "")).lower() == tier:
            s += 3
        elif tier and str(r.get("quality_tier", "")).lower() in ("varies", "unknown"):
            s += 1
        yr = str(r.get("rate_date") or "")[:4]
        s += (int(yr) if yr.isdigit() else 0) / 10000.0
        return s
    return max(cands, key=score)


def _src(r: Optional[Dict[str, Any]]) -> str:
    if not r:
        return "no verified unit price"
    src = r.get("source") or {}
    return f"{r['cost_id']}: {src.get('document', '')[:70]} ({r.get('rate_date', src.get('year', ''))}, {r.get('city')})"


# --------------------------------------------------------------------------------------------------
# Front works with no sourced unit price in data/d4_costs: an ALLOWANCE per unit, shown separately from the sourced
# total and labelled as an engineering default to be replaced by a contractor quote (PKR, 2026).
FRONT_ALLOWANCE = {
    "gate_ms": (3500, "sq ft"), "gate_ornamental": (6500, "sq ft"), "gate_timber": (5500, "sq ft"),
    "cladding_stone": (650, "sq ft"), "cladding_marble": (950, "sq ft"), "cladding_wood": (800, "sq ft"),
    "cladding_brick": (350, "sq ft"), "glass_slot": (1800, "sq ft"), "fins": (1500, "rft"), "jaali": (1200, "sq ft"),
    "soffit_wood": (850, "sq ft"), "soffit_plaster": (250, "sq ft"), "pergola": (2200, "sq ft"),
    "roof_tiles": (450, "sq ft"), "boundary_panel": (6000, "nos"), "light": (4500, "nos"), "tree": (3500, "nos"),
    "hedge": (400, "rft"), "planter": (6000, "nos"), "paving_pavers": (220, "sq ft"), "paving_stone": (380, "sq ft"),
    "paving_plain": (150, "sq ft"),
}
_GATE_CLASS = {"ornamental_cast": "gate_ornamental", "arched_iron": "gate_ornamental", "timber_panel": "gate_timber",
               "timber_arched": "gate_timber"}


def front_quantities(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Quantities of the chosen street front (generation.front_compose spec): the same boxes the elevation and the
    3D draw."""
    fq: Dict[str, Any] = {"items": [], "rcc_cft": 0.0, "masonry_cft": 0.0}

    def add(key, label, qty, note=""):
        if qty > 0.01:
            fq["items"].append({"key": key, "item": label, "quantity": round(qty, 1),
                                "unit": FRONT_ALLOWANCE[key][1], "note": note})
    bd = spec["boundary"]
    for g in bd["gates"]:
        key = _GATE_CLASS.get(g["type"], "gate_ms")
        add(key, f"{'Car' if g['kind'] == 'car' else 'Wicket'} gate - {bd['gate_label']}",
            (g["x1"] - g["x0"]) * (g["h"] - 0.2), f"{g['x1'] - g['x0']:.1f} x {g['h'] - 0.2:.1f} ft")
    for p in bd["pillars"]:
        fq["masonry_cft"] += (p["x1"] - p["x0"]) * (bd["t"] + 0.35) * p["h"]
    for b in spec["boxes"]:
        w, d, h = b["x1"] - b["x0"], b["y1"] - b["y0"], b["z1"] - b["z0"]
        k = b["kind"]
        if k in ("frame", "pilaster", "pergola_post"):
            fq["rcc_cft"] += w * d * h
        elif k == "cladding":
            add(f"cladding_{b['material'] if b['material'] in ('stone', 'marble', 'wood', 'brick') else 'stone'}",
                f"Feature wall cladding ({b['material']})", w * h)
        elif k == "glass_slot":
            add("glass_slot", "Full-height glazing (vertical slot)", w * h)
        elif k == "fin":
            add("fins", "Vertical fins", h)
        elif k == "jaali":
            add("jaali", "Jaali screen", w * h)
        elif k == "soffit":
            add("soffit_wood" if b["material"] == "wood" else "soffit_plaster", f"Soffit / fascia ({b['material']})",
                w * (d + h))
        elif k == "pergola_beam":
            slats = [s for s in spec["boxes"] if s["kind"] == "pergola_slat"]
            depth = (max(s["y1"] for s in slats) - b["y0"]) if slats else d
            add("pergola", "Roof-terrace pergola", w * depth)
        elif k == "roof_tiles" and b["z0"] <= min(x["z0"] for x in spec["boxes"] if x["kind"] == "roof_tiles"):
            add("roof_tiles", "Clay roof tiles (hip roof)", w * d * 1.12, "plan area x 1.12 for the slope")
        elif k == "boundary_panel":
            add("boundary_panel", "Decorative boundary wall panel", 1)
        elif k == "light":
            add("light", "Exterior wall / pillar light", 1)
    add("tree", "Trees (front lawn)", len(spec.get("trees", [])))
    add("hedge", "Clipped hedge behind the boundary wall", sum(hd["x1"] - hd["x0"] for hd in spec.get("hedges", [])))
    add("planter", "Planters on gate pillars", len(spec.get("planters", [])))
    for pv in spec.get("paving", []):
        add(f"paving_{pv['kind'] if pv['kind'] in ('pavers', 'stone', 'plain') else 'plain'}",
            f"Paved apron at the gate ({pv['kind']})", (pv["x1"] - pv["x0"]) * (pv["y1"] - pv["y0"]))
    for rb in spec.get("recessed_balcony", []):
        fq["rcc_cft"] += (rb["x1"] - rb["x0"]) * (rb["y_back"] - rb["y"]) * 0.5
    merged: Dict[str, Dict[str, Any]] = {}
    for it in fq["items"]:      # one line per item kind
        m = merged.setdefault(it["item"], dict(it, quantity=0.0))
        m["quantity"] = round(m["quantity"] + it["quantity"], 1)
    fq["items"] = list(merged.values())
    fq["rcc_cft"] = round(fq["rcc_cft"], 1)
    fq["masonry_cft"] = round(fq["masonry_cft"], 1)
    return fq


def measure(layout: Dict[str, Any], front: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Quantities of the design, measured from the checked layout geometry (and the chosen street front)."""
    from generation import angled
    from generation.scene3d import build_scene
    from generation.drawing_model import DrawingModelGenerator
    sc = build_scene(layout, front=front) if front is not None else build_scene(layout)
    H = sc["heights"]
    dmg = DrawingModelGenerator()
    floors = sorted(layout.get("floors", []), key=lambda f: int(f.get("level", 0)))
    storeys = int(layout.get("storeys") or 1)
    q: Dict[str, Any] = {"per_floor": [], "finish_sqft": {}, "doors": 0, "main_doors": 0, "arches": 0, "windows": 0,
                         "ventilators": 0, "fixtures": {}}
    brick_cft = wall_len = wall_face = 0.0
    gf_wall_len = 0.0
    for fi, f in enumerate(floors):
        lv = int(f.get("level", fi))
        roof = lv >= storeys
        wall_h = H["mumty"] if roof else H["ftf"] - H["slab"]
        dm = dmg.compile_floor_model(layout, floor_idx=fi, is_furnishing=True)
        f_cft = f_len = 0.0
        for w in dm.get("walls", []):
            try:
                a = Polygon(w["exterior"], w.get("interiors") or []).area
            except Exception:
                a = float(w.get("area_sqft", 0) or 0)
            t = float(w.get("thickness_ft", 0.75) or 0.75)
            f_cft += a * wall_h
            f_len += a / max(t, 0.1)
        # sill and lintel masonry inside the cut openings
        op_area = 0.0
        for o in sc["openings"]:
            if o["level"] != lv:
                continue
            width = o["e"] - o["s"]
            thick = o["t1"] - o["t0"]
            f_cft += width * thick * (o["sill"] + max(0.0, o["top"] - o["head"]))
            op_area += width * (o["head"] - o["sill"])
            k = o["kind"]
            if k == "window":
                q["windows"] += 1
            elif k == "ventilator":
                q["ventilators"] += 1
            elif k == "arch":
                q["arches"] += 1
            elif k.startswith("main"):
                q["main_doors"] += 1
            else:
                q["doors"] += 1
        brick_cft += f_cft
        wall_len += f_len
        wall_face += max(0.0, 2.0 * f_len * wall_h - 2.0 * op_area)
        if lv == 0:
            gf_wall_len = f_len
        covered = sum(angled.area(r) for r in f.get("rooms", [])
                      if str(r.get("category")) not in ("outdoor", "lawn", "ots", "pool", "void", "porch", "terrace",
                                                         "balcony", "garden")
                      and "PASSAGE" not in str(r.get("name", "")).upper())
        porch = sum(angled.area(r) for r in f.get("rooms", []) if str(r.get("category")) == "porch")
        q["per_floor"].append({"level": lv, "label": f.get("label"), "covered_sqft": round(covered, 1),
                               "porch_sqft": round(porch, 1), "wall_len_ft": round(f_len, 1),
                               "brick_cft": round(f_cft, 1), "roof_block": roof})
        for it in f.get("furniture") or []:
            t = str(it.get("type", ""))
            for key in ("water_closet", "wash_basin", "shower", "kitchen_sink", "cooking_hob", "kitchen_counter"):
                if t.startswith(key):
                    q["fixtures"][key] = q["fixtures"].get(key, 0) + 1
    slab_area = sum((s["x1"] - s["x0"] - 0.4) * (s["y1"] - s["y0"] - 0.4) for s in sc["slabs"])
    stair_cft = 0.0
    for st in sc["stairs"]:
        for s in st["steps"]:
            stair_cft += (s[2] - s[0]) * (s[3] - s[1]) * 0.55
        ld = st["landing"]
        stair_cft += (ld[2] - ld[0]) * (ld[3] - ld[1]) * 0.5
    floor_area = 0.0
    for fl in sc["floors"]:
        a = (fl["x1"] - fl["x0"]) * (fl["y1"] - fl["y0"])
        q["finish_sqft"][fl["finish"]] = round(q["finish_sqft"].get(fl["finish"], 0.0) + a, 1)
        if fl["level"] == 0 and fl["finish"] != "terrace_tile":
            floor_area += a
    plinth_area = sum(Polygon(p).area for p in (sc.get("plinth") or []))
    W, L = sc["plot"]["w"], sc["plot"]["l"]
    gate = sc["boundary"].get("gate")
    gate_w = (gate[1] - gate[0]) if gate else 0.0
    bw_front = max(0.0, W - gate_w) * sc["boundary"]["h_front"]
    if front is not None:     # the front wall is exactly the spec's segments (car gate, wicket gate and pillars excluded)
        bw_front = sum(b - a for a, b in front["boundary"]["segments"]) * front["boundary"]["h"]
    bw_rest = (2 * L + W) * sc["boundary"]["h"]
    drive = sum((s["x1"] - s["x0"]) * (s["y1"] - s["y0"]) for s in sc["site"] if s["kind"] == "paving")
    covered_total = sum(p["covered_sqft"] for p in q["per_floor"])
    q.update({
        "covered_sqft": round(covered_total, 1),
        "porch_sqft": round(sum(p["porch_sqft"] for p in q["per_floor"]), 1),
        "brick_masonry_cft": round(brick_cft, 1),
        "wall_length_ft": round(wall_len, 1),
        "plaster_sqft": round(wall_face, 1),
        "ceiling_sqft": round(slab_area, 1),
        "slab_concrete_cft": round(slab_area * H["slab"], 1),
        "stair_concrete_cft": round(stair_cft, 1),
        "plinth_sqft": round(plinth_area, 1),
        "plinth_masonry_cft": round(gf_wall_len * 0.75 * H["plinth"], 1),
        "foundation_cft": round(gf_wall_len * RATIO["foundation_w_ft"] * RATIO["foundation_d_ft"], 1),
        "floor_pcc_cft": round(floor_area * RATIO["pcc_thickness_ft"], 1),
        "boundary_wall_cft": round((bw_front + bw_rest) * 0.75, 1),
        "boundary_wall_sqft_face": round(2 * (bw_front + bw_rest), 1),
        "paving_sqft": round(drive, 1),
        "storeys": storeys,
    })
    if front is not None:
        q["front"] = front_quantities(front)
        q["boundary_wall_cft"] = round(q["boundary_wall_cft"] + q["front"]["masonry_cft"], 1)
    return q


def estimate(layout: Dict[str, Any], city: Optional[str] = None, tier: str = "standard",
             front: Optional[Dict[str, Any]] = None, quantities: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    rows = _load_costs()
    auth = str(layout.get("authority") or "LDA").upper()
    city = city or CITY_OF_AUTH.get(auth, CITY_OF_AUTH.get(auth.split("_")[0], "Lahore"))
    tier = (tier or "standard").lower()
    tier = {"balanced": "standard", "budget": "economy", "basic": "economy", "low": "economy", "high": "premium",
            "luxury": "premium", "mid": "standard", "medium": "standard"}.get(tier, tier)
    if tier not in ("economy", "standard", "premium"):
        tier = "standard"
    q = quantities or measure(layout, front=front)
    boq: List[Dict[str, Any]] = []

    def line(group, item, qty, unit, row, rate_scale=1.0, basis="measured from the design"):
        rate = float(row["rate_pkr"]) * rate_scale if row else None
        amt = round(qty * rate) if rate is not None else None
        boq.append({"group": group, "item": item, "quantity": round(qty, 2), "unit": unit,
                    "rate_pkr": round(rate, 2) if rate is not None else None, "amount_pkr": amt,
                    "rate_source": _src(row), "quantity_basis": basis,
                    **({"contractor": row.get("contractor_name") or "Verified contractor", "approved_on": row.get("approved_on")}
                       if row and row.get("contractor_approved") else {})})
        return amt or 0

    def newer(a, b):
        """The approved contractor price of the two, when only one is (bricks per brick / per 1000, steel per kg / ton)."""
        return b if b and (not a or (b.get("contractor_approved") and not a.get("contractor_approved"))) else a

    cem = _pick(rows, ("cement",), ("bag",), city)
    steel_kg = _pick(rows, ("steel",), ("kg",), city)
    steel_t = _pick(rows, ("steel",), ("ton",), city)
    brick_1 = _pick(rows, ("brick",), ("per brick",), city)
    brick_k = _pick(rows, ("brick",), ("1000",), city)
    sand = _pick(rows, ("sand",), ("cft",), city)
    crush = _pick(rows, ("crush",), ("cft",), city)

    # ---- materials from measured quantities --------------------------------------------------
    masonry = q["brick_masonry_cft"] + q["plinth_masonry_cft"] + q["boundary_wall_cft"] + q["foundation_cft"] * 0.6
    bricks = masonry * RATIO["bricks_per_cft"]
    mortar = masonry * RATIO["mortar_dry_cft_per_cft_brick"]
    c_m, s_m = RATIO["masonry_mix"]
    cement_cft = mortar * c_m / (c_m + s_m)
    sand_cft = mortar * s_m / (c_m + s_m)
    concrete = q["slab_concrete_cft"] + q["stair_concrete_cft"] + (q.get("front") or {}).get("rcc_cft", 0.0)
    dry = concrete * RATIO["concrete_dry_factor"]
    a, b, c = RATIO["slab_mix"]
    cement_cft += dry * a / (a + b + c)
    sand_cft += dry * b / (a + b + c)
    crush_cft = dry * c / (a + b + c)
    pcc = q["floor_pcc_cft"] + q["foundation_cft"] * 0.4
    pdry = pcc * RATIO["concrete_dry_factor"]
    a2, b2, c2 = RATIO["pcc_mix"]
    cement_cft += pdry * a2 / (a2 + b2 + c2)
    sand_cft += pdry * b2 / (a2 + b2 + c2)
    crush_cft += pdry * c2 / (a2 + b2 + c2)
    plaster_area = q["plaster_sqft"] + q["ceiling_sqft"] + q["boundary_wall_sqft_face"]
    pl = plaster_area * RATIO["plaster_thickness_ft"] * RATIO["plaster_dry_factor"]
    c3, s3 = RATIO["plaster_mix"]
    cement_cft += pl * c3 / (c3 + s3)
    sand_cft += pl * s3 / (c3 + s3)
    cement_bags = cement_cft / RATIO["cement_bag_cft"]
    steel = concrete * RATIO["slab_steel_kg_per_cft"]
    basis = f"measured quantities x standard ratios ({UNVERIFIED})"
    grey = 0
    if brick_1 and newer(brick_1, brick_k) is brick_1:
        grey += line("Grey structure materials", "Bricks (first class)", bricks, "nos", brick_1, basis=basis)
    else:
        grey += line("Grey structure materials", "Bricks (A-grade)", bricks, "nos", brick_k, 1 / 1000.0, basis=basis)
    grey += line("Grey structure materials", "Cement OPC 50 kg", cement_bags, "bags", cem, basis=basis)
    if steel_kg and newer(steel_kg, steel_t) is steel_kg:
        grey += line("Grey structure materials", "Steel Grade 60", steel, "kg", steel_kg, basis=basis)
    else:
        grey += line("Grey structure materials", "Steel Grade 60", steel / 1000.0, "ton", steel_t, basis=basis)
    grey += line("Grey structure materials", "Sand", sand_cft, "cft", sand, basis=basis)
    grey += line("Grey structure materials", "Crush / coarse aggregate", crush_cft, "cft", crush, basis=basis)

    # ---- labour: sourced labour share per sq ft of covered area ---------------------------------
    lab = _pick(rows, ("labour share",), ("sq ft",), city, category="labour_only")
    covered = q["covered_sqft"] + q["porch_sqft"]
    labour = line("Labour", "Grey structure labour (sourced labour share per sq ft covered)", covered, "sq ft", lab)

    # ---- finishing: sourced finishing rate; design finish quantities listed for information ------
    fin = _pick(rows, ("finishing only",), ("sq ft",), city, tier=tier)
    finishing = line("Finishing", f"Finishing package ({tier}): tiles, doors, windows, sanitary, kitchen, "
                                  f"electrical, paint", q["covered_sqft"], "sq ft covered", fin)
    for name, qty, unit in (("Floor tiles (kitchen, utility)", q["finish_sqft"].get("tile", 0), "sq ft"),
                            ("Bath wall/floor tiles (floor area)", q["finish_sqft"].get("bath_tile", 0), "sq ft"),
                            ("Marble flooring (living areas)", q["finish_sqft"].get("marble", 0), "sq ft"),
                            ("Wooden flooring (bedrooms)", q["finish_sqft"].get("wood", 0), "sq ft"),
                            ("Terrace tiles", q["finish_sqft"].get("terrace_tile", 0), "sq ft"),
                            ("Plaster / paint surface", plaster_area, "sq ft"),
                            ("Doors", q["doors"] + q["main_doors"], "nos"),
                            ("Windows and ventilators", q["windows"] + q["ventilators"], "nos"),
                            ("WCs", q["fixtures"].get("water_closet", 0), "nos"),
                            ("Wash basins", q["fixtures"].get("wash_basin", 0), "nos"),
                            ("Showers", q["fixtures"].get("shower", 0), "nos"),
                            ("Kitchen sinks", q["fixtures"].get("kitchen_sink", 0), "nos")):
        if qty:
            boq.append({"group": "Finishing (included in the package above)", "item": name, "quantity": round(qty, 1),
                        "unit": unit, "rate_pkr": None, "amount_pkr": None,
                        "rate_source": "no verified unit price (covered by the finishing package rate)",
                        "quantity_basis": "measured from the design"})
    paving = q["paving_sqft"]
    if paving:
        boq.append({"group": "External works", "item": "Driveway / path paving", "quantity": paving, "unit": "sq ft",
                    "rate_pkr": None, "amount_pkr": None, "rate_source": "no verified unit price",
                    "quantity_basis": "measured from the design"})
    # ---- basement (generation.amenities): sourced basement grey-structure rate + the finishing rate ------------
    basement = 0
    b_area = float(((layout.get("basement_floor") or {}).get("area_sqft")) or 0.0)
    if b_area > 0:
        b_row = _pick(rows, ("basement",), ("sq ft",), city)
        basement += line("Basement", "Basement grey structure (excavation, RCC retaining walls, raft slab, "
                                     "waterproofing - sourced composite rate)", b_area, "sq ft", b_row,
                         basis="basement area measured from the design")
        basement += line("Basement", f"Basement finishing ({tier})", b_area, "sq ft", fin,
                         basis="basement area measured from the design")
    subtotal = grey + labour + finishing + basement
    cont = round(subtotal * RATIO["contingency_pct"] / 100.0)
    total = subtotal + cont
    # ---- front works of the chosen front: measured quantities x allowance rates (no sourced price) ------------
    front_allow = 0
    for it in (q.get("front") or {}).get("items", []):
        rate, unit = FRONT_ALLOWANCE[it["key"]]
        amt = round(it["quantity"] * rate)
        front_allow += amt
        boq.append({"group": "Front works (allowance - replace with a contractor quote)", "item": it["item"],
                    "quantity": it["quantity"], "unit": unit, "rate_pkr": rate, "amount_pkr": amt,
                    "rate_source": f"allowance: {UNVERIFIED} (no sourced unit price in the cost table)",
                    "quantity_basis": "measured from the chosen front (same elements as the elevation and 3D)"
                                      + (f"; {it['note']}" if it.get("note") else "")})
    # ---- cross-check against the sourced market turnkey rate ------------------------------------
    tk = _pick(rows, ("turnkey",), ("sq ft",), city, tier=tier)
    market = round(float(tk["rate_pkr"]) * covered) if tk else None
    # every sourced turnkey rate, one per source (its own city and tier when it has them): the same covered area x
    # that source's published rate, so the client sees each website's figure by name
    by_src: Dict[str, Dict[str, Any]] = {}
    for r_ in rows:
        if r_.get("contractor_approved") and str(r_.get("city", "")).lower() != city.lower():
            continue
        if "turnkey" not in r_["item_en"].lower() or "sq ft" not in r_["unit"].lower():
            continue
        name_ = (r_.get("source") or {}).get("document", "").split(",")[0].strip() or r_["cost_id"]
        c_ = str(r_.get("city", "")).lower()
        t_ = str(r_.get("quality_tier", "")).lower()
        sc_ = (4 if c_ == city.lower() else (2 if "pakistan" in c_ else 0)) + \
            (3 if t_ == tier else (1 if t_ in ("unknown", "varies") else 0))
        if name_ not in by_src or sc_ > by_src[name_]["_s"]:
            by_src[name_] = dict(r_, _s=sc_)
    market_sources = []
    for name_, r_ in sorted(by_src.items(), key=lambda kv: float(kv[1]["rate_pkr"])):
        rate_ = float(r_["rate_pkr"])
        market_sources.append({
            "source": name_, "url": (r_.get("source") or {}).get("url"), "cost_id": r_["cost_id"],
            "city": r_.get("city"), "tier": r_.get("quality_tier"), "rate_date": r_.get("rate_date"),
            "rate_pkr_per_sqft": rate_, "total_pkr": round(rate_ * covered),
            "formula": f"{covered:,.0f} sq ft x PKR {rate_:,.0f} per sq ft",
            "exact_match": str(r_.get("city", "")).lower() == city.lower() and str(r_.get("quality_tier", "")).lower() == tier})
    _tots = sorted(m_["total_pkr"] for m_ in market_sources)
    mat_bench = _pick(rows, ("bulk material", "brick-wall"), ("sq ft",), city, category="material_only")
    mat_market = round(float(mat_bench["rate_pkr"]) * q["covered_sqft"]) if mat_bench else None
    unpriced = [b_["item"] for b_ in boq if b_["amount_pkr"] is None and not b_["group"].startswith("Finishing (")]
    return {
        "method": "design_quantities",
        "price_stamp": _price_stamp(),
        "contractor_prices": [{"item": b_["item"], "rate_pkr": b_["rate_pkr"], "unit": b_["unit"], "contractor": b_["contractor"],
                               "approved_on": b_["approved_on"]} for b_ in boq if b_.get("contractor")],
        "city": city, "tier": tier, "currency": "PKR",
        "quantities": q,
        "boq": boq,
        "summary": {"grey_structure_materials_pkr": grey, "labour_pkr": labour, "finishing_pkr": finishing,
                    "contingency_pct": RATIO["contingency_pct"], "contingency_pkr": cont,
                    "grand_total_pkr": total, "covered_sqft": round(covered, 1),
                    "basement_pkr": basement, "basement_sqft": round(b_area, 1),
                    "front_works_allowance_pkr": front_allow,
                    "grand_total_with_front_works_pkr": total + front_allow,
                    "front_works_basis": (f"measured from the chosen front x allowance rates ({UNVERIFIED}); "
                                          "frame / pilaster concrete and boundary masonry are in the sourced materials")
                    if front_allow else None,
                    "per_sqft_pkr": round(total / covered) if covered else None,
                    "contingency_basis": UNVERIFIED},
        "cross_check": {"market_turnkey_rate_pkr_per_sqft": float(tk["rate_pkr"]) if tk else None,
                        "market_turnkey_total_pkr": market, "rate_source": _src(tk),
                        "difference_pct": round((total - market) / market * 100.0, 1) if market else None,
                        "materials_benchmark_pkr": mat_market, "materials_benchmark_source": _src(mat_bench),
                        "materials_difference_pct": round((grey - mat_market) / mat_market * 100.0, 1) if mat_market else None,
                        "sources": market_sources,
                        "range_pkr": [_tots[0], _tots[-1]] if _tots else None,
                        "median_pkr": _tots[len(_tots) // 2] if _tots else None,
                        "sources_note": "Each website's published turnkey rate per sq ft x this design's covered area "
                                        "(rates collected by hand with their date; no live scraping). The basement "
                                        "and front works are not in these market figures.",
                        "why_lower": "The design estimate measures walls, slabs, stairs, plinth, foundations and finishes; "
                                     "it does not model RCC columns/beams, plumbing and electrical rough-in, water tanks "
                                     "or contractor margin, which market turnkey rates include."},
        "unpriced_items": unpriced,
        "notes": ["Quantities are measured from this design's checked plan (walls, slabs, stairs, openings, finishes).",
                  f"Material consumption ratios and the contingency are {UNVERIFIED}.",
                  "Prices are from the sourced cost table (cost_id, source, date on every line); items without a "
                  "verified unit price are listed but not priced."],
    }


def _price_stamp() -> float:
    try:
        from store import knowledge as _k
        return _k.stamp("cost")
    except Exception:
        return 0.0


def reprice(design: Dict[str, Any]) -> Dict[str, Any]:
    """A saved design with today's price list: the same measured quantities, priced again when an administrator has
    approved a price since the estimate was made. The saved file is not changed."""
    old = design.get("design_cost") if isinstance(design, dict) else None
    if not isinstance(old, dict) or not isinstance(old.get("quantities"), dict) or not old.get("summary"):
        return design
    now = _price_stamp()
    if not now or now <= float(old.get("price_stamp") or 0):
        return design
    try:
        new = estimate({"basement_floor": {"area_sqft": old["summary"].get("basement_sqft") or 0}}, city=old.get("city"),
                       tier=old.get("tier") or "standard", quantities=old["quantities"])
    except Exception as e:
        print(f"[cost] saved estimate kept: {type(e).__name__}: {e}")
        return design
    was, total = old["summary"].get("grand_total_pkr"), new["summary"]["grand_total_pkr"]
    if was and was != total:
        new["previous_total_pkr"] = was
    out = dict(design, design_cost=new)
    sync_cost_headline(out)
    return out


def sync_cost_headline(design: Dict[str, Any]) -> None:
    """One total everywhere: the cards, dashboard and project list read total_cost_pkr, the result page and the
    workspace read design_cost.summary.grand_total_pkr. The measured estimate is the headline; the quick
    rate x area figure is kept as quick_rate_total_pkr for comparison only."""
    if not isinstance(design, dict):
        return
    s = (design.get("design_cost") or {}).get("summary") or {}
    if s.get("grand_total_pkr"):
        if design.get("total_cost_pkr") and design.get("total_cost_pkr") != s["grand_total_pkr"]:
            design["quick_rate_total_pkr"] = design["total_cost_pkr"]
        design["total_cost_pkr"] = s["grand_total_pkr"]
