"""
Writes docs/BUILDING_RULES_PAKISTAN.md: every house rule of data/rules/rules_table.csv in one readable list, by city.
    python scripts/build_rules_document.py
Run it after every change to the table. The document holds nothing that is not in the table.
"""
import csv
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from generation.rag.rule_cards import NAMES, SCOPES  # noqa: E402
from generation.rules_applied import DOC_LINKS  # noqa: E402

CITIES = [("Islamabad and Rawalpindi", ["CDA", "RDA", "DHA_ISB_RWP", "BAHRIA_RWP_ISB"]), ("Lahore", ["LDA", "DHA_LAHORE"]),
          ("Karachi", ["SBCA", "DHA_KARACHI"]), ("Faisalabad, Multan and Gujranwala", ["FDA", "DHA_MULTAN", "DHA_GUJRANWALA"]),
          ("Peshawar", ["PDA", "DHA_PESHAWAR"]), ("Quetta", ["QDA", "DHA_QUETTA"])]
COLS = [("Front", ("front_setback_ft",), " ft"), ("Back", ("rear_setback_ft", "rear_open_space_pct_of_plot"), " ft"), ("Side", ("side_setback_ft", "side1_setback_ft", "side2_setback_ft"), " ft"),
        ("Covered area", ("max_ground_coverage_pct",), "%"), ("Floor area ratio", ("max_far",), ""), ("Storeys", ("max_storeys_excl_basement",), ""),
        ("Height", ("max_height_ft",), " ft"), ("First floor", ("first_floor_max_pct_of_ground_floor",), "% of ground")]
NOTES = {
    "SBCA": "Plot sizes are in square yards (25 sq yd = 1 marla of 225 sq ft). The second floor on plots up to 399 sq yd needs Additional Floor Charges. Old city areas, cantonments and private towns have their own tables.",
    "DHA_KARACHI": "Plot sizes are in square yards.",
    "FDA": "The file on FDA's website is marked draft.",
    "DHA_GUJRANWALA": "These regulations give no covered-area percentage; the open spaces decide it. The clear spaces include the boundary wall.",
    "DHA_LAHORE": "The clear spaces include the boundary wall.",
    "PDA": "A marla is 272.25 sq ft here. A size on the edge of two bands belongs to the smaller one.",
    "DHA_PESHAWAR": "Covered area includes the car porch. The notification's day and month are blank in our copy.",
    "QDA": "These are the province's rules. QDA may have its own rules in its schemes.",
    "DHA_QUETTA": "Covered area includes the car porch.",
    "RDA": "This is the 2007 edition; later amendments were not checked.",
    "CDA": "Read from a secondary copy of the schedules, so check them with CDA. CDA gives no covered-area percentage: the area inside the setbacks may be built on.",
    "BAHRIA_RWP_ISB": "From an unofficial copy of the 2008-2009 byelaws, so check them with Bahria Town.",
}
PLACES = {"cda_sectors": "CDA sectors", "cda_private_schemes": "Private housing schemes", "ict_residential_sectors": "Residential sectors, amendments of 2023",
          "all": "Every house plot", "cda_all": "Every house plot"}
SURE = {"verified_quote": "Checked: the quote was found in the document's text.",
        "official_page_read": "Read on the page of the PDF on the authority's own website."}
MISSING = [("MDA Multan (city)", "no official document found yet"), ("Bahria Town Karachi", "its own guidelines were not found; the design tool uses SBCA's rules and says so"),
           ("Bahria Town Lahore", "no official document"), ("DHA Bahawalpur", "only a copy on a property website, not used"),
           ("DHA City Karachi", "its website did not open"), ("Sialkot, Hyderabad, Sargodha, Abbottabad and other cities", "not looked for yet")]


def num(v):
    try:
        return f"{float(v):g}"
    except ValueError:
        return v


def cell(rs, params, unit, side):
    out = []
    for p in params:
        for v in dict.fromkeys((num(r["value"]), "both" if side and "both" in r["condition"] else "one" if side and "one side" in r["condition"] else "")
                               for r in rs if r["parameter"] == p):
            if p == "rear_open_space_pct_of_plot":
                out.append(f"{v[0]}% of the plot")
                continue
            t = "none" if v[0] == "0" and unit == " ft" else v[0] + unit
            out.append(t + (f", {v[1]} side{'s' if v[1] == 'both' else ''}" if v[1] and v[0] != "0" else ""))
    return " / ".join(dict.fromkeys(out))


