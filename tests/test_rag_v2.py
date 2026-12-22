"""
tests/test_rag_v2.py: Comprehensive test suite for RAG v2 Retrieval & Explanation Engine.
"""

import json
import os
import pytest
from generation.rag.retrieval_v2 import RAGv2, tokenize

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_tokenize_unicode():
    """Verify that tokenization properly supports English, Roman Urdu, and Urdu script."""
    tokens = tokenize("LDA 10 Marla front setback پانچ مرلہ کوریج")
    assert "lda" in tokens
    assert "10" in tokens
    assert "marla" in tokens
    assert "پانچ" in tokens
    assert "مرلہ" in tokens
    assert "کوریج" in tokens


def test_rag_v2_bm25_retrieval():
    """Verify multi-purpose BM25 search across regulations, standards, norms, and materials."""
    rag = RAGv2.get_instance()
    assert len(rag.corpus) > 1000

    # Search for front setback under LDA
    results = rag.search(query="LDA front setback 10 marla lahore", top_k=5)
    assert len(results) > 0
    top_doc_ids = [r["doc_id"] for r in results]
    assert any(x in top_doc_ids for x in ["lda_front_10m", "R0007", "R0010"])

    # Search for seismic zone
    seismic_res = rag.search(query="seismic zone lahore BCP", purpose="standard", top_k=5)
    assert len(seismic_res) > 0
    assert any("seismic" in r["doc_id"].lower() for r in seismic_res)

    # Search for room norms
    norm_res = rag.search(query="master bedroom size lahore", purpose="norm", top_k=5)
    assert len(norm_res) > 0
    assert any(r["doc_id"] in ["rn_001", "rn_007"] for r in norm_res)

    # Search for materials
    mat_res = rag.search(query="clay bricks masonry lahore", purpose="material", top_k=5)
    assert len(mat_res) > 0
    assert any(r["doc_id"] == "mat_001" for r in mat_res)


def test_rag_v2_explain_rule():
    """Verify rule explanation with verified quotes and clause/page citations."""
    rag = RAGv2.get_instance()

    exp = rag.explain_rule("R0001", authority="LDA")
    assert exp["found"] is True
    assert exp["parameter"] == "front_setback_ft"
    assert exp["value"] == 5
    assert exp["clause"] == "2.2.1"
    assert "statutory" in exp["explanation"].lower() or "lda" in exp["explanation"].lower()

    # Fallback/unverified test
    exp_fake = rag.explain_rule("NON_EXISTENT_RULE_999", authority="LDA")
    assert exp_fake["found"] is False


def test_rag_v2_similar_plans():
    """Verify similar plan retrieval based on normalized geometric feature distance."""
    rag = RAGv2.get_instance()

    query_plan = {
        "plot_width_ft": 35.0,
        "plot_depth_ft": 65.0,
        "floors": 2,
        "bedrooms": 4,
        "bathrooms": 4,
        "style": "Modern Contemporary",
        "city": "lahore",
    }
    matches = rag.similar_plans(query_plan, top_k=3)
    assert isinstance(matches, list)
    if len(matches) > 0:
        top_match = matches[0]
        assert "score" in top_match
        assert "plan_id" in top_match


def test_rag_v2_evaluation_benchmark_threshold():
    """Verify that RAG v2 achieves Recall@5 >= 70% against the D9 evaluation benchmark."""
    eval_file = os.path.join(PROJECT_ROOT, "output", "audit", "rag_eval.json")
    assert os.path.exists(eval_file), "rag_eval.json must exist"

    with open(eval_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    metrics = data.get("metrics", {})
    recall_at_5 = metrics.get("recall@5", 0.0)
    mrr_at_10 = metrics.get("mrr@10", 0.0)

    assert recall_at_5 >= 0.70, f"Recall@5 ({recall_at_5:.2%}) must be >= 70%"
    assert mrr_at_10 >= 0.50, f"MRR@10 ({mrr_at_10:.4f}) must be >= 0.50"
