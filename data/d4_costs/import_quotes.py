"""Convert your filled quotes_template.csv into confirmed rows in costs.jsonl.
Usage: python data/d4_costs/import_quotes.py"""
import csv,json
from pathlib import Path
H=Path(__file__).parent; C=H/"costs.jsonl"
rows=[json.loads(l) for l in C.open(encoding="utf-8") if l.strip()]; rows=[r for r in rows if r["status"]!="confirmed"]
n=0
for q in csv.DictReader((H/"quotes_template.csv").open(encoding="utf-8")):
    rate=(q.get("rate_pkr_per_sqft") or "").replace(",","").strip()
    if not rate: continue
    n+=1; wt=q["work_type(grey|finishing|turnkey|labour_only)"].strip()
    item={"grey":"Grey structure with material","turnkey":"Turnkey (grey + finishing)","finishing":"Finishing only","labour_only":"Labour only"}.get(wt,wt)
    rows.append(dict(cost_id=f"quote_{n:03d}",category="labour_only" if wt=="labour_only" else "composite_rate",item_en=item,item_urdu=None,
        unit="per sq ft covered",rate_pkr=float(rate),rate_min_pkr=None,rate_max_pkr=None,rate_date=q["date"] or None,city=q["city"],
        quality_tier=q["quality(economy|standard|premium)"] or "unknown",notes=f"{q['area']}; includes {q['includes']}; {q['plot_size']}; {q['storeys']} storeys; {q['notes']}",
        status="confirmed",source=dict(document=f"Contractor quote: {q['contractor_name']}",year=int(q['date'][:4]) if q['date'] else None,url=None)))
C.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8"); print(n,"quotes imported")
