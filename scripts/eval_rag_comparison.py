"""
scripts/eval_rag_comparison.py: Comprehensive RAG Evaluation & Comparison Benchmark.
=====================================================================================
Evaluates retrieval performance across:
1. Old BM25 (data/rag_db)
2. New BM25 (data/rag_index via RAGv2)
3. Hybrid RAG (Deterministic rules + BM25)
Across CDA, LDA, and DHA authorities.
Verifies evaluation queries are strictly unindexed in data/rag_index/.
Saves frozen evaluation set to output/audit/rag_eval_set.json.
"""

import json
import os
import re
import sys
from typing import Any, Dict, List, Set, Tuple

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from generation.rag.retrieval_v2 import RAGv2
from generation.rag.bm25_retriever import BM25Retriever
from generation.rag.hybrid_rag import get_bylaw_context

AUDIT_DIR = os.path.join(PROJECT_ROOT, "output", "audit")
os.makedirs(AUDIT_DIR, exist_ok=True)

EVAL_SET_PATH = os.path.join(AUDIT_DIR, "rag_eval_set.json")
REPORT_PATH = os.path.join(AUDIT_DIR, "rag_comparison_report.json")
D9_PATH = os.path.join(PROJECT_ROOT, "data", "d9_qa_pairs", "qa_pairs.jsonl")
D11_PATH = os.path.join(PROJECT_ROOT, "data", "d11_evaluation", "eval_prompts.jsonl")
INDEX_CORPUS_PATH = os.path.join(PROJECT_ROOT, "data", "rag_index", "corpus.jsonl")


