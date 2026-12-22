"""Rough construction cost estimate from data/d4_costs/costs.jsonl.
Usage: python data/d4_costs/cost_estimate.py --sqft 2250 --city Lahore --scope grey --tier standard
Uses your own contractor quotes (status 'confirmed') first; falls back to published rates."""
import json,argparse,statistics
from pathlib import Path
ap=argparse.ArgumentParser(); ap.add_argument("--sqft",type=float,required=True); ap.add_argument("--city",required=True)
ap.add_argument("--scope",choices=["grey","turnkey"],default="grey"); ap.add_argument("--tier",default="standard"); a=ap.parse_args()
R=[json.loads(l) for l in Path(__file__).with_name("costs.jsonl").open(encoding="utf-8") if l.strip()]
key="Grey structure" if a.scope=="grey" else "Turnkey"
def pick(statuses,tiers):
    return [r for r in R if r["status"] in statuses and r["city"].lower()==a.city.lower() and r["item_en"].startswith(key) and r["unit"].startswith("per sq ft") and r["quality_tier"] in tiers and r["rate_pkr"]]
rows=pick({"confirmed"},{a.tier}) or pick({"published_secondary"},{a.tier}) or pick({"published_secondary"},{a.tier,"varies","unknown"})
if not rows: raise SystemExit(f"No rates for {a.city}/{a.scope}/{a.tier}. Add quotes to quotes_template.csv.")
v=[r["rate_pkr"] for r in rows]; lo=min(r["rate_min_pkr"] or r["rate_pkr"] for r in rows); hi=max(r["rate_max_pkr"] or r["rate_pkr"] for r in rows)
med=statistics.median(v)
print(f"{a.city} {a.scope} {a.tier}: median Rs {med:,.0f}/sq ft (range {lo:,.0f}-{hi:,.0f}) from {len(rows)} rates")
print(f"Estimate for {a.sqft:,.0f} sq ft: Rs {med*a.sqft:,.0f}  (range Rs {lo*a.sqft:,.0f} - Rs {hi*a.sqft:,.0f})")
for r in rows: print(f"  {r['cost_id']} Rs {r['rate_pkr']:,} {r['rate_date']} {r['source']['document'][:60]}")
print("Published web rates, not quotes. Covered area = all floors. Excludes land, approvals, boundary wall unless stated.")
