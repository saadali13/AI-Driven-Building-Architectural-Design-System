"""
generation/rules_applied.py - which society rules a design follows, with where each number comes from.

Two jobs:

1. secondary_setbacks(): for societies whose setbacks exist in the rule table only as rows that still need a check
   against the official copy (CDA Schedule-1 / Schedule-5 secondary copies, Bahria Town byelaws read from page
   images), pick the row that matches this plot (size in sq yd AND frontage), so the engine never falls back to
   a guessed default when the society's own table says more. These rows are always labelled "needs check".

2. report(): the list shown on the design page, in the PDF drawing set and in the DXF - one line per rule:
   value required, value in the design, met or not, and the source (rule id, document, clause, page, quote,
   status, official link) so anyone can cross-check it in the admin console (Building Regulations) or online.

No numbers are invented here: every value comes from data/rules/rules_table.csv or the design's own bylaw context.
"""
from __future__ import annotations

import csv
import os
import re
import urllib.parse
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple


def authority_name(code: Any) -> str:
    """Display name of an authority code ("DHA_LAHORE" -> "DHA Lahore") for pages and documents."""
    try:
        from generation.layout_editor import _AUTH_NAMES
    except Exception:
        _AUTH_NAMES = {}
    c = str(code or "").strip()
    return _AUTH_NAMES.get(c.upper(), c.replace("_", " ") if c else "")

RULES_CSV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "rules", "rules_table.csv")

# Official pages / files of the source documents (checked 8 Dec 2026). A document without an official online copy
# gets no link; the report then offers a web search for its title instead.
DOC_LINKS: Dict[str, Dict[str, str]] = {
    "lda_bzr2019": {"official": "https://lda.gop.pk/website/downloads.php",
                    "copy": "https://khalidzafar.com/wp-content/files_mf/1685711737LDAAmendedBuildingRegulations2019.pdf"},
    "dha_lhr_2026": {"official": "https://dhalahore.org/wp-content/uploads/2026/04/20-Apr-2026-Byelaws-final.pdf"},
    "dhair_2022_2023": {"official": "https://dhai-r.com.pk/storage/app/media/dhairbyelawsregulations2022revised2023.pdf"},
    "pda_bcr2024": {"official": "https://pda.kp.gov.pk/uploads/downloads/pdf-attchment-eb8ee58e1da100cb9601e30fce2aaed4.pdf"},
    "dhap_2025": {"official": "https://www.dhapeshawar.org/Content/Pdf/Amended%20DHAP%20Regulations%20final.pdf"},
    "bal_bctpr2022": {"official": "https://balochistan.gov.pk/wp-content/uploads/2024/11/Balochistan-Building-Control-And-Town-Planning-Rules-2022-2022.pdf"},
    "sbca_kbtpr_2023": {"official": "https://sbca.gos.pk/pdf/R-AM-05-June-2023.pdf"},
    "dha_khi_2020": {"official": "https://www.dhakarachi.org/wp-content/uploads/2022/08/DHA-Kci-BCTP-2020.pdf"},
    "fda_bzr2020": {"official": "https://fda.gov.pk/uploads/documents/ruleslaws/tender_fda-building-and-zoning-regulations-2020_3541_16032023035430.pdf"},
    "dham_2025": {"official": "https://ucms.dhamultan.org/uploads/DHA_BY_LAWS_2025_81be75349c.pdf"},
    "dhag_2022": {"official": "https://www.dhagwa.com/Content/BldgControl/Regulations%202022/2)%20DHA%20Gujranwala%20Regulations%202022%20(Bye-Laws).pdf"},
    "dhaq_2024": {"official": "https://dhaquetta.org/web/content/dha.download.file/11/file_data"},
    "cda_rszr1993": {"official": "https://www.cda.gov.pk/Assets/pdf/1699885249_b05cb0e0_abed_43cf_8916_685822960e8d_.pdf"},
    "cda_bcr2020_amend2023": {"official": "https://cda.gov.pk/lawsAndRegulations"},
    "cda_schedule1_primarc": {"official": "https://cda.gov.pk/lawsAndRegulations"},
    "cda_schedule2_primarc": {"official": "https://cda.gov.pk/lawsAndRegulations"},
    "cda_schedule5_primarc": {"official": "https://cda.gov.pk/lawsAndRegulations"},
}

