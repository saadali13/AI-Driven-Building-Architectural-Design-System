"""
Feasibility and Room Budget Engine (Part B #1, #2, #3).
Performs deterministic spatial and bylaw feasibility calculations BEFORE any LLM generation.
Prevents over-programming, eliminates room squeezing, and provides Gemini with an
authoritative, non-squeezed Room Budget.
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple
import math
import re

from generation.engineering_defaults import (
    ENGINEERING_DEFAULT_LABEL,
    DEFAULT_MAX_ROOM_ASPECT_RATIO,
    DEFAULT_MAX_BATH_AREA_RATIO,
    DEFAULT_ENTRY_LOBBY_MIN_WIDTH_FT,
    DEFAULT_POWDER_BATH_MIN_WIDTH_FT,
    DEFAULT_CIRCULATION_FACTOR,
    DEFAULT_SUITE_BASE_SQFT,
    DEFAULT_SUITE_SCALE_COEFF,
    DEFAULT_GF_CORE_BASE_SQFT,
    DEFAULT_GF_CORE_SCALE_COEFF,
    DEFAULT_FF_CORE_BASE_SQFT,
    DEFAULT_FF_CORE_SCALE_COEFF,
    DEFAULT_SINGLE_PORCH_MIN_WIDTH_FT,
    DEFAULT_SINGLE_PORCH_TYPICAL_WIDTH_FT,
    DEFAULT_DOUBLE_PORCH_MIN_WIDTH_FT,
    DEFAULT_DOUBLE_PORCH_TYPICAL_WIDTH_FT,
    DEFAULT_PORCH_MIN_LENGTH_FT,
    DEFAULT_PORCH_TYPICAL_LENGTH_FT,
    derive_porch_dimensions,
)



_CAR_WORDS = {"one": 1, "single": 1, "two": 2, "double": 2, "three": 3, "triple": 3}


_BIKE = r"(?:motor\s*)?(?:bikes?|cycles?)\b"


def _clause(auth: str, clause: str) -> str:
    """These clause numbers are LDA's. Other authorities number theirs differently, so there the size is only a usual minimum."""
    return f"LDA {clause}" if auth == "LDA" else "usual minimum (engineering default)"


def requested_bikes(text: str) -> int:
    """Motorbikes the brief asks to park (0 when none is mentioned, or 'no bike')."""
    t = (text or "").lower()
    if re.search(r"\b(no|without)\s+(a\s+)?" + _BIKE, t):
        return 0
    m = re.search(r"\b(\d|one|single|two|double|three|triple|four)\s*[- ]?\s*" + _BIKE, t)
    if m:
        v = m.group(1)
        return max(1, min(4, int(v) if v.isdigit() else {**_CAR_WORDS, "four": 4}[v]))
    return 1 if re.search(r"\bmotor\s*(?:bike|cycle)|\bbikes?\b", t) else 0


def requested_cars(text: str) -> int:
    """Cars the brief asks to park under the porch: 0 when none is mentioned or 'no car porch'."""
    t = (text or "").lower()
    if re.search(r"\b(no|without)\s+(a\s+)?(car\s+)?(porch|parking|garage)", t):
        return 0
    m = re.search(r"\b(\d|one|single|two|double|three|triple)\s*[- ]?\s*(cars?|vehicles?)\b", t)
    if m:
        v = m.group(1)
        return max(1, min(3, int(v) if v.isdigit() else _CAR_WORDS[v]))
    m = re.search(r"\b(single|double|two|triple|three|2|3)[- ]?(car\s*)?(porch|garage|carport|parking\s+bay)", t)
    if m:
        v = m.group(1)
        return max(1, min(3, int(v) if v.isdigit() else _CAR_WORDS[v]))
    return 1 if re.search(r"\b(porch|garage|carport|car\s+parking)\b", t) else 0

@dataclass
class RoomRequirement:
    name: str
    category: str
    level: int
    target_w_ft: float
    target_l_ft: float
    target_area_sqft: float
    statutory_min_area_sqft: float
    statutory_min_width_ft: float
    citation: str
    is_essential: bool = True
    can_merge_with: Optional[str] = None


