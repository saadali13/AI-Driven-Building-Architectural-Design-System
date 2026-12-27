"""
scripts/build_rag_v2.py
Builds the unified RAG v2 corpus and BM25 index in data/rag_index/
Strictly indexes authorized datasets (rules, regulations, guidelines, standards, norms, materials, climate).
NEVER indexes evaluation data (d9_qa_pairs, d11_evaluation) or synthetic_unverified.
"""

import json
import math
import os
import re
import sys
from collections import defaultdict
from typing import Any, Dict, List, Set, Tuple

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

OUT_DIR = os.path.join(PROJECT_ROOT, "data", "rag_index")
CORPUS_PATH = os.path.join(OUT_DIR, "corpus.jsonl")
BM25_PATH = os.path.join(OUT_DIR, "bm25_v2.json")


def tokenize(text: str) -> List[str]:
    """Tokenizes text into lowercase tokens supporting unicode/Urdu script, snake_case, and architectural stemming."""
    raw_tokens = re.findall(r"[\w]+", (text or "").replace("_", " ").lower(), re.UNICODE)
    res = []
    for t in raw_tokens:
        if t == "marlas":
            t = "marla"
        elif t == "feet":
            t = "ft"
        elif t in ("stories", "storeys"):
            t = "storey"
        elif t == "setbacks":
            t = "setback"
        elif t in ("baths", "bathrooms"):
            t = "bath"
        elif t == "bedrooms":
            t = "bedroom"
        res.append(t)
    return res


