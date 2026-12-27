"""
Rebuilds both search indexes from the data files, in one command:   python scripts/build_rag.py

  data/rag_db/     docs.jsonl + bm25.json     the search the design engine and the layout planner use (kept in git)
  data/rag_index/  corpus.jsonl + bm25_v2.json  the search behind "explain this rule" (not in git: built here and in the server image)
  data/rag_index/vector/                        the search by meaning that the layout planner adds to the word search

Run it after every change to data/rules/ or data/d2_regulations/. Rules, rule cards and regulation text are written new from
those files; every other collection (codes, guidelines, plan cards, ...) is kept as it is in docs.jsonl.
"""
import json
import math
import os
import re
import sys
import time
from collections import Counter, defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
DB = os.path.join(ROOT, "data", "rag_db")
K1, B = 1.5, 0.75


def _lines(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def _write(path, text):
    """Whole file or nothing: a stopped build must not leave half an index."""
    with open(path + ".new", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(path + ".new", path)


def _dead(in_force):
    return str(in_force).startswith("superseded")


def documents():
    from generation.rag.rule_cards import NAMES, SCOPES, cards
    old = _lines(os.path.join(DB, "docs.jsonl"))
    regs, rules = [], []
    for c in _lines(os.path.join(ROOT, "data", "d2_regulations", "regulation_clauses.jsonl")):
        if _dead(c.get("in_force")) and c["doc_id"] == "dha_lhr_2014":
            continue                                    # the 2026 byelaws replaced it as a whole
        head = " | section " + " ".join(str(x) for x in (c.get("section"), c.get("section_title")) if x)
        regs.append({"id": f"regulations:{c['id']}", "collection": "regulations", "text": f"{c['document']}{head} | {c['text']}",
                     "meta": {"authority": c["authority"], "city": c["city"], "doc_id": c["doc_id"], "in_force": c["in_force"],
                              "topics": c.get("topics") or [], "extraction": c.get("extraction")},
                     "citation": {"type": "regulatory source", "document": c["document"], "section": c.get("section"), "pdf_pages": c.get("pdf_pages") or []}})
    for r in _lines(os.path.join(ROOT, "data", "rules", "rules_table.jsonl")):
        if r["status"] == "reference_only_superseded" or r.get("value") in (None, ""):
            continue
        page = r.get("pdf_page")
        place = SCOPES.get(r.get("scope"), str(r.get("scope") or "").replace("_", " "))
        rules.append({"id": f"rules:{r['rule_id']}", "collection": "rules",
                      "text": f"{NAMES.get(r['authority'], r['authority'])} {place}, plot {r.get('plot_label') or 'any size'}: "
                              f"{str(r['parameter']).replace('_ft', ' feet').replace('_', ' ')} = {r['value']} {r.get('value_unit') or ''}"
                              f"{' (' + r['condition'] + ')' if r.get('condition') else ''}. Source: {r['document']} clause {r.get('clause') or '-'} page {page}.",
                      "meta": {k: r.get(k) for k in ("authority", "city", "parameter", "value", "status", "plot_min_marla", "plot_max_marla",
                                                     "max_inclusive", "plot_min_sqyd", "plot_max_sqyd")},
                      "citation": {"type": "regulatory source", "document": r["document"], "section": r.get("clause"),
                                   "pdf_pages": [page] if page not in (None, "") else [], "quote": r.get("quote"), "rule_id": r["rule_id"]}})
    for c in cards():
        rules.append({"id": f"rules:{c['id']}", "collection": "rules", "text": c["text"],
                      "meta": {"authority": c["authority"], "city": c["city"], "status": c["status"], "kind": "rule_card", "plot": c["band"]},
                      "citation": {"type": "regulatory source", "document": c["document"], "section": ", ".join(c["clauses"]),
                                   "pdf_pages": c["pages"], "rule_ids": c["rule_ids"], "url": c["url"]}})
    kept = [d for d in old if d["collection"] not in ("regulations", "rules")]
    return regs + rules + kept


def bm25(docs):
    toks = [re.findall(r"[a-z0-9]+", d["text"].lower()) for d in docs]
    n, avg = len(docs), sum(map(len, toks)) / max(1, len(docs))
    counts = [Counter(t) for t in toks]
    df = Counter(w for c in counts for w in c)
    post = defaultdict(list)
    for i, c in enumerate(counts):
        for w, tf in c.items():
            idf = math.log((n - df[w] + 0.5) / (df[w] + 0.5) + 1.0)
            post[w].append([i, round(idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * len(toks[i]) / avg)), 4)])
    return {"N": n, "post": post}


def main():
    docs = documents()
    ids = [d["id"] for d in docs]
    if len(ids) != len(set(ids)):
        sys.exit("STOP: two documents have the same id: " + ", ".join(k for k, v in Counter(ids).items() if v > 1)[:300])
    index = bm25(docs)
    _write(os.path.join(DB, "docs.jsonl"), "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in docs))
    _write(os.path.join(DB, "bm25.json"), json.dumps(index, separators=(",", ":")))
    _write(os.path.join(DB, "index_info.json"), json.dumps({
        "built": time.strftime("%Y-%m-%dT%H:%M:%S"), "docs": len(docs), "by_collection": dict(Counter(d["collection"] for d in docs)),
        "authorities": dict(Counter(d["meta"]["authority"] for d in docs if d["collection"] in ("rules", "regulations"))),
        "vocab": len(index["post"])}, indent=2) + "\n")
    print(f"data/rag_db: {len(docs)} documents, {len(index['post'])} words")
    if "--db-only" not in sys.argv:
        from scripts.build_rag_v2 import build_rag_v2
        build_rag_v2()
        from generation.rag.vector_store import build
        info = build("lsa")
        print(f"data/rag_index/vector: {info['count']} vectors ({info['backend']})")


if __name__ == "__main__":
    main()
