import glob
import json
import re

print("=== SEARCHING FOR CDA STAIR WIDTH ===")
for p in glob.glob("data/**/*.jsonl", recursive=True):
    with open(p, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if "CDA" in line and ("stair" in line.lower() or "flight" in line.lower() or "3.25" in line or "3'-3" in line or "sched" in line.lower()):
                try:
                    obj = json.loads(line)
                    text = obj.get("quote") or obj.get("text") or obj.get("content") or str(obj)
                    if any(w in text.lower() for w in ["stair", "flight", "width", "3.25", "3'-3", "39"]):
                        print(f"[{p}:{idx+1}] {text[:200]}")
                except:
                    pass

print("\n=== SEARCHING FOR LDA / DHA STAIR WIDTH ===")
for p in glob.glob("data/**/*.jsonl", recursive=True):
    with open(p, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if ("LDA" in line or "DHA" in line) and ("6.4.1" in line or "stair" in line.lower()):
                try:
                    obj = json.loads(line)
                    text = obj.get("quote") or obj.get("text") or obj.get("content") or str(obj)
                    if "6.4.1" in str(obj) or ("stair" in text.lower() and ("3.5" in text or "3'-6" in text or "width" in text.lower())):
                        print(f"[{p}:{idx+1}] clause={obj.get('clause')} page={obj.get('pdf_page')} -> {text[:200]}")
                except:
                    pass
