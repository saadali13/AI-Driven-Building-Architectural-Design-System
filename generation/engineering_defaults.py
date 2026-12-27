"""
ArchiCraft AI Studio — Canonical Engineering Defaults Registry.
SINGLE SOURCE OF TRUTH for all non-statutory parameters, fallback section heights,
porch dimensions, room budgeting continuous coefficients, and geometric gate limits.

EVERY value in this module is explicitly labelled "engineering default, unverified"
in all diagnostic reports, CAD presentations, and quality gate outputs.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Optional, Tuple

# ============================================================================
# CANONICAL STATUS LABEL
# ============================================================================
ENGINEERING_DEFAULT_LABEL = "engineering default, unverified"

# ============================================================================
# 1. SECTION PROFILE & HEIGHTS (SINGLE SOURCE OF TRUTH)
# ============================================================================
# Standard Pakistani residential structural heights (used across 2D, 3D, Elevation, BOQ)
DEFAULT_PLINTH_HEIGHT_FT: float = 0.5                # [engineering default, unverified] One 6" step above the road crown (owner's choice, 26 Dec 2026)
DEFAULT_SLAB_THICKNESS_FT: float = 0.5               # [engineering default, unverified] 6-inch RCC structural slab
DEFAULT_FLOOR_CLEAR_HEIGHT_FT: float = 9.5           # [engineering default, unverified] Minimum finished floor to ceiling
DEFAULT_FLOOR_TO_FLOOR_HEIGHT_FT: float = 10.0       # [engineering default, unverified] 9.5 ft clear + 0.5 ft slab
DEFAULT_PARAPET_HEIGHT_FT: float = 3.0               # [engineering default, unverified] 36-inch rooftop safety parapet
DEFAULT_MUMTY_HEIGHT_FT: float = 8.5                 # [engineering default, unverified] Standard stairhead tower clear height
DEFAULT_CANTILEVER_MAX_PROJECTION_FT: float = 3.0    # [engineering default, unverified] Max sunshade/projection without columns
DEFAULT_TERRACE_MAX_DEPTH_FT: float = 8.0            # [engineering default, unverified] Max cantilevered terrace depth unsupported

# ============================================================================
# 2. CAR PORCH DIMENSIONS & RANGES
# ============================================================================
DEFAULT_SINGLE_PORCH_MIN_WIDTH_FT: float = 10.0      # [engineering default, unverified] Minimum compact single car bay
DEFAULT_SINGLE_PORCH_TYPICAL_WIDTH_FT: float = 11.0  # [engineering default, unverified] Standard residential single car porch
DEFAULT_DOUBLE_PORCH_MIN_WIDTH_FT: float = 18.0      # [engineering default, unverified] Minimum side-by-side double bay
DEFAULT_DOUBLE_PORCH_TYPICAL_WIDTH_FT: float = 20.0  # [engineering default, unverified] Generous double sedan/SUV porch
DEFAULT_PORCH_MIN_LENGTH_FT: float = 15.0            # [engineering default, unverified] Compact hatchback clear bay depth
DEFAULT_PORCH_TYPICAL_LENGTH_FT: float = 18.0        # [engineering default, unverified] Standard sedan/SUV clear bay depth
DEFAULT_PORCH_FRONTAGE_FRACTION: float = 0.35        # [engineering default, unverified] Typical fraction of plot width for porch

# ============================================================================
# 3. SPATIAL PROPORTIONS & ROOM BUDGET CONTINUOUS COEFFICIENTS
# ============================================================================
DEFAULT_MAX_ROOM_ASPECT_RATIO: float = 2.5           # [engineering default, unverified] Max length/width ratio for habitable rooms
DEFAULT_MAX_BATH_AREA_RATIO: float = 0.12            # [engineering default, unverified] Max bath area as fraction of floor covered area
DEFAULT_ENTRY_LOBBY_MIN_WIDTH_FT: float = 3.5        # [engineering default, unverified] Clear entrance foyer passage width
DEFAULT_POWDER_BATH_MIN_WIDTH_FT: float = 3.0        # [engineering default, unverified] Minimum powder room width
DEFAULT_CIRCULATION_FACTOR: float = 0.15             # [engineering default, unverified] 15% circulation allowance in floor area
DEFAULT_MIN_DINING_AREA_SQFT: float = 65.0           # [engineering default, unverified] Minimum dining room area
DEFAULT_MIN_DINING_WIDTH_FT: float = 7.0             # [engineering default, unverified] Minimum dining room narrowest dimension

# ============================================================================
# 4. STRUCTURAL GRID & COLUMN CONTINUITY (BCP-2007 RESIDENTIAL RCC)
# ============================================================================
DEFAULT_COLUMN_GRID_SNAP_RADIUS_FT: float = 0.75     # [engineering default, unverified] 9-inch column snap clustering radius
DEFAULT_COLUMN_MATCHING_RADIUS_FT: float = 1.5       # [engineering default, unverified] 18-inch vertical column-to-column continuity radius
DEFAULT_WALL_BEARING_TOLERANCE_FT: float = 0.75      # [engineering default, unverified] 9-inch wall bearing tolerance for upper columns
DEFAULT_MARLA_SQFT: float = 225.0                    # [engineering default, unverified] Standard Marla (Lahore/Punjab norms)
CDA_MARLA_SQFT: float = 250.0                        # [engineering default, unverified] Islamabad / CDA Marla norm
SQ_YD_TO_SQFT: float = 9.0                           # Statutory conversion: 1 sq yd = 9 sq ft
DEFAULT_CAD_VIEWPORT_REFERENCE_DIM_FT: float = 35.0  # [engineering default, unverified] Reference dimension for CAD viewport scaling



# Secondary cities fallback setbacks (when no primary statutory regulations exist)
SECONDARY_COMPACT_MARLA_THRESHOLD: float = 5.5       # [engineering default, unverified]
SECONDARY_MEDIUM_MARLA_THRESHOLD: float = 10.5      # [engineering default, unverified]
SECONDARY_FRONT_SETBACK_COMPACT: float = 5.0         # [engineering default, unverified]
SECONDARY_FRONT_SETBACK_MEDIUM: float = 10.0         # [engineering default, unverified]
SECONDARY_FRONT_SETBACK_LARGE: float = 15.0          # [engineering default, unverified]
SECONDARY_REAR_SETBACK_COMPACT: float = 5.0          # [engineering default, unverified]
SECONDARY_REAR_SETBACK_MEDIUM: float = 7.0           # [engineering default, unverified]
SECONDARY_REAR_SETBACK_LARGE: float = 10.0           # [engineering default, unverified]
SECONDARY_SIDE_SETBACK_COMPACT: float = 0.0          # [engineering default, unverified]
SECONDARY_SIDE_SETBACK_MEDIUM: float = 5.0           # [engineering default, unverified]
SECONDARY_SIDE_SETBACK_LARGE: float = 5.0            # [engineering default, unverified]

# Continuous room budget scaling factors (no arbitrary area threshold step-functions)
DEFAULT_SUITE_BASE_SQFT: float = 75.0                # [engineering default, unverified] Base bedroom suite footprint
DEFAULT_SUITE_SCALE_COEFF: float = 0.125             # [engineering default, unverified] Scale factor per unit of buildable area
DEFAULT_GF_CORE_BASE_SQFT: float = 170.0             # [engineering default, unverified] Base ground living/kitchen core
DEFAULT_GF_CORE_SCALE_COEFF: float = 0.15            # [engineering default, unverified] Scale factor for ground floor core
DEFAULT_FF_CORE_BASE_SQFT: float = 80.0              # [engineering default, unverified] Base upper living/lounge core
DEFAULT_FF_CORE_SCALE_COEFF: float = 0.20            # [engineering default, unverified] Scale factor for upper floor core


@dataclass
class BuildingSectionProfile:
    """
    Unified geometric height and vertical section profile.
    Consumed by 2D CAD sheets, Front Elevation renderer, 3D WebGL solids, and BOQ quantity calculator.
    """
    authority: str
    plinth_height_ft: float = DEFAULT_PLINTH_HEIGHT_FT
    floor_clear_height_ft: float = DEFAULT_FLOOR_CLEAR_HEIGHT_FT
    slab_thickness_ft: float = DEFAULT_SLAB_THICKNESS_FT
    floor_to_floor_height_ft: float = DEFAULT_FLOOR_TO_FLOOR_HEIGHT_FT
    parapet_height_ft: float = DEFAULT_PARAPET_HEIGHT_FT
    mumty_height_ft: float = DEFAULT_MUMTY_HEIGHT_FT
    cantilever_max_projection_ft: float = DEFAULT_CANTILEVER_MAX_PROJECTION_FT
    terrace_max_depth_ft: float = DEFAULT_TERRACE_MAX_DEPTH_FT
    provenance: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def get_provenance_label(self, param: str) -> str:
        return self.provenance.get(param, ENGINEERING_DEFAULT_LABEL)


def get_building_section_profile(bylaw_context: Optional[Any] = None, authority: str = "LDA") -> BuildingSectionProfile:
    """
    Resolves the single source of truth vertical profile.
    If statutory bylaw rules exist for an authority, adopts them with clause citations;
    otherwise binds to canonical engineering defaults and labels them 'engineering default, unverified'.
    """
    if isinstance(bylaw_context, dict):
        auth = bylaw_context.get("authority") or authority
        rules = bylaw_context.get("rules") or {}
    else:
        auth = getattr(bylaw_context, "authority", authority) if bylaw_context else authority
        rules = getattr(bylaw_context, "rules", {}) if bylaw_context else {}

    # If rules is empty or missing plinth rule, resolve dynamically from statutory table
    if not rules or ("plinth_min_ft" not in rules and "plinth_max_ft" not in rules):
        try:
            from generation.rag.rule_retriever import RuleRetriever
            db_rules, _, _, _ = RuleRetriever.query_rules(auth, marla=10.0)
            if db_rules:
                merged = dict(db_rules)
                merged.update(rules)
                rules = merged
        except Exception:
            pass

    def _get_r_val_cit(r_obj: Any) -> Tuple[float, str]:
        if isinstance(r_obj, dict):
            val = float(r_obj.get("value", 0.0))
            cit = r_obj.get("citation", {})
            r_id = cit.get("rule_id", "") if isinstance(cit, dict) else getattr(cit, "rule_id", "")
            r_cl = cit.get("clause", "") if isinstance(cit, dict) else getattr(cit, "clause", "")
            r_pg = cit.get("page", "") if isinstance(cit, dict) else getattr(cit, "page", "")
            id_prefix = f"{r_id} " if r_id else ""
            cl_part = f"Clause {r_cl}" if r_cl else ""
            pg_part = f", p.{r_pg}" if r_pg else ""
            cit_str = f"[{id_prefix}{auth} {cl_part}{pg_part}]".replace("  ", " ")
            return val, cit_str
        else:
            val = float(getattr(r_obj, "value", 0.0))
            cit = getattr(r_obj, "citation", None)
            r_id = getattr(cit, "rule_id", "") if cit else ""
            r_cl = getattr(cit, "clause", "") if cit else ""
            r_pg = getattr(cit, "page", "") if cit else ""
            id_prefix = f"{r_id} " if r_id else ""
            cl_part = f"Clause {r_cl}" if r_cl else ""
            pg_part = f", p.{r_pg}" if r_pg else ""
            cit_str = f"[{id_prefix}{auth} {cl_part}{pg_part}]".replace("  ", " ")
            return val, cit_str

    prov: Dict[str, str] = {}

    # 1. Plinth Height
    # The house stands near road level. Only a stated MINIMUM lifts it; a maximum is a ceiling, never the height to
    # build (houses used to be drawn 3'-6" to 4'-6" above the road because the maximum was taken as the design value).
    plinth = DEFAULT_PLINTH_HEIGHT_FT
    prov["plinth_height_ft"] = ENGINEERING_DEFAULT_LABEL
    if "plinth_min_ft" in rules:
        p_min, p_cit = _get_r_val_cit(rules["plinth_min_ft"])
        if p_min > plinth:
            plinth, prov["plinth_height_ft"] = p_min, p_cit
    for k_max in ("plinth_max_ft", "plinth_max_ft_other", "plinth_max_ft_terraced"):
        if k_max in rules:
            p_max, p_cit = _get_r_val_cit(rules[k_max])
            if 0 < p_max < plinth:
                plinth, prov["plinth_height_ft"] = p_max, p_cit

    # 2. Clear Ceiling Height
    if "min_ceiling_height_ft" in rules:
        clear_h, prov["floor_clear_height_ft"] = _get_r_val_cit(rules["min_ceiling_height_ft"])
    elif "min_storey_clear_height_ft" in rules:
        clear_h, prov["floor_clear_height_ft"] = _get_r_val_cit(rules["min_storey_clear_height_ft"])
    elif "min_habitable_room_height_ft" in rules:
        clear_h, prov["floor_clear_height_ft"] = _get_r_val_cit(rules["min_habitable_room_height_ft"])
    else:
        clear_h = DEFAULT_FLOOR_CLEAR_HEIGHT_FT
        prov["floor_clear_height_ft"] = ENGINEERING_DEFAULT_LABEL

    # 3. Slab Thickness
    slab = DEFAULT_SLAB_THICKNESS_FT
    prov["slab_thickness_ft"] = ENGINEERING_DEFAULT_LABEL

    # a stated minimum height to the roof slab (DHA Peshawar, two storeys) can ask for slightly taller floors
    if "min_height_to_roof_ft" in rules and int((bylaw_context.get("storeys") if isinstance(bylaw_context, dict) else getattr(bylaw_context, "storeys", 0)) or 0) == 2:
        h_min, h_cit = _get_r_val_cit(rules["min_height_to_roof_ft"])
        need = round((h_min - plinth) / 2.0 - slab, 2)
        if need > clear_h:
            clear_h, prov["floor_clear_height_ft"] = need, h_cit

    # 4. Floor-to-Floor Height
    fl_to_fl = clear_h + slab
    prov["floor_to_floor_height_ft"] = f"{clear_h:.1f} ft clear + {slab:.1f} ft slab ({prov['floor_clear_height_ft']})"

    # 5. Parapet Height
    if "parapet_height_ft" in rules:
        r = rules["parapet_height_ft"]
        parapet = float(r.value)
        prov["parapet_height_ft"] = f"[{auth} Clause {r.citation.clause}, p.{r.citation.page}]"
    else:
        parapet = DEFAULT_PARAPET_HEIGHT_FT
        prov["parapet_height_ft"] = ENGINEERING_DEFAULT_LABEL

    # 6. Mumty Height
    if "mumty_max_height_ft" in rules:
        r = rules["mumty_max_height_ft"]
        mumty = float(r.value)
        prov["mumty_height_ft"] = f"[{auth} Clause {r.citation.clause}, p.{r.citation.page}]"
    else:
        mumty = DEFAULT_MUMTY_HEIGHT_FT
        prov["mumty_height_ft"] = ENGINEERING_DEFAULT_LABEL

    # 7. Cantilever & Terrace Projections
    if "cantilever_max_projection_ft" in rules:
        r = rules["cantilever_max_projection_ft"]
        cantilever = float(r.value)
        prov["cantilever_max_projection_ft"] = f"[{auth} Clause {r.citation.clause}, p.{r.citation.page}]"
    else:
        cantilever = DEFAULT_CANTILEVER_MAX_PROJECTION_FT
        prov["cantilever_max_projection_ft"] = ENGINEERING_DEFAULT_LABEL

    terrace = DEFAULT_TERRACE_MAX_DEPTH_FT
    prov["terrace_max_depth_ft"] = ENGINEERING_DEFAULT_LABEL

    return BuildingSectionProfile(
        authority=auth,
        plinth_height_ft=plinth,
        floor_clear_height_ft=clear_h,
        slab_thickness_ft=slab,
        floor_to_floor_height_ft=fl_to_fl,
        parapet_height_ft=parapet,
        mumty_height_ft=mumty,
        cantilever_max_projection_ft=cantilever,
        terrace_max_depth_ft=terrace,
        provenance=prov,
    )


def derive_porch_dimensions(
    plot_w: float,
    build_w: float,
    has_car_porch: bool,
    is_double: bool = False,
    bylaw_context: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Derives compliant car porch dimensions dynamically from plot frontage and statutory bylaw context.
    Eliminates fixed step-functions; labels non-statutory parameters as 'engineering default, unverified'.
    """
    if not has_car_porch:
        return {
            "has_porch": False,
            "width_ft": 0.0,
            "length_ft": 0.0,
            "area_sqft": 0.0,
            "type": "none",
            "provenance": "No car porch requested",
        }

    rules = getattr(bylaw_context, "rules", {}) if bylaw_context else {}
    auth = getattr(bylaw_context, "authority", "LDA") if bylaw_context else "LDA"

    # Check statutory porch limits in rules
    max_w_rule = rules.get("porch_max_width_ft")
    max_len_rule = rules.get("porch_max_length_ft")
    min_w_rule = rules.get("min_porch_width_ft")

    # Dynamic target porch width based on single vs double
    if is_double:
        min_w = DEFAULT_DOUBLE_PORCH_MIN_WIDTH_FT
        typ_w = DEFAULT_DOUBLE_PORCH_TYPICAL_WIDTH_FT
        target_w = min(typ_w, max(min_w, build_w * 0.55))
        ptype = "double"
        source = f"{min_w:.1f}'-{typ_w:.1f}' double bay ({ENGINEERING_DEFAULT_LABEL})"
    else:
        min_w = DEFAULT_SINGLE_PORCH_MIN_WIDTH_FT
        typ_w = DEFAULT_SINGLE_PORCH_TYPICAL_WIDTH_FT
        if min_w_rule:
            min_w = float(min_w_rule.value)
            source = f"[{auth} Clause {min_w_rule.citation.clause}, p.{min_w_rule.citation.page}]"
        else:
            source = f"{min_w:.1f}'-{typ_w:.1f}' single bay ({ENGINEERING_DEFAULT_LABEL})"
        target_w = max(min_w, typ_w)
        ptype = "single"

    # Enforce statutory cap if bylaw sets a ceiling
    if max_w_rule:
        cap_w = float(max_w_rule.value)
        if target_w > cap_w:
            target_w = cap_w
            source += f" [Capped by {auth} Clause {max_w_rule.citation.clause}: max {cap_w} ft]"

    # Porch Length
    if max_len_rule:
        target_l = float(max_len_rule.value)
        len_source = f"[{auth} Clause {max_len_rule.citation.clause}, p.{max_len_rule.citation.page}]"
    else:
        target_l = DEFAULT_PORCH_TYPICAL_LENGTH_FT
        len_source = ENGINEERING_DEFAULT_LABEL

    # Check if porch is allowed to project into front setback
    # LDA Clause 2.1.4: Porch allowed in side/front space without consuming main building envelope
    # CDA: porch area capped in Schedule-1
    porch_in_setback_allowed = bool(rules.get("porch_in_front_setback") or auth in ("LDA", "RDA", "DHA_LAHORE"))

    return {
        "has_porch": True,
        "width_ft": round(target_w, 2),
        "length_ft": round(target_l, 2),
        "area_sqft": round(target_w * target_l, 2),
        "type": ptype,
        "min_width_ft": min_w,
        "projects_in_setback": porch_in_setback_allowed,
        "provenance_width": source,
        "provenance_length": len_source,
    }
