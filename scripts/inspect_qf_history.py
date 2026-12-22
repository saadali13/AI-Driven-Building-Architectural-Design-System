import json
import subprocess
import os

p_curr = "data/d5_boq/quantity_factors.jsonl"
p_prev = "data/d5_boq/quantity_factors.before_update.jsonl"

with open(p_curr, "r", encoding="utf-8") as f:
    curr = [json.loads(line) for line in f if line.strip()]

with open(p_prev, "r", encoding="utf-8") as f:
    prev = [json.loads(line) for line in f if line.strip()]

print(f"Current rows: {len(curr)}")
print(f"Previous rows: {len(prev)}")

curr_ids = set(r.get("id") or r.get("factor_id") for r in curr)
prev_ids = set(r.get("id") or r.get("factor_id") for r in prev)

added_ids = sorted(list(curr_ids - prev_ids))
print(f"Added IDs ({len(added_ids)}): {added_ids}")

print("\nSample added records:")
for r in curr:
    rid = r.get("id") or r.get("factor_id")
    if rid in added_ids[:5]:
        print(f"  {rid}: {r.get('category')} | {r.get('item_en')} | formula: {r.get('formula')} | status: {r.get('status')}")
