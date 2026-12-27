"""
One card per authority and plot size: "DHA Multan, 10 Marla: front 5 ft, rear 3 ft, side 5 ft on one side, covered area at most
75% ...". A question names a society and a plot size and wants everything at once; single rows of the rules table answer
only one part of it. The cards are written from data/rules/rules_table.csv and hold nothing else: each number keeps its
rule id, clause and page, and the card is only as sure as its least sure row.
"""
from __future__ import annotations

import csv
import os
from typing import Any, Dict, List, Tuple

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TABLE = os.path.join(ROOT, "data", "rules", "rules_table.csv")

NAMES = {"LDA": "LDA Lahore", "CDA": "CDA Islamabad", "RDA": "RDA Rawalpindi", "DHA_LAHORE": "DHA Lahore",
         "DHA_ISB_RWP": "DHA Islamabad and Rawalpindi", "BAHRIA_RWP_ISB": "Bahria Town Rawalpindi and Islamabad",
         "SBCA": "SBCA / KDA Karachi", "DHA_KARACHI": "DHA Karachi", "FDA": "FDA Faisalabad", "DHA_MULTAN": "DHA Multan",
         "DHA_GUJRANWALA": "DHA Gujranwala", "PDA": "PDA Peshawar", "DHA_PESHAWAR": "DHA Peshawar",
         "QDA": "QDA Quetta (Balochistan Rules)", "DHA_QUETTA": "DHA Quetta"}
SCOPES = {"approved_scheme": "approved scheme", "outside_approved_scheme": "outside an approved scheme",
          "built_up_area_road_gt25ft": "built-up area, road wider than 25 ft", "built_up_area_road_le25ft": "built-up area, road up to 25 ft"}
SAY: Tuple[Tuple[str, str, str], ...] = (
    ("front_setback_ft", "front setback", " ft"), ("rear_setback_ft", "rear setback", " ft"),
    ("rear_open_space_pct_of_plot", "rear open space", "% of the plot"), ("side_setback_ft", "side setback", " ft"),
    ("side1_setback_ft", "first side setback", " ft"), ("side2_setback_ft", "second side setback", " ft"),
    ("max_ground_coverage_pct", "ground coverage at most", "% of the plot"), ("max_far", "floor area ratio at most", ""),
    ("max_storeys_excl_basement", "storeys at most", " without the basement"), ("max_height_ft", "height at most", " ft"),
    ("first_floor_max_pct_of_ground_floor", "first floor at most", "% of the ground floor"))
SURE = {"verified_quote": 0, "official_page_read": 1}


def _num(v: str) -> str:
    try:
        return f"{float(v):g}"
    except (TypeError, ValueError):
        return str(v)


def _in_marla(r: Dict[str, str]) -> str:
    """Karachi counts in square yards; most people ask in marla (225 sq ft there)."""
    if r["plot_min_marla"] or r["plot_max_marla"] or not (r["plot_min_sqyd"] or r["plot_max_sqyd"]):
        return ""
    lo, hi = float(r["plot_min_sqyd"] or 0) / 25.0, float(r["plot_max_sqyd"] or 0) / 25.0
    return f" ({f'about {lo:.3g} to {hi:.3g}' if hi and lo else f'up to about {hi:.3g}' if hi else f'about {lo:.3g} and more'} marla of 225 sq ft)"


def _links() -> Dict[str, str]:
    from generation.rules_applied import DOC_LINKS
    return {k: v["official"] for k, v in DOC_LINKS.items() if v.get("official")}


def cards() -> List[Dict[str, Any]]:
    with open(TABLE, encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["status"] != "reference_only_superseded" and r["value"] not in ("", None)]
    known = {p for p, _, _ in SAY}
    links = _links()
    groups: Dict[Tuple[str, str, str, str], List[Dict[str, str]]] = {}
    for r in rows:
        if r["parameter"] in known and r["plot_label"]:
            groups.setdefault((r["authority"], r["doc_id"], r["scope"], r["plot_label"]), []).append(r)
    out = []
    for (auth, doc, scope, band), rs in groups.items():
        if len({r["parameter"] for r in rs}) < 2:
            continue                                # one number is not a card: its own row says it
        said = []
        for p, words, unit in SAY:
            vals = [r for r in rs if r["parameter"] == p]
            if len(vals) == 1 or len({r["value"] for r in vals}) == 1:
                vals = vals[:1]
            for r in vals:
                cond = f" ({r['condition']})" if r["condition"] and (len(vals) > 1 or p.startswith("side")) else ""
                said.append(f"{words} {_num(r['value'])}{unit}{cond}")
        name = NAMES.get(auth, auth)
        city = rs[0]["city"] or ""
        place = f", {SCOPES[scope]}" if scope in SCOPES else ""
        clauses = sorted({r["clause"] for r in rs if r["clause"]})
        pages = sorted({r["pdf_page"] for r in rs if r["pdf_page"]}, key=lambda x: (len(x), x))
        # the least sure row speaks for the card
        status = max((r["status"] for r in rs), key=lambda s: SURE.get(s, 2))
        out.append({
            "id": f"card:{auth}:{doc}:{scope}:{band}".replace(" ", "_"), "authority": auth, "city": city, "band": band, "status": status,
            "rule_ids": [r["rule_id"] for r in rs], "clauses": clauses, "pages": pages, "document": rs[0]["document"], "url": links.get(doc, ""),
            "text": f"House building rules, {name}{place}, plot {band}{_in_marla(rs[0])}: {'; '.join(said)}. Source: {rs[0]['document']}, "
                    f"clause {', '.join(clauses) or 'not numbered'}, page {', '.join(pages)}."
                    + ("" if status in SURE else " Needs a check against the official document.")})
    return out
