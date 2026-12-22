"""
Typed Data Structures for Statutory Bylaw Compliance & Citations
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class Citation:
    """Exact legal provenance for any numeric regulation value."""
    authority: str
    clause: str
    page: int
    document: str
    source_file: str
    quote: str
    status: str
    parameter: str = ""
    rule_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "authority": self.authority,
            "clause": self.clause,
            "page": self.page,
            "document": self.document,
            "source_file": self.source_file,
            "quote": self.quote,
            "status": self.status,
            "parameter": self.parameter,
        }

    def summary_line(self) -> str:
        param = f"{self.parameter}: " if self.parameter else ""
        rid = f"[{self.rule_id} " if self.rule_id else "["
        return f"{rid}{self.authority} Clause {self.clause}, p.{self.page}] {param}\"{self.quote}\" ({self.status})"


@dataclass
class BylawRule:
    """A resolved parameter value with full citation."""
    parameter: str
    value: float
    value_unit: str
    citation: Citation
    condition: str = ""
    unverified: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "parameter": self.parameter,
            "value": self.value,
            "value_unit": self.value_unit,
            "condition": self.condition,
            "unverified": self.unverified,
            "citation": self.citation.to_dict(),
        }


@dataclass
class BylawContext:
    """
    Binding context resolved deterministically from official regulations.
    Passed to the ArchiScript generator, 2D Geometry Engine, Quality Gate,
    3D Massing Extruder, and Blueprint Presentation.
    """
    authority: str
    city: str
    plot_marla: float
    plot_width_ft: float
    plot_length_ft: float
    storeys: int = 1
    
    # Statutory setbacks
    front_setback_ft: float = 0.0
    rear_setback_ft: float = 0.0
    side_setback_ft: float = 0.0
    side1_setback_ft: float = 0.0
    side2_setback_ft: float = 0.0
    side_count: int = 0
    is_corner: bool = False
    
    # Statutory zoning limits
    max_ground_coverage_pct: float = 70.0
    max_far: Optional[float] = None
    max_height_ft: Optional[float] = None
    max_storeys: Optional[int] = None
    
    # Minimum architectural space standards
    min_habitable_room_area_sqft: float = 100.0
    min_habitable_room_width_ft: float = 8.0
    min_kitchen_area_sqft: float = 50.0
    min_kitchen_width_ft: float = 6.0
    min_air_well_area_sqft: float = 50.0
    min_air_well_width_ft: float = 6.0
    min_bath_wc_opening_sqft: float = 2.0
    min_clear_ceiling_height_ft: float = 9.5
    
    # Single source of truth vertical profile
    section_profile: Optional[Any] = None
    
    # Metadata and provenance
    source_quality: str = "primary"  # "primary" (from rules_table) or "secondary" (fallback)
    bracket_label: str = ""
    is_standard_size: bool = True
    authority_assumed: bool = False
    area_sqft: float = 0.0
    sqyd: float = 0.0
    rules: Dict[str, BylawRule] = field(default_factory=dict)
    citations: List[Citation] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    advisory_notes: List[str] = field(default_factory=list)
    assumptions: List[str] = field(default_factory=list)

    def __post_init__(self):
        if self.section_profile is None:
            from generation.engineering_defaults import get_building_section_profile
            self.section_profile = get_building_section_profile(self)


    def get_citation_block(self) -> str:
        """Formats an executive summary of applied statutory clauses for CAD sheets."""
        lines = [
            f"=== STATUTORY COMPLIANCE & BYLAW PROVENANCE ({self.authority} — {self.city}) ===",
            f"Plot Classification: {self.plot_marla:.1f} Marla ({self.plot_width_ft:.1f} x {self.plot_length_ft:.1f} ft)",
            f"Mandatory Setbacks: Front {self.front_setback_ft:.1f} ft | Rear {self.rear_setback_ft:.1f} ft | Side {self.side_setback_ft:.1f} ft",
            f"Max Ground Coverage: {self.max_ground_coverage_pct:.1f}% | Min Clear Height: {self.min_clear_ceiling_height_ft:.1f} ft",
            "Referenced Bylaw Clauses:"
        ]
        for c in self.citations[:8]:
            lines.append(f"  • {c.summary_line()}")
        for w in self.warnings:
            if "nearest band used, not an exact rule" in w:
                lines.append(f"  • [ADVISORY] {w}")
        if self.source_quality == "secondary":
            lines.append("  [NOTE] Sourced from secondary regional guidance. Formal municipal verification advised.")
        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "authority": self.authority,
            "city": self.city,
            "plot_marla": self.plot_marla,
            "plot_width_ft": self.plot_width_ft,
            "plot_length_ft": self.plot_length_ft,
            "storeys": self.storeys,
            "front_setback_ft": self.front_setback_ft,
            "rear_setback_ft": self.rear_setback_ft,
            "side_setback_ft": self.side_setback_ft,
            "max_ground_coverage_pct": self.max_ground_coverage_pct,
            "max_far": self.max_far,
            "max_height_ft": self.max_height_ft,
            "max_storeys": self.max_storeys,
            "min_habitable_room_area_sqft": self.min_habitable_room_area_sqft,
            "min_habitable_room_width_ft": self.min_habitable_room_width_ft,
            "min_kitchen_area_sqft": self.min_kitchen_area_sqft,
            "min_kitchen_width_ft": self.min_kitchen_width_ft,
            "min_air_well_area_sqft": self.min_air_well_area_sqft,
            "min_air_well_width_ft": self.min_air_well_width_ft,
            "min_clear_ceiling_height_ft": self.min_clear_ceiling_height_ft,
            "source_quality": self.source_quality,
            "citations": [c.to_dict() for c in self.citations],
            "conflicts": self.conflicts,
            "warnings": self.warnings,
            "advisory_notes": self.advisory_notes,
            "assumptions": self.assumptions,
        }


def get_bylaw_context(*args, **kwargs):
    from generation.rag.hybrid_rag import get_bylaw_context as _gbc
    return _gbc(*args, **kwargs)

