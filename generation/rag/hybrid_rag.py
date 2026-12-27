"""
Hybrid Orchestrator: Layer 1 (Deterministic Rules) + Layer 2 (BM25 Text Search) + Fallback
Produces strongly typed BylawContext and provides few-shot structural references.
"""
from __future__ import annotations

import dataclasses
import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from generation.rag.bylaw_context import BylawContext, Citation, BylawRule
from generation.rag.rule_retriever import RuleRetriever
from generation.rag.bm25_retriever import BM25Retriever
from generation.rag.fallback_retriever import FallbackRetriever
from generation.engineering_defaults import (
    SECONDARY_COMPACT_MARLA_THRESHOLD,
    SECONDARY_MEDIUM_MARLA_THRESHOLD,
    SECONDARY_FRONT_SETBACK_COMPACT,
    SECONDARY_FRONT_SETBACK_MEDIUM,
    SECONDARY_FRONT_SETBACK_LARGE,
    SECONDARY_REAR_SETBACK_COMPACT,
    SECONDARY_REAR_SETBACK_MEDIUM,
    SECONDARY_REAR_SETBACK_LARGE,
    SECONDARY_SIDE_SETBACK_COMPACT,
    SECONDARY_SIDE_SETBACK_MEDIUM,
    SECONDARY_SIDE_SETBACK_LARGE,
    DEFAULT_MARLA_SQFT,
    CDA_MARLA_SQFT,
    SQ_YD_TO_SQFT,
    ENGINEERING_DEFAULT_LABEL,
    get_building_section_profile,
)

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PLAN_CARDS_PATH = ROOT_DIR / "data" / "plan_cards" / "plan_cards.jsonl"
FACADES_PATH = ROOT_DIR / "data" / "d8_facades" / "facade_presets.jsonl"

_PLAN_CARDS_CACHE: Optional[List[Dict[str, Any]]] = None
_FACADES_CACHE: Optional[List[Dict[str, Any]]] = None


def clear_caches() -> None:
    """Clear in-memory RAG caches so subsequent requests reload updated indexes."""
    global _PLAN_CARDS_CACHE, _FACADES_CACHE
    _PLAN_CARDS_CACHE = None
    _FACADES_CACHE = None
    try:
        from generation.rag.vector_store import VectorStore
        VectorStore.clear_cache()
    except Exception:
        pass


def resolve_authority_and_city(
    prompt: str,
    city_hint: Optional[str] = None,
    authority_hint: Optional[str] = None,
) -> Tuple[str, str]:
    """Infers the governing building control authority and city from prompt or explicit parameters."""
    text = f"{prompt} {city_hint or ''} {authority_hint or ''}".lower()

    def said(*codes: str) -> bool:      # short codes as whole words: "update" is not PDA, "victorian" is not ICT
        return any(re.search(rf"(?<![a-z]){c}(?![a-z])", text) for c in codes)

    # DHA scheme detection
    if said("dha"):
        if "lahore" in text:
            return "DHA_LAHORE", "Lahore"
        if any(c in text for c in ("islamabad", "rawalpindi", "isb", "rwp")):
            return "DHA_ISB_RWP", "Islamabad / Rawalpindi"
        if "karachi" in text:
            return "DHA_KARACHI", "Karachi"
        if "peshawar" in text:
            return "DHA_PESHAWAR", "Peshawar"
        return "DHA_LAHORE", "Lahore"

    # Bahria Town: the verified Bahria bylaws are the Rawalpindi / Islamabad ones. Bahria Town Lahore and Karachi
    # follow their city's rules here (see bahria_substitution_notice), never the Islamabad set.
    if "bahria" in text:
        if "lahore" in text:
            return "LDA", "Lahore"
        if "karachi" in text:
            return "SBCA", "Karachi"
        return "BAHRIA_RWP_ISB", "Rawalpindi / Islamabad"

    # Major Cities
    if "lahore" in text or said("lda"):
        return "LDA", "Lahore"
    if "islamabad" in text or said("cda", "ict"):
        return "CDA", "Islamabad"
    if "rawalpindi" in text or said("rda", "pindi"):
        return "RDA", "Rawalpindi"
    if "karachi" in text or said("sbca", "kda", "sindh"):
        return "SBCA", "Karachi"
    if "peshawar" in text or said("pda", "kpk"):
        return "PDA", "Peshawar"
    if "quetta" in text or said("qda") or "balochistan" in text:
        return "QDA", "Quetta"

    # Fallback default
    return "LDA", "Lahore"


