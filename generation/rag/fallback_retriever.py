"""
Secondary Fallback Retriever for Cities without Primary Regulation PDFs
(Karachi / SBCA, Peshawar / PDA, Quetta / QDA).
Explicitly marks returned context as 'source_quality: secondary'.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
FALLBACK_PATH = ROOT_DIR / "data" / "fallback" / "secondary_cities.jsonl"

_FALLBACK_CACHE: Optional[List[Dict[str, Any]]] = None


def _load_fallback_rows() -> List[Dict[str, Any]]:
    global _FALLBACK_CACHE
    if _FALLBACK_CACHE is not None:
        return _FALLBACK_CACHE

    rows: List[Dict[str, Any]] = []
    if FALLBACK_PATH.exists():
        with open(FALLBACK_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    _FALLBACK_CACHE = rows
    return _FALLBACK_CACHE


class FallbackRetriever:
    """Retrieves secondary guidance summaries when primary PDF extraction is not available."""

    @classmethod
    def get_fallback_context(
        cls,
        city: str,
        marla: float,
        query: str = "",
    ) -> List[Dict[str, Any]]:
        rows = _load_fallback_rows()
        if not rows:
            return []

        city_lower = city.strip().lower()
        q_tokens = set(re.findall(r"[a-z0-9]+", f"{city_lower} {query}".lower()))

        scored: List[Tuple[float, Dict[str, Any]]] = []
        for r in rows:
            r_city = str(r.get("city", "")).lower()
            r_auth = str(r.get("authority", "")).lower()
            r_text = str(r.get("text", "")).lower()

            score = 0.0
            if city_lower and city_lower in r_city:
                score += 1.0
            if city_lower and city_lower in r_auth:
                score += 0.8

            # Token overlap
            doc_tokens = set(re.findall(r"[a-z0-9]+", f"{r_text} {r_auth}"))
            if q_tokens and doc_tokens:
                score += 0.2 * len(q_tokens & doc_tokens)

            if score > 0:
                item = dict(r)
                item["source_quality"] = "secondary"
                item["score"] = round(score, 3)
                scored.append((score, item))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item for _, item in scored[:4]]