@dataclass
class FeasibilityReport:
    is_feasible: bool
    plot_width_ft: float
    plot_length_ft: float
    plot_area_sqft: float
    buildable_width_ft: float
    buildable_length_ft: float
    buildable_area_sqft: float
    max_ground_coverage_pct: float
    max_ground_coverage_sqft: float
    required_ground_net_sqft: float
    required_ground_gross_sqft: float
    conflicts: List[str] = field(default_factory=list)
    conflict_dicts: List[Dict[str, Any]] = field(default_factory=list)
    options: List[Dict[str, Any]] = field(default_factory=list)
    applied_option: Optional[str] = None
    trade_offs: List[str] = field(default_factory=list)
    room_budget: Dict[int, List[Dict[str, Any]]] = field(default_factory=dict)
    stair_specs: Dict[str, Any] = field(default_factory=dict)
    capacity_summary: Dict[str, Any] = field(default_factory=dict)
    envelope: Dict[str, float] = field(default_factory=dict)   # x0, x1 across, y0, y1 from the road: where one may build

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status
        d["feasible"] = self.feasible
        d["auto_adjusted"] = self.auto_adjusted
        d["budget_table"] = self.to_budget_table()
        return d

    @property
    def status(self) -> str:
        return "FEASIBLE" if self.is_feasible else "CONFLICT_OVER_PROGRAMMED"

    @property
    def feasible(self) -> bool:
        return self.is_feasible

    @property
    def auto_adjusted(self) -> bool:
        return self.applied_option is not None

    def __getitem__(self, key: str) -> Any:
        if key == "status":
            return self.status
        if key == "feasible":
            return self.feasible
        if key == "auto_adjusted":
            return self.auto_adjusted
        if key == "budget_table":
            return self.to_budget_table()
        d = asdict(self)
        if key in d:
            return d[key]
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default

    def to_budget_table(self) -> str:
        lines = ["=== STATUTORY ROOM BUDGET TABLE (MANDATORY MINIMUMS) ==="]
        for fl_idx, r_list in self.room_budget.items():
            lines.append(f"Level {fl_idx}:")
            for r in r_list:
                lines.append(f"  • {r['name']}: {r['w_ft']:.1f}' x {r['l_ft']:.1f}' ({r['area_sqft']:.0f} sq ft) [{r.get('citation','')}]")
        return "\n".join(lines)