def build_rag_v2():
    os.makedirs(OUT_DIR, exist_ok=True)
    chunks: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()

    # 1. Statutory Rules (data/rules/rules_table.jsonl)
    rules_file = os.path.join(PROJECT_ROOT, "data", "rules", "rules_table.jsonl")
    if os.path.exists(rules_file):
        with open(rules_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                rule_id = r.get("rule_id")
                if not rule_id or rule_id in seen_ids:
                    continue
                seen_ids.add(rule_id)

                status = r.get("status", "engineering default, unverified")
                is_verified = status in ("verified_quote", "official_page_read")
                auth = str(r.get("authority", "LDA")).upper()
                param = r.get("parameter", "")
                val = r.get("value", "")
                unit = r.get("value_unit", "")
                clause = r.get("clause", "")
                page = r.get("pdf_page", "")
                cond = r.get("condition", "")
                quote = r.get("quote", "")
                plot_label = r.get("plot_label", "")

                text_parts = [
                    f"Statutory rule {rule_id} under {auth} ({r.get('city', '')}):",
                    f"Parameter: {param} = {val} {unit}.",
                ]
                if plot_label:
                    text_parts.append(f"Plot Size: {plot_label}.")
                if cond:
                    text_parts.append(f"Condition: {cond}.")
                if clause:
                    text_parts.append(f"Clause: {clause}.")
                if page:
                    text_parts.append(f"Page: {page}.")
                if quote:
                    text_parts.append(f"Statutory Text: \"{quote}\"")

                full_text = " ".join(text_parts)
                chunks.append({
                    "chunk_id": rule_id,
                    "doc_id": rule_id,
                    "purpose": "bylaw",
                    "authority": auth,
                    "city": str(r.get("city", "")).lower(),
                    "clause": str(clause),
                    "page": str(page),
                    "parameter": str(param),
                    "status": status if is_verified else "engineering default, unverified",
                    "text": full_text,
                    "raw_data": {
                        "parameter": param,
                        "value": val,
                        "value_unit": unit,
                        "condition": cond,
                        "quote": quote,
                        "clause": clause,
                        "page": page,
                    }
                })

    # 1b. One card per authority and plot size with all its house rules together (generation/rag/rule_cards.py)
    from generation.rag.rule_cards import cards
    for c in cards():
        chunks.append({"chunk_id": c["id"], "doc_id": c["id"], "purpose": "bylaw", "authority": c["authority"], "city": c["city"].lower(),
                       "clause": ", ".join(c["clauses"]), "page": ", ".join(c["pages"]), "parameter": "house_rules",
                       "status": c["status"] if c["status"] in ("verified_quote", "official_page_read") else "engineering default, unverified",
                       "text": c["text"], "raw_data": {"text": c["text"], "rule_ids": c["rule_ids"], "url": c["url"]}})
        seen_ids.add(c["id"])

    # 2. Regulation Clauses (data/d2_regulations/regulation_clauses.jsonl)
    reg_file = os.path.join(PROJECT_ROOT, "data", "d2_regulations", "regulation_clauses.jsonl")
    if os.path.exists(reg_file):
        with open(reg_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                reg = json.loads(line)
                reg_id = reg.get("id")
                if not reg_id or reg_id in seen_ids:
                    continue
                seen_ids.add(reg_id)

                auth = str(reg.get("authority", "LDA")).upper()
                sec = reg.get("section", "")
                sec_title = reg.get("section_title", "")
                text = reg.get("text", "")
                status = reg.get("status", "verified_quote")

                full_text = f"Regulation clause {reg_id} [{auth}] Section {sec} ({sec_title}): {text}"
                chunks.append({
                    "chunk_id": reg_id,
                    "doc_id": reg_id,
                    "purpose": "bylaw",
                    "authority": auth,
                    "city": str(reg.get("city", "")).lower(),
                    "clause": str(sec),
                    "page": str(reg.get("pdf_pages", "")),
                    "parameter": sec_title,
                    "status": status if status == "verified_quote" else "engineering default, unverified",
                    "text": full_text,
                    "raw_data": {
                        "section": sec,
                        "section_title": sec_title,
                        "text": text,
                    }
                })

    # 3. Design Guidelines (data/d6_guidelines/guidelines.jsonl)
    guide_file = os.path.join(PROJECT_ROOT, "data", "d6_guidelines", "guidelines.jsonl")
    if os.path.exists(guide_file):
        with open(guide_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                g = json.loads(line)
                gid = g.get("guideline_id")
                if not gid or gid in seen_ids:
                    continue
                seen_ids.add(gid)

                rule_txt = g.get("rule_text", "")
                param = g.get("parameter", "")
                cat = g.get("category", "")
                v_min = g.get("value_min")
                v_typ = g.get("value_typical")
                v_max = g.get("value_max")
                unit = g.get("unit", "")

                full_text = f"Design Guideline {gid} [{cat} - {param}]: {rule_txt}. Typical: {v_typ} {unit} (min {v_min}, max {v_max})."
                chunks.append({
                    "chunk_id": gid,
                    "doc_id": gid,
                    "purpose": "guideline",
                    "authority": "NATIONAL",
                    "city": "all",
                    "clause": "",
                    "page": "",
                    "parameter": param,
                    "status": "derived_unverified",
                    "text": full_text,
                    "raw_data": {
                        "category": cat,
                        "parameter": param,
                        "value_typical": v_typ,
                        "unit": unit,
                    }
                })

    # 4. Standards & Structural Codes (data/d3_standards/standards.jsonl & code_clauses.jsonl)
    for s_fname in ["standards.jsonl", "code_clauses.jsonl"]:
        s_path = os.path.join(PROJECT_ROOT, "data", "d3_standards", s_fname)
        if os.path.exists(s_path):
            with open(s_path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    s = json.loads(line)
                    sid = s.get("std_id") or s.get("id") or s.get("clause_id") or s.get("standard_id")
                    if not sid or sid in seen_ids:
                        continue
                    seen_ids.add(sid)

                    code_name = s.get("code") or s.get("title") or s.get("standard_name", "Building Code of Pakistan")
                    stext = s.get("text") or s.get("requirement") or s.get("description", "")
                    param = str(s.get("parameter", "structural"))

                    extra = ""

                    full_text = f"Building Standard {sid} [{code_name} - {param}]: {stext}{extra}"
                    chunks.append({
                        "chunk_id": sid,
                        "doc_id": sid,
                        "purpose": "standard",
                        "authority": "BCP",
                        "city": str(s.get("region", "all")).lower(),
                        "clause": str(s.get("clause", "")),
                        "page": str(s.get("page", "")),
                        "parameter": param,
                        "status": "verified_quote" if s.get("status") in ["verified", "confirmed"] else "engineering default, unverified",
                        "text": full_text,
                        "raw_data": s
                    })

    # 5. Room Norms (data/d8_room_norms/room_norms.jsonl)
    norms_file = os.path.join(PROJECT_ROOT, "data", "d8_room_norms", "room_norms.jsonl")
    if os.path.exists(norms_file):
        with open(norms_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                n = json.loads(line)
                nid = n.get("norm_id")
                if not nid or nid in seen_ids:
                    continue
                seen_ids.add(nid)

                rtype = n.get("room_type", "")
                param = n.get("parameter", "")
                vmin = n.get("value_min", "")
                vtyp = n.get("value_typical", "")
                unit = n.get("unit", "")
                notes = n.get("notes", "")

                extra = ""

                full_text = f"Room Norm {nid} [{rtype} - {param}]: typical {vtyp} {unit} (min {vmin} {unit}). Context: {n.get('plot_context', '')}. Notes: {notes}.{extra}"
                chunks.append({
                    "chunk_id": nid,
                    "doc_id": nid,
                    "purpose": "norm",
                    "authority": "NEUFERT_PK",
                    "city": "lahore",
                    "clause": "",
                    "page": "",
                    "parameter": f"{rtype}_{param}",
                    "status": "derived_unverified",
                    "text": full_text,
                    "raw_data": n
                })

    # 6. Materials (data/d7_materials/materials.jsonl)
    mat_file = os.path.join(PROJECT_ROOT, "data", "d7_materials", "materials.jsonl")
    if os.path.exists(mat_file):
        with open(mat_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                m = json.loads(line)
                mid = m.get("mat_id")
                if not mid or mid in seen_ids:
                    continue
                seen_ids.add(mid)

                name_en = m.get("name_en", "")
                name_ur = m.get("name_urdu", "")
                cat = m.get("category", "")
                spec = m.get("grade_or_spec", "")
                use = m.get("typical_use", "")
                reg_note = m.get("region_note", "")

                extra = ""

                full_text = f"Material Specification {mid} [{cat} - {name_en} ({name_ur})]: {spec}. Typical use: {use}. Region: {reg_note}.{extra}"
                chunks.append({
                    "chunk_id": mid,
                    "doc_id": mid,
                    "purpose": "material",
                    "authority": "PSQCA",
                    "city": "all",
                    "clause": "",
                    "page": "",
                    "parameter": cat,
                    "status": "verified_quote" if m.get("status") == "confirmed" else "engineering default, unverified",
                    "text": full_text,
                    "raw_data": m
                })

    # 7. Climate (data/d5_climate/climate.jsonl)
    clim_file = os.path.join(PROJECT_ROOT, "data", "d5_climate", "climate.jsonl")
    if os.path.exists(clim_file):
        with open(clim_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                c = json.loads(line)
                cid = c.get("climate_id")
                if not cid or cid in seen_ids:
                    continue
                seen_ids.add(cid)

                city = c.get("city", "")
                param = c.get("parameter", "")
                val = c.get("value", "")
                unit = c.get("unit", "")
                notes = c.get("notes", "")

                extra = ""

                full_text = f"Climate Data {cid} [{city} - {param}]: {val} {unit}. Period: {c.get('period', '')}. Notes: {notes}.{extra}"
                chunks.append({
                    "chunk_id": cid,
                    "doc_id": cid,
                    "purpose": "climate",
                    "authority": "PMD",
                    "city": str(city).lower(),
                    "clause": "",
                    "page": "",
                    "parameter": param,
                    "status": "approximate",
                    "text": full_text,
                    "raw_data": c
                })

    # Write corpus.jsonl
    with open(CORPUS_PATH, "w", encoding="utf-8") as f:
        for ch in chunks:
            f.write(json.dumps(ch, ensure_ascii=False) + "\n")
    print(f"Wrote {len(chunks)} chunks to {CORPUS_PATH}")

    # Build BM25 Inverted Index
    N = len(chunks)
    doc_lens = []
    doc_token_counts: List[Dict[str, int]] = []
    df: Dict[str, int] = defaultdict(int)

    for ch in chunks:
        toks = tokenize(ch["text"])
        doc_lens.append(len(toks))
        counts: Dict[str, int] = defaultdict(int)
        for t in toks:
            counts[t] += 1
        doc_token_counts.append(counts)
        for t in counts.keys():
            df[t] += 1

    avg_dl = sum(doc_lens) / max(1, N)

    # BM25 Hyperparameters: k1=1.5, b=0.75
    k1 = 1.5
    b = 0.75
    postings: Dict[str, List[Tuple[int, float]]] = defaultdict(list)

    for term, doc_freq in df.items():
        # Robertson-Spärck Jones IDF
        idf = math.log((N - doc_freq + 0.5) / (doc_freq + 0.5) + 1.0)
        for doc_idx, counts in enumerate(doc_token_counts):
            if term in counts:
                tf = counts[term]
                dl = doc_lens[doc_idx]
                tf_norm = (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * (dl / avg_dl)))
                score = round(idf * tf_norm, 4)
                if score > 0.001:
                    postings[term].append((doc_idx, score))

    bm25_data = {
        "num_docs": N,
        "avg_doc_len": round(avg_dl, 2),
        "k1": k1,
        "b": b,
        "postings": postings,
    }

    with open(BM25_PATH, "w", encoding="utf-8") as f:
        json.dump(bm25_data, f)
    print(f"Wrote BM25 inverted index ({len(postings)} terms) to {BM25_PATH}")


if __name__ == "__main__":
    build_rag_v2()
