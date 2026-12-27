"""
Deterministic Hard-Rule Layer for Statutory Building Regulations
Queries data/rules/rules_table.jsonl with strict status policy and clause-level provenance.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from generation.rag.bylaw_context import Citation, BylawRule
from generation.engineering_defaults import (
    DEFAULT_MARLA_SQFT,
    CDA_MARLA_SQFT,
    SQ_YD_TO_SQFT,
)

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
RULES_JSONL_PATH = ROOT_DIR / "data" / "rules" / "rules_table.jsonl"

# Rows the engine builds to: quotes matched in the document's text, and tables read on the authority's own page.
# Every other status is shown as a reference only.
BINDING_STATUS = ("verified_quote", "official_page_read")

_RULES_CACHE: Optional[List[Dict[str, Any]]] = None


def _knowledge_overlay(kind, rows):
    """Regulation / cost changes approved in the admin console (store.knowledge), laid over the source rows.
    Never fails a design: on any problem the source rows are used unchanged."""
    try:
        from store import knowledge as _k
        return _k.overlay_rules(rows) if kind == "rule" else _k.overlay_costs(rows)
    except Exception:
        return rows


def _load_rules_table() -> List[Dict[str, Any]]:
    global _RULES_CACHE
    if _RULES_CACHE is not None:
        return _knowledge_overlay("rule", _RULES_CACHE)

    rows: List[Dict[str, Any]] = []
    if RULES_JSONL_PATH.exists():
        with open(RULES_JSONL_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    else:
        logger.warning(f"Rules table not found at {RULES_JSONL_PATH}")

    _RULES_CACHE = rows
    return _knowledge_overlay("rule", _RULES_CACHE)


class RuleRetriever:
    """
    Deterministic retriever for Pakistani municipal building regulations.
    Enforces status policies, handles precedence, and captures verbatim quotes with clause & page.
    """

    @classmethod
    def normalize_authority(cls, authority: str) -> str:
        auth_upper = authority.strip().upper() if authority else "LDA"
        if auth_upper in ("LDA", "LAHORE DEVELOPMENT AUTHORITY"):
            return "LDA"
        elif auth_upper in ("DHA_LAHORE", "DHA LAHORE", "DEFENCE LAHORE"):
            return "DHA_LAHORE"
        elif auth_upper in ("CDA", "CAPITAL DEVELOPMENT AUTHORITY"):
            return "CDA"
        elif auth_upper in ("RDA", "RAWALPINDI DEVELOPMENT AUTHORITY"):
            return "RDA"
        elif auth_upper in ("DHA_ISB_RWP", "DHA ISLAMABAD", "DHA RAWALPINDI"):
            return "DHA_ISB_RWP"
        elif auth_upper in ("BAHRIA", "BAHRIA TOWN", "BAHRIA_RWP_ISB"):
            return "BAHRIA_RWP_ISB"
        return auth_upper

    @classmethod
    def get_authority_marla_sqft(cls, authority: str) -> Optional[float]:
        """Reads marla_sqft definition directly from the statutory rules table for the authority."""
        all_rows = _load_rules_table()
        target_auth = cls.normalize_authority(authority)
        for r in all_rows:
            if r.get("authority") == target_auth and r.get("marla_sqft") is not None:
                return float(r["marla_sqft"])
        return None

    @classmethod
    def query_rules(
        cls,
        authority: str,
        marla: float,
        scope: Optional[str] = None,
        include_unverified: bool = True,
        include_superseded: bool = False,
        sqyd: Optional[float] = None,
        frontage_ft: Optional[float] = None,
    ) -> Tuple[Dict[str, BylawRule], List[Citation], List[str], List[str]]:
        """
        Retrieves matching parameter rules for an authority and plot size.
        Returns (rules_by_parameter, citations_list, conflicts_list, warnings_list).
        """
        all_rows = _load_rules_table()
        target_auth = cls.normalize_authority(authority)

        statutory_marla_sqft = cls.get_authority_marla_sqft(target_auth)
        resolved_factor = statutory_marla_sqft if statutory_marla_sqft is not None else (CDA_MARLA_SQFT if target_auth == "CDA" else DEFAULT_MARLA_SQFT)
        calc_sqyd = sqyd if sqyd is not None else (marla * resolved_factor / SQ_YD_TO_SQFT)

        matching_rows: List[Dict[str, Any]] = []
        for r in all_rows:
            if r.get("authority") != target_auth:
                continue

            # Status filtering
            status = r.get("status", "")
            if status == "reference_only_superseded" and not include_superseded:
                continue
            if status not in BINDING_STATUS and not include_unverified:
                continue

            # Scope filtering
            r_scope = r.get("scope", "all")
            if scope and r_scope != "all" and r_scope != scope:
                # Prefer approved_scheme as default residential scope
                if scope != "approved_scheme" or r_scope not in ("approved_scheme", "dha_residential", "cda_sectors"):
                    continue

            # Marla band filtering
            p_min = r.get("plot_min_marla")
            p_max = r.get("plot_max_marla")
            is_inc = bool(r.get("max_inclusive", False))

            if p_min is not None:
                if is_inc:
                    if not (p_min <= marla <= (p_max if p_max is not None else 9999.0)):
                        continue
                else:
                    if not (p_min <= marla < (p_max if p_max is not None else 9999.0)):
                        continue

            # Sqyd band filtering (CDA and authorities using sqyd)
            s_min = r.get("plot_min_sqyd")
            s_max = r.get("plot_max_sqyd")
            if s_min is not None or s_max is not None:
                low_s = float(s_min) if s_min is not None else 0.0
                high_s = float(s_max) if s_max is not None else 999999.0
                if is_inc:
                    if not (low_s <= calc_sqyd <= high_s):
                        continue
                else:
                    if not (low_s <= calc_sqyd < high_s):
                        continue

            matching_rows.append(r)

        # A plot of exactly the shared size ("up to 7 marla" / "above 7 up to 10") belongs to the smaller band only
        closed = {(r.get("scope"), r.get("parameter")) for r in matching_rows
                  if r.get("max_inclusive") and r.get("plot_max_marla") == marla and (r.get("plot_min_marla") or 0) < marla}
        if closed:
            matching_rows = [r for r in matching_rows if not (r.get("plot_min_marla") == marla and r.get("plot_max_marla") != marla
                                                              and (r.get("scope"), r.get("parameter")) in closed)]

        closed_y = {(r.get("scope"), r.get("parameter")) for r in matching_rows
                    if r.get("max_inclusive") and r.get("plot_max_sqyd") == calc_sqyd and (r.get("plot_min_sqyd") or 0) < calc_sqyd}
        if closed_y:
            matching_rows = [r for r in matching_rows if not (r.get("plot_min_sqyd") == calc_sqyd
                                                              and (r.get("scope"), r.get("parameter")) in closed_y)]

        # Discrete Plot Bracket Fallback: For authorities with discrete size tiers (e.g. DHA, Bahria, CDA),
        # if no setback rules matched this exact marla/sqyd, map to the nearest standard bracket.
        has_setbacks = any(r.get("parameter") == "front_setback_ft" for r in matching_rows)
        fallback_used = False
        fallback_band = None
        if not has_setbacks:
            auth_setback_rows = [
                r for r in all_rows
                if r.get("authority") == target_auth
                and "setback" in r.get("parameter", "")
                and (r.get("plot_min_marla") is not None or r.get("plot_min_sqyd") is not None)
                and (include_unverified or r.get("status") in BINDING_STATUS)
                and (include_superseded or r.get("status") != "reference_only_superseded")
            ]
            if auth_setback_rows:
                has_marla_rows = any(r.get("plot_min_marla") is not None for r in auth_setback_rows)
                if has_marla_rows:
                    available_marlas = sorted(set(r.get("plot_min_marla") for r in auth_setback_rows if r.get("plot_min_marla") is not None))
                    lower_or_equal = [m for m in available_marlas if m <= marla]
                    fallback_band = max(lower_or_equal) if lower_or_equal else min(available_marlas)
                    fallback_used = True
                    for r in auth_setback_rows:
                        if r.get("plot_min_marla") == fallback_band:
                            row_copy = dict(r)
                            row_copy["_fallback_band"] = f"{fallback_band:g} Marla"
                            matching_rows.append(row_copy)
                else:
                    available_sqyds = sorted(set(r.get("plot_min_sqyd") for r in auth_setback_rows if r.get("plot_min_sqyd") is not None))
                    lower_or_equal = [s for s in available_sqyds if s <= calc_sqyd]
                    fallback_band = max(lower_or_equal) if lower_or_equal else min(available_sqyds)
                    fallback_used = True
                    for r in auth_setback_rows:
                        if r.get("plot_min_sqyd") == fallback_band:
                            row_copy = dict(r)
                            row_copy["_fallback_band"] = f"{fallback_band:g} sq yd"
                            matching_rows.append(row_copy)

        # Parameter resolution & conflict handling
        rules_by_param: Dict[str, BylawRule] = {}
        citations: List[Citation] = []
        conflicts: List[str] = []
        warnings: List[str] = []

        # Sort so latest available / verified quotes are evaluated first
        def _sort_key(item):
            stat_rank = 0 if item.get("status") in BINDING_STATUS else 1
            in_force_rank = 0 if "latest" in str(item.get("in_force", "")) else 1
            return (stat_rank, in_force_rank)

        matching_rows.sort(key=_sort_key)

        for row in matching_rows:
            param = row.get("parameter")
            if not param:
                continue

            raw_val = row.get("value")
            try:
                numeric_val = float(raw_val)
            except (ValueError, TypeError):
                # Non-numeric parameter (e.g. text guidelines)
                continue

            fb_band = row.get("_fallback_band")
            clause_str = str(row.get("clause", "Unknown"))
            if fb_band is not None:
                clause_str = f"{clause_str} [nearest band used, not an exact rule: mapped to {fb_band} band]"
                fb_warn = f"[{target_auth}] nearest band used, not an exact rule: mapped {marla:g} Marla plot to nearest {fb_band} statutory bracket ({row.get('clause')})"
                if fb_warn not in warnings:
                    warnings.append(fb_warn)

            citation = Citation(
                rule_id=str(row.get("rule_id") or ""),
                authority=row.get("authority", target_auth),
                clause=clause_str,
                page=int(row.get("pdf_page") or 0),
                document=row.get("document", ""),
                source_file=row.get("source_file", ""),
                quote=row.get("quote", ""),
                status=row.get("status", "verified_quote"),
                parameter=param,
            )

            is_unverified = (row.get("status") not in BINDING_STATUS)
            if is_unverified:
                warnings.append(f"Rule for {param} ({citation.clause}) has status '{row.get('status')}'; using with advisory warning.")

            bylaw_rule = BylawRule(
                parameter=param,
                value=numeric_val,
                value_unit=row.get("value_unit", "ft"),
                citation=citation,
                condition=row.get("condition", ""),
                unverified=is_unverified,
            )

            if param in rules_by_param:
                existing = rules_by_param[param]
                if abs(existing.value - numeric_val) > 1e-4:
                    conflicts.append(
                        f"Conflict on '{param}': {existing.value} {existing.value_unit} ({existing.citation.clause}) vs "
                        f"{numeric_val} {row.get('value_unit')} ({citation.clause}). Kept latest."
                    )
                continue  # keep the higher ranked (already added)

            rules_by_param[param] = bylaw_rule
            citations.append(citation)

        return rules_by_param, citations, conflicts, warnings

    @classmethod
    def get_bracket_label(
        cls,
        authority: str,
        marla: float,
        sqyd: float,
        include_unverified: bool = True,
        scope: Optional[str] = None,
    ) -> str:
        """Return the human-readable area bracket label from rules_table.jsonl for (authority, marla/sqyd)."""
        all_rows = _load_rules_table()
        target_auth = cls.normalize_authority(authority)
        best_label = ""
        for r in all_rows:
            if r.get("authority") != target_auth:
                continue
            status = r.get("status", "")
            if status == "reference_only_superseded":
                continue
            if status not in BINDING_STATUS and not include_unverified:
                continue
            if "setback" not in r.get("parameter", "") and "coverage" not in r.get("parameter", ""):
                continue
            if scope and r.get("scope") != scope:
                continue
            p_min, p_max = r.get("plot_min_marla"), r.get("plot_max_marla")
            s_min, s_max = r.get("plot_min_sqyd"), r.get("plot_max_sqyd")
            is_inc = bool(r.get("max_inclusive", False))
            if p_min is not None:
                hi = float(p_max) if p_max is not None else 9999.0
                ok = (float(p_min) <= marla <= hi) if is_inc else (float(p_min) <= marla < hi)
                if not ok:
                    continue
            elif s_min is not None or s_max is not None:
                lo_s = float(s_min) if s_min is not None else 0.0
                hi_s = float(s_max) if s_max is not None else 999999.0
                ok = (lo_s <= sqyd <= hi_s) if is_inc else (lo_s <= sqyd < hi_s)
                if not ok:
                    continue
            else:
                continue
            lbl = str(r.get("plot_label") or "").strip()
            if lbl:
                best_label = lbl
                if status in BINDING_STATUS:
                    return best_label
        if best_label:
            return best_label
        # Fallback: nearest discrete band label
        auth_rows = [
            r for r in all_rows
            if r.get("authority") == target_auth
            and ("setback" in r.get("parameter", "") or "coverage" in r.get("parameter", ""))
            and r.get("status") != "reference_only_superseded"
            and (r.get("plot_min_marla") is not None or r.get("plot_min_sqyd") is not None)
        ]
        if auth_rows:
            marla_rows = [r for r in auth_rows if r.get("plot_min_marla") is not None]
            if marla_rows:
                vals = sorted(set(float(r["plot_min_marla"]) for r in marla_rows))
                lo = max([v for v in vals if v <= marla], default=min(vals))
                hi_list = [v for v in vals if v > marla]
                if hi_list:
                    return f"{lo:g} to {min(hi_list):g} Marla"
                return f"{lo:g} Marla & above"
        return ""