def sections():
    with open(os.path.join(ROOT, "data", "rules", "rules_table.csv"), encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["status"] != "reference_only_superseded" and r["value"]]
    known = {p for _, ps, _ in COLS for p in ps}
    for city, auths in CITIES:
        for a in auths:
            mine = [r for r in rows if r["authority"] == a]
            blocks = []
            for doc, scope in dict.fromkeys((r["doc_id"], r["scope"]) for r in mine):
                here = [r for r in mine if (r["doc_id"], r["scope"]) == (doc, scope)]
                bands = {}
                for r in here:
                    if r["parameter"] in known:
                        bands.setdefault(r["plot_label"] or "all sizes", []).append(r)
                if not bands:
                    continue
                # some documents print the open spaces and the covered area for different plot sizes: two tables then, not one with holes
                space = {"front_setback_ft", "rear_setback_ft", "rear_open_space_pct_of_plot", "side_setback_ft"}
                has = {b: ({r["parameter"] for r in rs} & space, {r["parameter"] for r in rs} - space) for b, rs in bands.items()}
                split = any(x and not y for x, y in has.values()) and any(y and not x for x, y in has.values())
                lines = []
                for want in ((COLS[:3], COLS[3:]) if split else (COLS,)):
                    keys = {p for c in want for p in c[1]}
                    part = {b: rs for b, rs in bands.items() if any(r["parameter"] in keys for r in rs)}
                    cols = [c for c in want if any(r["parameter"] in c[1] for rs in part.values() for r in rs)]
                    lines += ([""] if lines else []) + ["| Plot | " + " | ".join(c[0] for c in cols) + " |", "|" + "-" * (4 * len(cols) + 4) + "|" + "-----|" * len(cols)]
                    for b, rs in part.items():
                        lines.append(f"| {'Every plot' if b in ('all residential', 'all sizes') else b[0].upper() + b[1:]} | " + " | ".join(cell(rs, c[1], c[2], c[0] == "Side") for c in cols) + " |")
                used = [r for rs in bands.values() for r in rs]
                clauses = ", ".join(dict.fromkeys(r["clause"] for r in used if r["clause"]))
                pages = ", ".join(sorted({r["pdf_page"] for r in used if r["pdf_page"]}, key=lambda x: (len(x), x)))
                url = DOC_LINKS.get(doc, {}).get("official", "")
                name = re.sub(r"\s*\|\s*", " ", here[0]["document"])
                src = f"[{name}](<{url}>)" if url else name
                blocks.append((PLACES.get(scope) or SCOPES.get(scope) or "By plot size", lines, f"Source: {src}, clause {clauses}, page {pages}."))
            status = "" if not mine else next((SURE[s] for s in SURE if all(r["status"] == s for r in mine)), "Needs a check against the official document.")
            yield city, a, NAMES[a], status, NOTES.get(a, ""), blocks


def main():
    out = ["<!-- written by scripts/build_rules_document.py: change data/rules/rules_table.csv, not this file -->", "# House building rules in Pakistan, by city and society", "",
           "Open spaces, covered area, storeys and height for a house, from the documents of 15 authorities, as they stood on 27 December 2026. "
           "Rules change: ask your authority for the latest copy before you submit a plan.", ""]
    last = ""
    for city, _a, name, status, note, blocks in sections():
        if city != last:
            out += [f"## {city}", ""]
            last = city
        out += [f"### {name}", "", " ".join(x for x in (status, note) if x), ""]
        for scope, lines, src in blocks:
            out += ([f"**{scope[0].upper() + scope[1:]}**", ""] if len(blocks) > 1 else []) + lines + ["", src, ""]
    out += ["## Not in this list yet", "", "| Place | Why |", "|---|---|"] + [f"| {p} | {w} |" for p, w in MISSING] + [""]
    path = os.path.join(ROOT, "docs", "BUILDING_RULES_PAKISTAN.md")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out))
    print(path, len(out), "lines")


if __name__ == "__main__":
    main()
