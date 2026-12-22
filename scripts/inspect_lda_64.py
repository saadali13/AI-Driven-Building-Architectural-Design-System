import json

with open("data/source_docs/_text/lda_bzr2019.jsonl", "r", encoding="utf-8") as f:
    for idx, line in enumerate(f):
        if "6.4 Stair Cases" in line:
            obj = json.loads(line)
            print("Found in line", idx)
            print("Page:", obj.get("page"))
            text = obj.get("text", "")
            start = text.find("6.4 Stair Cases")
            print(text[start:start+1800])
