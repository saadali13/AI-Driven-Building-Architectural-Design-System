import json
import os
import re
from collections import defaultdict

def normalize(text: str) -> str:
    if not text:
        return ""
    # Normalize unicode spaces, non-breaking spaces, dashes, quotes
    t = text.replace('\u00a0', ' ').replace('\u2013', '-').replace('\u2014', '-').replace('\u2018', "'").replace('\u2019', "'")
    t = re.sub(r'\s+', ' ', t).strip().lower()
    return t

def main():
    text_dir = "data/source_docs/_text"
    pages = {} # (doc_id, pdf_page) -> text
    doc_pages = defaultdict(list) # doc_id -> list of pdf_pages

    # Load all doc text
    for fname in os.listdir(text_dir):
        if not fname.endswith(".jsonl"):
            continue
        fpath = os.path.join(text_dir, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    doc_id = data.get("doc_id")
                    p_num = data.get("pdf_page")
                    text = data.get("text", "")
                    if doc_id and p_num is not None:
                        pages[(doc_id, p_num)] = text
                        doc_pages[doc_id].append(p_num)
                except Exception:
                    pass

    rules_path = "data/rules/rules_table.jsonl"
    results = [] # dict per rule

    with open(rules_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            rule_id = r.get("rule_id")
            auth = r.get("authority", "UNKNOWN")
            status = r.get("status", "UNKNOWN")
            doc_id = r.get("doc_id")
            pdf_page = r.get("pdf_page")
            quote = r.get("quote", "")

            if not quote or not quote.strip():
                outcome = "no_quote"
            else:
                norm_q = normalize(quote)
                page_text = pages.get((doc_id, pdf_page))
                if page_text is None:
                    # check if doc exists at all
                    if doc_id not in doc_pages:
                        outcome = "doc_not_found"
                    else:
                        outcome = "page_not_found"
                else:
                    norm_page = normalize(page_text)
                    if norm_q in norm_page:
                        outcome = "pass"
                    else:
                        # check if it exists on an adjacent page (+- 1) or anywhere in doc
                        found_other = False
                        for p in doc_pages[doc_id]:
                            if norm_q in normalize(pages.get((doc_id, p), "")):
                                outcome = f"fail_on_page_{pdf_page}_found_on_{p}"
                                found_other = True
                                break
                        if not found_other:
                            outcome = "fail"

            results.append({
                "rule_id": rule_id,
                "authority": auth,
                "status": status,
                "outcome": outcome,
                "doc_id": doc_id,
                "pdf_page": pdf_page,
                "quote": quote
            })

    # Summary tables
    # 1. By Authority
    by_auth = defaultdict(lambda: defaultdict(int))
    # 2. By Status
    by_status = defaultdict(lambda: defaultdict(int))

    for r in results:
        simplified = "pass" if r["outcome"] == "pass" else ("no_quote" if r["outcome"] == "no_quote" else ("not_found" if "not_found" in r["outcome"] else "fail"))
        by_auth[r["authority"]][simplified] += 1
        by_status[r["status"]][simplified] += 1

    print("================================================================================")
    print("                     RULE QUOTE VERIFICATION SUMMARY                          ")
    print("================================================================================")
    print("\n--- RESULTS BY AUTHORITY ---")
    print(f"{'Authority':<20} | {'Total':<6} | {'Pass':<6} | {'Fail':<6} | {'Not Found':<10} | {'No Quote':<8}")
    print("-" * 68)
    for auth in sorted(by_auth.keys()):
        tot = sum(by_auth[auth].values())
        p = by_auth[auth]["pass"]
        f = by_auth[auth]["fail"]
        nf = by_auth[auth]["not_found"]
        nq = by_auth[auth]["no_quote"]
        print(f"{auth:<20} | {tot:<6} | {p:<6} | {f:<6} | {nf:<10} | {nq:<8}")

    print("\n--- RESULTS BY RULE STATUS ---")
    print(f"{'Status':<42} | {'Total':<6} | {'Pass':<6} | {'Fail':<6} | {'Not Found':<10} | {'No Quote':<8}")
    print("-" * 90)
    for st in sorted(by_status.keys()):
        tot = sum(by_status[st].values())
        p = by_status[st]["pass"]
        f = by_status[st]["fail"]
        nf = by_status[st]["not_found"]
        nq = by_status[st]["no_quote"]
        print(f"{st:<42} | {tot:<6} | {p:<6} | {f:<6} | {nf:<10} | {nq:<8}")

    # Report verified_quote rules that failed
    mislabeled = [r for r in results if r["status"] == "verified_quote" and r["outcome"] != "pass"]
    print(f"\nTotal rules labeled 'verified_quote' that FAILED verification: {len(mislabeled)}")
    if mislabeled:
        print("Sample mislabeled rules:")
        for m in mislabeled[:10]:
            print(f"  {m['rule_id']} ({m['authority']}) doc={m['doc_id']} p.{m['pdf_page']} outcome={m['outcome']}: {m['quote'][:80]}")

if __name__ == "__main__":
    main()
