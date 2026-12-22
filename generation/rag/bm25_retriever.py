"""
Offline BM25 Text Search Engine over data/rag_db
Loads pre-computed inverted index (bm25.json) and corpus (docs.jsonl) without external dependencies.
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
RAG_DB_DIR = ROOT_DIR / "data" / "rag_db"
DOCS_PATH = RAG_DB_DIR / "docs.jsonl"
BM25_PATH = RAG_DB_DIR / "bm25.json"

_DOCS_CACHE: Optional[List[Dict[str, Any]]] = None
_BM25_POSTINGS: Optional[Dict[str, List[Tuple[int, float]]]] = None


def _load_rag_database() -> Tuple[List[Dict[str, Any]], Dict[str, List[Tuple[int, float]]]]:
    global _DOCS_CACHE, _BM25_POSTINGS
    if _DOCS_CACHE is not None and _BM25_POSTINGS is not None:
        return _DOCS_CACHE, _BM25_POSTINGS

    docs: List[Dict[str, Any]] = []
    if DOCS_PATH.exists():
        with open(DOCS_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    docs.append(json.loads(line))

    postings: Dict[str, List[Tuple[int, float]]] = {}
    if BM25_PATH.exists():
        with open(BM25_PATH, "r", encoding="utf-8") as f:
            raw_bm25 = json.load(f)
            postings = raw_bm25.get("post", {})

    _DOCS_CACHE = docs
    _BM25_POSTINGS = postings
    return _DOCS_CACHE, _BM25_POSTINGS


class BM25Retriever:
    """Fast, zero-dependency offline BM25 retriever querying precomputed postings."""

    @classmethod
    def search(
        cls,
        query: str,
        top_k: int = 5,
        collection: Optional[str] = None,
        authority: Optional[str] = None,
        city: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        docs, postings = _load_rag_database()
        if not docs or not postings:
            return []

        tokens = re.findall(r"[a-z0-9]+", (query or "").lower())
        if not tokens:
            return []

        # Accumulate postings scores
        scores: Dict[int, float] = {}
        for t in tokens:
            if t in postings:
                for doc_idx, term_score in postings[t]:
                    scores[doc_idx] = scores.get(doc_idx, 0.0) + term_score

        if not scores:
            return []

        # Filter by collection, authority, city
        auth_norm = authority.strip().upper() if authority else None
        city_norm = city.strip().lower() if city else None

        filtered_results: List[Tuple[float, Dict[str, Any]]] = []
        for doc_idx, total_score in scores.items():
            if doc_idx >= len(docs):
                continue
            doc = docs[doc_idx]

            # Collection filter
            if collection and doc.get("collection") != collection:
                continue

            meta = doc.get("meta") or {}
            # Authority filter
            if auth_norm:
                doc_auth = str(meta.get("authority", "")).upper()
                if doc_auth and doc_auth != auth_norm and doc_auth != "ALL":
                    continue

            # City filter
            if city_norm:
                doc_city = str(meta.get("city", "")).lower()
                if doc_city and doc_city != city_norm and doc_city != "all":
                    continue

            # Metadata affinity boost
            boost = 1.0
            if auth_norm and auth_norm in str(meta.get("authority", "")).upper():
                boost += 0.35
            if city_norm and city_norm in str(meta.get("city", "")).lower():
                boost += 0.25

            final_score = total_score * boost
            hit = dict(doc)
            hit["score"] = round(final_score, 4)
            filtered_results.append((final_score, hit))

        filtered_results.sort(key=lambda x: x[0], reverse=True)
        return [hit for _, hit in filtered_results[: max(1, top_k)]]