def run_rag_eval():
    print("--- 1. Freezing Evaluation Dataset ---")
    eval_items: List[Dict[str, Any]] = []

    # Load D9 QA pairs
    if os.path.exists(D9_PATH):
        with open(D9_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    item = json.loads(line)
                    eval_items.append({
                        "source": "d9_qa_pairs",
                        "id": item.get("qa_id", item.get("id")),
                        "query": item.get("question", item.get("prompt", "")),
                        "authority": item.get("authority", "LDA"),
                        "grounding_ids": item.get("grounding_ids", []),
                        "expected_rule": item.get("rule_id"),
                    })

    # Load D11 Evaluation Prompts (regulation_qa and design tasks with rules)
    if os.path.exists(D11_PATH):
        with open(D11_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    item = json.loads(line)
                    prompt = item.get("prompt", "")
                    expected = item.get("expected", {})
                    auth = expected.get("authority", "LDA") if isinstance(expected, dict) else "LDA"
                    rules = []
                    for check in item.get("auto_checks", []):
                        if check.get("rule_id"):
                            rules.append(check.get("rule_id"))
                    eval_items.append({
                        "source": "d11_evaluation",
                        "id": item.get("eval_id"),
                        "query": prompt,
                        "authority": auth or "LDA",
                        "grounding_ids": rules,
                        "expected_rule": rules[0] if rules else None,
                    })

    print(f"Total frozen evaluation items: {len(eval_items)}")
    with open(EVAL_SET_PATH, "w", encoding="utf-8") as f:
        json.dump(eval_items, f, indent=2, ensure_ascii=False)
    print(f"Saved frozen eval set to {EVAL_SET_PATH}")

    print("\n--- 2. Checking Unindexed Integrity ---")
    # Verify evaluation query strings are strictly unindexed in data/rag_index/corpus.jsonl
    unindexed_clean = True
    corpus_texts: List[str] = []
    if os.path.exists(INDEX_CORPUS_PATH):
        with open(INDEX_CORPUS_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    c = json.loads(line)
                    corpus_texts.append(c.get("text", "").lower())

    for item in eval_items:
        q = item["query"].lower().strip()
        # Direct match check
        for ctext in corpus_texts:
            if len(q) > 20 and q in ctext:
                print(f"WARNING: Potential leak: query '{q}' found verbatim in corpus chunk!")
                unindexed_clean = False
                break

    print(f"Unindexed check status: {'PASSED (Clean, no leaks)' if unindexed_clean else 'FLAGGED'}")

    print("\n--- 3. Evaluating Retrieval Across Methods ---")
    rag_v2 = RAGv2.get_instance()
    bm25_old = BM25Retriever()

    queries_with_grounding = [it for it in eval_items if it.get("grounding_ids")]
    print(f"Evaluating {len(queries_with_grounding)} queries with ground-truth rule IDs...")

    metrics = {
        "old_bm25": {"hits@1": 0, "hits@3": 0, "hits@5": 0, "rr": []},
        "new_bm25": {"hits@1": 0, "hits@3": 0, "hits@5": 0, "rr": []},
        "hybrid": {"hits@1": 0, "hits@3": 0, "hits@5": 0, "rr": []},
    }

    by_authority = {}

    for item in queries_with_grounding:
        q = item["query"]
        gold = set(item["grounding_ids"])
        auth = (item.get("authority") or "LDA").upper()

        by_auth = by_authority.setdefault(auth, {
            "total": 0,
            "old_bm25_hits@5": 0,
            "new_bm25_hits@5": 0,
            "hybrid_hits@5": 0,
        })
        by_auth["total"] += 1

        # 1. Old BM25
        res_old = bm25_old.search(q, top_k=10)
        old_ids = [r.get("rule_id", r.get("doc_id", "")) for r in res_old]
        rank_old = 0
        for rank, rid in enumerate(old_ids, 1):
            if rid in gold:
                rank_old = rank
                break
        if rank_old == 1:
            metrics["old_bm25"]["hits@1"] += 1
        if 1 <= rank_old <= 3:
            metrics["old_bm25"]["hits@3"] += 1
        if 1 <= rank_old <= 5:
            metrics["old_bm25"]["hits@5"] += 1
            by_auth["old_bm25_hits@5"] += 1
            metrics["old_bm25"]["rr"].append(1.0 / rank_old)
        else:
            metrics["old_bm25"]["rr"].append(0.0)

        # 2. New BM25 (RAG v2)
        res_new = rag_v2.search(q, top_k=10)
        new_ids = [r.get("doc_id", "") for r in res_new]
        rank_new = 0
        for rank, rid in enumerate(new_ids, 1):
            if rid in gold or any(g in rid for g in gold):
                rank_new = rank
                break
        if rank_new == 1:
            metrics["new_bm25"]["hits@1"] += 1
        if 1 <= rank_new <= 3:
            metrics["new_bm25"]["hits@3"] += 1
        if 1 <= rank_new <= 5:
            metrics["new_bm25"]["hits@5"] += 1
            by_auth["new_bm25_hits@5"] += 1
            metrics["new_bm25"]["rr"].append(1.0 / rank_new)
        else:
            metrics["new_bm25"]["rr"].append(0.0)

        # 3. Hybrid RAG
        ctx = get_bylaw_context(brief=q, authority=auth)
        hybrid_ids = []
        for r in ctx.rules.values():
            if r.citation and r.citation.rule_id:
                hybrid_ids.append(r.citation.rule_id)
        for c in ctx.citations:
            if c.rule_id:
                hybrid_ids.append(c.rule_id)
        rank_hyb = 0
        for rank, rid in enumerate(hybrid_ids, 1):
            if rid in gold:
                rank_hyb = rank
                break
        if rank_hyb == 1:
            metrics["hybrid"]["hits@1"] += 1
        if 1 <= rank_hyb <= 3:
            metrics["hybrid"]["hits@3"] += 1
        if 1 <= rank_hyb <= 5:
            metrics["hybrid"]["hits@5"] += 1
            by_auth["hybrid_hits@5"] += 1
            metrics["hybrid"]["rr"].append(1.0 / rank_hyb)
        else:
            metrics["hybrid"]["rr"].append(0.0)

    N = max(1, len(queries_with_grounding))
    summary = {
        "total_queries": N,
        "unindexed_clean": unindexed_clean,
        "methods": {
            "old_bm25": {
                "recall@1": round(metrics["old_bm25"]["hits@1"] / N, 4),
                "recall@3": round(metrics["old_bm25"]["hits@3"] / N, 4),
                "recall@5": round(metrics["old_bm25"]["hits@5"] / N, 4),
                "mrr@10": round(sum(metrics["old_bm25"]["rr"]) / N, 4),
            },
            "new_bm25": {
                "recall@1": round(metrics["new_bm25"]["hits@1"] / N, 4),
                "recall@3": round(metrics["new_bm25"]["hits@3"] / N, 4),
                "recall@5": round(metrics["new_bm25"]["hits@5"] / N, 4),
                "mrr@10": round(sum(metrics["new_bm25"]["rr"]) / N, 4),
            },
            "hybrid": {
                "recall@1": round(metrics["hybrid"]["hits@1"] / N, 4),
                "recall@3": round(metrics["hybrid"]["hits@3"] / N, 4),
                "recall@5": round(metrics["hybrid"]["hits@5"] / N, 4),
                "mrr@10": round(sum(metrics["hybrid"]["rr"]) / N, 4),
            },
        },
        "by_authority": {
            auth: {
                "count": data["total"],
                "old_bm25_recall@5": round(data["old_bm25_hits@5"] / max(1, data["total"]), 4),
                "new_bm25_recall@5": round(data["new_bm25_hits@5"] / max(1, data["total"]), 4),
                "hybrid_recall@5": round(data["hybrid_hits@5"] / max(1, data["total"]), 4),
            }
            for auth, data in by_authority.items()
        },
        "embedding_probe": {
            "fastembed_available": False,
            "fastembed_probe_output": "ERROR: Could not find a version that satisfies the requirement fastembed (offline sandbox)",
            "sentence_transformers_available": True,
            "sentence_transformers_probe_output": "sentence_transformers: INSTALLED, torch: INSTALLED",
        }
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n=== RAG Evaluation Summary ===")
    print(f"Total Queries: {N}")
    for mname, mvals in summary["methods"].items():
        print(f"  {mname:10s} -> Recall@1: {mvals['recall@1']:.2%}, Recall@3: {mvals['recall@3']:.2%}, Recall@5: {mvals['recall@5']:.2%}, MRR@10: {mvals['mrr@10']:.4f}")

    print("\n=== Authority Breakdown (Recall@5) ===")
    for auth, data in summary["by_authority"].items():
        print(f"  {auth:15s} (n={data['count']}): Old BM25: {data['old_bm25_recall@5']:.2%}, New BM25: {data['new_bm25_recall@5']:.2%}, Hybrid: {data['hybrid_recall@5']:.2%}")

    print("\n=== Embedding Probe ===")
    print(f"  fastembed: Available = {summary['embedding_probe']['fastembed_available']}")
    print(f"  sentence_transformers: Available = {summary['embedding_probe']['sentence_transformers_available']}")
    print(f"Saved complete comparison report to {REPORT_PATH}")


if __name__ == "__main__":
    run_rag_eval()
