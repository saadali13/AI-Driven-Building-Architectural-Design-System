"""Facts for the public house-size and guide pages (frontend-v2/src/seo/facts.json).

    python scripts/build_search_pages.py

Nothing is written by hand: room lists and costs come from the same solved layouts as the gallery drawings
(scripts/build_gallery.py), rules from data/rules/rules_table.csv and builders' rates from data/costs/builder_rates.csv.
Only rules whose text was matched in the authority's own document (status verified_quote) are used.
Run it again after build_gallery.py, or when a rule or a rate changes.
"""
import csv
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
os.chdir(ROOT)
os.environ.setdefault("ARCHAI_LLM_OFF", "1")

from generation.rules_applied import DOC_LINKS  # noqa: E402

SKIP = {"outdoor", "circulation", "void", "open"}
SIZES = {"3m": 3, "5m": 5, "7m": 7, "8m": 8, "10m": 10, "10mc": 10, "10ms": 10, "12m": 12, "1k": 20, "1kc": 20, "2k": 40}      # marla of 225 sq ft
PARAMS = {"front_setback_ft": "front", "rear_setback_ft": "rear", "side_setback_ft": "side",
          "max_ground_coverage_pct": "coverage", "max_storeys_excl_basement": "storeys", "max_height_ft": "height"}
NAMES = {"LDA": "LDA Lahore", "DHA_LAHORE": "DHA Lahore", "DHA_ISB_RWP": "DHA Islamabad and Rawalpindi",
         "PDA": "PDA Peshawar", "DHA_PESHAWAR": "DHA Peshawar", "QDA": "Quetta", "SBCA": "Karachi (SBCA)",
         "DHA_KARACHI": "DHA Karachi", "FDA": "FDA Faisalabad", "DHA_MULTAN": "DHA Multan", "DHA_GUJRANWALA": "DHA Gujranwala", "DHA_QUETTA": "DHA Quetta"}


def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def rules():
    """One row per authority and plot band."""
    out = {}
    with open("data/rules/rules_table.csv", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            a, p = r["authority"], PARAMS.get(r["parameter"])
            if r["parameter"] == "rear_open_space_pct_of_plot" and r["scope"] == "approved_scheme" and (a, r["plot_label"]) in out:
                out[(a, r["plot_label"])]["rear_note"] = f"{r['value']}% of the plot"
            if r["status"] not in ("verified_quote", "official_page_read") or a not in NAMES or not p or not str(r["in_force"]).startswith("yes"):
                continue
            if (a == "LDA" and r["scope"] != "approved_scheme") or r["scope"] == "outside_approved_scheme":
                continue
            band = r["plot_label"]
            lo, hi = _num(r["plot_min_marla"]), _num(r["plot_max_marla"])
            row = out.setdefault((a, band), {"authority": NAMES[a], "band": band, "document": r["document"], "sources": [],
                                             "marla": [lo, hi], "sqyd": [_num(r["plot_min_sqyd"]), _num(r["plot_max_sqyd"])]})
            row[p] = _num(r["value"])
            if a == "SBCA":                              # "60-119": the next band starts at the upper edge
                row["under"] = True
            if r["status"] == "official_page_read":
                row["url"] = DOC_LINKS[r["doc_id"]]["official"]
            if a in ("PDA", "DHA_PESHAWAR", "QDA", "DHA_KARACHI", "DHA_QUETTA"):      # "above 7 up to 10": the upper edge belongs to the band
                row["upto"], row["marla_sqft"] = True, _num(r["marla_sqft"]) or 225.0
            if p == "side" and "both" in r["condition"]:
                row["side_note"] = "both sides"
            elif p == "side" and "one side" in r["condition"]:
                row["side_note"] = "one side"
            src = f"clause {r['clause']}, page {r['pdf_page']}"
            if src not in row["sources"]:
                row["sources"].append(src)
    return list(out.values())


def houses():
    import build_gallery as bg
    from generation.design_cost import estimate
    from generation.program_solver import solve
    man = {i["id"]: i for i in json.load(open("frontend-v2/public/gallery/manifest.json", encoding="utf-8"))["items"]}
    out = []
    for key, plot, iid, w, l_, auth, style, _n, brief, summary in bg.ITEMS:
        if key not in SIZES:
            continue
        lay = solve(brief, w, l_, None, auth, style=style)
        if not lay.get("success"):
            sys.exit(f"{key}: no layout, facts not written")
        city = next((c for c in ("Rawalpindi", "Islamabad", "Lahore") if c in brief), None)
        cost = estimate(lay, city=city)
        floors = []
        for f in lay["floors"][:2]:
            floors.append([{"name": r["name"].title().replace("Tv ", "TV "), "w": r["w_ft"], "l": r["l_ft"]}
                           for r in f["rooms"] if r["category"] not in SKIP])
        s = cost["summary"]
        out.append({"key": key, "id": iid, "plot": plot, "marla": SIZES[key], "w": w, "l": l_, "style": man[iid]["style"],
                    "place": summary.split(" · ")[0], "beds": sum(1 for f in floors for r in f if r["name"].startswith("Bedroom")),
                    "setbacks": {k: lay[k + "_setback_ft"] for k in ("front", "rear", "side")},
                    "floors": floors, "covered_sqft": round(s["covered_sqft"]),
                    "cost": {"city": cost["city"], "total": s["grand_total_pkr"], "grey": s["grey_structure_materials_pkr"],
                             "labour": s["labour_pkr"], "finishing": s["finishing_pkr"], "other": s["contingency_pkr"], "per_sqft": s["per_sqft_pkr"]}})
        print(key, "ok")
    return out


def builders():
    with open("data/costs/builder_rates.csv", encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["status"] == "published"]
    return [{"builder": r["builder"], "city": r["city"].replace(";", ", "), "scope": r["scope"], "tier": r["tier"],
             "low": _num(r["low_pkr_sqft"]), "high": _num(r["high_pkr_sqft"]), "min_marla": _num(r["min_marla"]) or 0, "max_marla": _num(r["max_marla"]) or 0, "date": r["source_date"], "url": r["url"]} for r in rows]


if __name__ == "__main__":
    facts = {"made": time.strftime("%Y-%m-%d"), "houses": houses(), "rules": rules(), "builders": builders()}
    os.makedirs("frontend-v2/src/seo", exist_ok=True)
    with open("frontend-v2/src/seo/facts.json", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(facts, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(len(facts["rules"]), "rule rows,", len(facts["builders"]), "builder rates")
