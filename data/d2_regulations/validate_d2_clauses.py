"""Validate data/d2_regulations/regulation_clauses.jsonl. Run: python data/d2_regulations/validate_d2_clauses.py"""
import json,sys
from pathlib import Path
from collections import Counter
P=Path(__file__).with_name("regulation_clauses.jsonl")
REQ=["id","authority","doc_id","document","in_force","pdf_pages","text","citation_type","status"]
err=0; ids=Counter(); c=Counter()
for l in P.open(encoding="utf-8"):
    r=json.loads(l); ids[r["id"]]+=1; c[(r["authority"],r["doc_id"])]+=1
    if any(r.get(k) in (None,"",[]) for k in REQ): print("missing field",r.get("id")); err+=1
    if len(r["text"])<40: print("too short",r["id"]); err+=1
err+=sum(1 for k,v in ids.items() if v>1)
for k,v in sorted(c.items()): print(k,v)
print(sum(c.values()),"clauses,",err,"errors"); sys.exit(1 if err else 0)
