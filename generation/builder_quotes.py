"""
generation/builder_quotes.py - what named builders ask for this house.

Two sources, never mixed:
* `published`: rates that construction companies print on their own websites (data/costs/builder_rates.csv: company, page
  address, date on the page, the day it was read). A city without such a page stays empty (status needs_source).
* `listed`: rates that verified contractors wrote in their own ArchiCraft listing ("Rs 3,200 per sq ft").

`check_pages()` opens every page and notes whether the printed figures are still there. The server runs it once a day
(`start_daily_check`) and an administrator can run it at any time. A figure that is gone from its page is marked, and the
figures found in its place are put before an administrator: nothing changes for clients until the administrator saves it.
"""
from __future__ import annotations

import csv
import json
import os
import re
import statistics
import threading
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


def rows() -> List[Dict[str, str]]:
    """The table with the changes administrators saved laid over it."""
    base = _rows()
    try:
        from store import knowledge
        return knowledge.overlay_builders(base)
    except Exception:
        return base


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
    for r in rows():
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
        gone = r["rate_id"] in (c.get("missing") or []) and _after(c, r)
        items.append({"id": r["rate_id"], "builder": r["builder"], "scope": r["scope"], "scope_label": SCOPES[r["scope"]], "low": lo, "high": hi,
                      "total_low": round(lo * sqft), "total_high": round(hi * sqft), "includes": r["includes"], "excludes": r["excludes"],
                      "page_date": r["source_date"], "read_on": max(str(c.get("checked_on") or ""), r["read_on"]) if c.get("ok") and not gone else r["read_on"],
                      "office": r.get("office") or "", "phone": r.get("phone") or "", "city": city, "url": r["url"], "note": r["note"], "changed": bool(gone)})
    order = {"grey": 0, "finishing": 1, "turnkey": 2, "labour": 3}
    items.sort(key=lambda i: (order[str(i["scope"])], i["low"], i["high"]))
    return {"items": items, "status": "published" if items else "needs_source", "market": _market(items, sqft), "checked_on": _last_check(checks),
            "note": None if items else f"We found no builder in {city or 'this city'} who prints a dated rate of their own. Ask two or three for a written BOQ."}


def _after(check: Dict[str, Any], r: Dict[str, Any]) -> bool:
    """Was the page checked after this rate was read (or saved by an administrator)?"""
    if r.get("read_at"):
        return float(check.get("checked_at") or 0) > float(r["read_at"])
    return str(check.get("checked_on") or "") >= (r.get("read_on") or "")


def _last_check(checks: Dict[str, Dict[str, Any]]) -> Optional[str]:
    return max((str(c.get("checked_on")) for c in checks.values() if c.get("ok")), default=None)


def _market(items: List[Dict[str, Any]], sqft: float) -> Dict[str, Dict[str, Any]]:
    """Per scope: the lowest, the middle and the highest of the builders' rates (each builder counts once, at the middle
    of its own range), times this covered area."""
    out: Dict[str, Dict[str, Any]] = {}
    for sc in SCOPES:
        mine: Dict[str, List[float]] = {}
        for i in items:
            if i["scope"] == sc and not i["changed"]:
                mine.setdefault(i["builder"], []).append((i["low"] + i["high"]) / 2)
        if not mine:
            continue
        mid = statistics.median(statistics.mean(v) for v in mine.values())
        rates = [i for i in items if i["scope"] == sc and not i["changed"]]
        lo, hi = min(i["low"] for i in rates), max(i["high"] for i in rates)
        out[sc] = {"builders": len(mine), "low": lo, "middle": round(mid), "high": hi,
                   "total_low": round(lo * sqft), "total_middle": round(mid * sqft), "total_high": round(hi * sqft)}
    return out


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


def approved(city: str, sqft: float, tier: str = "standard") -> List[Dict[str, Any]]:
    """Rates per sq ft that verified contractors proposed and an administrator approved, in this city."""
    from generation.design_cost import _load_costs
    out = []
    for r in _load_costs():
        if not r.get("contractor_approved") or str(r.get("city") or "").lower() != (city or "").lower() or "sq ft" not in str(r.get("unit")):
            continue
        t = str(r.get("quality_tier") or "").lower()
        if t in ("economy", "standard", "premium") and t != tier:
            continue
        sc, rate = scope_in(str(r["item_en"])), float(r["rate_pkr"])
        out.append({"id": r["cost_id"], "builder": r.get("contractor_name"), "title": r["item_en"], "city": r["city"], "scope": sc,
                    "scope_label": SCOPES.get(sc, str(r["item_en"])), "low": rate, "high": rate, "total_low": round(rate * sqft),
                    "total_high": round(rate * sqft), "price_text": f"{r['item_en']}, approved on {r.get('approved_on')}", "approved_on": r.get("approved_on"),
                    "same_city": True})
    return out


def _text_of(page: bytes) -> str:
    import html
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", page.decode("utf-8", "ignore"))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


