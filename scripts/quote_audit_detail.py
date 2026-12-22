import json, os, re
from collections import Counter

def normalize(text: str) -> str:
    if not text:
        return ""
    t = text.replace('\u00a0', ' ').replace('\u2013', '-').replace('\u2014', '-').replace('\u2018', "'").replace('\u2019', "'")
    t = re.sub(r'\s+', ' ', t).strip().lower()
    return t

text_dir = "data/source_docs/_text"
pages = {}
for fname in os.listdir(text_dir):
    if not fname.endswith(".jsonl"):
        continue
    with open(os.path.join(text_dir, fname), "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            if d.get("doc_id") and d.get("pdf_page") is not None:
                pages[(d["doc_id"], d["pdf_page"])] = d.get("text", "")

passes = []
fails = []

with open("data/rules/rules_table.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip():
            continue
        r = json.loads(line)
        doc_id = r.get("doc_id")
        p_num = r.get("pdf_page")
        q = r.get("quote", "")
        st = r.get("status")
        p_text = pages.get((doc_id, p_num), "")
        if normalize(q) in normalize(p_text):
            if len(passes) < 5:
                passes.append((r, p_text))
        else:
            fails.append((r, p_text))

print("=== 5 SAMPLE PASSES (QUOTE vs PAGE TEXT) ===")
for r, pt in passes:
    print("-" * 80)
    print(f"Rule: {r['rule_id']} | Authority: {r.get('authority')} | Status: {r.get('status')}")
    print(f"Document: {r.get('doc_id')} (PDF Page {r.get('pdf_page')})")
    print(f"QUOTE:\n{r.get('quote')}")
    norm_q = normalize(r.get("quote"))
    norm_p = normalize(pt)
    idx = norm_p.find(norm_q)
    snippet = norm_p[max(0, idx - 40): min(len(norm_p), idx + len(norm_q) + 40)]
    print(f"PAGE TEXT MATCH SNIPPET:\n...{snippet}...\n")

print("=" * 80)
print(f"TOTAL RULES ANALYZED: {len(passes) + len(fails)}")
print(f"Total Passes: {604 - len(fails)}")
print(f"Total Fails (including doc/page not found): {len(fails)}")
print("\nFAIL BREAKDOWN BY STATUS:")
for st, cnt in Counter(f[0].get("status") for f in fails).items():
    print(f"  {st:<42}: {cnt}")

print("\nSAMPLE FAILS (QUOTE vs PAGE TEXT):")
for r, pt in fails[:3]:
    print("-" * 80)
    print(f"Rule: {r['rule_id']} | Authority: {r.get('authority')} | Status: {r.get('status')}")
    print(f"Document: {r.get('doc_id')} (PDF Page {r.get('pdf_page')})")
    print(f"QUOTE:\n{r.get('quote')}")
    if pt:
        print(f"PAGE TEXT (First 200 chars):\n{pt[:200]}...")
    else:
        print("PAGE TEXT: [None / Page not found in extracted text]")
