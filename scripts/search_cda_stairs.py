import glob
import json

for p in glob.glob("data/source_docs/_text/cda_*.jsonl"):
    with open(p, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if "stair" in line.lower():
                try:
                    obj = json.loads(line)
                    text = obj.get("text", "")
                    for l in text.split("\n"):
                        if "stair" in l.lower() and any(w in l.lower() for w in ["width", "flight", "clear", "feet", "ft", "inch", "3."]):
                            print(f"[{p} line {idx}] {l.strip()}")
                except:
                    pass