STATUS_LABEL = {
    "verified_quote": "Verified (quote checked in the official document)",
    "official_page_read": "Read on the authority's own website (page and clause given)",
    "verified_quote_unofficial_copy": "Verified quote (unofficial copy of the document)",
    "verified_quote_ocr_needs_human_check": "Quote found, needs a human check",
    "secondary_copy_image_read_needs_check": "Needs check (read from a secondary copy)",
    "read_from_page_image_needs_check": "Needs check (read from a page image)",
    "reference_only_superseded": "Superseded (reference only)",
    "engineering_default": "Engineering default (no rule found)",
    "secondary_fallback": "Secondary guidance (no primary document)",
}

# for societies without verified setbacks: which document set to prefer (lower = first)
_DOC_ORDER = {"cda_schedule1_primarc": 0, "cda_schedule5_primarc": 1, "bahria_bylaws": 0}
_SKIP_STATUS = ("reference_only_superseded",)


@lru_cache(maxsize=1)
def _rows() -> Tuple[Dict[str, str], ...]:
    with open(RULES_CSV, encoding="utf-8") as f:
        return tuple(csv.DictReader(f))


def _num(s: str) -> Optional[float]:
    try:
        return float(str(s).strip())
    except (TypeError, ValueError):
        return None


def _frontage_ok(spec: str, w: float) -> bool:
    spec = (spec or "").strip().lower()
    if not spec or not w:
        return True
    m = re.match(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", spec)
    if m:
        return float(m.group(1)) - 0.5 <= w <= float(m.group(2)) + 0.99
    m = re.match(r"(\d+(?:\.\d+)?)\s*(\+|&\s*above|and\s*above)", spec)
    if m:
        return w >= float(m.group(1)) - 0.5
    return True


def _size_ok(r: Dict[str, str], sqyd: float, marla: float) -> bool:
    lo, hi = _num(r.get("plot_min_sqyd")), _num(r.get("plot_max_sqyd"))
    if lo is not None or hi is not None:
        return (lo or 0) - 0.5 <= sqyd <= (hi if hi is not None else 1e9) + 0.5
    lo, hi = _num(r.get("plot_min_marla")), _num(r.get("plot_max_marla"))
    if lo is not None or hi is not None:
        # the row's own marla size (225 sq ft for most tables), half a marla of tolerance for rounded plots
        mk = _num(r.get("marla_sqft")) or 225.0
        mr = sqyd * 9.0 / mk
        return (lo or 0) - 0.5 <= mr <= (hi if hi is not None else 1e9) + 0.5
    return True


def secondary_setbacks(authority: str, sqyd: float, frontage_ft: float, marla: float, brief: str = "") -> Dict[str, Dict[str, str]]:
    """Best matching rows (setbacks, coverage, storeys) among rows that still need a check. Where the society has two
    tables for one plot size (Bahria: Safari Valley / Phase VIII) the brief decides; without a phase the row that asks
    for more open space is used, so the design is inside both."""
    phase8 = bool(re.search(r"phase\s*[-:]?\s*(8|viii)\b", (brief or "").lower()))
    safari = "safari" in (brief or "").lower()
    cands: Dict[str, List[Tuple[int, int, Dict[str, str]]]] = {}
    for r in _rows():
        if r["authority"] != authority or r["status"] in _SKIP_STATUS or r["status"] in ("verified_quote", "official_page_read"):
            continue
        p = r["parameter"]
        if p not in ("front_setback_ft", "rear_setback_ft", "side1_setback_ft", "side2_setback_ft", "side_setback_ft",
                     "max_ground_coverage_pct", "max_storeys_excl_basement"):
            continue
        if not _size_ok(r, sqyd, marla) or not _frontage_ok(r.get("frontage_ft", ""), frontage_ft):
            continue
        has_front = 0 if (r.get("frontage_ft") or "").strip() else 1     # a frontage-specific row wins
        cands.setdefault(p, []).append((_DOC_ORDER.get(r["doc_id"], 5), has_front, r))
    out = {}
    for p, lst in cands.items():
        lst.sort(key=lambda t: (t[0], t[1]))
        same = [t[2] for t in lst if t[:2] == lst[0][:2]]
        named = [r for r in same if (phase8 and "phase viii" in r["plot_label"].lower()) or
                 (safari and "safari" in r["plot_label"].lower())]
        pick = named or same
        less = p in ("max_ground_coverage_pct", "max_storeys_excl_basement")
        out[p] = sorted(pick, key=lambda r: (_num(r["value"]) or 0.0) * (1 if less else -1))[0]
    # one document for all four values (never mix schedules)
    if out:
        doc = min(out.values(), key=lambda r: _DOC_ORDER.get(r["doc_id"], 5))["doc_id"]
        out = {p: r for p, r in out.items() if r["doc_id"] == doc}
    return out


def _links(doc_id: str, document: str) -> Dict[str, str]:
    d = dict(DOC_LINKS.get(doc_id, {}))
    d["search"] = "https://www.google.com/search?q=" + urllib.parse.quote_plus(document or doc_id)
    return d


def _row_by_id(rule_id: str) -> Optional[Dict[str, str]]:
    for r in _rows():
        if r["rule_id"] == rule_id:
            return r
    return None


_PARAM_LABEL = {"front_setback_ft": "Front setback", "rear_setback_ft": "Rear setback",
                "side_setback_ft": "Side setback", "side1_setback_ft": "Side setback (side 1)",
                "side2_setback_ft": "Side setback (side 2)", "max_ground_coverage_pct": "Ground coverage",
                "max_storeys": "Storeys", "max_height_ft": "Building height", "max_far": "Total floor area",
                "first_floor_max_pct_of_ground_floor": "First floor area",
                "min_kitchen_area_sqft": "Kitchen area (minimum)", "min_habitable_room_area_sqft": "Room area (minimum)"}


_NOT_COVERED = ("outdoor", "lawn", "open", "ots", "void", "pool", "terrace", "garden", "passage", "porch", "balcony")


def sources_line(ctx: Any, auth: str, limit: int = 4) -> str:
    """One line for a drawing sheet: whose rules were used and where they stand. It never says approved or verified."""
    cites = (ctx.get("citations") if isinstance(ctx, dict) else getattr(ctx, "citations", None)) or []
    name = authority_name(auth) or auth
    where = []
    for c in cites:
        g = c.get if isinstance(c, dict) else (lambda k, _c=c: getattr(_c, k, ""))
        if g("rule_id") and g("authority") == auth and g("clause"):
            where.append(f"cl. {g('clause')} (p. {g('page')})")
    where = list(dict.fromkeys(where))[:limit]
    return f"RULES USED: {name}" + (", " + ", ".join(where) if where else ", general figures") + ". NOT AN APPROVAL: CONFIRM WITH THE AUTHORITY."


def _first_floor(layout: Dict[str, Any], auth: str, coverage_pct: float) -> Optional[Tuple[str, str, bool, Dict[str, Any]]]:
    """DHAs limit the first floor to a share of the ground floor. The ground floor counts with its porch; where the document says
    "of the permissible ground floor area", the share is of what may be built, not of what is built."""
    floors = layout.get("floors") or []
    area = float(layout.get("plot_width_ft") or 0) * float(layout.get("plot_length_ft") or 0)
    if len(floors) < 2 or int(layout.get("storeys") or 0) < 2 or not area:
        return None
    from generation.engineering_defaults import DEFAULT_MARLA_SQFT
    marla = area / DEFAULT_MARLA_SQFT

    def band(m: float):
        return next((r for r in _rows() if r["authority"] == auth and r["parameter"] == "first_floor_max_pct_of_ground_floor"
                     and (_num(r["plot_min_marla"]) or 0) <= m <= (_num(r["plot_max_marla"]) or 1e9)), None)
    row = band(marla) or band(round(marla))          # "10 marla" 35x65 is 10.1
    if not row:
        return None

    def built(f):
        return sum(float(r.get("w_ft") or 0) * float(r.get("l_ft") or 0) for r in f.get("rooms", [])
                   if (str(r.get("category", "")).lower() == "porch" or str(r.get("category", "")).lower() not in _NOT_COVERED)
                   and "PASSAGE" not in str(r.get("name", "")).upper())
    ground, upper = built(floors[0]), built(floors[1])
    may = "permissible" in row["condition"] and coverage_pct > 0
    base = max(ground, area * coverage_pct / 100.0) if may else ground
    if not base:
        return None
    pct, limit = 100.0 * upper / base, float(row["value"])
    of = "the permitted ground floor" if may else "the ground floor"
    return (f"at most {limit:g}% of {of}", f"{pct:.0f}% ({upper:,.0f} sq ft)", pct <= limit + 0.5,
            {"rule_id": row["rule_id"], "status": row["status"], "document": row["document"], "clause": row["clause"], "page": row["pdf_page"], "quote": row["quote"]})


def preview(ctx: Any) -> List[Dict[str, Any]]:
    """The rules for this plot before anything is drawn, each with its clause, page and the document on the web. Only rules that
    were found in the table are listed: a figure without a source is not shown as a rule."""
    say = (("front_setback_ft", "Open space in front", "At least {:g} ft"), ("rear_setback_ft", "Open space at the back", "At least {:g} ft"),
           ("side_setback_ft", "Open space at the side", "At least {:g} ft"),
           ("max_ground_coverage_pct", "Covered area on the ground", "At most {:g}% of the plot"),
           ("max_far", "Covered area on all floors", "At most {:g} x the plot"), ("max_storeys_excl_basement", "Storeys", "At most {:g}, basement not counted"),
           ("max_height_ft", "Height", "At most {:g} ft"))
    out = []
    for param, label, words in say:
        r = (getattr(ctx, "rules", None) or {}).get(param)
        c = getattr(r, "citation", None)
        v = _num(str(getattr(r, "value", "")))
        if c is None or v is None or not getattr(c, "rule_id", ""):
            continue
        cond = str(getattr(r, "condition", "") or "")
        value = "None asked" if v == 0 and "setback" in param else words.format(v)
        if param == "side_setback_ft" and v:
            value += " on both sides" if "both" in cond else " on one side" if "one side" in cond else ""
        row = _row_by_id(c.rule_id) or {}
        out.append({"rule": label, "value": value, "source_clause": f"{c.document}, clause {c.clause}, page {c.page}", "rule_id": c.rule_id,
                    "status": c.status, "status_label": STATUS_LABEL.get(c.status, c.status),
                    "url": DOC_LINKS.get(row.get("doc_id", ""), {}).get("official", "")})
    return out


# what each authority measures the height to
_HEIGHT_TO = {"PDA": "to the top of the parapet", "DHA_KARACHI": "to the top of the parapet", "FDA": "to the top of the parapet",
              "DHA_PESHAWAR": "to the top of the stair hall", "DHA_MULTAN": "to the top of the stair hall",
              "DHA_GUJRANWALA": "to the top of the stair hall", "DHA_QUETTA": "to the top of the stair hall", "QDA": "to the roof slab"}


def report(layout: Dict[str, Any]) -> Dict[str, Any]:
    """Rules applied to a checked design, with the design's own values and the sources."""
    b = layout.get("bylaw_context") or {}
    if not isinstance(b, dict):
        b = {}
    auth = str(layout.get("authority") or b.get("authority") or "")
    sp = layout.get("site_plan") or {}
    m = sp.get("measured") or {}
    by = sp.get("bylaw") or {}
    cites = {c.get("parameter"): c for c in (b.get("citations") or []) if isinstance(c, dict) and c.get("parameter")}
    items: List[Dict[str, Any]] = []

    def add(param: str, required: Any, design: Any, met: Optional[bool], unit: str = "ft", cite: Optional[dict] = None):
        c = cite or cites.get(param) or {}
        row = _row_by_id(c.get("rule_id", "")) if c.get("rule_id") else None
        doc_id = (row or {}).get("doc_id", "")
        status = c.get("status") or ("engineering_default" if b.get("source_quality") == "engineering_default" else "")
        rule_name = _PARAM_LABEL.get(param, param.replace("_", " "))
        req_str = f"{required} {unit}".strip() if unit and not isinstance(required, str) else str(required)
        doc_str = c.get("document", "")
        clause_str = c.get("clause", "")
        source_clause = ", ".join(p for p in (doc_str, clause_str) if p) or "Engineering default"
        items.append({
            "parameter": param, "label": rule_name,
            "rule": rule_name, "value": req_str, "source_clause": source_clause,
            "required": required, "design": design, "unit": unit, "met": met,
            "rule_id": c.get("rule_id", ""), "document": doc_str, "clause": clause_str,
            "page": c.get("page", ""), "quote": c.get("quote", ""), "status": status,
            "status_label": STATUS_LABEL.get(status, status or "Engineering default (no rule found)"),
            "verified": status == "verified_quote",
            "links": _links(doc_id, doc_str) if (doc_id or doc_str) else {},
            "plot_band": (row or {}).get("plot_label", ""),
        })

    f_req, r_req, s_req = by.get("front"), by.get("rear"), by.get("side")
    if f_req is not None and m:
        add("front_setback_ft", f_req, m.get("front"), m.get("front", 0) + 0.3 >= float(f_req))
    if r_req is not None and m:
        add("rear_setback_ft", r_req, m.get("rear"), m.get("rear", 0) + 0.3 >= float(r_req))
    if s_req is not None and m:
        one = bool(by.get("one_side"))
        left, right = float(m.get("left") or 0), float(m.get("right") or 0)
        ok = (max(left, right) if one else min(left, right)) + 0.3 >= float(s_req)
        req = f"{float(s_req):g} ft" + (" on one side" if one else (" on each side" if float(s_req) > 0 else ""))
        cite = cites.get("side_setback_ft") or cites.get("side1_setback_ft") or cites.get("side2_setback_ft")
        add("side_setback_ft", req, f"{left:g} ft left / {right:g} ft right", ok, unit="", cite=cite)
    cov = b.get("max_ground_coverage_pct")
    if cov and m.get("footprint_sqft"):
        plot = float(layout.get("plot_width_ft") or 0) * float(layout.get("plot_length_ft") or 0)
        if plot:
            pct = round(100.0 * float(m["footprint_sqft"]) / plot, 1)
            porch = sum(float(r.get("w_ft") or 0) * float(r.get("l_ft") or 0)
                        for f in (layout.get("floors") or [])[:1] for r in f.get("rooms", []) if r.get("category") == "porch")
            bare = round(max(0.0, 100.0 * (float(m["footprint_sqft"]) - porch) / plot), 1)
            cite_cov = cites.get("max_ground_coverage_pct") or {}
            quote = (str(cite_cov.get("quote") or "") + " " + str((_row_by_id(cite_cov.get("rule_id", "")) or {}).get("condition") or "")).lower()
            limit = float(cov) + 0.5
            if pct <= limit:
                met_, shown = True, f"{pct:g} %"
            elif "porch" in quote or bare > limit:
                met_, shown = False, f"{pct:g} %"
            else:       # inside the limit without the open car porch, over it with: the document does not say which counts
                met_, shown = None, f"{bare:g} % without the car porch, {pct:g} % with it"
            add("max_ground_coverage_pct", f"at most {float(cov):g} %", shown, met_, unit="")
            if met_ is None:
                items[-1]["note"] = "Ask the authority whether an open car porch counts towards coverage."
    if b.get("max_far") and auth in ("PDA", "QDA", "SBCA", "FDA"):
        plot = float(layout.get("plot_width_ft") or 0) * float(layout.get("plot_length_ft") or 0)
        if plot:
            total = sum(float(r.get("w_ft") or 0) * float(r.get("l_ft") or 0) for f in (layout.get("floors") or []) for r in f.get("rooms", [])
                        if str(r.get("category", "")).lower() not in _NOT_COVERED and "PASSAGE" not in str(r.get("name", "")).upper())
            far = round(total / plot, 2)
            add("max_far", f"at most {float(b['max_far']):g} x plot area", f"{far:g} x plot area ({total:,.0f} sq ft on all floors)",
                far <= float(b["max_far"]) + 0.01, unit="")
    if b.get("max_height_ft") and auth in _HEIGHT_TO:
        from generation.engineering_defaults import get_building_section_profile
        sp_ = get_building_section_profile(b, auth)
        h = sp_.plinth_height_ft + int(layout.get("storeys") or 1) * sp_.floor_to_floor_height_ft
        where = _HEIGHT_TO[auth]
        h += {"to the top of the parapet": sp_.parapet_height_ft, "to the top of the stair hall": sp_.mumty_height_ft}.get(where, 0.0)
        add("max_height_ft", f"at most {float(b['max_height_ft']):g} ft", f"{h:g} ft {where}", h <= float(b["max_height_ft"]) + 0.01, unit="")
    if b.get("max_storeys"):
        st = int(layout.get("storeys") or 0)
        add("max_storeys", f"at most {int(b['max_storeys'])}", st, st <= int(b["max_storeys"]), unit="",
            cite=cites.get("max_storeys") or cites.get("max_storeys_excl_basement"))
    first = _first_floor(layout, auth, float(b.get("max_ground_coverage_pct") or 0) if (cites.get("max_ground_coverage_pct") or {}).get("rule_id") else 0.0)
    if first:
        add("first_floor_max_pct_of_ground_floor", *first[:3], unit="", cite=first[3])
    verified = sum(1 for i in items if i["verified"])
    read = sum(1 for i in items if i["status"] == "official_page_read")
    note = ("All the numbers above are verified quotes from the official documents." if items and verified == len(items)
            else "The numbers were read on the authority's own website; the clause and page are on each line. Confirm them with the "
                 "authority before you submit drawings for approval." if items and verified + read == len(items)
            else "Some numbers are not verified quotes (see each line): check them with the society before you "
                 "submit drawings for approval.")
    return {
        "authority": auth, "authority_name": authority_name(auth), "city": b.get("city", ""), "source_quality": b.get("source_quality", ""),
        "plot_marla": b.get("plot_marla"), "items": items, "verified_count": verified, "count": len(items),
        "warnings": [w for w in (b.get("warnings") or []) if "verify" in w.lower() or "default" in w.lower()
                     or "needs" in w.lower()][:4],
        "note": note,
    }