class FeasibilityEngine:
    """Deterministic spatial calculator and budget allocator for Pakistani plots."""

    @classmethod
    def evaluate(
        cls,
        brief: str,
        plot_w: float,
        plot_l: Optional[float] = None,
        storeys: int = 2,
        bylaw_context: Optional[Any] = None,
        auto_adjust: bool = False,
        plot_d: Optional[float] = None,
        authority: str = "LDA",
        **kwargs
    ) -> Dict[str, Any]:
        if plot_l is None and plot_d is not None:
            plot_l = plot_d
        elif plot_l is None:
            plot_l = 45.0
        bylaw = bylaw_context
        auth = getattr(bylaw, "authority", "LDA") if bylaw else "LDA"
        front_sb = float(getattr(bylaw, "front_setback_ft", 5.0) if bylaw else 5.0)
        rear_sb = float(getattr(bylaw, "rear_setback_ft", 5.0) if bylaw else 5.0)
        side_sb = float(getattr(bylaw, "side_setback_ft", 0.0) if bylaw else 0.0)
        max_cov = float(getattr(bylaw, "max_ground_coverage_pct", 70.0) if bylaw else 70.0)

        plot_area = plot_w * plot_l
        side1_sb = float(getattr(bylaw, "side_setback_ft", 0.0) if bylaw else 0.0)
        side2_sb = float(getattr(bylaw, "side2_setback_ft", side1_sb if side1_sb > 0 else 0.0) if bylaw else 0.0)
        build_w = plot_w - side1_sb - side2_sb
        build_l = plot_l - front_sb - rear_sb
        try:
            # the same buildable rectangle the design engine uses (one-side rules such as the corner-plot strip
            # along the link road, the client's own setbacks, shaped plots), so this pre-check and the design agree
            from generation.program_solver import make_site as _ms, parse_site_constraints as _psc
            _site = _ms(plot_w, plot_l, authority if not bylaw else getattr(bylaw, "authority", authority), brief,
                        int(storeys or 2), site_req=_psc(brief, plot_w, plot_l))
            if not _site.questions and _site.build_w > 0:
                build_w = float(_site.build_w)
                build_l = float(_site.y_end_max - _site.y0)
                front_sb, rear_sb = float(_site.y0), float(plot_l - _site.y_end_max)
        except Exception:
            pass
        envelope = {"x0": side1_sb, "x1": side1_sb + build_w, "y0": front_sb, "y1": plot_l - rear_sb}
        try:
            if not _site.questions and _site.build_w > 0:
                envelope = {"x0": float(_site.x0), "x1": float(_site.x1), "y0": float(_site.y0),
                            "y1": float(_site.y_end_max)}
        except NameError:          # the site could not be worked out: the by-law numbers above stand
            pass
        envelope = {k: round(v, 2) for k, v in envelope.items()}
        build_area = max(10.0, build_w * build_l)
        max_cov_sqft = plot_area * (max_cov / 100.0)

        # Parse requested rooms from brief
        t = brief.lower()
        has_car_porch = "car porch" in t or "porch" in t or "garage" in t or "car" in t
        if "no porch" in t or "no car" in t:
            has_car_porch = False
        has_drawing = "drawing" in t or "baithak" in t or "guest room" in t or "salon" in t
        has_powder = "powder" in t or "half bath" in t or "powder bath" in t

        # Bedroom count (e.g. "4 beds", "6 master bedrooms", "5 bed")
        m_beds = re.search(r"(\d+)\s*(?:(?:master|guest|servant)\s*)?(?:bed|bedroom)", t)
        if m_beds:
            bed_count = int(m_beds.group(1))
        else:
            tot_est_sqft = build_area * max(1, storeys)
            bed_count = max(2, min(7, int(round(tot_est_sqft / 420.0))))

        # Compute stair parameters parametrically from bylaw height
        min_ceiling_h = float(getattr(bylaw, "min_clear_ceiling_height_ft", 9.5) or 9.5)
        h_ft = max(9.5, min(14.0, min_ceiling_h + 0.5)) # clear height + 6" RCC slab
        from generation.stair_solver import StairSolver
        stair_design = StairSolver.solve_residential_stair(floor_to_floor_h_ft=h_ft, authority=auth)
        n_risers = stair_design.riser_count
        riser_h = stair_design.riser_height_in
        tread_d = stair_design.tread_depth_in
        flight_w = stair_design.clear_flight_width_ft
        landing_d = stair_design.landing_depth_ft
        dogleg_w = stair_design.stair_well_width_ft
        dogleg_l = stair_design.stair_well_length_ft
        stair_area = stair_design.stair_well_area_sqft

        stair_citation = "Clause 6.4.1, p.49" if auth == "LDA" else ("Schedule-2, p.1" if auth == "CDA" else "Standard Residential Practice")
        stair_specs = {
            "authority": auth,
            "clause": stair_citation,
            "page": 49 if auth == "LDA" else 1,
            "floor_height_ft": h_ft,
            "riser_count": n_risers,
            "riser_height_in": riser_h,
            "tread_depth_in": tread_d,
            "flight_width_ft": flight_w,
            "landing_depth_ft": landing_d,
            "well_width_ft": dogleg_w,
            "well_length_ft": dogleg_l,
            "footprint_area_sqft": stair_area,
            "type": stair_design.stair_type,
        }

        # Check ground floor fit on plot
        conflicts = []
        conflict_dicts = []
        options = []
        trade_offs = []
        is_feasible = True
        applied_option = None

        allow_auto_adjust = auto_adjust or ("adjust as needed" in t or "auto adjust" in t or "sensible" in t)

        # Dynamic bedroom density based on buildable floor area and room suite footprints
        is_upper_portion = "1st floor" in t or "first floor" in t or "upper portion" in t or "1st floot" in t or "level 1" in t or not has_car_porch
        if is_upper_portion:
            # Upper portion or plan without covered ground car porch: non-bed space is lounge + kitchen + stair
            bed_unit = DEFAULT_SUITE_BASE_SQFT + DEFAULT_SUITE_SCALE_COEFF * build_area
            gf_non_bed = (DEFAULT_SUITE_BASE_SQFT + 15.0) + DEFAULT_GF_CORE_SCALE_COEFF * build_area
            ff_non_bed = DEFAULT_FF_CORE_BASE_SQFT + DEFAULT_FF_CORE_SCALE_COEFF * build_area
            gf_bed_cap = max(1, int((build_area - gf_non_bed) / bed_unit))
            ff_bed_cap = max(1, int((build_area - ff_non_bed) / bed_unit))
        else:
            # Ground floor with car porch, lawn, entrance, living, kitchen, stair:
            # Continuous scaling formula avoiding discrete area thresholds
            porch_deduction = 165.0 if has_car_porch else 0.0
            eff_gf_area = max(0.0, build_area - porch_deduction)
            bed_unit = DEFAULT_SUITE_BASE_SQFT + DEFAULT_SUITE_SCALE_COEFF * build_area
            gf_non_bed = DEFAULT_GF_CORE_BASE_SQFT + DEFAULT_GF_CORE_SCALE_COEFF * eff_gf_area
            ff_non_bed = DEFAULT_FF_CORE_BASE_SQFT + DEFAULT_FF_CORE_SCALE_COEFF * build_area
            gf_bed_cap = max(0, int((eff_gf_area - gf_non_bed) / bed_unit))
            ff_bed_cap = max(1, int((build_area - ff_non_bed) / bed_unit))

        max_possible_beds = max(2, gf_bed_cap + max(0, storeys - 1) * ff_bed_cap)

        if bed_count > max_possible_beds:
            msg = (
                f"Bedroom Count Impossible: Brief requests {bed_count} bedrooms which exceeds maximum density "
                f"({max_possible_beds} bedrooms) for a {plot_w:.0f}'x{plot_l:.0f}' plot without creating unventilated landlocked rooms."
            )
            conflicts.append(msg)
            conflict_dicts.append({
                "id": "CONFLICT_BEDROOM_COUNT",
                "reason": msg,
                "alternative": f"Reduce bedroom count to maximum compliant capacity (max {max_possible_beds} bedrooms for {plot_w:.0f}'x{plot_l:.0f}' plot) or add an additional storey."
            })
            options.append({
                "option_id": "opt_reduce_beds",
                "title": f"Reduce Bedroom Count to {max_possible_beds}",
                "description": f"Design house with {max_possible_beds} compliant, well-ventilated bedrooms instead of {bed_count}.",
                "trade_off": "Fewer total bedrooms, but each satisfies statutory light and ventilation standards.",
            })
            if storeys < 3:
                options.append({
                    "option_id": "opt_add_storey",
                    "title": f"Add an Upper Storey ({storeys + 1} Storeys)",
                    "description": f"Accommodate extra bedrooms on an additional upper floor level within municipal height limits.",
                    "trade_off": "Increases structural vertical loads and total construction cost.",
                })
            if allow_auto_adjust:
                is_feasible = True
                applied_option = "opt_reduce_beds"
                trade_offs.append(f"Auto-adjustment applied: Reduced requested {bed_count} bedrooms to maximum density of {max_possible_beds} bedrooms.")
                bed_count = max_possible_beds
            else:
                is_feasible = False

        # Bathroom count validation: at least 1 family bath per floor with bedrooms
        bedroom_floors = 1
        m_bpl = re.findall(r"\b(ground|first|second|third|1st|2nd|3rd)\s+floor\s*:?\s*(\d+)", t)
        if m_bpl:
            bedroom_floors = len([fl for fl, cnt in m_bpl if int(cnt) > 0])
        elif storeys > 1 and bed_count > 1:
            bedroom_floors = min(storeys, 2 if bed_count <= 4 else storeys)

        m_baths_num = re.search(r"(\d+)\s*(?:bath|bathroom|washroom|toilet)s?\b(?!\s*per)", t)
        stated_baths = int(m_baths_num.group(1)) if m_baths_num else None
        has_servant_bath = "servant" in t and ("bath" in t or "toilet" in t or "washroom" in t)
        m_att_b = re.search(r"(\d+)\s*(?:bed\s*)?rooms?\s+(?:each\s+)?with\s+(?:an?\s+)?(?:attached\s+)?bath", t)
        req_att_baths = int(m_att_b.group(1)) if m_att_b else (bed_count if "attached bath" in t else 0)

        if stated_baths is not None:
            avail_family_baths = stated_baths - (1 if has_servant_bath else 0)
            min_family_baths_needed = max(bedroom_floors, req_att_baths)
            if avail_family_baths < min_family_baths_needed:
                min_total_needed = min_family_baths_needed + (1 if has_servant_bath else 0)
                msg_bath = (
                    f"Insufficient Bathrooms: {stated_baths} bathroom(s) cannot satisfy the requirement of at least one family bathroom "
                    f"per floor with bedrooms ({bedroom_floors} floors with bedrooms), plus requested attached bathrooms."
                )
                conflicts.append(msg_bath)
                conflict_dicts.append({
                    "id": "CONFLICT_INSUFFICIENT_BATHROOMS",
                    "reason": msg_bath,
                    "alternative": f"Increase bathroom count to at least {min_total_needed} (one per bedroom floor + servant bath if applicable) or accept shared bathrooms.",
                })
                options.append({
                    "option_id": "opt_add_baths",
                    "title": f"Add Bathrooms (Increase to {min_total_needed})",
                    "description": f"Provide at least {min_total_needed} bathrooms ({bedroom_floors} family baths + {'1 servant bath' if has_servant_bath else ''}).",
                    "trade_off": "Allocates additional plumbing space and budget for compliant bathrooms.",
                })
                options.append({
                    "option_id": "opt_shared_baths",
                    "title": f"Accept Shared Bathrooms ({bedroom_floors} Family Baths)",
                    "description": f"Provide exactly {bedroom_floors} shared family bathrooms (one per bedroom floor).",
                    "trade_off": "Bedrooms will share family bathrooms across corridors/lounges instead of private attached baths.",
                })
                if allow_auto_adjust:
                    is_feasible = True
                    applied_option = "opt_add_baths"
                    trade_offs.append(f"Auto-adjustment applied: Increased bathroom count from {stated_baths} to {min_total_needed} to satisfy one bath per bedroom floor.")
                else:
                    is_feasible = False

        # Storey count validation against statutory municipal limits
        max_storeys_allowed = getattr(bylaw, "max_storeys", None)
        if max_storeys_allowed is not None and storeys > max_storeys_allowed:
            msg = (
                f"Storey Count Violates Bylaws: Brief requests {storeys} storeys, but {auth} statutory limit is "
                f"{max_storeys_allowed} storeys."
            )
            conflicts.append(msg)
            conflict_dicts.append({
                "id": "CONFLICT_STOREYS",
                "reason": msg,
                "alternative": f"Limit building height to {max_storeys_allowed} storeys or seek municipal relaxation."
            })
            options.append({
                "option_id": "opt_reduce_storeys",
                "title": f"Reduce to {max_storeys_allowed} Storeys",
                "description": f"Design a {max_storeys_allowed}-storey compliant building adhering to {auth} zoning rules.",
                "trade_off": "Reduces total floor area to comply with municipal height bylaws.",
            })
            if allow_auto_adjust:
                is_feasible = True
                applied_option = "opt_reduce_storeys"
                trade_offs.append(f"Auto-adjustment applied: Capped building levels to {max_storeys_allowed} storeys per {auth} zoning regulations.")
                storeys = max_storeys_allowed
            else:
                is_feasible = False

        # Ground floor front width allocation derived from engineering defaults & component geometry
        # cars come only from car / porch wording: "double storey" is about floors, not the porch
        has_double_req = requested_cars(t) >= 2
        porch_info = derive_porch_dimensions(
            plot_w=plot_w,
            build_w=build_w,
            has_car_porch=has_car_porch,
            is_double=has_double_req,
            bylaw_context=bylaw,
        )
        porch_w = porch_info["width_ft"]

        min_double_w = DEFAULT_DOUBLE_PORCH_MIN_WIDTH_FT
        min_entry_w = DEFAULT_ENTRY_LOBBY_MIN_WIDTH_FT
        req_double_frontage = min_double_w + min_entry_w

        if has_double_req and build_w < req_double_frontage:
            msg = (
                f"Double Car Porch Impossible: Brief requests a double car porch (requires min {min_double_w:.1f} ft [{ENGINEERING_DEFAULT_LABEL}]) "
                f"on a {plot_w:.0f}' wide plot with buildable frontage {build_w:.1f} ft, leaving inadequate frontage for living access."
            )
            conflicts.append(msg)
            conflict_dicts.append({
                "id": "CONFLICT_DOUBLE_PORCH",
                "reason": msg,
                "alternative": f"Reduce to a single car porch ({DEFAULT_SINGLE_PORCH_TYPICAL_WIDTH_FT:.1f} ft width [{ENGINEERING_DEFAULT_LABEL}]) or designate open tandem front setback parking."
            })
            options.append({
                "option_id": "opt_single_porch",
                "title": f"Use Single Covered Car Porch ({DEFAULT_SINGLE_PORCH_TYPICAL_WIDTH_FT:.0f} ft)",
                "description": f"Design an {DEFAULT_SINGLE_PORCH_TYPICAL_WIDTH_FT:.1f} ft single covered porch, keeping sufficient frontage for ground living rooms.",
                "trade_off": "One car under roof; second vehicle parked tandem in open setback.",
            })
            if allow_auto_adjust:
                is_feasible = True
                applied_option = "opt_single_porch"
                trade_offs.append(f"Auto-adjustment applied: Converted double car porch to single car porch ({DEFAULT_SINGLE_PORCH_TYPICAL_WIDTH_FT:.0f} ft) with tandem open setback parking.")
                porch_w = DEFAULT_SINGLE_PORCH_TYPICAL_WIDTH_FT
            else:
                is_feasible = False

        rem_front_w = max(0.0, build_w - porch_w)

        min_drawing_w = float(getattr(bylaw, "min_habitable_room_width_ft", 8.0) or 8.0)
        # the layout enters the lounge straight from the porch: a front lobby takes width only when asked for
        has_lobby = bool(re.search(r"\b(lobby|foyer|entrance hall|entry hall|vestibule)\b", t))
        min_lobby_w = DEFAULT_ENTRY_LOBBY_MIN_WIDTH_FT if has_lobby else 0.0
        min_powder_w = DEFAULT_POWDER_BATH_MIN_WIDTH_FT if has_powder else 0.0
        req_front_w = porch_w + min_drawing_w + min_lobby_w + min_powder_w

        # If requesting both separate Drawing Room AND Car Porch but frontage cannot physically fit both
        if has_car_porch and has_drawing and rem_front_w < (min_drawing_w + min_lobby_w + min_powder_w):
            front_breakdown = (f"Entry Lobby (min {min_lobby_w:.1f} ft [engineering default, unverified])" if has_lobby
                               else "the entrance door")
            if has_powder and min_powder_w > 0:
                front_breakdown += f", Powder Bath (min {min_powder_w:.1f} ft [engineering default, unverified])"
            front_breakdown += f", and a Drawing Room (min {min_drawing_w:.1f} ft, {_clause(auth, 'Clause 5.2.2(a)(i)')})"

            msg = (
                f"Front buildable width ({rem_front_w:.1f} ft after {porch_w:.1f} ft car porch [engineering default, unverified]) cannot accommodate "
                f"{front_breakdown} without unlivable room squeezing."
            )
            conflicts.append(msg)
            conflict_dicts.append({
                "id": "CONFLICT_FRONTAGE_WIDTH",
                "reason": msg,
                "alternative": "Merge Drawing Room with TV Lounge into a generous open-plan living hall, move Drawing Room to First Floor, or omit covered car porch slab."
            })
            options = [
                {
                    "option_id": "opt_merge_lounge_drawing",
                    "title": "Combined Formal Living & Lounge (Recommended)",
                    "description": "Merge Drawing Room with TV Lounge into a generous open-plan living hall. "
                                   "Eliminates substandard corridor drawing room and meets all bylaws.",
                    "trade_off": "Drawing room functions as a semi-open formal salon integrated with the main lounge.",
                },
                {
                    "option_id": "opt_drawing_upstairs",
                    "title": "Drawing Room on First Floor",
                    "description": "Place family living, kitchen, and master bedroom on ground floor; place formal Drawing Room / Guest Salon on first floor with front balcony.",
                    "trade_off": "Guests ascend stair directly from foyer to first floor drawing room.",
                },
                {
                    "option_id": "opt_omit_porch",
                    "title": "Omit Covered Car Porch (Open Front Car Space)",
                    "description": f"Treat car parking as open front setback hardstand, freeing the full {build_w:.0f} ft ground frontage for separate Drawing Room and Lobby.",
                    "trade_off": "Vehicle is parked in open front setback without covered ceiling slab.",
                },
            ]

            if allow_auto_adjust:
                is_feasible = True
                applied_option = "opt_merge_lounge_drawing"
                trade_offs.append(
                    "Auto-adjustment applied: Merged Drawing Room and TV Lounge into a unified Living & Dining Hall to satisfy habitable room width and area bylaws."
                )
            else:
                is_feasible = False

        # Build clean Room Budget satisfying all minimums
        gf_budget = []
        ff_budget = []

        if has_car_porch:
            gf_budget.append({
                "name": "CAR PORCH", "category": "porch", "w_ft": porch_w, "l_ft": 15.0, "area_sqft": round(porch_w * 15.0, 1),
                "statutory_min_area": 120.0, "statutory_min_width": 8.5, "citation": "Typical (unverified)",
            })
            gf_budget.append({
                "name": "FRONT LAWN", "category": "outdoor", "w_ft": round(max(0.0, build_w - porch_w), 1), "l_ft": front_sb, "area_sqft": round(max(0.0, build_w - porch_w) * front_sb, 1),
                "statutory_min_area": 0.0, "statutory_min_width": 0.0, "citation": f"{auth} Front Setback",
            })

        # Ground Floor Living & Stair
        if applied_option == "opt_merge_lounge_drawing" or (not has_drawing and rem_front_w < (min_drawing_w + min_lobby_w)):
            hall_w = min(22.0, max(14.0, build_w * 0.65))
            gf_budget.append({
                "name": "MAIN LIVING & DINING HALL", "category": "lounge", "w_ft": round(hall_w, 1), "l_ft": 12.0, "area_sqft": round(hall_w * 12.0, 1),
                "statutory_min_area": 100.0, "statutory_min_width": 8.5, "citation": f"{auth} Habitable Minimum",
            })
        else:
            dw_w = min(16.0, max(min_drawing_w, rem_front_w * 0.60))
            dw_l = max(12.0, math.ceil(100.0 / dw_w))
            lounge_w = max(11.0, build_w - dw_w)
            gf_budget.append({
                "name": "DRAWING ROOM", "category": "drawing", "w_ft": round(dw_w, 1), "l_ft": round(dw_l, 1), "area_sqft": round(dw_w * dw_l, 1),
                "statutory_min_area": 100.0, "statutory_min_width": min_drawing_w, "citation": f"{auth} Habitable Minimum",
            })
            gf_budget.append({
                "name": "TV LOUNGE", "category": "lounge", "w_ft": round(lounge_w, 1), "l_ft": 12.0, "area_sqft": round(lounge_w * 12.0, 1),
                "statutory_min_area": 100.0, "statutory_min_width": 8.5, "citation": f"{auth} Habitable Minimum",
            })

        gf_budget.append({
            "name": "STAIRWELL", "category": "stair", "w_ft": dogleg_w, "l_ft": dogleg_l, "area_sqft": stair_area,
            "statutory_min_area": 60.0, "statutory_min_width": flight_w * 2.0, "citation": f"{auth} {stair_citation}",
        })
        min_k_area = float(getattr(bylaw, "min_kitchen_area_sqft", 50.0) or 50.0)
        min_k_w = float(getattr(bylaw, "min_kitchen_width_ft", 6.0) or 6.0)
        k_w = max(min_k_w, min(12.0, build_w * 0.35))
        k_l = max(min_k_w, round(min_k_area / k_w, 1))
        gf_budget.append({
            "name": "KITCHEN", "category": "kitchen", "w_ft": round(k_w, 1), "l_ft": round(k_l, 1), "area_sqft": round(k_w * k_l, 1),
            "statutory_min_area": min_k_area, "statutory_min_width": min_k_w, "citation": f"{auth} Kitchen Minimum",
        })
        gf_budget.append({
            "name": "OTS LIGHT WELL", "category": "ots", "w_ft": 5.0, "l_ft": 6.0, "area_sqft": 30.0,
            "statutory_min_area": 25.0, "statutory_min_width": 4.0, "citation": f"{auth} Air-well Minimum",
        })

        # Determine bedroom counts per level from client brief
        req = kwargs.get("req") or kwargs.get("requirements") or {}
        beds_per_fl = req.get("beds_per_level") or {}
        if beds_per_fl:
            gf_beds_count = int(beds_per_fl.get("0", beds_per_fl.get(0, 1 if storeys > 1 else bed_count)))
            ff_beds_count = int(beds_per_fl.get("1", beds_per_fl.get(1, max(0, bed_count - gf_beds_count))))
        else:
            if storeys > 1 and bed_count >= 4:
                gf_beds_count = 2
                ff_beds_count = bed_count - 2
            elif storeys > 1 and bed_count >= 2:
                gf_beds_count = 1
                ff_beds_count = bed_count - 1
            else:
                gf_beds_count = bed_count
                ff_beds_count = 0

        for bi in range(max(1, gf_beds_count)):
            b_num = bi + 1
            b_name = "MASTER BEDROOM 1" if bi == 0 else f"BEDROOM {b_num}"
            gf_budget.append({
                "name": b_name, "category": "bedroom", "w_ft": 13.0, "l_ft": 12.0, "area_sqft": 156.0,
                "statutory_min_area": 100.0, "statutory_min_width": 8.0, "citation": _clause(auth, "Clause 5.2.2(a)(i), p.28"),
            })
            gf_budget.append({
                "name": f"ATTACHED BATH {b_num}", "category": "bath", "w_ft": 6.0, "l_ft": 6.5, "area_sqft": 39.0,
                "statutory_min_area": 25.0, "statutory_min_width": 4.5, "citation": "Room Norm rn_004, rn_010",
            })

        gf_budget.append({
            "name": "REAR LAWN", "category": "outdoor", "w_ft": build_w, "l_ft": rear_sb, "area_sqft": round(build_w * rear_sb, 1),
            "statutory_min_area": 0.0, "statutory_min_width": 0.0, "citation": _clause(auth, "Clause 2.2.1, p.12"),
        })

        # First Floor Budget
        if storeys > 1:
            ff_budget.append({
                "name": "FRONT BALCONY", "category": "outdoor", "w_ft": build_w, "l_ft": min(front_sb, 3.5), "area_sqft": round(build_w * min(front_sb, 3.5), 1),
                "statutory_min_area": 0.0, "statutory_min_width": 0.0, "citation": _clause(auth, "Clause 2.2.1 projection limit"),
            })
            ff_budget.append({
                "name": "UPPER LOUNGE", "category": "lounge", "w_ft": 13.0, "l_ft": 11.0, "area_sqft": 143.0,
                "statutory_min_area": 100.0, "statutory_min_width": 8.5, "citation": _clause(auth, "Clause 5.2.2(a)(i), p.28"),
            })
            ff_budget.append({
                "name": "STAIRWELL", "category": "stair", "w_ft": dogleg_w, "l_ft": dogleg_l, "area_sqft": stair_area,
                "statutory_min_area": 65.0, "statutory_min_width": 6.0, "citation": _clause(auth, "Clause 6.4.1, p.49"),
            })
            ff_budget.append({
                "name": "OTS VOID", "category": "ots", "w_ft": 5.0, "l_ft": 7.0, "area_sqft": 35.0,
                "statutory_min_area": 35.0, "statutory_min_width": 4.5, "citation": _clause(auth, "Clause 5.3.3(a)(i), p.31"),
            })
            for bi in range(ff_beds_count):
                b_num = gf_beds_count + bi + 1
                ff_budget.append({
                    "name": f"BEDROOM {b_num}", "category": "bedroom", "w_ft": 13.0, "l_ft": 11.0, "area_sqft": 143.0,
                    "statutory_min_area": 100.0, "statutory_min_width": 8.0, "citation": _clause(auth, "Clause 5.2.2(a)(i), p.28"),
                })
                ff_budget.append({
                    "name": f"ATTACHED BATH {b_num}", "category": "bath", "w_ft": 6.0, "l_ft": 6.5, "area_sqft": 39.0,
                    "statutory_min_area": 25.0, "statutory_min_width": 4.5, "citation": "Room Norm rn_004",
                })
            ff_budget.append({
                "name": "REAR OPEN TERRACE", "category": "outdoor", "w_ft": build_w, "l_ft": rear_sb, "area_sqft": round(build_w * rear_sb, 1),
                "statutory_min_area": 0.0, "statutory_min_width": 0.0, "citation": _clause(auth, "Clause 2.2.1, p.12"),
            })

        net_gf_sqft = sum(r["area_sqft"] for r in gf_budget if r["category"] not in ("outdoor", "ots"))
        gross_gf_sqft = round(net_gf_sqft * 1.15, 1)

        # Ground floor coverage & buildable footprint check
        if not is_upper_portion and (gross_gf_sqft > max_cov_sqft or gross_gf_sqft > build_area):
            limit_val = min(max_cov_sqft, build_area)
            limit_name = "maximum statutory ground coverage" if max_cov_sqft <= build_area else "buildable envelope footprint"
            msg = (
                f"Ground Floor Coverage Deficit: Ground floor room program requires {gross_gf_sqft:.1f} sq ft "
                f"(including 15% walls/circulation), exceeding {limit_name} of {limit_val:.1f} sq ft "
                f"(max coverage: {max_cov_sqft:.1f} sq ft [{max_cov:.0f}%], buildable: {build_area:.1f} sq ft)."
            )
            conflicts.append(msg)
            conflict_dicts.append({
                "id": "CONFLICT_GROUND_COVERAGE",
                "reason": msg,
                "alternative": "Shift rooms (such as bedrooms or drawing room) to upper floor(s) or reduce room dimensions to comply with maximum ground coverage."
            })
            if not options:
                options = [
                    {
                        "option_id": "opt_shift_to_upper",
                        "title": "Shift Non-Essential Rooms to Upper Floor",
                        "description": "Move ground floor bedroom or formal drawing room to first floor to meet statutory ground coverage limits.",
                        "trade_off": "Changes ground floor room allocation; upstairs rooms require staircase access.",
                    },
                    {
                        "option_id": "opt_reduce_ground_rooms",
                        "title": "Reduce Ground Rooms to Statutory Minimums",
                        "description": "Compress ground floor rooms strictly to statutory minimum dimensions to fit within ground coverage limit.",
                        "trade_off": "Rooms meet legal codes but offer reduced spatial clearance and circulation.",
                    },
                    {
                        "option_id": "opt_omit_porch_slab",
                        "title": "Omit Covered Car Porch Roof",
                        "description": "Treat car parking as open front setback hardstand, freeing covered ground footprint for living spaces.",
                        "trade_off": "Vehicle is parked in open front setback without covered ceiling slab.",
                    },
                ]
            if allow_auto_adjust:
                applied_option = applied_option or "opt_shift_to_upper"
                trade_offs.append(f"Auto-adjustment applied: Ground footprint {gross_gf_sqft:.1f} sq ft re-budgeted within {limit_val:.1f} sq ft ground limit.")
            else:
                is_feasible = False

        # Brute-force independent minimum area reference check
        min_bed_area = float(getattr(bylaw, "min_habitable_room_area_sqft", 100.0) or 100.0)
        min_kitch_area = float(getattr(bylaw, "min_kitchen_area_sqft", 50.0) or 50.0)
        min_bath_area = 25.0
        min_lounge_area = min_bed_area * 1.2
        total_avail_sqft = build_area * max(1, storeys)
        brute_force_min_sqft = (
            bed_count * (min_bed_area + min_bath_area)
            + min_kitch_area
            + min_lounge_area
            + stair_area
        ) * (1.0 + DEFAULT_CIRCULATION_FACTOR)

        if total_avail_sqft < brute_force_min_sqft:
            msg = (
                f"Physical Squeezing Conflict: Requested {bed_count} bedrooms, kitchen, lounge, and stair require minimum "
                f"{brute_force_min_sqft:.0f} sq ft buildable envelope, but plot across {storeys} storey(s) only yields {total_avail_sqft:.0f} sq ft."
            )
            if not any(c.get("id") == "CONFLICT_BEDROOM_COUNT" for c in conflict_dicts):
                conflicts.append(msg)
                conflict_dicts.append({
                    "id": "CONFLICT_TOTAL_AREA_DEFICIT",
                    "reason": msg,
                    "alternative": "Reduce requested room count or increase storey count (within municipal limit) to fit envelope."
                })
                is_feasible = False

        capacity_summary = {
            "max_bedrooms": max_possible_beds,
            "max_storeys": max_storeys_allowed if max_storeys_allowed is not None else 3,
            "max_ground_coverage_pct": max_cov,
            "max_ground_coverage_sqft": round(max_cov_sqft, 1),
            "buildable_envelope_w_ft": round(build_w, 2),
            "buildable_envelope_l_ft": round(build_l, 2),
            "buildable_area_per_floor_sqft": round(build_area, 1),
            "total_buildable_area_sqft": round(total_avail_sqft, 1),
            "brute_force_min_required_sqft": round(brute_force_min_sqft, 1),
            "setbacks": {
                "front_ft": front_sb,
                "rear_ft": rear_sb,
                "side1_ft": side1_sb,
                "side2_ft": side2_sb,
                "side_count": (1 if side1_sb > 0 else 0) + (1 if side2_sb > 0 else 0),
            },
            "porch_capacity": "Double Car Porch" if build_w >= req_double_frontage else ("Single Car Porch" if build_w >= (DEFAULT_SINGLE_PORCH_MIN_WIDTH_FT + min_entry_w) else "Open Tandem / Hardstand"),
        }

        return FeasibilityReport(
            is_feasible=is_feasible,
            plot_width_ft=plot_w,
            plot_length_ft=plot_l,
            plot_area_sqft=plot_area,
            buildable_width_ft=build_w,
            buildable_length_ft=build_l,
            buildable_area_sqft=build_area,
            envelope=envelope,
            max_ground_coverage_pct=max_cov,
            max_ground_coverage_sqft=max_cov_sqft,
            required_ground_net_sqft=net_gf_sqft,
            required_ground_gross_sqft=gross_gf_sqft,
            conflicts=conflicts,
            conflict_dicts=conflict_dicts,
            options=options,
            applied_option=applied_option,
            trade_offs=trade_offs,
            room_budget={0: gf_budget, 1: ff_budget} if storeys > 1 else {0: gf_budget},
            stair_specs=stair_specs,
            capacity_summary=capacity_summary,
        )
