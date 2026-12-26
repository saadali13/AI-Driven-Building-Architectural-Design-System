"""
generation/builder_quotes.py - what named builders ask for this house.

Two sources, never mixed:
* `published`: rates that construction companies print on their own websites (data/costs/builder_rates.csv: company, page
  address, date on the page, the day it was read). A city without such a page stays empty (status needs_source).
* `listed`: rates that verified contractors wrote in their own ArchiCraft listing ("Rs 3,200 per sq ft").

`python -m generation.builder_quotes` opens every page again and notes whether the printed figures are still there. The
result is shown beside each rate; a figure that is gone from its page is marked, never replaced by a guess.
"""
from __future__ import annotations

import csv
import json
import os
import re
import time
from typing import Any, Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "data", "costs", "builder_rates.csv")
SCOPES = {"grey": "Grey structure with material", "finishing": "Finishing only", "turnkey": "Complete house", "labour": "Labour only, you buy the material"}


def _check_path() -> str:
    out = os.environ.get("ARCHAI_OUTPUT_DIR") or os.path.join(ROOT, "output")
    return os.path.join(out, "builder_rates_check.json")


def _rows() -> List[Dict[str, str]]:
    with open(CSV_PATH, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _checks() -> Dict[str, Dict[str, Any]]:
    try:
        with open(_check_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def published(city: str, sqft: float, marla: Optional[float] = None, tier: str = "standard") -> Dict[str, Any]:
    """The builders' printed rates that apply to this city and size, with the total for this covered area."""
    want = (city or "").strip().lower()
    checks, items = _checks(), []
    for r in _rows():
        if want not in [c.strip().lower() for c in r["city"].split(";")] or r["status"] != "published":
            continue
        if r["tier"] and r["tier"] != tier:
            continue
        lo_m, hi_m = float(r["min_marla"] or 0), float(r["max_marla"] or 0)
        if marla and ((lo_m and marla < lo_m) or (hi_m and marla >= hi_m)):
            continue
        if not marla and (lo_m or hi_m) and not (lo_m <= 10 and (not hi_m or hi_m > 10)):
            continue
        lo, hi = float(r["low_pkr_sqft"]), float(r["high_pkr_sqft"])
        c = checks.get(r["url"]) or {}
        gone = r["rate_id"] in (c.get("missing") or [])
        items.append({"id": r["rate_id"], "builder": r["builder"], "scope": r["scope"], "scope_label": SCOPES[r["scope"]], "low": lo, "high": hi,
                      "total_low": round(lo * sqft), "total_high": round(hi * sqft), "includes": r["includes"], "excludes": r["excludes"],
                      "page_date": r["source_date"], "read_on": c.get("checked_on") if c.get("ok") and not gone else r["read_on"],
                      "url": r["url"], "note": r["note"], "changed": bool(gone)})
    order = {"grey": 0, "finishing": 1, "turnkey": 2, "labour": 3}
    items.sort(key=lambda i: (order[str(i["scope"])], i["low"], i["high"]))
    return {"items": items, "status": "published" if items else "needs_source",
            "note": None if items else f"We found no builder in {city or 'this city'} who prints a dated rate of their own. Ask two or three for a written BOQ."}


_RATE = re.compile(r"(\d{1,2},?\d{3}|\d{3,5})(?:\s*(?:-|–|to|se)\s*(?:rs\.?\s*|pkr\s*)?(\d{1,2},?\d{3}|\d{3,5}))?\s*(?:/-)?\s*(?:rs\.?|pkr|rupees)?\s*(?:/|per|a|har|fi)\s*(?:sq\.?\s*(?:ft|feet|foot)|sqft|square\s*(?:foot|feet))", re.I)


def rate_in(text: str) -> Optional[Dict[str, float]]:
    """A price per sq ft written in a listing, or None when it gives none (a lump sum is not turned into a rate)."""
    m = _RATE.search(text or "")
    if not m:
        return None
    lo = float(m.group(1).replace(",", ""))
    hi = float((m.group(2) or m.group(1)).replace(",", ""))
    if lo > hi:
        lo, hi = hi, lo
    return {"low": lo, "high": hi} if 100 <= lo and hi <= 40000 else None


def scope_in(text: str) -> str:
    t = (text or "").lower()
    if re.search(r"turn\s?key|complete house|with finishing|key in hand", t):
        return "turnkey"
    if re.search(r"labou?r (rate|only)|only labou?r|without material", t):
        return "labour"
    if re.search(r"finishing", t) and not re.search(r"gr[ae]y", t):
        return "finishing"
    return "grey" if re.search(r"gr[ae]y|structure", t) else "other"


def listed(listings: List[Dict[str, Any]], city: str, sqft: float) -> List[Dict[str, Any]]:
    """Verified contractors on this site who wrote a rate per sq ft in their listing."""
    out = []
    for it in listings:
        r = rate_in(it.get("price_text") or "")
        if not r:
            continue
        sc = scope_in(f"{it.get('price_text')} {it.get('title')} {it.get('description')}")
        out.append({"id": it["id"], "builder": (it.get("owner") or {}).get("name") or it.get("title"), "title": it.get("title"), "city": it.get("city"),
                    "scope": sc, "scope_label": SCOPES.get(sc, "Scope not stated, ask"), "low": r["low"], "high": r["high"],
                    "total_low": round(r["low"] * sqft), "total_high": round(r["high"] * sqft), "rating": it.get("rating"), "reviews": it.get("reviews"),
                    "price_text": it.get("price_text"), "same_city": str(it.get("city") or "").lower() == (city or "").lower()})
    out.sort(key=lambda i: (not i["same_city"], i["low"]))
    return out[:12]


def refresh(timeout: float = 20.0) -> Dict[str, Any]:
    """Opens each builder's page and checks that the figures we show are still printed there."""
    import html
    import urllib.request
    res: Dict[str, Any] = {}
    by_url: Dict[str, List[Dict[str, str]]] = {}
    for r in _rows():
        if r["status"] == "published":
            by_url.setdefault(r["url"], []).append(r)
    for url, rows in by_url.items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ArchiCraft rate check (https://archicraft.site)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:      # noqa: S310 - fixed https addresses from our own table
                text = html.unescape(resp.read(4_000_000).decode("utf-8", "ignore")).replace(",", "")
        except Exception as exc:
            res[url] = {"ok": False, "error": type(exc).__name__, "checked_on": time.strftime("%Y-%m-%d")}
            continue
        miss = [r["rate_id"] for r in rows if not (re.search(rf"(?<!\d){r['low_pkr_sqft']}(?!\d)", text) and re.search(rf"(?<!\d){r['high_pkr_sqft']}(?!\d)", text))]
        res[url] = {"ok": True, "missing": miss, "checked_on": time.strftime("%Y-%m-%d")}
    os.makedirs(os.path.dirname(_check_path()), exist_ok=True)
    with open(_check_path(), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    return res


if __name__ == "__main__":
    for u, d in refresh().items():
        print("ok     " if d.get("ok") and not d.get("missing") else "changed" if d.get("ok") else "no page", u, ",".join(d.get("missing") or []) or d.get("error") or "")
