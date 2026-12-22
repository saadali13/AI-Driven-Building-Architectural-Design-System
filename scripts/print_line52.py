import json

with open("data/source_docs/_text/cda_bcr2020_amend2023.jsonl", "r", encoding="utf-8") as f:
    for idx, line in enumerate(f):
        if idx == 52:
            obj = json.loads(line)
            print(obj.get("text"))
