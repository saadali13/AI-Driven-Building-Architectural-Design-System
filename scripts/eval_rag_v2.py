"""
scripts/eval_rag_v2.py
Evaluates RAG v2 retrieval against unindexed evaluation benchmark data/d9_qa_pairs/qa_pairs.jsonl
Computes Recall@5 and MRR@10 metrics and writes results to output/audit/rag_eval.json
"""

import json
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from generation.rag.retrieval_v2 import RAGv2

QA_FILE = os.path.join(PROJECT_ROOT, "data", "d9_qa_pairs", "qa_pairs.jsonl")
OUT_FILE = os.path.join(PROJECT_ROOT, "output", "audit", "rag_eval.json")


# The question file names six rules by ids that no index ever had. They are the rows below: society, plot size and
# rule taken from the id itself, row looked up in data/rules/rules_table.csv.
GOLD_ROWS = {"lda_cov_5m": ("R0034",), "lda_height_res": ("R0033",), "lda_front_5m": ("R0004",),
             "lda_front_10m": ("R0007",), "lda_side_5m": ("R0006",), "lda_side_10m": ("R0009",)}


def evaluate_rag():
    os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
    rag = RAGv2.get_instance()

    queries = []
    with open(QA_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                queries.append(json.loads(line))

    eval_queries = [q for q in queries if q.get("grounding_ids")]
    total = len(eval_queries)

    hits_at_1 = 0
    hits_at_3 = 0
    hits_at_5 = 0
    hits_at_10 = 0
    reciprocal_ranks = []
    per_query_results = []

    for q in eval_queries:
        question = q.get("question", "")
        grounding_ids = {r for g in q.get("grounding_ids", []) for r in GOLD_ROWS.get(g, (g,))}

        results = rag.search(query=question, top_k=10)
        retrieved_ids = [r["doc_id"] for r in results]

        # Check hits
        hit_rank = 0
        for rank, rid in enumerate(retrieved_ids, start=1):
            if rid in grounding_ids:
                hit_rank = rank
                break

        if hit_rank == 1:
            hits_at_1 += 1
        if 1 <= hit_rank <= 3:
            hits_at_3 += 1
        if 1 <= hit_rank <= 5:
            hits_at_5 += 1
        if 1 <= hit_rank <= 10:
            hits_at_10 += 1
            reciprocal_ranks.append(1.0 / hit_rank)
        else:
            reciprocal_ranks.append(0.0)

        per_query_results.append({
            "query": question,
            "gold_ids": list(grounding_ids),
            "retrieved_ids": retrieved_ids,
            "hit_rank": hit_rank if hit_rank > 0 else None,
        })

    recall_at_1 = round(hits_at_1 / max(1, total), 4)
    recall_at_3 = round(hits_at_3 / max(1, total), 4)
    recall_at_5 = round(hits_at_5 / max(1, total), 4)
    recall_at_10 = round(hits_at_10 / max(1, total), 4)
    mrr_at_10 = round(sum(reciprocal_ranks) / max(1, total), 4)

    eval_results = {
        "benchmark": "data/d9_qa_pairs/qa_pairs.jsonl",
        "total_queries": total,
        "metrics": {
            "recall@1": recall_at_1,
            "recall@3": recall_at_3,
            "recall@5": recall_at_5,
            "recall@10": recall_at_10,
            "mrr@10": mrr_at_10,
        },
        "hits": {
            "hits_at_1": hits_at_1,
            "hits_at_3": hits_at_3,
            "hits_at_5": hits_at_5,
            "hits_at_10": hits_at_10,
        },
        "per_query": per_query_results,
    }

    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(eval_results, f, indent=2, ensure_ascii=False)

    print(f"RAG v2 Evaluation Complete on {total} questions:")
    print(f"  Recall@1:  {recall_at_1:.2%}")
    print(f"  Recall@3:  {recall_at_3:.2%}")
    print(f"  Recall@5:  {recall_at_5:.2%}")
    print(f"  Recall@10: {recall_at_10:.2%}")
    print(f"  MRR@10:    {mrr_at_10:.4f}")
    print(f"Results saved to {OUT_FILE}")

    if recall_at_5 < 0.70:
        raise ValueError(f"Recall@5 ({recall_at_5:.2%}) is below required 70% threshold!")


if __name__ == "__main__":
    evaluate_rag()
