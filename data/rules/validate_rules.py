"""Validate data/rules/rules_table.jsonl.
Re-checks every 'verbatim_in_page_text' quote against data/source_docs/_text/<doc_id>.jsonl.
Run: python data/rules/validate_rules.py"""
import json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REQ=["rule_id","authority","parameter","value","value_unit","doc_id","clause","pdf_page","quote","quote_check","in_force","status"]
norm=lambda s: re.sub(r"\s+"," ",s or "").strip()
pages={}
for f in (ROOT/"source_docs"/"_text").glob("*.jsonl"):
    for l in f.open(encoding="utf-8"):
        r=json.loads(l); pages[(r["doc_id"],r["pdf_page"])]=norm(r["text"])
err=0; n=0; ids=set()
for l in (ROOT/"rules"/"rules_table.jsonl").open(encoding="utf-8"):
    r=json.loads(l); n+=1
    miss=[k for k in REQ if r.get(k) in (None,"")]
    if miss: print("missing",r.get("rule_id"),miss); err+=1
    if r["rule_id"] in ids: print("duplicate",r["rule_id"]); err+=1
    ids.add(r["rule_id"])
    if r["quote_check"]=="verbatim_in_page_text" and norm(r["quote"]) not in pages.get((r["doc_id"],r["pdf_page"]),""):
        print("quote not found",r["rule_id"],r["doc_id"],r["pdf_page"]); err+=1
print(f"{n} rules, {err} errors"); sys.exit(1 if err else 0)
