"""
Pakistan Construction Rules RAG — Adapter Layer
Delegates to the deterministic generation.rag engine (built on data/rules and data/rag_db).
Maintains full backward compatibility with all existing pipeline callers.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

JSONL_PATH = Path(__file__).resolve().parent.parent / "data" / "rag_db" / "docs.jsonl"
VECTORS_PATH = Path(__file__).resolve().parent.parent / "data" / "rag_db" / "bm25.json"

from generation.rag.bylaw_context import BylawContext, Citation, BylawRule
from generation.rag.hybrid_rag import (
    get_bylaw_context,
    retrieve_bylaw_text,
    retrieve_example_plans,
    retrieve_facade_presets,
    resolve_authority_and_city,
)
from generation.rag.bm25_retriever import BM25Retriever

logger = logging.getLogger(__name__)


def retrieve_pakistan_rules(
    query: str,
    top_k: int = 6,
    api_key: Optional[str] = None,
    use_embeddings: bool = False,
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Retrieves top_k relevant Pakistan construction rules & planning guidelines via offline BM25.
    Returns (entries_with_scores, mode) where mode is 'bm25_offline'.
    """
    hits = BM25Retriever.search(query, top_k=top_k)
    results: List[Dict[str, Any]] = []
    for h in hits:
        meta = h.get("meta") or {}
        citation = h.get("citation") or {}
        results.append({
            "id": h.get("id"),
            "title": citation.get("document") or h.get("id"),
            "authority": meta.get("authority", "National"),
            "province": meta.get("province", "Punjab"),
            "city": meta.get("city", "Lahore"),
            "society": meta.get("society", ""),
            "topic": ", ".join(meta.get("topics", [])),
            "source_title": citation.get("document", "Official Bylaws"),
            "source_url": "",
            "source_type": "primary" if h.get("collection") == "regulations" else "code",
            "text": h.get("text", ""),
            "score": h.get("score", 0.0),
        })
    return results, "bm25_offline"


def build_planner_context(
    brief: str,
    plot_w: float = 0.0,
    plot_l: float = 0.0,
    floors: int = 0,
    top_k: int = 5,
    api_key: Optional[str] = None,
    use_embeddings: bool = False,
) -> Dict[str, Any]:
    """
    Builds an authoritative PLANNER BRIEFING from data/rules/rules_table.jsonl and data/rag_db.
    Provides binding numeric parameters and clause citations to the LLM and the pipeline.
    """
    bylaw_ctx = get_bylaw_context(brief, plot_w=plot_w, plot_l=plot_l, floors=floors or 1)

    side_rule = bylaw_ctx.rules.get("side_setback_ft") or bylaw_ctx.rules.get("side1_setback_ft")
    if side_rule and side_rule.citation and side_rule.citation.status in ("verified_quote", "official_page_read"):
        side_cite = f"({side_rule.condition or 'mandatory'} under {side_rule.citation.authority} {side_rule.citation.clause} p.{side_rule.citation.page})"
    else:
        side_cite = "(engineering default, unverified)"

    all_verified = bool(bylaw_ctx.rules) and all(
        r.citation.status in ("verified_quote", "official_page_read") for r in bylaw_ctx.rules.values() if r.citation
    )
    stat_line = (
        f"STATUTORY PROVENANCE: Source Quality is '{bylaw_ctx.source_quality.upper()}'. All numeric bounds are legally binding."
        if all_verified
        else f"STATUTORY PROVENANCE: Source Quality is '{bylaw_ctx.source_quality.upper()}'. Unverified bounds are engineering defaults."
    )

    lines = [
        f"=== PAKISTAN ARCHITECTURAL BYLAW SPECIFICATION ({bylaw_ctx.authority} — {bylaw_ctx.city}) ===",
        stat_line,
        "PLANNER GUIDANCE: Framed strictly as planner design guidance (NOT A STOPPER).",
        f"- Mandatory Front Setback: {bylaw_ctx.front_setback_ft:g} ft",
        f"- Mandatory Rear Setback: {bylaw_ctx.rear_setback_ft:g} ft",
        f"- Mandatory Side Setback: {bylaw_ctx.side_setback_ft:g} ft {side_cite}",
        f"- Max Ground Coverage: {bylaw_ctx.max_ground_coverage_pct:g}% of plot area",
        f"- Min Clear Storey Height: {bylaw_ctx.min_clear_ceiling_height_ft:g} ft",
        f"- Min Habitable Room Area: {bylaw_ctx.min_habitable_room_area_sqft:g} sq ft (width >= {bylaw_ctx.min_habitable_room_width_ft:g} ft)",
        f"- Min Kitchen Area: {bylaw_ctx.min_kitchen_area_sqft:g} sq ft (width >= {bylaw_ctx.min_kitchen_width_ft:g} ft)",
        f"- Min Air-Well / OTS Area: {bylaw_ctx.min_air_well_area_sqft:g} sq ft (width >= {bylaw_ctx.min_air_well_width_ft:g} ft)",
        "",
        "APPLIED BYLAW CLAUSES & CITATIONS:",
    ]
    for c in bylaw_ctx.citations[:6]:
        lines.append(f"  • {c.summary_line()}")

    # Retrieve real Pakistani floor plan reference cards matching Marla size
    examples = retrieve_example_plans(bylaw_ctx.plot_marla, top_k=1)
    if examples:
        lines.append("")
        lines.append("REAL PAKISTANI PLAN REFERENCE CARD (few-shot structural zoning guide):")
        ex = examples[0]
        lines.append(f"  • {ex.get('text', '')}")

    def _auth_display(auth: str) -> str:
        if auth == "DHA_LAHORE":
            return "DHA Lahore"
        if auth == "DHA_ISLAMABAD":
            return "DHA Islamabad"
        return auth

    refs: List[Dict[str, Any]] = [
        {
            "id": c.clause,
            "title": f"{_auth_display(c.authority)} Clause {c.clause}",
            "authority": _auth_display(c.authority),
            "city": bylaw_ctx.city,
            "page": c.page,
            "document": c.document,
            "quote": c.quote,
            "status": c.status,
        }
        for c in bylaw_ctx.citations
    ]
    if not refs:
        refs.append({
            "id": f"{bylaw_ctx.authority}-GUIDE",
            "title": f"{_auth_display(bylaw_ctx.authority)} Regional Guidelines",
            "authority": _auth_display(bylaw_ctx.authority),
            "city": bylaw_ctx.city,
            "page": 1,
            "document": f"{bylaw_ctx.authority} Building Regulations",
            "quote": "Regional design and planning guidelines",
            "status": "guideline",
        })

    return {
        "context_text": "\n".join(lines),
        "references": refs,
        "mode": "deterministic_rules",
        "bylaw_context": bylaw_ctx,
    }
