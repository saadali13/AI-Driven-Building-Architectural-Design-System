"""
Asks the rules search a question about every society and plot size it has, in plain words, and checks that the answer is the row
the design engine itself uses. The questions and answers both come from data/rules/rules_table.csv, so a wrong size band, a
society the search does not recognise or an index that was not rebuilt shows up here.
    python scripts/eval_rules_search.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

ASK = {"front_setback_ft": ("front setback", "samne kitni jagah chhorni hai, front"), "max_ground_coverage_pct": ("covered area", "ground coverage")}
SAY = {"LDA": "LDA Lahore", "CDA": "CDA Islamabad", "RDA": "RDA Rawalpindi", "DHA_LAHORE": "DHA Lahore", "DHA_ISB_RWP": "DHA Islamabad",
       "BAHRIA_RWP_ISB": "Bahria Town Rawalpindi", "SBCA": "KDA Karachi", "DHA_KARACHI": "DHA Karachi", "FDA": "FDA Faisalabad", "DHA_MULTAN": "DHA Multan",
       "DHA_GUJRANWALA": "DHA Gujranwala", "PDA": "PDA Peshawar", "DHA_PESHAWAR": "DHA Peshawar", "QDA": "QDA Quetta", "DHA_QUETTA": "DHA Quetta"}
PLOTS = {5: (25, 45), 10: (35, 65), 20: (50, 90)}


def run():
    from generation.rag.bm25_retriever import BM25Retriever
    from generation.rag.hybrid_rag import get_bylaw_context
    from generation.rag.retrieval_v2 import RAGv2
    rag = RAGv2.get_instance()
    res = {}
    for auth, place in SAY.items():
        r = res[auth] = {"asked": 0, "exact": 0, "card": 0, "cards_asked": 0, "live": 0, "miss": []}
        for marla, (w, d) in PLOTS.items():
            ctx = get_bylaw_context(f"{marla} marla house {w}x{d} {place}", plot_w=w, plot_l=d, floors=2, authority=auth)
            used = {k: v for k, v in ctx.rules.items() if getattr(v.citation, "rule_id", "")}
            for param, words in ASK.items():
                if param not in used:
                    continue
                for q in words:
                    r["asked"] += 1
                    hits = rag.search(f"{q} for a {marla} marla house in {place}", top_k=3)
                    want = float(used[param].value)
                    good = [h for h in hits if h["authority"] == auth and h["parameter"] == param and str(h["raw_data"].get("value")) not in ("None", "") and float(h["raw_data"]["value"]) == want]
                    if good:
                        r["exact"] += 1
                    else:
                        r["miss"].append(f"{q} {marla} marla: want {want:g}, got {[(h['doc_id'], h['raw_data'].get('value')) for h in hits]}")
            r["cards_asked"] += 1
            hits = rag.search(f"what are the rules for a {marla} marla house in {place}", top_k=3)
            r["card"] += any(h["parameter"] == "house_rules" and h["authority"] == auth for h in hits)
            live = BM25Retriever.search(f"{place} {marla} marla setback coverage", top_k=5)
            r["live"] += any((h.get("meta") or {}).get("authority") == auth and h["collection"] == "rules" for h in live)
    return res


if __name__ == "__main__":
    out = run()
    print(f"{'authority':16}{'exact rule':>12}{'whole card':>12}{'live search':>13}")
    for a, r in out.items():
        print(f"{a:16}{r['exact']:>7}/{r['asked']:<4}{r['card']:>7}/{r['cards_asked']:<4}{r['live']:>8}/{r['cards_asked']}")
    for a, r in out.items():
        for m in r["miss"][:4]:
            print("MISS", a, m)
    asked, exact = sum(r["asked"] for r in out.values()), sum(r["exact"] for r in out.values())
    print(f"{exact} of {asked} questions answered with the rule the engine uses")
    sys.exit(0 if exact >= 0.9 * asked else 1)
