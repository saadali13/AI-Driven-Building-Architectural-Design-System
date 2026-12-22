import json

print("=== LDA Stair Search ===")
with open("data/source_docs/_text/lda_bzr2019.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        obj = json.loads(line)
        text = obj.get("text", "")
        if "stair" in text.lower():
            print(f"LDA Page {obj.get('page')}:")
            for l in text.split("\n"):
                if "stair" in l.lower() or "flight" in l.lower() or "riser" in l.lower() or "tread" in l.lower() or "landing" in l.lower() or "6.4" in l:
                    print("  ", l)

print("\n=== CDA Stair Search ===")
with open("data/source_docs/_text/cda_ict_2023.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        obj = json.loads(line)
        text = obj.get("text", "")
        if "stair" in text.lower():
            print(f"CDA Page {obj.get('page')}:")
            for l in text.split("\n"):
                if "stair" in l.lower() or "flight" in l.lower() or "width" in l.lower():
                    print("  ", l)