def _num_or0(v) -> float:
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return 0.0


def get_bylaw_context(
    brief: str,
    plot_w: Optional[float] = None,
    plot_l: Optional[float] = None,
    floors: int = 1,
    city: Optional[str] = None,
    authority: Optional[str] = None,
    **kwargs,
) -> BylawContext:
    """
    Main entry point for statutory architectural intelligence.
    Determines authority, calculates plot Marla, resolves Layer 1 rules,
    enriches with Layer 2 BM25 text clauses, and produces typed BylawContext.
    """
    if "plot_width_ft" in kwargs and kwargs["plot_width_ft"] is not None:
        plot_w = float(kwargs["plot_width_ft"])
    if "plot_length_ft" in kwargs and kwargs["plot_length_ft"] is not None:
        plot_l = float(kwargs["plot_length_ft"])
    if "plot_w" in kwargs and kwargs["plot_w"] is not None:
        plot_w = float(kwargs["plot_w"])
    if "plot_l" in kwargs and kwargs["plot_l"] is not None:
        plot_l = float(kwargs["plot_l"])
    from generation.brief_parser import normalise_plot_size

    auth, resolved_city = resolve_authority_and_city(brief, city, authority)

    # Unit parsing: support Kanal, Marla, Sq Yd, Sq Ft or dimension feet
    t_brief = brief.lower()
    is_corner = bool(kwargs.get("is_corner") or "corner" in t_brief)

    # Derive area and Marla dynamically based on authority conversion norms
    statutory_marla = RuleRetriever.get_authority_marla_sqft(auth)
    if statutory_marla is not None:
        marla_factor = statutory_marla
    elif auth in ("CDA", "DHA_ISB_RWP"):
        marla_factor = CDA_MARLA_SQFT
    else:
        marla_factor = DEFAULT_MARLA_SQFT

    norm = normalise_plot_size(
        brief,
        plot_w=float(plot_w or 0.0),
        plot_l=float(plot_l or 0.0),
        marla_sqft=marla_factor,
    )
    assumptions: List[str] = []

    if "bahria" in t_brief and auth != "BAHRIA_RWP_ISB":
        assumptions.append(f"Bahria Town {resolved_city}'s own bylaws are not in the verified rule set, so the "
                           f"{auth} {resolved_city} rules are used. Confirm setbacks and coverage with Bahria Town "
                           f"{resolved_city} before construction.")

    auth_explicit = bool(authority and str(authority).strip()) or any(
        k in str(brief).upper() for k in ("LDA", "DHA", "CDA", "RDA", "BAHRIA", "SBCA", "KDA", "PDA", "QDA", "LAHORE", "ISLAMABAD", "RAWALPINDI", "KARACHI", "PESHAWAR", "QUETTA")
    )
    if not auth_explicit:
        assumptions.append(
            f"No building authority was specified, so documented rules for {auth} ({resolved_city}) were applied as an assumption. Please confirm your society or authority."
        )

    plot_w = float(norm["width_ft"])
    plot_l = float(norm["length_ft"])
    area = float(norm["area_sqft"])
    marla = float(norm["marla"])
    sqyd = float(norm["sqyd"])
    is_standard_size = bool(norm["is_standard_size"])

    if norm.get("assumed_dims"):
        if re.search(r"(\d+(?:\.\d+)?)\s*(?:kanals?|marlas?|sq\s*\.?\s*yd|sqyd|yards?|sq\s*\.?\s*ft|sqft)", t_brief):
            assumptions.append(
                f"Plot dimensions assumed as {plot_w:.1f} × {plot_l:.1f} ft using standard 1.8 aspect ratio for {marla:.2f} Marla ({area:.0f} sq ft) plot."
            )
        else:
            assumptions.append(
                f"Plot dimensions assumed as {plot_w:.1f} × {plot_l:.1f} ft (10 Marla default) because no plot size was stated."
            )

    # Karachi: no primary PDF in the dataset yet (Peshawar, DHA Peshawar and Quetta have theirs since 27 Dec 2026)
    if auth in ("SBCA", "DHA_KARACHI") or resolved_city == "Karachi":
        fallback_rows = FallbackRetriever.get_fallback_context(resolved_city, marla, brief)
        ctx = BylawContext(
            authority=auth,
            city=resolved_city,
            plot_marla=marla,
            plot_width_ft=plot_w,
            plot_length_ft=plot_l,
            storeys=floors,
            is_corner=is_corner,
            source_quality="secondary",
            assumptions=assumptions,
        )
        if marla <= SECONDARY_COMPACT_MARLA_THRESHOLD:
            ctx.front_setback_ft = SECONDARY_FRONT_SETBACK_COMPACT
            ctx.rear_setback_ft = SECONDARY_REAR_SETBACK_COMPACT
            ctx.side_setback_ft = SECONDARY_SIDE_SETBACK_COMPACT
        elif marla <= SECONDARY_MEDIUM_MARLA_THRESHOLD:
            ctx.front_setback_ft = SECONDARY_FRONT_SETBACK_MEDIUM
            ctx.rear_setback_ft = SECONDARY_REAR_SETBACK_MEDIUM
            ctx.side_setback_ft = SECONDARY_SIDE_SETBACK_MEDIUM
        else:
            ctx.front_setback_ft = SECONDARY_FRONT_SETBACK_LARGE
            ctx.rear_setback_ft = SECONDARY_REAR_SETBACK_LARGE
            ctx.side_setback_ft = SECONDARY_SIDE_SETBACK_LARGE

        ctx.side1_setback_ft = ctx.side_setback_ft
        ctx.side2_setback_ft = ctx.side_setback_ft if marla > SECONDARY_MEDIUM_MARLA_THRESHOLD else 0.0
        ctx.side_count = (1 if ctx.side1_setback_ft > 0 else 0) + (1 if ctx.side2_setback_ft > 0 else 0)

        for f in fallback_rows:
            ctx.advisory_notes.append(f"[{f.get('title', 'Advisory')}] {f.get('text', '')}")
            ctx.citations.append(Citation(
                authority=auth,
                clause="Secondary-Guidance",
                page=1,
                document=f.get("source_title", "Secondary Regulatory Guide"),
                source_file="secondary_cities.jsonl",
                quote=f.get("text", "")[:120],
                status="secondary_fallback",
            ))
        ctx.warnings.append(f"City '{resolved_city}' relies on secondary regulatory guidance; primary PDFs not in dataset.")
        return ctx

    # PDA has two schedules: plots in approved schemes, and all other plots
    scope = None
    if auth == "PDA":
        outside = re.search(r"\b(?:outside|other than|not (?:in|inside))\s+(?:of\s+)?(?:an?\s+|any\s+|the\s+)?(?:pda\s+)?"
                            r"(?:approved\s+)?(?:housing\s+)?(?:schemes?|society|societies)\b|\bunapproved\b", t_brief)
        scope = "outside_approved_scheme" if outside else "approved_scheme"

    # Layer 1: Query deterministic rules table (only verified rules for binding parameters)
    rules_dict, citations, conflicts, warnings = RuleRetriever.query_rules(
        authority=auth,
        marla=marla,
        sqyd=sqyd,
        frontage_ft=plot_w,
        include_unverified=False,
        scope=scope,
    )
    if scope == "approved_scheme":
        assumptions.append("PDA Schedule-1 (approved schemes and societies) is used. For a plot outside an approved scheme, "
                           "write \"outside approved scheme\" and Schedule-2 is used instead.")
    if auth == "QDA":
        assumptions.append("Quetta follows the Balochistan Building Control and Town Planning Rules 2022, which do not define a marla: "
                           f"{marla_factor:g} sq ft is used. QDA may have its own rules in its schemes: confirm with QDA.")
    if auth == "DHA_PESHAWAR":
        assumptions.append("The DHA Peshawar Regulations 2025 copy has no day and month on its notification: confirm with DHA Peshawar "
                           "that it is the version in force.")

    # If authority has zero verified rules (e.g. CDA, BAHRIA), apply labelled engineering defaults and response warning
    has_verified = any(r.citation.status == "verified_quote" for r in rules_dict.values())
    advisory_notes = []
    if not has_verified:
        warnings.append(f"No verified rules for {auth}: values are defaults; verify with the authority")
        adv_rules, _, _, _ = RuleRetriever.query_rules(
            authority=auth,
            marla=marla,
            sqyd=sqyd,
            frontage_ft=plot_w,
            include_unverified=True,
        )
        for p_name, r_obj in adv_rules.items():
            advisory_notes.append(f"[{r_obj.citation.status}] {p_name} = {r_obj.value:g} {r_obj.value_unit} (unverified reference row {r_obj.citation.rule_id})")

    bracket_label = RuleRetriever.get_bracket_label(auth, marla, sqyd, include_unverified=True, scope=scope)
    if not is_standard_size and bracket_label:
        assumptions.append(
            f"Non-standard plot ({plot_w:g} ft × {plot_l:g} ft, {marla:.2f} marla): rules for {bracket_label} applied."
        )

    ctx = BylawContext(
        authority=auth,
        city=resolved_city,
        plot_marla=marla,
        plot_width_ft=plot_w,
        plot_length_ft=plot_l,
        storeys=floors,
        is_corner=is_corner,
        source_quality="primary" if has_verified else "engineering_default",
        bracket_label=bracket_label,
        is_standard_size=is_standard_size,
        authority_assumed=not auth_explicit,
        area_sqft=area,
        sqyd=sqyd,
        rules=rules_dict,
        citations=citations,
        conflicts=conflicts,
        warnings=warnings,
        advisory_notes=advisory_notes,
        assumptions=assumptions,
    )

    # If no verified statutory rules exist, assign labelled engineering defaults
    if not has_verified:
        if marla <= SECONDARY_COMPACT_MARLA_THRESHOLD:
            ctx.front_setback_ft = SECONDARY_FRONT_SETBACK_COMPACT
            ctx.rear_setback_ft = SECONDARY_REAR_SETBACK_COMPACT
            ctx.side_setback_ft = SECONDARY_SIDE_SETBACK_COMPACT
        elif marla <= SECONDARY_MEDIUM_MARLA_THRESHOLD:
            ctx.front_setback_ft = SECONDARY_FRONT_SETBACK_MEDIUM
            ctx.rear_setback_ft = SECONDARY_REAR_SETBACK_MEDIUM
            ctx.side_setback_ft = SECONDARY_SIDE_SETBACK_MEDIUM
        else:
            ctx.front_setback_ft = SECONDARY_FRONT_SETBACK_LARGE
            ctx.rear_setback_ft = SECONDARY_REAR_SETBACK_LARGE
            ctx.side_setback_ft = SECONDARY_SIDE_SETBACK_LARGE
        ctx.side1_setback_ft = ctx.side_setback_ft
        ctx.side2_setback_ft = 0.0
        ctx.side_count = 1 if ctx.side_setback_ft > 0 else 0
        ctx.sides_from_rows = True            # a default side setback is one side only
        # The society's own table rows that still need a check (CDA Schedule-1 secondary copy, Bahria Town byelaws
        # read from page images) are the society's figures for this plot size and frontage: they are used as they
        # stand, instead of a general default, and marked as still needing a check.
        try:
            from generation.rules_applied import secondary_setbacks
            sec = secondary_setbacks(auth, sqyd, float(plot_w or 0), marla, brief=brief)
        except Exception as e_sec:
            sec = {}
            warnings.append(f"secondary setback rows not read: {e_sec}")
        if sec:
            def _v(p):
                try:
                    return float(sec[p]["value"]) if p in sec else None
                except (TypeError, ValueError):
                    return None
            f_, r_ = _v("front_setback_ft"), _v("rear_setback_ft")
            s1_ = _v("side1_setback_ft") if _v("side1_setback_ft") is not None else _v("side_setback_ft")
            s2_ = _v("side2_setback_ft")
            if f_ is not None:
                ctx.front_setback_ft = f_
            if r_ is not None:
                ctx.rear_setback_ft = r_
            if s1_ is not None or s2_ is not None:
                sides = [x for x in (s1_, s2_) if x is not None]
                ctx.side1_setback_ft = max(sides)
                ctx.side2_setback_ft = min(sides) if len(sides) == 2 else 0.0
                ctx.side_setback_ft = max(sides)
                ctx.side_count = sum(1 for x in sides if x > 0)
                ctx.sides_from_rows = True        # read by program_solver.make_site (one side or both)
            cov_, st_ = _v("max_ground_coverage_pct"), _v("max_storeys_excl_basement")
            if cov_:
                ctx.max_ground_coverage_pct = cov_
            if st_ and int(floors or 0) > int(st_):
                # an unverified row does not stop a design; the client is told plainly
                ctx.warnings.append(
                    f"{auth} table ({sec['max_storeys_excl_basement'].get('rule_id')}) lists {int(st_)} storeys for this plot and "
                    f"{int(floors)} are designed: get the society's written approval first (the table copy still needs a check).")
            any_row = sec.get("front_setback_ft") or next(iter(sec.values()))
            for p_, row_ in sec.items():
                ctx.citations.append(Citation(
                    authority=auth, clause=row_.get("clause", ""), page=int(_num_or0(row_.get("pdf_page"))),
                    document=row_.get("document", ""), source_file=row_.get("source_file", ""),
                    quote=row_.get("quote", "")[:200], status=row_.get("status", ""),
                    parameter=p_, rule_id=row_.get("rule_id", "")))
            ctx.source_quality = "secondary_needs_check"
            ctx.warnings[:] = [w_ for w_ in ctx.warnings if not str(w_).startswith("No verified rules")]
            ctx.warnings.append(
                f"{auth} setbacks taken from {any_row.get('document', 'the society table')} "
                f"({any_row.get('plot_label', '')}): front {ctx.front_setback_ft:g} ft, rear {ctx.rear_setback_ft:g} ft, "
                f"sides {ctx.side1_setback_ft:g} / {ctx.side2_setback_ft:g} ft - read from a copy that still needs a "
                f"check against the official document; verify with the society before submitting drawings.")

    # Populate primary parameters from resolved rules
    if "front_setback_ft" in rules_dict:
        ctx.front_setback_ft = rules_dict["front_setback_ft"].value
    if "rear_setback_ft" in rules_dict:
        ctx.rear_setback_ft = rules_dict["rear_setback_ft"].value
    elif "rear_open_space_pct_of_plot" in rules_dict:
        # "20% open space at back side": a full-width strip of that share of the plot
        rr = rules_dict["rear_open_space_pct_of_plot"]
        ctx.rear_setback_ft = round(plot_l * rr.value / 100.0, 2)
        ctx.citations.append(dataclasses.replace(rr.citation, parameter="rear_setback_ft"))
    if "side_setback_ft" in rules_dict:
        ctx.side_setback_ft = rules_dict["side_setback_ft"].value
    
    # Side setback resolution (0, 1, or 2 sides)
    # without verified rules the sides set above (society table rows or defaults) are kept
    s1 = 0.0 if has_verified else float(ctx.side1_setback_ft or 0.0)
    s2 = 0.0 if has_verified else float(ctx.side2_setback_ft or 0.0)
    if "side1_setback_ft" in rules_dict:
        s1 = rules_dict["side1_setback_ft"].value
    elif "side_setback_ft" in rules_dict:
        s1 = rules_dict["side_setback_ft"].value

    if "side2_setback_ft" in rules_dict:
        s2 = rules_dict["side2_setback_ft"].value
    elif "side_setback_ft" in rules_dict and rules_dict["side_setback_ft"].value > 0:
        cond = str(rules_dict["side_setback_ft"].condition or "").lower()
        if "both" in cond or "2 sides" in cond or "each side" in cond or "both sides" in cond:
            s2 = s1
        elif not cond:
            # If condition text unknown, use one side and warn
            s2 = 0.0
            ctx.warnings.append(f"Side setback condition for {auth} ({rules_dict['side_setback_ft'].citation.rule_id if rules_dict['side_setback_ft'].citation else 'rule'}) not explicitly stating both sides; applying one-side setback by default.")

    # Corner plot adaptation: secondary street setback
    if is_corner:
        if s1 == 0.0 and s2 == 0.0:
            s1 = ctx.front_setback_ft if ctx.front_setback_ft > 0 else 5.0
            ctx.advisory_notes.append(f"[Corner Plot] Secondary street frontage requires {s1:.1f} ft side open passage")
        elif s2 == 0.0:
            s2 = max(s1, 5.0)

    ctx.side1_setback_ft = s1
    ctx.side2_setback_ft = s2
    ctx.side_setback_ft = max(s1, s2)
    ctx.side_count = (1 if s1 > 0 else 0) + (1 if s2 > 0 else 0)

    if "max_ground_coverage_pct" in rules_dict:
        ctx.max_ground_coverage_pct = rules_dict["max_ground_coverage_pct"].value
    if "max_far" in rules_dict:
        ctx.max_far = rules_dict["max_far"].value
    if "max_height_ft" in rules_dict:
        ctx.max_height_ft = rules_dict["max_height_ft"].value
    if "max_storeys_excl_basement" in rules_dict:
        ctx.max_storeys = int(rules_dict["max_storeys_excl_basement"].value)
    if "min_habitable_room_area_sqft" in rules_dict:
        ctx.min_habitable_room_area_sqft = rules_dict["min_habitable_room_area_sqft"].value
    elif "min_living_room_area_sqft" in rules_dict:
        ctx.min_habitable_room_area_sqft = rules_dict["min_living_room_area_sqft"].value

    if "min_habitable_room_width_ft" in rules_dict:
        ctx.min_habitable_room_width_ft = rules_dict["min_habitable_room_width_ft"].value
    elif "min_living_room_dimension_ft" in rules_dict:
        ctx.min_habitable_room_width_ft = rules_dict["min_living_room_dimension_ft"].value
    if "min_kitchen_area_sqft" in rules_dict:
        ctx.min_kitchen_area_sqft = rules_dict["min_kitchen_area_sqft"].value
    if "min_kitchen_width_ft" in rules_dict:
        ctx.min_kitchen_width_ft = rules_dict["min_kitchen_width_ft"].value
    if "air_well_min_area_sqft_upto_2_storey" in rules_dict:
        ctx.min_air_well_area_sqft = rules_dict["air_well_min_area_sqft_upto_2_storey"].value
    if "air_well_min_width_ft" in rules_dict:
        ctx.min_air_well_width_ft = rules_dict["air_well_min_width_ft"].value
    if "min_storey_clear_height_ft" in rules_dict:
        ctx.min_clear_ceiling_height_ft = rules_dict["min_storey_clear_height_ft"].value

    # CDA Statutory minimum width policy: 9.0 ft minimum (8.0 ft allowed with penalty: warn, do not pass silently)
    if auth == "CDA":
        if ctx.min_habitable_room_width_ft < 9.0:
            ctx.min_habitable_room_width_ft = 9.0
            ctx.warnings.append("[CDA Schedule-2] Habitable room width statutory minimum is 9.0 ft (8.0 ft allowed only with municipal penalty: warning)")

    # Ensure section profile is initialized
    ctx.section_profile = get_building_section_profile(ctx, auth)

    # A height limit can allow fewer storeys than the storey count does (Quetta City: ground + 2 on a small plot, 30 ft)
    if auth in ("PDA", "DHA_PESHAWAR", "QDA") and ctx.max_height_ft and ctx.max_storeys:
        sp = ctx.section_profile
        fit = int((ctx.max_height_ft - sp.plinth_height_ft + 1e-6) // sp.floor_to_floor_height_ft)
        if 1 <= fit < ctx.max_storeys:
            ctx.warnings.append(f"{auth} allows {ctx.max_storeys} storeys on this plot, but the {ctx.max_height_ft:g} ft height limit "
                                f"leaves room for {fit}; {fit} is used.")
            ctx.max_storeys = fit

    # Layer 2: Retrieve relevant explanatory text via BM25
    bm25_hits = BM25Retriever.search(f"{auth} {marla:.0f} marla setbacks coverage fire seismic", top_k=3, authority=auth)
    for h in bm25_hits:
        ctx.advisory_notes.append(f"[{h.get('id')}] {h.get('text', '')[:160]}")

    return ctx


def retrieve_bylaw_text(
    query: str,
    top_k: int = 5,
    authority: Optional[str] = None,
    city: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """BM25 search over official regulations, codes, and guidelines."""
    return BM25Retriever.search(query, top_k=top_k, authority=authority, city=city)


DB_PATH = ROOT_DIR / "data" / "db" / "archicraft.sqlite"


def retrieve_example_plans(plot_marla: Any, top_k: int = 2) -> List[Dict[str, Any]]:
    """Retrieves reference example Pakistani house plan cards closest to target Marla size.
    Explicitly tagged as reference example (unverified, third-party source).
    """
    global _PLAN_CARDS_CACHE
    if _PLAN_CARDS_CACHE is None:
        cards: List[Dict[str, Any]] = []
        if PLAN_CARDS_PATH.exists():
            with open(PLAN_CARDS_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        c = json.loads(line)
                        c["trust_status"] = "reference example (unverified, third-party source)"
                        cards.append(c)
        _PLAN_CARDS_CACHE = cards

    try:
        if isinstance(plot_marla, str):
            nums = re.findall(r"\d+(?:\.\d+)?", plot_marla)
            target_marla = float(nums[0]) if nums else 10.0
        else:
            target_marla = float(plot_marla)
    except Exception:
        target_marla = 10.0

    matching = [c for c in _PLAN_CARDS_CACHE if abs(float(c.get("plot_marla", 0)) - target_marla) <= 2.0]
    matching.sort(key=lambda x: abs(float(x.get("plot_marla", 0)) - target_marla))
    return matching[:top_k]


def retrieve_climate(city: str) -> Optional[Dict[str, Any]]:
    """Retrieves climate zone data from SQLite for design adaptation (insulation, rainfall)."""
    if not DB_PATH.exists():
        return None
    try:
        import sqlite3
        con = sqlite3.connect(str(DB_PATH))
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        cur.execute("SELECT * FROM climate WHERE lower(cities) LIKE lower(?) LIMIT 1;", (f"%{city}%",))
        row = cur.fetchone()
        con.close()
        return dict(row) if row else None
    except Exception:
        return None


def retrieve_seismic_zone(location: str) -> Optional[Dict[str, Any]]:
    """Retrieves BCP-2007 seismic hazard zone from SQLite for structural checks."""
    if not DB_PATH.exists():
        return None
    try:
        import sqlite3
        con = sqlite3.connect(str(DB_PATH))
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        cur.execute("SELECT * FROM seismic_zones WHERE lower(tehsil) LIKE lower(?) LIMIT 1;", (f"%{location}%",))
        row = cur.fetchone()
        con.close()
        return dict(row) if row else None
    except Exception:
        return None


def retrieve_room_norms(room_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves empirical room norms from SQLite, strictly labelled typical (unverified)."""
    if not DB_PATH.exists():
        return []
    try:
        import sqlite3
        con = sqlite3.connect(str(DB_PATH))
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        if room_type:
            cur.execute("SELECT * FROM room_norms WHERE lower(room_type) = lower(?);", (room_type,))
        else:
            cur.execute("SELECT * FROM room_norms;")
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows
    except Exception:
        return []


def retrieve_standards(domain: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves building standards and code provisions from SQLite."""
    if not DB_PATH.exists():
        return []
    try:
        import sqlite3
        con = sqlite3.connect(str(DB_PATH))
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        if domain:
            cur.execute("SELECT * FROM standards WHERE lower(domain) = lower(?);", (domain,))
        else:
            cur.execute("SELECT * FROM standards;")
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows
    except Exception:
        return []


def retrieve_facade_presets(style_name: Optional[str] = None) -> List[Dict[str, Any]]:
    """Loads architectural facade style presets with render color parameters."""
    global _FACADES_CACHE
    if _FACADES_CACHE is None:
        facades: List[Dict[str, Any]] = []
        if FACADES_PATH.exists():
            with open(FACADES_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        facades.append(json.loads(line))
        _FACADES_CACHE = facades

    if not style_name:
        return _FACADES_CACHE

    s_lower = style_name.lower()
    return [f for f in _FACADES_CACHE if s_lower in str(f.get("style_name", "")).lower() or s_lower in str(f.get("tags", []))]
