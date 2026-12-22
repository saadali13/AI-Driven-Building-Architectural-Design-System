import json

with open("data/d5_boq/quantity_factors.jsonl", "r", encoding="utf-8") as f:
    qf = [json.loads(line) for line in f if line.strip()]
print(f"Total rows in data/d5_boq/quantity_factors.jsonl: {len(qf)}")
ids = [r.get("id") or r.get("factor_id") for r in qf]
print(f"ID range: {ids[0]} to {ids[-1]}")

with open("data/d3_standards/seismic_zones.jsonl", "r", encoding="utf-8") as f:
    sz = [json.loads(line) for line in f if line.strip()]
print(f"Total rows in data/d3_standards/seismic_zones.jsonl: {len(sz)}")
zones = set(r.get("zone") or r.get("seismic_zone") for r in sz)
print(f"Distinct zones in seismic_zones: {zones}")
print(f"Sample seismic record 1: {sz[0]}")
print(f"Sample seismic record 2: {sz[1]}")
