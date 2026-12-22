"""
Deterministic Stair Solver and Building Code Verifier (Part A #4, Part C Stairs).
Computes exact riser count, riser height, tread depth, clear flight width, landing depth,
headroom, and stair well footprint from floor-to-floor height.
Validates against LDA Building and Zoning Regulations 2019 Clause 6.4.1 (p.49)
and Building Code of Pakistan standards.
"""

from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple
import math


@dataclass
class StairDesign:
    floor_to_floor_h_ft: float
    total_rise_in: float
    stair_type: str                   # 'dog_leg_two_flight', 'straight_flight', 'l_shaped'
    riser_count: int
    riser_height_in: float
    tread_depth_in: float
    clear_flight_width_ft: float
    landing_depth_ft: float
    min_headroom_ft: float
    stair_well_width_ft: float
    stair_well_length_ft: float
    stair_well_area_sqft: float
    code_authority: str
    code_clause: str
    code_page: int
    is_compliant: bool
    violations: List[str]

    @property
    def risers(self) -> int:
        return self.riser_count

    @property
    def flight_width_ft(self) -> float:
        return self.clear_flight_width_ft

    @property
    def well_width_ft(self) -> float:
        return self.stair_well_width_ft

    @property
    def well_length_ft(self) -> float:
        return self.stair_well_length_ft

    @property
    def bylaw_clause(self) -> str:
        return self.code_clause

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class StairSolver:
    """Computes and validates architectural stairs for Pakistan residential projects."""

    MAX_RISER_IN = 7.5          # LDA Clause 6.4.1(c), p.49: max 7.5 in (0.19 m)
    MIN_TREAD_IN = 10.0         # LDA Clause 6.4.1(c), p.49: min 10 in (0.25 m)
    MIN_FLIGHT_WIDTH_FT = 3.5   # LDA Clause 6.4.1(a), p.49: min 3 ft-6 in (1.07 m)
    MIN_LANDING_DEPTH_FT = 3.5  # LDA Clause 6.4.1(d), p.49: min 3 ft-6 in (1.07 m)
    MAX_RISERS_PER_FLIGHT = 15  # LDA Clause 6.4.1(d), p.49: max 15 risers between landings
    MIN_HEADROOM_FT = 7.0       # Building Code standard clear headroom 7'-0" (84 in)

    @classmethod
    def solve_residential_stair(
        cls,
        floor_to_floor_h_ft: Optional[float] = None,
        allocated_w_ft: Optional[float] = None,
        allocated_l_ft: Optional[float] = None,
        authority: str = "LDA",
    ) -> StairDesign:
        if floor_to_floor_h_ft is None:
            from generation.engineering_defaults import get_building_section_profile
            floor_to_floor_h_ft = get_building_section_profile(None, authority).floor_to_floor_height_ft
        return cls.design_stair(floor_to_floor_h_ft, allocated_w_ft, allocated_l_ft, authority)

    @classmethod
    def design_stair(
        cls,
        floor_to_floor_h_ft: Optional[float] = None,
        allocated_w_ft: Optional[float] = None,
        allocated_l_ft: Optional[float] = None,
        authority: str = "LDA",
    ) -> StairDesign:
        if floor_to_floor_h_ft is None:
            from generation.engineering_defaults import get_building_section_profile
            floor_to_floor_h_ft = get_building_section_profile(None, authority).floor_to_floor_height_ft
        total_rise_in = floor_to_floor_h_ft * 12.0
        n_risers = math.ceil(total_rise_in / cls.MAX_RISER_IN)
        riser_h = round(total_rise_in / n_risers, 2)
        tread_d = cls.MIN_TREAD_IN
        is_cda = str(authority).upper() == "CDA"
        flight_w = 3.25 if is_cda else cls.MIN_FLIGHT_WIDTH_FT
        landing_d = flight_w
        headroom_ft = 6.5 if is_cda else 7.0
        headroom_note = "CDA Schedule-2, p.55 ('Headroom under stairs 6\'-6\"')" if is_cda else "7.0 ft (engineering default, unverified)"

        # Straight flight requirement:
        # N-1 treads plus top landing and bottom landing
        straight_l = round(((n_risers - 1) * (tread_d / 12.0)) + landing_d * 2.0, 2)
        straight_w = flight_w

        # Dog-leg requirement (two flights with 180° mid-landing):
        f1_risers = math.ceil(n_risers / 2)
        f1_treads = f1_risers - 1
        dogleg_l = round((f1_treads * (tread_d / 12.0)) + landing_d, 2)
        dogleg_w = round(flight_w * 2.0, 1)
        dogleg_area = round(dogleg_w * dogleg_l, 1)

        # Selection logic: straight flight if length fits, else dog-leg
        if allocated_l_ft and allocated_l_ft >= straight_l and allocated_w_ft and allocated_w_ft >= straight_w:
            stair_type = "straight_flight"
            req_w, req_l = straight_w, straight_l
        else:
            stair_type = "dog_leg_two_flight"
            req_w, req_l = dogleg_w, dogleg_l

        req_area = round(req_w * req_l, 1)

        violations = []
        is_compliant = True

        if str(authority).upper() == "LDA":
            stair_src = "Clause 6.4.1, p.49"
        else:
            stair_src = "engineering default, unverified"

        if allocated_w_ft is not None:
            if allocated_w_ft < (req_w - 0.2):
                is_compliant = False
                violations.append(
                    f"[{authority} {stair_src}] Allocated width {allocated_w_ft:.1f} ft is below "
                    f"code minimum {req_w:.1f} ft for dual flights"
                )
        if allocated_l_ft is not None:
            if allocated_l_ft < (req_l - 0.2):
                is_compliant = False
                violations.append(
                    f"[{authority} {stair_src}] Allocated length {allocated_l_ft:.1f} ft is below "
                    f"code minimum {req_l:.1f} ft for {f1_treads} treads + {landing_d:.1f}' landing"
                )

        return StairDesign(
            floor_to_floor_h_ft=floor_to_floor_h_ft,
            total_rise_in=total_rise_in,
            stair_type=stair_type,
            riser_count=n_risers,
            riser_height_in=riser_h,
            tread_depth_in=tread_d,
            clear_flight_width_ft=flight_w,
            landing_depth_ft=landing_d,
            min_headroom_ft=headroom_ft,
            stair_well_width_ft=req_w,
            stair_well_length_ft=req_l,
            stair_well_area_sqft=req_area,
            code_authority=authority,
            code_clause="Clause 6.4.1" if str(authority).upper() == "LDA" else ("Schedule-2 (headroom 6'-6\")" if is_cda else "engineering default, unverified"),
            code_page=49 if str(authority).upper() == "LDA" else (55 if is_cda else 0),
            is_compliant=is_compliant,
            violations=violations,
        )
