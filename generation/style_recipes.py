"""
generation/style_recipes.py: Authoritative Architectural Style Recipes for Facade Design.
========================================================================================
Defines 14 distinct style recipes across 4 core architectural styles:
- Modern 1-5: box_frame, stone_wood_contemporary, minimal_white, brick_steel_industrial, tropical_modern
- Spanish 1-5: mission, revival_villa, mediterranean, hacienda, andalusian
- Classical 1-5: neoclassical, pakistani_classic, colonial, georgian, palladian
- Traditional 1-5: jaali_courtyard, mughal, brick_vernacular, haveli, multani_kashi

Each recipe specifies:
- composition rules (symmetry/asymmetry, solid-to-glass ratio)
- frames (which openings get projecting frames and depth)
- cladding zones (material + placement rule)
- opening shapes (rect / arched / cusped)
- window frame thickness and colour
- railings (glass / iron / balustrade / jaali / timber)
- projections (sunshades, cantilever slabs, canopies with tiles)
- parapet/roof treatment (concealed / tiled_canopy / cornice / chhatri / sloped_tile)
- columns (none / square / tuscan / round)
- colour palette
- lighting accents
- signature elements (identifying features)

Rules depend strictly on the building's front geometry (openings, floors, porch, balcony),
never on plot size.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Tuple


@dataclass
class CompositionRules:
    symmetry: str  # 'symmetric', 'asymmetric', 'balanced_asymmetric'
    solid_to_glass_ratio: float  # typically 0.50 - 0.82


@dataclass
class FrameRule:
    target_openings: str  # 'all', 'upper_openings', 'main_window', 'none'
    depth_ft: float
    thickness_ft: float
    color: str
    material: str = "plaster"


@dataclass
class CladdingZoneRule:
    zone_id: str
    material: str  # 'stone', 'timber', 'brick', 'marble', 'stucco', 'travertine'
    location: str  # 'beside_entrance', 'corner_quoins', 'accent_wall', 'all_facade', 'horizontal_bands'
    width_ratio: float  # fraction of front building width
    color: str


@dataclass
class WindowFrameRule:
    thickness_ft: float
    color: str
    mullion_pattern: str  # 'minimal', 'single_cross', 'industrial_grid', 'georgian_multipanel'


@dataclass
class RailingRule:
    type: str  # 'glass', 'iron', 'balustrade', 'jaali', 'timber'
    height_ft: float
    color: str
    material: str


@dataclass
class ProjectionRule:
    has_cantilever_slab: bool
    slab_projection_ft: float
    has_sunshades: bool
    sunshade_depth_ft: float
    has_canopy_tiles: bool = False
    has_planter_boxes: bool = False
    planter_projection_ft: float = 0.0


@dataclass
class ParapetRoofRule:
    type: str  # 'concealed', 'tiled_canopy', 'cornice', 'chhatri', 'sloped_tile'
    height_ft: float
    color: str
    material: str
    dentil_cornice: bool = False
    has_chhatri: bool = False
    tile_color: Optional[str] = None


@dataclass
class ColumnRule:
    type: str  # 'none', 'square', 'tuscan', 'round'
    width_ft: float
    color: str
    material: str
    is_double_height: bool = False
    has_fluting: bool = False
    has_capital: bool = False


@dataclass
class StyleRecipe:
    style: str  # 'modern', 'spanish', 'classical', 'traditional'
    sub_style: str  # e.g. 'box_frame', 'mission', etc.
    name: str
    description: str
    composition: CompositionRules
    frames: FrameRule
    cladding_zones: List[CladdingZoneRule]
    opening_shape: str  # 'rect', 'arched', 'cusped'
    window_frame: WindowFrameRule
    railings: RailingRule
    projections: ProjectionRule
    parapet_roof: ParapetRoofRule
    columns: ColumnRule
    colour_palette: Dict[str, str]
    lighting_accents: List[str]
    signature_elements: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "style": self.style,
            "sub_style": self.sub_style,
            "name": self.name,
            "description": self.description,
            "composition": {
                "symmetry": self.composition.symmetry,
                "solid_to_glass_ratio": self.composition.solid_to_glass_ratio,
            },
            "frames": {
                "target_openings": self.frames.target_openings,
                "depth_ft": self.frames.depth_ft,
                "thickness_ft": self.frames.thickness_ft,
                "color": self.frames.color,
                "material": self.frames.material,
            },
            "cladding_zones": [
                {
                    "zone_id": z.zone_id,
                    "material": z.material,
                    "location": z.location,
                    "width_ratio": z.width_ratio,
                    "color": z.color,
                }
                for z in self.cladding_zones
            ],
            "opening_shape": self.opening_shape,
            "window_frame": {
                "thickness_ft": self.window_frame.thickness_ft,
                "color": self.window_frame.color,
                "mullion_pattern": self.window_frame.mullion_pattern,
            },
            "railings": {
                "type": self.railings.type,
                "height_ft": self.railings.height_ft,
                "color": self.railings.color,
                "material": self.railings.material,
            },
            "projections": {
                "has_cantilever_slab": self.projections.has_cantilever_slab,
                "slab_projection_ft": self.projections.slab_projection_ft,
                "has_sunshades": self.projections.has_sunshades,
                "sunshade_depth_ft": self.projections.sunshade_depth_ft,
                "has_canopy_tiles": self.projections.has_canopy_tiles,
                "has_planter_boxes": self.projections.has_planter_boxes,
                "planter_projection_ft": self.projections.planter_projection_ft,
            },
            "parapet_roof": {
                "type": self.parapet_roof.type,
                "height_ft": self.parapet_roof.height_ft,
                "color": self.parapet_roof.color,
                "material": self.parapet_roof.material,
                "dentil_cornice": self.parapet_roof.dentil_cornice,
                "has_chhatri": self.parapet_roof.has_chhatri,
                "tile_color": self.parapet_roof.tile_color,
            },
            "columns": {
                "type": self.columns.type,
                "width_ft": self.columns.width_ft,
                "color": self.columns.color,
                "material": self.columns.material,
                "is_double_height": self.columns.is_double_height,
                "has_fluting": self.columns.has_fluting,
                "has_capital": self.columns.has_capital,
            },
            "colour_palette": self.colour_palette,
            "lighting_accents": self.lighting_accents,
            "signature_elements": self.signature_elements,
        }


# =============================================================================
# THE 14 CANONICAL STYLE RECIPES
# =============================================================================

STYLE_RECIPES: Dict[str, StyleRecipe] = {
    # -------------------------------------------------------------------------
    # 1. MODERN: BOX-FRAME
    # -------------------------------------------------------------------------
    "modern_box_frame": StyleRecipe(
        style="modern",
        sub_style="box_frame",
        name="Modern Box-Frame",
        description="Bold geometric volumetric cantilever box frames with frameless glass and deep reveals.",
        composition=CompositionRules(symmetry="asymmetric", solid_to_glass_ratio=0.55),
        frames=FrameRule(
            target_openings="upper_openings",
            depth_ft=1.5,
            thickness_ft=0.5,
            color="#1E293B",
            material="metal",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="charcoal_accent_panel",
                material="stone",
                location="beside_entrance",
                width_ratio=0.25,
                color="#334155",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.15, color="#0F172A", mullion_pattern="minimal"),
        railings=RailingRule(type="glass", height_ft=3.25, color="#BAE6FD", material="glass"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.5,
            has_sunshades=True,
            sunshade_depth_ft=1.2,
        ),
        parapet_roof=ParapetRoofRule(type="concealed", height_ft=3.0, color="#1E293B", material="metal"),
        columns=ColumnRule(type="none", width_ft=0.0, color="#0F172A", material="metal"),
        colour_palette={
            "wall_base": "#FFFFFF",
            "wall_upper": "#F8FAFC",
            "wall_accent": "#1E293B",
            "slab_color": "#E2E8F0",
            "frame_color": "#0F172A",
            "glass_color": "#BAE6FD",
            "wood_accent": "#B45309",
            "stone_accent": "#64748B",
            "gate_color": "#1E293B",
            "plinth_color": "#94A3B8",
            "roof_color": "#1E293B",
        },
        lighting_accents=["linear_cove_glow", "warm_recessed_downlights"],
        signature_elements=[
            "projecting_box_frame",
            "floating_cantilever_slab",
            "frameless_glass_railing",
            "monolithic_coping",
        ],
    ),

    # -------------------------------------------------------------------------
    # 2. MODERN: STONE & WOOD CONTEMPORARY
    # -------------------------------------------------------------------------
    "modern_stone_wood_contemporary": StyleRecipe(
        style="modern",
        sub_style="stone_wood_contemporary",
        name="Modern Stone & Wood Contemporary",
        description="Warm contemporary residential facade combining natural split stone ashlar with vertical teak louvers.",
        composition=CompositionRules(symmetry="balanced_asymmetric", solid_to_glass_ratio=0.60),
        frames=FrameRule(
            target_openings="upper_openings",
            depth_ft=1.2,
            thickness_ft=0.4,
            color="#78716C",
            material="stone",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="natural_stone_band",
                material="stone",
                location="beside_entrance",
                width_ratio=0.28,
                color="#78716C",
            ),
            CladdingZoneRule(
                zone_id="vertical_timber_louvers",
                material="timber",
                location="accent_wall",
                width_ratio=0.22,
                color="#92400E",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.18, color="#292524", mullion_pattern="minimal"),
        railings=RailingRule(type="glass", height_ft=3.25, color="#BFDBFE", material="glass"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.2,
            has_sunshades=True,
            sunshade_depth_ft=1.5,
        ),
        parapet_roof=ParapetRoofRule(type="concealed", height_ft=3.0, color="#44403C", material="metal"),
        columns=ColumnRule(type="square", width_ft=1.2, color="#78716C", material="stone"),
        colour_palette={
            "wall_base": "#F5F5F4",
            "wall_upper": "#E7E5E4",
            "wall_accent": "#78716C",
            "slab_color": "#D6D3D1",
            "frame_color": "#292524",
            "glass_color": "#BFDBFE",
            "wood_accent": "#92400E",
            "stone_accent": "#78716C",
            "gate_color": "#292524",
            "plinth_color": "#57534E",
            "roof_color": "#44403C",
        },
        lighting_accents=["vertical_timber_grazers", "stone_wall_washers"],
        signature_elements=[
            "stone_cladding_band",
            "vertical_timber_louvers",
            "timber_soffit_canopy",
            "bronze_glass_railing",
        ],
    ),

    # -------------------------------------------------------------------------
    # 3. MODERN: MINIMAL WHITE
    # -------------------------------------------------------------------------
    "modern_minimal_white": StyleRecipe(
        style="modern",
        sub_style="minimal_white",
        name="Modern Minimal White",
        description="Sculptural purity of monolithic white planes, recessed shadow gaps, and full-height glass apertures.",
        composition=CompositionRules(symmetry="asymmetric", solid_to_glass_ratio=0.50),
        frames=FrameRule(
            target_openings="none",
            depth_ft=0.0,
            thickness_ft=0.0,
            color="#FFFFFF",
            material="plaster",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="white_microcement",
                material="stucco",
                location="all_facade",
                width_ratio=1.0,
                color="#FFFFFF",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.10, color="#0F172A", mullion_pattern="minimal"),
        railings=RailingRule(type="glass", height_ft=3.25, color="#CFFAFE", material="glass"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.0,
            has_sunshades=False,
            sunshade_depth_ft=0.0,
        ),
        parapet_roof=ParapetRoofRule(type="concealed", height_ft=3.0, color="#F8FAFC", material="plaster"),
        columns=ColumnRule(type="none", width_ft=0.0, color="#0F172A", material="metal"),
        colour_palette={
            "wall_base": "#FFFFFF",
            "wall_upper": "#FFFFFF",
            "wall_accent": "#F1F5F9",
            "slab_color": "#FFFFFF",
            "frame_color": "#0F172A",
            "glass_color": "#CFFAFE",
            "wood_accent": "#D1D5DB",
            "stone_accent": "#F1F5F9",
            "gate_color": "#0F172A",
            "plinth_color": "#E2E8F0",
            "roof_color": "#F8FAFC",
        },
        lighting_accents=["linear_shadow_gap_recesses", "concealed_under_slab_led"],
        signature_elements=[
            "monolithic_white_envelope",
            "frameless_glass_balustrade",
            "slimline_black_frames",
            "shadow_gap_reveals",
        ],
    ),

    # -------------------------------------------------------------------------
    # 4. MODERN: BRICK & STEEL INDUSTRIAL
    # -------------------------------------------------------------------------
    "modern_brick_and_steel_industrial": StyleRecipe(
        style="modern",
        sub_style="brick_and_steel_industrial",
        name="Modern Brick & Steel Industrial",
        description="Raw industrial architectural language with exposed red clay brickwork, black steel I-beams, and multi-pane grid glazing.",
        composition=CompositionRules(symmetry="asymmetric", solid_to_glass_ratio=0.65),
        frames=FrameRule(
            target_openings="all",
            depth_ft=0.75,
            thickness_ft=0.35,
            color="#111827",
            material="metal",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="exposed_brickwork",
                material="brick",
                location="all_facade",
                width_ratio=1.0,
                color="#991B1B",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.20, color="#111827", mullion_pattern="industrial_grid"),
        railings=RailingRule(type="iron", height_ft=3.25, color="#111827", material="metal"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.4,
            has_sunshades=True,
            sunshade_depth_ft=1.0,
        ),
        parapet_roof=ParapetRoofRule(type="concealed", height_ft=3.0, color="#1F2937", material="metal"),
        columns=ColumnRule(type="square", width_ft=1.0, color="#111827", material="metal"),
        colour_palette={
            "wall_base": "#991B1B",
            "wall_upper": "#7F1D1D",
            "wall_accent": "#111827",
            "slab_color": "#1F2937",
            "frame_color": "#111827",
            "glass_color": "#E0F2FE",
            "wood_accent": "#78350F",
            "stone_accent": "#374151",
            "gate_color": "#111827",
            "plinth_color": "#374151",
            "roof_color": "#1F2937",
        },
        lighting_accents=["industrial_gooseneck_sconces", "bulkhead_cage_lights"],
        signature_elements=[
            "exposed_brick_facade",
            "steel_i_beam_lintels",
            "industrial_multipanel_windows",
            "steel_rod_railing",
        ],
    ),

    # -------------------------------------------------------------------------
    # 5. MODERN: TROPICAL MODERN
    # -------------------------------------------------------------------------
    "modern_tropical_modern": StyleRecipe(
        style="modern",
        sub_style="tropical_modern",
        name="Modern Tropical Modern",
        description="Deep eaves, timber slat screens, integrated lush cantilever planter boxes, and indoor-outdoor porosity.",
        composition=CompositionRules(symmetry="asymmetric", solid_to_glass_ratio=0.58),
        frames=FrameRule(
            target_openings="upper_openings",
            depth_ft=1.8,
            thickness_ft=0.45,
            color="#B45309",
            material="timber",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="teak_screen_band",
                material="timber",
                location="accent_wall",
                width_ratio=0.30,
                color="#B45309",
            ),
            CladdingZoneRule(
                zone_id="basalt_stone_plinth",
                material="stone",
                location="beside_entrance",
                width_ratio=0.25,
                color="#334155",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.16, color="#1E293B", mullion_pattern="minimal"),
        railings=RailingRule(type="timber", height_ft=3.25, color="#B45309", material="timber"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=3.2,
            has_sunshades=True,
            sunshade_depth_ft=2.0,
            has_planter_boxes=True,
            planter_projection_ft=1.8,
        ),
        parapet_roof=ParapetRoofRule(type="sloped_tile", height_ft=3.5, color="#78350F", material="timber"),
        columns=ColumnRule(type="square", width_ft=1.0, color="#B45309", material="timber"),
        colour_palette={
            "wall_base": "#FAF5FF",
            "wall_upper": "#F3E8FF",
            "wall_accent": "#B45309",
            "slab_color": "#78350F",
            "frame_color": "#1E293B",
            "glass_color": "#BAE6FD",
            "wood_accent": "#B45309",
            "stone_accent": "#334155",
            "gate_color": "#1E293B",
            "plinth_color": "#334155",
            "roof_color": "#78350F",
        },
        lighting_accents=["warm_soffit_downlights", "foliage_uplighters"],
        signature_elements=[
            "deep_cantilever_overhangs",
            "integrated_planter_boxes",
            "vertical_teak_screens",
            "timber_soffit_fascia",
        ],
    ),

    # -------------------------------------------------------------------------
    # 6. SPANISH: MISSION
    # -------------------------------------------------------------------------
    "spanish_mission": StyleRecipe(
        style="spanish",
        sub_style="mission",
        name="Spanish Mission",
        description="Classic mission revival with semicircular arched colonnade, terracotta S-tile parapet eaves, and wrought-iron juliet grilles.",
        composition=CompositionRules(symmetry="asymmetric", solid_to_glass_ratio=0.74),
        frames=FrameRule(
            target_openings="all",
            depth_ft=0.8,
            thickness_ft=0.4,
            color="#D97706",
            material="stucco",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="sand_stucco",
                material="stucco",
                location="all_facade",
                width_ratio=1.0,
                color="#FEF3C7",
            ),
        ],
        opening_shape="arched",
        window_frame=WindowFrameRule(thickness_ft=0.20, color="#78350F", mullion_pattern="single_cross"),
        railings=RailingRule(type="iron", height_ft=3.25, color="#1C1917", material="metal"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.0,
            has_sunshades=False,
            sunshade_depth_ft=0.0,
            has_canopy_tiles=True,
        ),
        parapet_roof=ParapetRoofRule(
            type="tiled_canopy",
            height_ft=3.2,
            color="#C2410C",
            material="terracotta",
            tile_color="#C2410C",
        ),
        columns=ColumnRule(type="round", width_ft=1.3, color="#FEF3C7", material="stucco", has_capital=True),
        colour_palette={
            "wall_base": "#FEF3C7",
            "wall_upper": "#FDE68A",
            "wall_accent": "#C2410C",
            "slab_color": "#D97706",
            "frame_color": "#78350F",
            "glass_color": "#93C5FD",
            "wood_accent": "#78350F",
            "stone_accent": "#D97706",
            "gate_color": "#1C1917",
            "plinth_color": "#B45309",
            "roof_color": "#C2410C",
        },
        lighting_accents=["wrought_iron_carriage_lanterns"],
        signature_elements=[
            "semicircular_arched_loggia",
            "terracotta_mission_eaves",
            "wrought_iron_curved_grille",
            "round_stucco_columns",
        ],
    ),

    # -------------------------------------------------------------------------
    # 7. SPANISH: REVIVAL VILLA
    # -------------------------------------------------------------------------
    "spanish_revival_villa": StyleRecipe(
        style="spanish",
        sub_style="revival_villa",
        name="Spanish Revival Villa",
        description="Aristocratic Spanish villa with rusticated corner quoins, carved corbels under cantilever balconies, and clay barrel tile roofline.",
        composition=CompositionRules(symmetry="balanced_asymmetric", solid_to_glass_ratio=0.72),
        frames=FrameRule(
            target_openings="all",
            depth_ft=0.9,
            thickness_ft=0.45,
            color="#B45309",
            material="stone",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="corner_stone_quoins",
                material="stone",
                location="corner_quoins",
                width_ratio=0.15,
                color="#D97706",
            ),
        ],
        opening_shape="arched",
        window_frame=WindowFrameRule(thickness_ft=0.22, color="#451A03", mullion_pattern="single_cross"),
        railings=RailingRule(type="iron", height_ft=3.25, color="#1C1917", material="metal"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.5,
            has_sunshades=False,
            sunshade_depth_ft=0.0,
            has_canopy_tiles=True,
        ),
        parapet_roof=ParapetRoofRule(
            type="sloped_tile",
            height_ft=3.5,
            color="#B45309",
            material="terracotta",
            tile_color="#B45309",
        ),
        columns=ColumnRule(type="round", width_ft=1.4, color="#F59E0B", material="stone", has_capital=True),
        colour_palette={
            "wall_base": "#FEF9C3",
            "wall_upper": "#FEF08A",
            "wall_accent": "#D97706",
            "slab_color": "#B45309",
            "frame_color": "#451A03",
            "glass_color": "#93C5FD",
            "wood_accent": "#78350F",
            "stone_accent": "#D97706",
            "gate_color": "#1C1917",
            "plinth_color": "#92400E",
            "roof_color": "#B45309",
        },
        lighting_accents=["bracketed_bronze_lanterns", "uplit_corbel_frieze"],
        signature_elements=[
            "rusticated_corner_quoins",
            "carved_stone_corbels",
            "arched_colonnade_loggia",
            "barrel_tile_roof",
        ],
    ),

    # -------------------------------------------------------------------------
    # 8. SPANISH: MEDITERRANEAN
    # -------------------------------------------------------------------------
    "spanish_mediterranean": StyleRecipe(
        style="spanish",
        sub_style="mediterranean",
        name="Spanish Mediterranean",
        description="Breezy Mediterranean estate with timber rafter pergolas, louvred shutters, and warm off-white render.",
        composition=CompositionRules(symmetry="balanced_asymmetric", solid_to_glass_ratio=0.68),
        frames=FrameRule(
            target_openings="all",
            depth_ft=0.6,
            thickness_ft=0.35,
            color="#0369A1",
            material="timber",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="travertine_plinth",
                material="travertine",
                location="beside_entrance",
                width_ratio=0.25,
                color="#D6D3D1",
            ),
        ],
        opening_shape="arched",
        window_frame=WindowFrameRule(thickness_ft=0.18, color="#78350F", mullion_pattern="minimal"),
        railings=RailingRule(type="iron", height_ft=3.25, color="#1E293B", material="metal"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.6,
            has_sunshades=True,
            sunshade_depth_ft=1.8,
            has_canopy_tiles=True,
        ),
        parapet_roof=ParapetRoofRule(
            type="tiled_canopy",
            height_ft=3.0,
            color="#C2410C",
            material="terracotta",
            tile_color="#C2410C",
        ),
        columns=ColumnRule(type="round", width_ft=1.2, color="#FFFBEB", material="stucco", has_capital=True),
        colour_palette={
            "wall_base": "#FFFBEB",
            "wall_upper": "#FEF3C7",
            "wall_accent": "#0369A1",
            "slab_color": "#E2E8F0",
            "frame_color": "#78350F",
            "glass_color": "#BAE6FD",
            "wood_accent": "#92400E",
            "stone_accent": "#D6D3D1",
            "gate_color": "#1E293B",
            "plinth_color": "#A8A29E",
            "roof_color": "#C2410C",
        },
        lighting_accents=["ceramic_wall_sconces"],
        signature_elements=[
            "timber_rafter_pergola",
            "timber_louvred_shutters",
            "roman_tile_eaves_coping",
            "tapered_round_columns",
        ],
    ),

    # -------------------------------------------------------------------------
    # 9. CLASSICAL: NEOCLASSICAL
    # -------------------------------------------------------------------------
    "classical_neoclassical": StyleRecipe(
        style="classical",
        sub_style="neoclassical",
        name="Classical Neoclassical",
        description="Formal bilateral symmetry, fluted Tuscan columns, denticulated cornice, pedimented portico, and stone urn balusters.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.75),
        frames=FrameRule(
            target_openings="all",
            depth_ft=0.75,
            thickness_ft=0.45,
            color="#94A3B8",
            material="stone",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="ashlar_ground_rustication",
                material="stone",
                location="all_facade",
                width_ratio=1.0,
                color="#E2E8F0",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.22, color="#1E293B", mullion_pattern="georgian_multipanel"),
        railings=RailingRule(type="balustrade", height_ft=3.25, color="#CBD5E1", material="stone"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=3.0,
            has_sunshades=False,
            sunshade_depth_ft=0.0,
        ),
        parapet_roof=ParapetRoofRule(
            type="cornice",
            height_ft=3.8,
            color="#94A3B8",
            material="stone",
            dentil_cornice=True,
        ),
        columns=ColumnRule(
            type="tuscan",
            width_ft=1.6,
            color="#CBD5E1",
            material="stone",
            has_fluting=True,
            has_capital=True,
        ),
        colour_palette={
            "wall_base": "#E2E8F0",
            "wall_upper": "#F8FAFC",
            "wall_accent": "#94A3B8",
            "slab_color": "#CBD5E1",
            "frame_color": "#1E293B",
            "glass_color": "#93C5FD",
            "wood_accent": "#475569",
            "stone_accent": "#CBD5E1",
            "gate_color": "#0F172A",
            "plinth_color": "#64748B",
            "roof_color": "#94A3B8",
        },
        lighting_accents=["up_lit_column_pedestals", "cornice_grazing_floodlights"],
        signature_elements=[
            "fluted_tuscan_columns",
            "dentil_cornice",
            "stone_baluster_railing",
            "pediment_portico",
        ],
    ),

    # -------------------------------------------------------------------------
    # 10. CLASSICAL: PAKISTANI CLASSIC
    # -------------------------------------------------------------------------
    "classical_pakistani_classic": StyleRecipe(
        style="classical",
        sub_style="pakistani_classic",
        name="Classical Pakistani Classic",
        description="Monumental double-height porch columns, heavy plaster gola mouldings, concrete urn balustrades, and grand stepped parapet crowns.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.76),
        frames=FrameRule(
            target_openings="all",
            depth_ft=0.85,
            thickness_ft=0.50,
            color="#FFFFFF",
            material="plaster",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="rockwall_finish_facade",
                material="stucco",
                location="all_facade",
                width_ratio=1.0,
                color="#F5F5DC",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.25, color="#374151", mullion_pattern="georgian_multipanel"),
        railings=RailingRule(type="balustrade", height_ft=3.25, color="#E5E0D8", material="stone"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=3.5,
            has_sunshades=False,
            sunshade_depth_ft=0.0,
        ),
        parapet_roof=ParapetRoofRule(
            type="cornice",
            height_ft=4.2,
            color="#DCD5C9",
            material="plaster",
            dentil_cornice=True,
        ),
        columns=ColumnRule(
            type="tuscan",
            width_ft=2.0,
            color="#E5E0D8",
            material="stone",
            is_double_height=True,
            has_fluting=True,
            has_capital=True,
        ),
        colour_palette={
            "wall_base": "#F5F5DC",
            "wall_upper": "#EFE9DF",
            "wall_accent": "#FFFFFF",
            "slab_color": "#DCD5C9",
            "frame_color": "#374151",
            "glass_color": "#93C5FD",
            "wood_accent": "#78350F",
            "stone_accent": "#DCD5C9",
            "gate_color": "#111827",
            "plinth_color": "#9CA3AF",
            "roof_color": "#DCD5C9",
        },
        lighting_accents=["pedestal_column_spotlights", "crown_cornice_illumination"],
        signature_elements=[
            "double_height_fluted_columns",
            "moulded_plaster_architrave",
            "stone_baluster_railing",
            "stepped_parapet_crown",
        ],
    ),

    # -------------------------------------------------------------------------
    # 11. CLASSICAL: COLONIAL
    # -------------------------------------------------------------------------
    "classical_colonial": StyleRecipe(
        style="classical",
        sub_style="colonial",
        name="Classical Colonial",
        description="Wrap-around colonial veranda with square panelled columns, horizontal entablature bands, and Chippendale cross-brace railings.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.70),
        frames=FrameRule(
            target_openings="all",
            depth_ft=0.6,
            thickness_ft=0.35,
            color="#1E3A8A",
            material="timber",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="colonial_smooth_stucco",
                material="stucco",
                location="all_facade",
                width_ratio=1.0,
                color="#FFFFFF",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.20, color="#0F172A", mullion_pattern="georgian_multipanel"),
        railings=RailingRule(type="balustrade", height_ft=3.25, color="#FFFFFF", material="timber"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=3.0,
            has_sunshades=True,
            sunshade_depth_ft=1.4,
        ),
        parapet_roof=ParapetRoofRule(
            type="cornice",
            height_ft=3.2,
            color="#E2E8F0",
            material="plaster",
            dentil_cornice=False,
        ),
        columns=ColumnRule(type="square", width_ft=1.4, color="#FFFFFF", material="timber", has_capital=True),
        colour_palette={
            "wall_base": "#FFFFFF",
            "wall_upper": "#F8FAFC",
            "wall_accent": "#1E3A8A",
            "slab_color": "#E2E8F0",
            "frame_color": "#0F172A",
            "glass_color": "#BAE6FD",
            "wood_accent": "#FFFFFF",
            "stone_accent": "#E2E8F0",
            "gate_color": "#0F172A",
            "plinth_color": "#64748B",
            "roof_color": "#334155",
        },
        lighting_accents=["colonial_pendant_lanterns"],
        signature_elements=[
            "square_panelled_columns",
            "colonial_cross_brace_railing",
            "colonial_entablature",
            "timber_louvred_shutters",
        ],
    ),

    # -------------------------------------------------------------------------
    # 12. TRADITIONAL: JAALI COURTYARD
    # -------------------------------------------------------------------------
    "traditional_jaali_courtyard": StyleRecipe(
        style="traditional",
        sub_style="jaali_courtyard",
        name="Traditional Jaali Courtyard",
        description="Perforated geometric stone jaali screens, bracketed stone chhajja sunshades, travertine ashlar bands, and stepped coping crowns.",
        composition=CompositionRules(symmetry="balanced_asymmetric", solid_to_glass_ratio=0.78),
        frames=FrameRule(
            target_openings="all",
            depth_ft=1.2,
            thickness_ft=0.45,
            color="#D97706",
            material="stone",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="travertine_ashlar_bands",
                material="travertine",
                location="horizontal_bands",
                width_ratio=1.0,
                color="#FDE68A",
            ),
            CladdingZoneRule(
                zone_id="geometric_jaali_screen",
                material="stone",
                location="accent_wall",
                width_ratio=0.35,
                color="#B45309",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.20, color="#78350F", mullion_pattern="minimal"),
        railings=RailingRule(type="jaali", height_ft=3.25, color="#D97706", material="stone"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.8,
            has_sunshades=True,
            sunshade_depth_ft=2.2,
        ),
        parapet_roof=ParapetRoofRule(
            type="chhatri",
            height_ft=3.8,
            color="#D97706",
            material="stone",
            has_chhatri=False,
        ),
        columns=ColumnRule(type="square", width_ft=1.4, color="#B45309", material="stone", has_capital=True),
        colour_palette={
            "wall_base": "#FFFBEB",
            "wall_upper": "#FEF3C7",
            "wall_accent": "#D97706",
            "slab_color": "#FDE68A",
            "frame_color": "#78350F",
            "glass_color": "#BAE6FD",
            "wood_accent": "#B45309",
            "stone_accent": "#D97706",
            "gate_color": "#78350F",
            "plinth_color": "#B45309",
            "roof_color": "#92400E",
        },
        lighting_accents=["jaali_backlit_night_glow", "bracket_uplighters"],
        signature_elements=[
            "geometric_jaali_screen",
            "bracketed_chhajja",
            "travertine_ashlar_band",
            "stepped_coping_crown",
        ],
    ),

    # -------------------------------------------------------------------------
    # 13. TRADITIONAL: MUGHAL
    # -------------------------------------------------------------------------
    "traditional_mughal": StyleRecipe(
        style="traditional",
        sub_style="mughal",
        name="Traditional Mughal",
        description="Imperial Mughal architecture featuring multi-foil cusped arches, rooftop domed chhatri pavilions, red sandstone facing, and white marble trim.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.80),
        frames=FrameRule(
            target_openings="all",
            depth_ft=1.0,
            thickness_ft=0.5,
            color="#FFFFFF",
            material="marble",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="red_sandstone_facing",
                material="stone",
                location="all_facade",
                width_ratio=1.0,
                color="#991B1B",
            ),
            CladdingZoneRule(
                zone_id="white_marble_inlay",
                material="marble",
                location="beside_entrance",
                width_ratio=0.30,
                color="#FFFFFF",
            ),
        ],
        opening_shape="cusped",
        window_frame=WindowFrameRule(thickness_ft=0.22, color="#450A0A", mullion_pattern="minimal"),
        railings=RailingRule(type="jaali", height_ft=3.25, color="#FEF3C7", material="marble"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=3.0,
            has_sunshades=True,
            sunshade_depth_ft=2.4,
        ),
        parapet_roof=ParapetRoofRule(
            type="chhatri",
            height_ft=4.5,
            color="#991B1B",
            material="stone",
            has_chhatri=True,
        ),
        columns=ColumnRule(type="round", width_ft=1.5, color="#FFFFFF", material="marble", has_fluting=True, has_capital=True),
        colour_palette={
            "wall_base": "#991B1B",
            "wall_upper": "#7F1D1D",
            "wall_accent": "#FFFFFF",
            "slab_color": "#B91C1C",
            "frame_color": "#450A0A",
            "glass_color": "#BAE6FD",
            "wood_accent": "#78350F",
            "stone_accent": "#FFFFFF",
            "gate_color": "#450A0A",
            "plinth_color": "#450A0A",
            "roof_color": "#991B1B",
        },
        lighting_accents=["chhatri_dome_illumination", "niche_cove_washers"],
        signature_elements=[
            "cusped_multifoil_arches",
            "rooftop_chhatri_pavilion",
            "stone_chhajja_brackets",
            "white_marble_inlay",
        ],
    ),

    # -------------------------------------------------------------------------
    # 14. TRADITIONAL: BRICK VERNACULAR
    # -------------------------------------------------------------------------
    "traditional_brick_vernacular": StyleRecipe(
        style="traditional",
        sub_style="brick_vernacular",
        name="Traditional Brick Vernacular",
        description="Local Pakistani kiln-fired brick masonry, hit-and-miss jali lattice bonds, heavy timber lintel beams, and sloped vernacular tile eaves.",
        composition=CompositionRules(symmetry="asymmetric", solid_to_glass_ratio=0.72),
        frames=FrameRule(
            target_openings="all",
            depth_ft=0.8,
            thickness_ft=0.4,
            color="#78350F",
            material="timber",
        ),
        cladding_zones=[
            CladdingZoneRule(
                zone_id="vernacular_brick_facing",
                material="brick",
                location="all_facade",
                width_ratio=1.0,
                color="#B45309",
            ),
            CladdingZoneRule(
                zone_id="brick_jali_lattice",
                material="brick",
                location="accent_wall",
                width_ratio=0.25,
                color="#78350F",
            ),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.22, color="#78350F", mullion_pattern="minimal"),
        railings=RailingRule(type="iron", height_ft=3.25, color="#292524", material="metal"),
        projections=ProjectionRule(
            has_cantilever_slab=True,
            slab_projection_ft=2.4,
            has_sunshades=True,
            sunshade_depth_ft=1.8,
            has_canopy_tiles=True,
        ),
        parapet_roof=ParapetRoofRule(
            type="sloped_tile",
            height_ft=3.2,
            color="#B45309",
            material="terracotta",
            tile_color="#B45309",
        ),
        columns=ColumnRule(type="square", width_ft=1.4, color="#B45309", material="brick", has_capital=True),
        colour_palette={
            "wall_base": "#B45309",
            "wall_upper": "#92400E",
            "wall_accent": "#78350F",
            "slab_color": "#451A03",
            "frame_color": "#78350F",
            "glass_color": "#E0F2FE",
            "wood_accent": "#92400E",
            "stone_accent": "#78350F",
            "gate_color": "#292524",
            "plinth_color": "#451A03",
            "roof_color": "#B45309",
        },
        lighting_accents=["copper_cowl_wall_lights"],
        signature_elements=[
            "exposed_brick_jali_lattice",
            "vernacular_sloped_tile_eaves",
            "timber_beam_lintel",
            "corbelled_brick_piers",
        ],
    ),
    # ---- added sub-styles (4th and 5th of each family) -------------------------------------
    "spanish_hacienda": StyleRecipe(
        style="spanish",
        sub_style="hacienda",
        name="Spanish Hacienda",
        description="Earthy ochre hacienda with exposed timber beams, deep-set arched openings, timber balcony rails and square timber posts.",
        composition=CompositionRules(symmetry="balanced_asymmetric", solid_to_glass_ratio=0.74),
        frames=FrameRule(target_openings="upper_openings", depth_ft=0.8, thickness_ft=0.45, color="#7C4A1E", material="timber"),
        cladding_zones=[
            CladdingZoneRule(zone_id="rubble_base", material="stone", location="beside_entrance", width_ratio=0.30, color="#B8A07E"),
        ],
        opening_shape="arched",
        window_frame=WindowFrameRule(thickness_ft=0.22, color="#5B3A1A", mullion_pattern="single_cross"),
        railings=RailingRule(type="timber", height_ft=3.25, color="#7C4A1E", material="timber"),
        projections=ProjectionRule(has_cantilever_slab=False, slab_projection_ft=0.0, has_sunshades=False,
                                   sunshade_depth_ft=0.0, has_canopy_tiles=True),
        parapet_roof=ParapetRoofRule(type="tiled_canopy", height_ft=3.0, color="#9A3412", material="terracotta",
                                     tile_color="#9A3412"),
        columns=ColumnRule(type="square", width_ft=1.25, color="#7C4A1E", material="timber"),
        colour_palette={"wall_base": "#E9C894", "wall_upper": "#EFD3A6", "wall_accent": "#7C4A1E",
                        "slab_color": "#D6C3A3", "frame_color": "#5B3A1A", "glass_color": "#C7D8E6",
                        "wood_accent": "#7C4A1E", "stone_accent": "#B8A07E", "gate_color": "#3F2A14",
                        "plinth_color": "#A08A6A", "roof_color": "#9A3412"},
        lighting_accents=["wrought_iron_lanterns"],
        signature_elements=["exposed_timber_vigas", "timber_balcony_rails", "square_timber_posts", "barrel_tile_eaves"],
    ),
    "spanish_andalusian": StyleRecipe(
        style="spanish",
        sub_style="andalusian",
        name="Spanish Andalusian",
        description="Whitewashed Andalusian house with cobalt azulejo tile bands, black iron window grilles and a low tiled eave.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.72),
        frames=FrameRule(target_openings="none", depth_ft=0.0, thickness_ft=0.0, color="#FFFFFF"),
        cladding_zones=[
            CladdingZoneRule(zone_id="azulejo_bands", material="stucco", location="horizontal_bands", width_ratio=1.0, color="#1D4ED8"),
        ],
        opening_shape="arched",
        window_frame=WindowFrameRule(thickness_ft=0.16, color="#111827", mullion_pattern="georgian_multipanel"),
        railings=RailingRule(type="iron", height_ft=3.25, color="#111827", material="wrought_iron"),
        projections=ProjectionRule(has_cantilever_slab=False, slab_projection_ft=0.0, has_sunshades=False,
                                   sunshade_depth_ft=0.0, has_canopy_tiles=False, has_planter_boxes=True,
                                   planter_projection_ft=0.8),
        parapet_roof=ParapetRoofRule(type="sloped_tile", height_ft=2.5, color="#B45309", material="terracotta",
                                     tile_color="#B45309"),
        columns=ColumnRule(type="round", width_ft=1.0, color="#FFFFFF", material="stucco"),
        colour_palette={"wall_base": "#FFFFFF", "wall_upper": "#FAFAF9", "wall_accent": "#1D4ED8",
                        "slab_color": "#E5E7EB", "frame_color": "#111827", "glass_color": "#BFDBFE",
                        "wood_accent": "#78350F", "stone_accent": "#E7E5E4", "gate_color": "#111827",
                        "plinth_color": "#1D4ED8", "roof_color": "#B45309"},
        lighting_accents=["iron_wall_lanterns"],
        signature_elements=["azulejo_tile_bands", "iron_window_grilles", "whitewash", "flower_planters"],
    ),
    "classical_georgian": StyleRecipe(
        style="classical",
        sub_style="georgian",
        name="Classical Georgian",
        description="Symmetric red-brick Georgian front with white stone quoins, small-pane sash windows and a white dentil cornice.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.70),
        frames=FrameRule(target_openings="all", depth_ft=0.35, thickness_ft=0.3, color="#F8FAFC", material="stone"),
        cladding_zones=[
            CladdingZoneRule(zone_id="brick_body", material="brick", location="all_facade", width_ratio=1.0, color="#9F3A2A"),
            CladdingZoneRule(zone_id="white_quoins", material="stone", location="corner_quoins", width_ratio=0.05, color="#F8FAFC"),
        ],
        opening_shape="rect",
        window_frame=WindowFrameRule(thickness_ft=0.16, color="#F8FAFC", mullion_pattern="georgian_multipanel"),
        railings=RailingRule(type="iron", height_ft=3.25, color="#111827", material="metal"),
        projections=ProjectionRule(has_cantilever_slab=False, slab_projection_ft=0.0, has_sunshades=False,
                                   sunshade_depth_ft=0.0),
        parapet_roof=ParapetRoofRule(type="cornice", height_ft=3.0, color="#F8FAFC", material="stone", dentil_cornice=True),
        columns=ColumnRule(type="square", width_ft=1.25, color="#F8FAFC", material="stone", has_capital=True),
        colour_palette={"wall_base": "#9F3A2A", "wall_upper": "#9F3A2A", "wall_accent": "#F8FAFC",
                        "slab_color": "#F1F5F9", "frame_color": "#1F2937", "glass_color": "#CBD5E1",
                        "wood_accent": "#1F2937", "stone_accent": "#F8FAFC", "gate_color": "#111827",
                        "plinth_color": "#57534E", "roof_color": "#334155"},
        lighting_accents=["carriage_lamps"],
        signature_elements=["red_brick_body", "white_stone_quoins", "sash_windows", "dentil_cornice"],
    ),
    "classical_palladian": StyleRecipe(
        style="classical",
        sub_style="palladian",
        name="Classical Palladian",
        description="Cream stone Palladian villa: arched openings, double-height tuscan columns at the entrance, balustraded terraces and a heavy cornice.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.66),
        frames=FrameRule(target_openings="all", depth_ft=0.5, thickness_ft=0.4, color="#E7DCC3", material="stone"),
        cladding_zones=[
            CladdingZoneRule(zone_id="ashlar", material="stone", location="all_facade", width_ratio=1.0, color="#EFE6D0"),
            CladdingZoneRule(zone_id="string_course", material="stone", location="horizontal_bands", width_ratio=1.0, color="#D9CBA8"),
        ],
        opening_shape="arched",
        window_frame=WindowFrameRule(thickness_ft=0.2, color="#78716C", mullion_pattern="georgian_multipanel"),
        railings=RailingRule(type="balustrade", height_ft=3.5, color="#EFE6D0", material="stone"),
        projections=ProjectionRule(has_cantilever_slab=False, slab_projection_ft=0.0, has_sunshades=False,
                                   sunshade_depth_ft=0.0),
        parapet_roof=ParapetRoofRule(type="cornice", height_ft=3.5, color="#D9CBA8", material="stone", dentil_cornice=True),
        columns=ColumnRule(type="tuscan", width_ft=1.6, color="#F5EEDC", material="stone", is_double_height=True,
                           has_fluting=True, has_capital=True),
        colour_palette={"wall_base": "#EFE6D0", "wall_upper": "#F3ECDA", "wall_accent": "#D9CBA8",
                        "slab_color": "#E7DCC3", "frame_color": "#57534E", "glass_color": "#D1DCE5",
                        "wood_accent": "#57534E", "stone_accent": "#D9CBA8", "gate_color": "#292524",
                        "plinth_color": "#A8A29E", "roof_color": "#78716C"},
        lighting_accents=["column_uplights"],
        signature_elements=["double_height_portico", "stone_balustrades", "arched_windows", "heavy_cornice"],
    ),
    "traditional_haveli": StyleRecipe(
        style="traditional",
        sub_style="haveli",
        name="Traditional Lahori Haveli",
        description="Walled-city haveli front: small red brick, carved timber jharokha frames around cusped openings, timber balcony screens and a brick cornice.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.78),
        frames=FrameRule(target_openings="upper_openings", depth_ft=1.0, thickness_ft=0.5, color="#5B3A1A", material="timber"),
        cladding_zones=[
            CladdingZoneRule(zone_id="nanak_shahi_brick", material="brick", location="all_facade", width_ratio=1.0, color="#A0522D"),
        ],
        opening_shape="cusped",
        window_frame=WindowFrameRule(thickness_ft=0.24, color="#5B3A1A", mullion_pattern="single_cross"),
        railings=RailingRule(type="timber", height_ft=3.25, color="#5B3A1A", material="timber"),
        projections=ProjectionRule(has_cantilever_slab=False, slab_projection_ft=0.0, has_sunshades=True,
                                   sunshade_depth_ft=1.5),
        parapet_roof=ParapetRoofRule(type="cornice", height_ft=3.0, color="#7C2D12", material="brick", dentil_cornice=True),
        columns=ColumnRule(type="round", width_ft=1.1, color="#5B3A1A", material="timber", has_capital=True),
        colour_palette={"wall_base": "#A0522D", "wall_upper": "#A65A35", "wall_accent": "#5B3A1A",
                        "slab_color": "#C9A27E", "frame_color": "#5B3A1A", "glass_color": "#D6C7A8",
                        "wood_accent": "#5B3A1A", "stone_accent": "#C9A27E", "gate_color": "#3F2A14",
                        "plinth_color": "#7C2D12", "roof_color": "#7C2D12"},
        lighting_accents=["brass_lanterns"],
        signature_elements=["timber_jharokha", "nanak_shahi_brick", "cusped_arches", "carved_timber_screens"],
    ),
    "traditional_multani_kashi": StyleRecipe(
        style="traditional",
        sub_style="multani_kashi",
        name="Traditional Multani Kashi",
        description="White lime-plaster front with Multani blue kashi tile bands, cusped arches, jaali parapets and small domed chhatris.",
        composition=CompositionRules(symmetry="symmetric", solid_to_glass_ratio=0.74),
        frames=FrameRule(target_openings="all", depth_ft=0.45, thickness_ft=0.35, color="#1E40AF", material="tile"),
        cladding_zones=[
            CladdingZoneRule(zone_id="kashi_bands", material="stucco", location="horizontal_bands", width_ratio=1.0, color="#1E40AF"),
            CladdingZoneRule(zone_id="kashi_panel", material="stucco", location="beside_entrance", width_ratio=0.18, color="#38BDF8"),
        ],
        opening_shape="cusped",
        window_frame=WindowFrameRule(thickness_ft=0.18, color="#1E3A8A", mullion_pattern="minimal"),
        railings=RailingRule(type="jaali", height_ft=3.25, color="#F8FAFC", material="lime_plaster"),
        projections=ProjectionRule(has_cantilever_slab=False, slab_projection_ft=0.0, has_sunshades=False,
                                   sunshade_depth_ft=0.0),
        parapet_roof=ParapetRoofRule(type="chhatri", height_ft=3.0, color="#F8FAFC", material="lime_plaster",
                                     has_chhatri=True),
        columns=ColumnRule(type="round", width_ft=1.1, color="#F8FAFC", material="lime_plaster", has_capital=True),
        colour_palette={"wall_base": "#F8FAFC", "wall_upper": "#FFFFFF", "wall_accent": "#1E40AF",
                        "slab_color": "#E2E8F0", "frame_color": "#1E3A8A", "glass_color": "#BAE6FD",
                        "wood_accent": "#78350F", "stone_accent": "#E2E8F0", "gate_color": "#1E3A8A",
                        "plinth_color": "#1E40AF", "roof_color": "#1E40AF"},
        lighting_accents=["blue_glass_lanterns"],
        signature_elements=["kashi_tile_bands", "cusped_arches", "jaali_parapet", "chhatris"],
    ),
}


DEFAULT_SUB_STYLES: Dict[str, str] = {
    "modern": "box_frame",
    "spanish": "mission",
    "classical": "neoclassical",
    "traditional": "jaali_courtyard",
}


def normalize_style_key(style: str, sub_style: Optional[str] = None) -> str:
    """Normalizes input (style, sub_style) strings into canonical recipe keys."""
    raw_st = (style or "modern").lower().strip().replace("-", "_").replace(" ", "_")
    raw_sub = (sub_style or "").lower().strip().replace("-", "_").replace(" ", "_")

    # If sub_style or style matches a full recipe key directly
    if raw_sub in STYLE_RECIPES:
        return raw_sub
    if raw_st in STYLE_RECIPES:
        return raw_st

    # Check if either matches any recipe's sub_style directly
    for k, v in STYLE_RECIPES.items():
        if raw_sub == v.sub_style or raw_st == v.sub_style:
            return k

    search_target = f"{raw_st} {raw_sub}".strip()

    # Determine main style family
    family = "modern"
    if any(k in search_target for k in ("spanish", "mediterranean", "mission", "revival", "hacienda", "andalus")):
        family = "spanish"
    elif any(k in search_target for k in ("classic", "neoclassic", "pakistani", "colonial", "georgian", "palladian")):
        family = "classical"
    elif any(k in search_target for k in ("traditional", "jaali", "mughal", "vernacular", "haveli", "multani", "kashi")):
        family = "traditional"

    # Match sub-style or fall back to default
    if family == "modern":
        if "stone" in search_target or "wood" in search_target:
            sub = "stone_wood_contemporary"
        elif "minimal" in search_target or "white" in search_target:
            sub = "minimal_white"
        elif "brick" in search_target or "steel" in search_target or "industrial" in search_target:
            sub = "brick_and_steel_industrial"
        elif "tropical" in search_target:
            sub = "tropical_modern"
        else:
            sub = "box_frame"
    elif family == "spanish":
        if "revival" in search_target or "villa" in search_target:
            sub = "revival_villa"
        elif "mediterranean" in search_target:
            sub = "mediterranean"
        elif "hacienda" in search_target:
            sub = "hacienda"
        elif "andalus" in search_target:
            sub = "andalusian"
        else:
            sub = "mission"
    elif family == "classical":
        if "pakistan" in search_target:
            sub = "pakistani_classic"
        elif "colonial" in search_target:
            sub = "colonial"
        elif "georgian" in search_target:
            sub = "georgian"
        elif "palladian" in search_target:
            sub = "palladian"
        else:
            sub = "neoclassical"
    elif family == "traditional":
        if "mughal" in search_target:
            sub = "mughal"
        elif "vernacular" in search_target or "brick" in search_target:
            sub = "brick_vernacular"
        elif "haveli" in search_target:
            sub = "haveli"
        elif "multani" in search_target or "kashi" in search_target:
            sub = "multani_kashi"
        else:
            sub = "jaali_courtyard"
    else:
        sub = DEFAULT_SUB_STYLES[family]

    key = f"{family}_{sub}"
    return key if key in STYLE_RECIPES else f"{family}_{DEFAULT_SUB_STYLES[family]}"


def get_recipe(style: str, sub_style: Optional[str] = None) -> StyleRecipe:
    """Returns the StyleRecipe matching (style, sub_style) with deterministic fallback."""
    key = normalize_style_key(style, sub_style)
    return STYLE_RECIPES[key]


def list_all_recipes() -> List[StyleRecipe]:
    """Returns all 14 canonical style recipes in structured catalog order."""
    return list(STYLE_RECIPES.values())
