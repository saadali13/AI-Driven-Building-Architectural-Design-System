"""
Seeded Random Spot Check with NEW Seed (Seed = 2026).
Picks 10 rules and 10 cost rows spread across authorities and categories.
Prints raw JSONL line + raw page text (or 'source not checked' for costs).
Reports matches and mismatches.
"""
import json
import os
import random
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
RULES_PATH = ROOT_DIR / "data" / "rules" / "rules_table.jsonl"
COSTS_PATH = ROOT_DIR / "data" / "d4_costs" / "costs.jsonl"
TEXT_DIR = ROOT_DIR / "data" / "source_docs" / "_text"

def normalize_text(text: str) -> str:
    if not text:
        return ""
    t = text.replace('\u00a0', ' ').replace('\u2013', '-').replace('\u2014', '-').replace('\u2018', "'").replace('\u2019', "'")
    t = re.sub(r'[\s\n\r\t]+', ' ', t)
    t = re.sub(r"[’‘'`\"]", "", t)
    return t.strip().lower()

def run_spot_check():
    # 1. Load all doc text into memory index by (doc_id, pdf_page)
    pages = {}
    for fname in os.listdir(TEXT_DIR):
        if not fname.endswith(".jsonl"):
            continue
        fpath = TEXT_DIR / fname
        with open(fpath, "r", encoding="utf-8") as sf:
            for line in sf:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    d_id = data.get("doc_id")
                    p_num = data.get("pdf_page")
                    txt = data.get("text", "")
                    if d_id and p_num is not None:
                        pages[(d_id, p_num)] = txt
                except Exception:
                    pass

    # 2. Load Rules
    with open(RULES_PATH, "r", encoding="utf-8") as f:
        all_rules = [json.loads(line) for line in f if line.strip()]

    # 3. Seeded selection (Seed = 2026)
    rng = random.Random(2026)
    authorities = sorted(list(set(r["authority"] for r in all_rules)))
    sampled_rules = []
    used_ids = set()

    for auth in authorities:
        auth_pool = [r for r in all_rules if r["authority"] == auth and r["rule_id"] not in used_ids]
        if auth_pool:
            pick = rng.choice(auth_pool)
            sampled_rules.append(pick)
            used_ids.add(pick["rule_id"])

    # Fill up to 10
    remaining = [r for r in all_rules if r["rule_id"] not in used_ids]
    rng.shuffle(remaining)
    sampled_rules.extend(remaining[:10 - len(sampled_rules)])

    print("================================================================================")
    print("           PART 1 #4: SEEDED RANDOM SPOT CHECK (SEED = 2026) - 10 RULES        ")
    print("================================================================================\n")

    rule_matches = 0
    rule_mismatches = 0

    for idx, r in enumerate(sampled_rules, 1):
        rid = r["rule_id"]
        auth = r["authority"]
        param = r["parameter"]
        val = r["value"]
        unit = r["value_unit"]
        doc = r.get("doc_id", "")
        pg = r.get("pdf_page", 1)
        quote = r.get("quote", "")
        status = r.get("status", "")

        print(f"--- [Rule Sample {idx:02d}] {rid} ({auth}) ---")
        print(f"Raw JSONL Record:\n{json.dumps(r)}")
        print(f"Parameter: {param} = {val} {unit} | Clause: {r.get('clause')} | Page: {pg} | Status: {status}")
        print(f"Stored Quote: \"{quote}\"")

        page_text = pages.get((doc, pg), "")

        if page_text:
            norm_q = normalize_text(quote)
            norm_p = normalize_text(page_text)
            if norm_q in norm_p:
                rule_matches += 1
                match_status = "MATCH (Verbatim Substring Found)"
            else:
                rule_mismatches += 1
                match_status = "MISMATCH / NEEDS_CHECK (Quote not verbatim in page text)"
            snippet = page_text[:250].replace('\n', ' ')
            print(f"Page Text Excerpt (Page {pg}): \"{snippet}...\"")
            print(f"Verification Result: {match_status}\n")
        else:
            if status == "verified_quote":
                rule_mismatches += 1
                match_status = "PAGE TEXT NOT FOUND IN OCR EXTRACTS"
            else:
                match_status = f"Source page text not checked (Status is '{status}')"
            print(f"Page Text: [Document {doc} page {pg} has no extracted text file; status is {status}]")
            print(f"Verification Result: {match_status}\n")

    # 4. Sample 10 Costs
    with open(COSTS_PATH, "r", encoding="utf-8") as f:
        all_costs = [json.loads(line) for line in f if line.strip()]

    rng.shuffle(all_costs)
    sampled_costs = all_costs[:10]

    print("================================================================================")
    print("           PART 1 #4: SEEDED RANDOM SPOT CHECK (SEED = 2026) - 10 COSTS        ")
    print("================================================================================\n")

    for idx, c in enumerate(sampled_costs, 1):
        cid = c.get("cost_id")
        city = c.get("city")
        cat = c.get("category")
        item = c.get("item_en")
        tier = c.get("quality_tier")
        rate = c.get("rate_pkr")
        unit = c.get("unit")
        date = c.get("rate_date")
        src = c.get("source", {}).get("document", "Market Benchmark")

        print(f"--- [Cost Sample {idx:02d}] {cid} ({city}) ---")
        print(f"Raw JSONL Record:\n{json.dumps(c)}")
        print(f"Item: {item} ({cat}, {tier}) = {rate} PKR per {unit}")
        print(f"Rate Date: {date} | Source Document: {src}")
        print("Status: source not checked (cost rates are secondary market surveys)\n")

    print(f"SUMMARY: Rules Spot Check - {rule_matches} verbatim matches, {rule_mismatches} non-verbatim / unextracted.")

if __name__ == "__main__":
    run_spot_check()
