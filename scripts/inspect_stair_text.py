import json

print("=== LDA Cl. 6.4 text ===")
with open("data/source_docs/_text/lda_bzr2019.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        obj = json.loads(line)
        page = obj.get("page")
        if page in [49, 50, 51]:
            text = obj.get("text", "")
            if "stair" in text.lower() or "6.4" in text:
                print(f"--- Page {page} ---")
                print(text)

print("\n=== CDA Schedule 2 text ===")
with open("data/d2_regulations/regulation_clauses.jsonl", "r", encoding="utf-8") as f:
    for idx, line in enumerate(f):
        if idx in [464, 465, 466]:
            obj = json.loads(line)
            print(f"--- Clause {obj.get('clause')} ---")
            print(obj.get("text", "")[:1000])
