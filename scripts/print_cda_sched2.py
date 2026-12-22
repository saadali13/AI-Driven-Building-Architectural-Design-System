import json

for fname in ["data/source_docs/_text/cda_bcr2020.jsonl", "data/source_docs/_text/cda_bcr2020_amend2023.jsonl"]:
    with open(fname, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if idx in [51, 52, 53, 54, 55]:
                obj = json.loads(line)
                print(f"=== {fname} line {idx} ===")
                text = obj.get("text", "")
                for l in text.split("\n"):
                    if any(w in l.lower() for w in ["stair", "headroom", "width", "schedule - 2", "schedule 2"]):
                        print("  ", l)
