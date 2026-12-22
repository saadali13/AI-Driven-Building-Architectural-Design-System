"""Two quick tools that work without generating a design.

brief_check(form)  - the guided form asks before accepting a choice: can these rooms fit this plot under the by-laws?
                     Uses the same feasibility engine as generation (by-law setbacks and coverage), no AI call, ~1 s.
quick_cost(form)   - a house cost estimate from plot size / covered area, storeys, city and finish tier, itemised
                     with the source of every rate. It is an area-based estimate (no plan), labelled as such.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

ROOMS = {
    "drawing_room": "drawing room", "dining_room": "dining room", "tv_lounge": "TV lounge", "family_lounge": "family lounge",
    "kitchen": "kitchen", "dirty_kitchen": "dirty kitchen", "prayer_room": "prayer room", "servant_room": "servant room",
    "study": "study room", "guest_room": "guest room", "store": "store room", "laundry": "laundry",
    "home_office": "home office", "gym": "gym",
}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FormError(ValueError):
    def __init__(self, field_errors: Dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in field_errors.items()))
        self.field_errors = field_errors


def _num(form, key, lo, hi, errs, required=True, integer=False, default=None):
    v = form.get(key)
    if v in (None, ""):
        if required:
            errs[key] = "required"
        return default
    try:
        x = float(v)
    except (TypeError, ValueError):
        errs[key] = "must be a number"
        return default
    if not lo <= x <= hi:
        errs[key] = f"between {lo:g} and {hi:g}"
        return default
    return int(x) if integer else x


def _brief(form: Dict[str, Any], W: float, L: float, storeys: int) -> str:
    marla = round(W * L / 225.0, 1)
    parts = [f"{marla:g} marla house {W:g}x{L:g}"]
    place = " ".join(str(form.get(k) or "").strip() for k in ("authority", "city") if form.get(k))
    if place:
        parts[0] += f" in {place}"
    parts.append({1: "single storey", 2: "double storey", 3: "triple storey"}.get(storeys, f"{storeys} storey"))
    if form.get("bedrooms"):
        parts.append(f"{int(form['bedrooms'])} bedrooms")
    if form.get("bathrooms"):
        parts.append(f"{int(form['bathrooms'])} bathrooms")
    parts += [ROOMS[r] for r in (form.get("rooms") or []) if r in ROOMS]
    cars = int(form.get("cars") or 0)
    parts.append(f"car porch for {cars} car{'s' if cars != 1 else ''}" if cars else "no car porch")
    if form.get("basement"):
        parts.append("basement")
    if form.get("rooftop"):
        parts.append("rooftop terrace with mumty")
    return ", ".join(parts)


def brief_check(form: Dict[str, Any]) -> Dict[str, Any]:
    errs: Dict[str, str] = {}
    W = _num(form, "plot_width_ft", 10, 200, errs)
    L = _num(form, "plot_length_ft", 15, 400, errs)
    storeys = _num(form, "storeys", 1, 4, errs, integer=True, default=2) or 2
    _num(form, "bedrooms", 0, 15, errs, required=False, integer=True)
    _num(form, "bathrooms", 0, 20, errs, required=False, integer=True)
    _num(form, "cars", 0, 6, errs, required=False, integer=True)
    bad = [r for r in (form.get("rooms") or []) if r not in ROOMS]
    if bad:
        errs["rooms"] = "unknown: " + ", ".join(map(str, bad))
    if errs:
        raise FormError(errs)
    brief = _brief(form, W, L, storeys)
    from generation.rag.hybrid_rag import get_bylaw_context
    from generation.feasibility_engine import FeasibilityEngine
    ctx = get_bylaw_context(brief, plot_w=W, plot_l=L, floors=storeys)
    auth = getattr(ctx, "authority", "LDA")
    rep = FeasibilityEngine.evaluate(brief=brief, plot_w=W, plot_d=L, storeys=storeys, bylaw_context=ctx,
                                     authority=auth, auto_adjust=False)
    d = rep.to_dict() if hasattr(rep, "to_dict") else dict(rep)
    conflicts = []
    for c in d.get("conflicts") or []:
        text = c.get("message") if isinstance(c, dict) else str(c)
        topic = ("bedrooms" if re.search(r"bedroom", text, re.I) else "parking" if re.search(r"porch|car", text, re.I)
                 else "coverage" if re.search(r"coverage|area", text, re.I) else "layout")
        conflicts.append({"topic": topic, "message": text})
    limits = {}
    m = re.search(r"maximum density \((\d+) bedrooms?\)", " ".join(c["message"] for c in conflicts), re.I)
    if m:
        limits["max_bedrooms"] = int(m.group(1))
    options = []
    for o in d.get("options") or []:
        options.append(o if isinstance(o, str) else {k: v for k, v in o.items() if isinstance(v, (str, int, float, bool))})
    # Only the bedroom-density limit is reliable enough to BLOCK a choice. The other pre-checks (porch width,
    # ground-floor area sum) are stricter than the real designer - it builds 5 marla houses with 3 bedrooms, a
    # drawing room, a lounge and a 1-car porch that pass every check - so they are shown as warnings only and the
    # full check happens when the design is generated.
    blocking = [c for c in conflicts if c["topic"] == "bedrooms" and limits.get("max_bedrooms") is not None]
    warnings = [dict(c, message=c["message"]) for c in conflicts if c not in blocking]
    return {"success": True, "feasible": not blocking, "authority": auth, "brief_used": brief,
            "blocking": blocking, "warnings": warnings, "limits": limits, "options": options[:6],
            "warning_note": ("These are early warnings from the by-law pre-check, which is stricter than the designer. "
                             "You can keep these choices: the designer tries to fit them and tells you exactly what "
                             "did not fit.") if warnings else None,
            "areas": {k: d.get(k) for k in ("plot_area_sqft", "buildable_area_sqft", "max_ground_coverage_pct",
                                             "max_ground_coverage_sqft", "required_ground_gross_sqft") if d.get(k) is not None},
            "note": "Checked against the by-law setbacks and ground coverage for this authority before any design is drawn."}


def _factor_status() -> Dict[str, str]:
    out = {}
    p = os.path.join(ROOT, "data", "d5_boq", "quantity_factors.jsonl")
    try:
        for line in open(p, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                out[r.get("factor_id")] = str(r.get("status") or "")
    except OSError:
        pass
    return out


def quick_cost(form: Dict[str, Any]) -> Dict[str, Any]:
    errs: Dict[str, str] = {}
    storeys = _num(form, "storeys", 1, 4, errs, integer=True, default=2) or 2
    covered = _num(form, "covered_area_sqft", 200, 40000, errs, required=False)
    W = _num(form, "plot_width_ft", 10, 200, errs, required=covered is None)
    L = _num(form, "plot_length_ft", 15, 400, errs, required=covered is None)
    beds = _num(form, "bedrooms", 0, 15, errs, required=False, integer=True, default=None)
    baths = _num(form, "bathrooms", 0, 20, errs, required=False, integer=True, default=None)
    tier = str(form.get("tier") or "standard").lower()
    if tier not in ("economy", "standard", "premium"):
        errs["tier"] = "economy, standard or premium"
    city = str(form.get("city") or "").strip()[:40] or "Lahore"
    if errs:
        raise FormError(errs)
    covered_source = "you entered it"
    if covered is None:
        from generation.rag.hybrid_rag import get_bylaw_context
        ctx = get_bylaw_context(f"{W:g}x{L:g} house in {city}", plot_w=W, plot_l=L, floors=storeys)
        from generation.feasibility_engine import FeasibilityEngine
        d = FeasibilityEngine.evaluate(brief=f"{W:g}x{L:g} house", plot_w=W, plot_d=L, storeys=storeys, bylaw_context=ctx,
                                       authority=getattr(ctx, "authority", "LDA"))
        d = d.to_dict() if hasattr(d, "to_dict") else dict(d)
        cov = float(d.get("max_ground_coverage_sqft") or W * L * 0.65)
        covered = round(cov * storeys, 0)
        covered_source = (f"estimated: maximum ground coverage under {getattr(ctx, 'authority', 'LDA')} rules "
                          f"({cov:.0f} sq ft) x {storeys} storey(s). Enter your covered area for a closer figure.")
    from generation.cost_data_engine import CostDataEngine
    tier_map = {"economy": "economy", "standard": "standard", "premium": "premium"}
    est = CostDataEngine.get_instance().estimate_cost(covered, storeys, beds or max(1, storeys * 2), baths or max(1, storeys * 2),
                                                     city, tier_map[tier])
    fstat = _factor_status()
    items = []
    for it in est.get("line_items") or []:
        st = fstat.get(it.get("source_factor_id"), "")
        items.append(dict(it, factor_status=st,
                          factor_label=("engineering factor, needs review" if "review" in st else
                                        "synthetic - not used" if "synthetic" in st else (st.replace("_", " ") or "sourced"))))
    t = est.get("totals") or {}
    return {"success": True, "method": "area_based_estimate", "covered_area_sqft": covered, "covered_area_source": covered_source,
            "city": city, "tier": tier, "storeys": storeys, "totals": t, "line_items": items,
            "benchmarks": est.get("benchmarks"), "parameters": est.get("parameters"),
            "per_sqft_pkr": t.get("cost_per_sqft_pkr"),
            "notes": ["An estimate from covered area, not a quotation. A generated design gives a closer figure because "
                      "quantities are measured from its plan.",
                      "Each material line shows the market rate it uses (source id) and the quantity factor; factors marked "
                      "'needs review' are engineering defaults awaiting an engineer's check.",
                      "Front works (gate, cladding, landscaping) are not included."]}
