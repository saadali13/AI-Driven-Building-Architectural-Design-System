"""
generation/front_design.py - the street front of the house: gate, wicket gate, two-tone walls with one accent
colour, landscaping and balcony treatment, in 5 variations per style.

The house geometry (faces, openings, porch, terraces) always comes from the checked floor plan
(generation.plan_elevation.build_front_view). A front variation only chooses how that geometry is finished:
colours, the gate and wicket gate in the boundary wall, planting and paving in front of the house, and whether a
first-floor front terrace is drawn open or recessed (covered by the roof slab carried over it, between cheek walls).

Colours are design choices (not rules); nothing here is a bylaw number.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from generation.style_recipes import STYLE_RECIPES

GATE_TYPES = {
    "horizontal_slat": "Sliding gate with horizontal slats",
    "solid_panel": "Flush metal panel gate with a light slot",
    "perforated": "Perforated metal sheet gate",
    "vertical_bar": "Vertical square-bar gate",
    "spear_iron": "Wrought-iron bars with spear finials",
    "panel_iron": "Solid lower panel with iron bars above",
    "arched_iron": "Arched-top iron gate with scrollwork",
    "timber_arched": "Arched timber plank gate with iron straps",
    "timber_panel": "Framed timber panel gate with brass studs",
    "jaali_metal": "Metal gate with a jaali (lattice) panel",
    "ornamental_cast": "Ornamental cast gate with gold scrollwork",
}

# gate types per style family: [signature, alternative]
_FAMILY_GATES = {
    "modern": ["horizontal_slat", "solid_panel"],
    "industrial": ["perforated", "vertical_bar"],
    "spanish": ["arched_iron", "timber_arched"],
    "classical": ["spear_iron", "panel_iron"],
    "traditional": ["timber_panel", "jaali_metal"],
}

# alternative accent colours per family (door + gate + boundary coping share one)
_FAMILY_ACCENTS = {
    "modern": [("Teak", "#8B5A2B"), ("Charcoal", "#27272A"), ("Bronze", "#6B4F2A")],
    "industrial": [("Black steel", "#111827"), ("Rust", "#9A3412"), ("Graphite", "#374151")],
    "spanish": [("Terracotta", "#B4532A"), ("Forest green", "#2F4F3A"), ("Navy", "#1E3A5F")],
    "classical": [("Black", "#111827"), ("Hunter green", "#1F3D2B"), ("Burgundy", "#6B1F2A")],
    "traditional": [("Sheesham", "#5B3A1A"), ("Kashi blue", "#1E40AF"), ("Deep red", "#7F1D1D")],
}

# a darker / lighter partner tone for the two-tone front, per family
_FAMILY_DARK_TONE = {
    "modern": "#3F4650",
    "industrial": "#3B3B3B",
    "spanish": "#C9A36B",
    "classical": "#8C8579",
    "traditional": "#8B5A2B",
}


@dataclass
class Landscaping:
    trees: int = 1                 # trees in the front lawn / beside the gate
    hedge: bool = True             # clipped hedge showing over the boundary wall
    paving: str = "pavers"         # driveway apron: "pavers", "stone", "plain"
    planters: bool = False         # planters on the boundary wall pillars


@dataclass
class FrontVariation:
    id: str                        # v1..v5
    label: str
    description: str
    wall_base: str                 # ground-floor wall colour
    wall_upper: str                # upper-floor wall colour (two-tone: differs from the base)
    accent: str                    # one accent shared by the main door, gate and boundary coping / pillars
    accent_name: str
    gate_type: str
    wicket_gate: bool = True       # pedestrian door beside the car gate
    balcony: str = "open"          # "open" | "recessed"
    landscaping: Landscaping = field(default_factory=Landscaping)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["gate_label"] = GATE_TYPES.get(self.gate_type, self.gate_type)
        return d


def _family(recipe_key: str) -> str:
    rec = STYLE_RECIPES[recipe_key]
    if "industrial" in recipe_key:
        return "industrial"
    return rec.style if rec.style in _FAMILY_GATES else "modern"


def _hex(c: str) -> List[int]:
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def _mix(c1: str, c2: str, t: float) -> str:
    a, b = _hex(c1), _hex(c2)
    t = max(0.0, min(1.0, t))
    return "#" + "".join(f"{int(round(a[i] + (b[i] - a[i]) * t)):02x}" for i in range(3))


def _lum(c: str) -> float:
    r, g, b = _hex(c)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def _distinct(base: str, other: str, partner: str, min_diff: float = 0.09) -> str:
    """A second tone that reads as clearly different from base (two-tone front): `other` if it already does,
    else the closest mix towards `partner`, else towards a light cream (dark houses) or slate (light houses)."""
    if abs(_lum(base) - _lum(other)) >= min_diff:
        return other
    targets = ("#F1EADB", partner) if _lum(base) < 0.35 else (partner, "#F1EADB" if _lum(base) < 0.5 else "#4B5563")
    for target in targets:          # a dark base gets a lighter partner, never a darker one
        for t in (0.25, 0.4, 0.55, 0.7, 0.85):
            c = _mix(base, target, t)
            if abs(_lum(base) - _lum(c)) >= min_diff:
                return c
    return "#F1EADB" if _lum(base) < 0.5 else "#4B5563"


def _accent_ok(accent: str, walls: List[str]) -> str:
    """The accent must stand out from both wall tones (door/gate read against the wall)."""
    if all(abs(_lum(accent) - _lum(w)) >= 0.18 for w in walls):
        return accent
    darker = _mix(accent, "#111111", 0.55)
    return darker if all(abs(_lum(darker) - _lum(w)) >= 0.18 for w in walls) else "#1F2937"


def variations(recipe_key: str) -> List[FrontVariation]:
    """The 5 front variations of one style. v1 is the style's signature front."""
    if recipe_key not in STYLE_RECIPES:
        raise KeyError(f"unknown style: {recipe_key}")
    rec = STYLE_RECIPES[recipe_key]
    fam = _family(recipe_key)
    pal = rec.colour_palette
    base = pal.get("wall_base", "#FFFFFF")
    upper = _distinct(base, pal.get("wall_upper", base), pal.get("wall_accent", _FAMILY_DARK_TONE[fam]))
    sig_accent = pal.get("gate_color") or pal.get("wall_accent", "#1F2937")
    dark = _FAMILY_DARK_TONE[fam]
    v2_base = _distinct(base, _mix(dark, base, 0.15), dark)
    v3_upper = _distinct(base, _mix(dark, upper, 0.1), dark)
    if recipe_key == "modern_minimal_white":     # every version stays white: only the second tone changes, softly
        v2_base, v3_upper = "#C9C5BC", "#DEDBD4"
        base, upper = "#FFFFFF", _distinct("#FFFFFF", "#E4E2DC", dark)
    g_sig, g_alt = _FAMILY_GATES[fam]
    alt_accents = _FAMILY_ACCENTS[fam]

    out = [
        FrontVariation("v1", "Signature", f"{rec.name} as designed: {GATE_TYPES[g_sig].lower()} with a wicket gate.",
                       base, upper, _accent_ok(sig_accent, [base, upper]), "Signature", g_sig,
                       landscaping=Landscaping(trees=1, hedge=True, paving="pavers")),
        FrontVariation("v2", "Dark ground floor", "Ground floor in the darker tone, upper floor light; the accent ties "
                       "door, gate and boundary together.",
                       v2_base, base, _accent_ok(alt_accents[0][1], [v2_base, base]),
                       alt_accents[0][0], g_sig, landscaping=Landscaping(trees=1, hedge=True, paving="stone")),
        FrontVariation("v3", "Dark upper floor", "Light ground floor under a darker upper floor.",
                       base, v3_upper, _accent_ok(alt_accents[1][1], [base, v3_upper]),
                       alt_accents[1][0], g_alt, landscaping=Landscaping(trees=2, hedge=True, paving="pavers")),
        FrontVariation("v4", "Alternative gate", f"{GATE_TYPES[g_alt]}, a different accent and planters on the gate "
                       "pillars.",
                       upper, base, _accent_ok(alt_accents[2][1], [upper, base]), alt_accents[2][0], g_alt,
                       landscaping=Landscaping(trees=1, hedge=False, paving="stone", planters=True)),
        FrontVariation("v5", "Recessed balcony", "Signature colours with the first-floor front terrace recessed "
                       "under the roof slab between cheek walls, and fuller planting.",
                       base, upper, _accent_ok(sig_accent, [base, upper]), "Signature", g_sig, balcony="recessed",
                       landscaping=Landscaping(trees=2, hedge=True, paving="pavers", planters=True)),
    ]
    own = {"modern_minimal_white": [("One white frame", "One deep white frame round all upper floors, shaded wall behind, thin black window frames."),
                                    ("White slabs", "Each floor ends in a thin white slab; one tall white wall holds them."),
                                    ("White fins", "Thin white fins beside deep openings."),
                                    ("Folded roof", "A white roof slab that turns down on one side; planters on the gate pillars."),
                                    ("Stacked frames", "A white frame for every floor, one of them pushed aside, with fuller planting.")],
           "classical_pakistani_classic": [("Signature", "Columned portico under a pediment, balusters, corner stones and a spear gate."),
                                           ("Small portico, dark ground floor", "A narrower portico at one side; the ground floor in a darker stone colour."),
                                           ("Wide portico", "Three columns, arches with keystones over the large windows, darker upper floor."),
                                           ("Small portico, iron gate", "A narrower portico, another accent colour and planters on the gate pillars."),
                                           ("Columns in pairs", "Columns in pairs at both ends of the portico, and fuller planting.")]}.get(recipe_key)
    for v, (label, text) in zip(out, own or []):
        v.label, v.description = label, text
    return out


def get_variation(recipe_key: str, variation_id: Optional[str] = None, balcony: Optional[str] = None) -> FrontVariation:
    vs = variations(recipe_key)
    v = next((x for x in vs if x.id == (variation_id or "v1")), vs[0])
    if balcony in ("open", "recessed"):
        v = FrontVariation(**{**asdict(v), "landscaping": v.landscaping, "balcony": balcony})
    return v


def catalog(recipe_keys: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Every style with its 5 variations, for the "I want this type" picker."""
    out = []
    for key in (recipe_keys or list(STYLE_RECIPES)):
        rec = STYLE_RECIPES[key]
        out.append({"recipe_key": key, "name": rec.name, "family": _family(key), "description": rec.description,
                    "variations": [v.to_dict() for v in variations(key)]})
    return out


def front_choice_key(recipe_key: str, variation_id: str, balcony: Optional[str] = None) -> str:
    return f"{recipe_key}__{variation_id}" + (f"__{balcony}" if balcony else "")