_NEAR = {"grey": r"gr[ae]y", "turnkey": r"turn\s?key|complete|finished", "finishing": r"finishing", "labour": r"labou?r"}


def found_rates(text: str, scope: str) -> List[Dict[str, float]]:
    """Rates per sq ft printed on a page close to the words of this scope, for an administrator to look at."""
    out: List[Dict[str, float]] = []
    for m in _RATE.finditer(text):
        if not re.search(_NEAR[scope], text[max(0, m.start() - 160):m.end() + 60], re.I):
            continue
        r = rate_in(m.group(0))
        if r and r not in out:
            out.append(r)
    return out[:6]


def refresh(timeout: float = 20.0, fetch=None) -> Dict[str, Any]:
    """Opens each builder's page and checks that the figures we show are still printed there."""
    import urllib.request

    def get(url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": "ArchiCraft rate check (https://archicraft.site)"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:      # noqa: S310 - https addresses from our own table
            return resp.read(4_000_000)
    res: Dict[str, Any] = {}
    by_url: Dict[str, List[Dict[str, str]]] = {}
    for r in rows():
        if r["status"] == "published" and r["url"].startswith("https://"):
            by_url.setdefault(r["url"], []).append(r)
    for url, mine in by_url.items():
        try:
            text = _text_of((fetch or get)(url))
        except Exception as exc:
            res[url] = {"ok": False, "error": type(exc).__name__, "checked_on": time.strftime("%Y-%m-%d"), "checked_at": time.time()}
            continue
        bare = text.replace(",", "")
        miss = [r["rate_id"] for r in mine if not all(re.search(rf"(?<!\d){float(r[k]):g}(?!\d)", bare) for k in ("low_pkr_sqft", "high_pkr_sqft"))]
        found = {r["rate_id"]: found_rates(text, r["scope"]) for r in mine if r["rate_id"] in miss}
        res[url] = {"ok": True, "missing": miss, "found": found, "checked_on": time.strftime("%Y-%m-%d"), "checked_at": time.time()}
    os.makedirs(os.path.dirname(_check_path()), exist_ok=True)
    tmp = _check_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    os.replace(tmp, _check_path())
    return res


_BUSY = threading.Lock()


def check_in_background() -> bool:
    """False when a check is already running."""
    if not _BUSY.acquire(blocking=False):
        return False

    def run():
        try:
            refresh()
        except Exception as e:
            print(f"[builder rates] check failed: {type(e).__name__}: {e}")
        finally:
            _BUSY.release()
    threading.Thread(target=run, name="builder-rates", daemon=True).start()
    return True


def start_daily_check(hours: float = 24.0) -> None:
    """Called once at server start (not in tests): a check when the last one is older than `hours`, then every hours."""
    if os.environ.get("ARCHAI_BUILDER_CHECK", "1") == "0":
        return

    def loop():
        time.sleep(90)
        while True:
            try:
                age = time.time() - os.path.getmtime(_check_path())
            except OSError:
                age = 1e9
            if age >= hours * 3600:
                check_in_background()
            time.sleep(1800)
    threading.Thread(target=loop, name="builder-rates-daily", daemon=True).start()


def admin_list() -> Dict[str, Any]:
    checks, items = _checks(), []
    for r in rows():
        c = checks.get(r.get("url") or "") or {}
        if r["status"] == "removed":
            continue
        fresh = _after(c, r)
        state = ("no_builder" if r["status"] != "published" else "not_checked" if not c or not fresh else "no_page" if not c.get("ok")
                 else "changed" if r["rate_id"] in (c.get("missing") or []) else "same")
        items.append({"id": r["rate_id"], "builder": r["builder"], "city": r["city"].replace(";", ", "), "scope": r["scope"],
                      "scope_label": SCOPES.get(r["scope"], ""), "tier": r["tier"], "low": float(r["low_pkr_sqft"] or 0) or None,
                      "high": float(r["high_pkr_sqft"] or 0) or None, "url": r["url"], "office": r.get("office") or "", "page_date": r["source_date"],
                      "read_on": r["read_on"], "state": state, "checked_on": c.get("checked_on"), "found": (c.get("found") or {}).get(r["rate_id"]) or [],
                      "note": r["note"]})
    rank = {"changed": 0, "no_page": 1, "not_checked": 2, "same": 3, "no_builder": 4}
    items.sort(key=lambda i: (rank[str(i["state"])], str(i["city"]), str(i["builder"])))
    return {"items": items, "total": len(items), "last_check": _last_check(checks), "running": _BUSY.locked(),
            "changed": sum(1 for i in items if i["state"] == "changed")}


if __name__ == "__main__":
    for u, d in refresh().items():
        print("ok     " if d.get("ok") and not d.get("missing") else "changed" if d.get("ok") else "no page", u, ",".join(d.get("missing") or []) or d.get("error") or "")
