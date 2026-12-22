import json

files_to_check = [
    ("d2_reg", "data/d2_regulations/regulation_clauses.jsonl"),
    ("d3_code", "data/d3_standards/code_clauses.jsonl"),
    ("d7_mat", "data/d7_materials/materials.jsonl"),
    ("d9_tex", "data/d9_textures/textures.jsonl"),
    ("d12_misc", "data/d12_misc/misc.jsonl"),
    ("fallback", "data/fallback/secondary_cities.jsonl"),
    ("boq_mat", "data/d5_boq/materials.jsonl"),
    ("pk_lexicon", "data/d10_pk_english/lexicon.json"),
]

for label, p in files_to_check:
    if p.endswith(".json"):
        with open(p, "r", encoding="utf-8") as f:
            obj = json.load(f)
            print(f"{label} ({p}): JSON dict with {len(obj)} keys -> {list(obj.keys())[:5]}")
    else:
        with open(p, "r", encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]
            print(f"{label} ({p}): {len(lines)} rows -> sample keys: {list(lines[0].keys())}")
