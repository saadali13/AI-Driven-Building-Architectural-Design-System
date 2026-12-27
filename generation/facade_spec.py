"""
FacadeSpec: Single Source of Truth for Front Elevation & 3D Massing Models.
=============================================================================
Defines shared parametric heights, front openings, style recipes, concrete
architectural elements, materials, and boundary walls across both 2D technical
elevation drawings and 3D Three.js nodes.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Tuple

from generation.engineering_defaults import (
    DEFAULT_PLINTH_HEIGHT_FT,
    DEFAULT_FLOOR_TO_FLOOR_HEIGHT_FT,
    DEFAULT_SLAB_THICKNESS_FT,
    DEFAULT_PARAPET_HEIGHT_FT,
    DEFAULT_MUMTY_HEIGHT_FT,
    get_building_section_profile,
)
from generation.style_recipes import (
    StyleRecipe,
    get_recipe,
    list_all_recipes,
    STYLE_RECIPES,
    normalize_style_key,
)


@dataclass
class FacadeHeights:
    """Parametric vertical heights (in feet) sourced from engineering_defaults.py."""
    plinth_h: float = DEFAULT_PLINTH_HEIGHT_FT
    floor_to_floor_h: float = DEFAULT_FLOOR_TO_FLOOR_HEIGHT_FT
    slab_thickness: float = DEFAULT_SLAB_THICKNESS_FT
    parapet_h: float = DEFAULT_PARAPET_HEIGHT_FT
    mumty_h: float = DEFAULT_MUMTY_HEIGHT_FT

    def get_floor_base_z(self, level: int) -> float:
        """Elevation z of finished floor level."""
        return self.plinth_h + level * self.floor_to_floor_h

    def get_slab_top_z(self, level: int) -> float:
        """Elevation z of the ceiling slab over level."""
        return self.get_floor_base_z(level) + self.floor_to_floor_h

    def get_roof_slab_z(self, storeys: int) -> float:
        """Elevation z of the uppermost main roof slab."""
        return self.plinth_h + storeys * self.floor_to_floor_h

    def get_parapet_top_z(self, storeys: int) -> float:
        return self.get_roof_slab_z(storeys) + self.parapet_h

    def get_mumty_top_z(self, storeys: int) -> float:
        return self.get_roof_slab_z(storeys) + self.mumty_h

    def to_dict(self) -> Dict[str, float]:
        return {
            "plinth_h": self.plinth_h,
            "floor_to_floor_h": self.floor_to_floor_h,
            "slab_thickness": self.slab_thickness,
            "parapet_h": self.parapet_h,
            "mumty_h": self.mumty_h,
        }


@dataclass
class OpeningSpec:
    """A door, window, or ventilator facing the street facade."""
    id: str
    level: int
    kind: str  # 'main_door', 'window', 'balcony_door', 'ventilator'
    x0: float
    x1: float
    z0: float
    z1: float
    width: float
    height: float
    mullions_h: int = 1
    mullions_v: int = 1
    has_arch: bool = False
    has_keystone: bool = False
    has_louver: bool = False
    has_shading_hood: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "level": self.level,
            "kind": self.kind,
            "x0": round(self.x0, 3),
            "x1": round(self.x1, 3),
            "z0": round(self.z0, 3),
            "z1": round(self.z1, 3),
            "width": round(self.width, 3),
            "height": round(self.height, 3),
            "mullions_h": self.mullions_h,
            "mullions_v": self.mullions_v,
            "has_arch": self.has_arch,
            "has_keystone": self.has_keystone,
            "has_louver": self.has_louver,
            "has_shading_hood": self.has_shading_hood,
        }


@dataclass
class MaterialPalette:
    """Architectural material finishes and hex colors."""
    wall_base: str = "#F8FAFC"
    wall_upper: str = "#F1F5F9"
    wall_accent: str = "#334155"
    slab_color: str = "#CBD5E1"
    frame_color: str = "#1E293B"
    glass_color: str = "#93C5FD"
    roof_color: str = "#64748B"
    wood_accent: str = "#92400E"
    stone_accent: str = "#E2E8F0"
    gate_color: str = "#0F172A"
    plinth_color: str = "#94A3B8"

    def to_dict(self) -> Dict[str, str]:
        return {
            "wall_base": self.wall_base,
            "wall_upper": self.wall_upper,
            "wall_accent": self.wall_accent,
            "slab_color": self.slab_color,
            "frame_color": self.frame_color,
            "glass_color": self.glass_color,
            "roof_color": self.roof_color,
            "wood_accent": self.wood_accent,
            "stone_accent": self.stone_accent,
            "gate_color": self.gate_color,
            "plinth_color": self.plinth_color,
        }


@dataclass
class BoundaryWallSpec:
    """Front boundary wall and gates along street frontage."""
    height: float = 6.0
    main_gate_x0: float = 4.5
    main_gate_x1: float = 16.5
    main_gate_h: float = 6.5
    wicket_gate_x0: float = 17.5
    wicket_gate_x1: float = 21.0
    wicket_gate_h: float = 6.5
    piers: List[Dict[str, float]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "height": self.height,
            "main_gate_x0": self.main_gate_x0,
            "main_gate_x1": self.main_gate_x1,
            "main_gate_h": self.main_gate_h,
            "wicket_gate_x0": self.wicket_gate_x0,
            "wicket_gate_x1": self.wicket_gate_x1,
            "wicket_gate_h": self.wicket_gate_h,
            "piers": self.piers,
        }


@dataclass
class FacadeElement:
    """A concrete 3D/2D architectural element with exact spatial coordinates and materials."""
    id: str
    element_type: str  # e.g. 'wall', 'opening', 'column', 'projecting_box_frame', etc.
    role: str          # semantic role
    x0: float
    x1: float
    z0: float
    z1: float
    y0: float
    y1: float
    color: str
    material_type: str  # 'plaster', 'stone', 'timber', 'brick', 'metal', 'glass', 'terracotta', 'marble'
    signature: bool = False
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "element_type": self.element_type,
            "role": self.role,
            "x0": round(self.x0, 3),
            "x1": round(self.x1, 3),
            "z0": round(self.z0, 3),
            "z1": round(self.z1, 3),
            "y0": round(self.y0, 3),
            "y1": round(self.y1, 3),
            "width": round(self.x1 - self.x0, 3),
            "height": round(self.z1 - self.z0, 3),
            "depth": round(self.y1 - self.y0, 3),
            "color": self.color,
            "material_type": self.material_type,
            "signature": self.signature,
            "details": self.details,
        }

    def to_three_d_node(self) -> Dict[str, Any]:
        """Translates into a canonical Three.js mesh node dictionary."""
        w = round(self.x1 - self.x0, 3)
        h = round(self.z1 - self.z0, 3)
        d = round(max(0.2, self.y1 - self.y0), 3)
        return {
            "role": self.element_type,
            "name": self.id,
            "category": self.role,
            "mesh_type": self.element_type,
            "x": round((self.x0 + self.x1) / 2.0, 3),
            "y": round((self.z0 + self.z1) / 2.0, 3),
            "z": round((self.y0 + self.y1) / 2.0, 3),
            "width": w,
            "height": h,
            "depth": d,
            "material": {
                "color": self.color,
                "material_type": self.material_type,
            },
            "signature": self.signature,
        }


STYLE_ELEMENTS: Dict[str, List[str]] = {
    "modern_cantilever": [
        "cantilever_portal_frame",
        "pergola_louvers",
        "glass_railings",
        "monolithic_coping",
        "horizontal_reveals",
    ],
    "spanish_neoclassical": [
        "terracotta_tile_eaves",
        "arched_openings",
        "fluted_pilasters_and_quoins",
        "dentil_cornice",
        "wrought_iron_railings",
    ],
    "brick_timber_sloped": [
        "sloped_standing_seam_roof",
        "exposed_brick_panels",
        "vertical_timber_louvers",
        "timber_fascia_eaves",
        "timber_slat_railings",
    ],
    "jaali_courtyard": [
        "geometric_jaali_screens",
        "travertine_ashlar_bands",
        "perforated_parapet_breeze_wall",
        "cantilevered_planter_boxes",
        "stepped_coping_crown",
    ],
}


def get_style_elements(style: str) -> List[str]:
    """Returns canonical style elements for a given architectural style."""
    key = normalize_style_key(style)
    if key in STYLE_RECIPES:
        return list(STYLE_RECIPES[key].signature_elements)
    norm = style.lower().strip()
    if any(k in norm for k in ("spanish", "classic", "neoclassic", "traditional")):
        return list(STYLE_ELEMENTS.get("spanish_neoclassical", []))
    elif any(k in norm for k in ("brick", "timber", "wood", "sloped", "pitched")):
        return list(STYLE_ELEMENTS.get("brick_timber_sloped", []))
    elif any(k in norm for k in ("jaali", "courtyard", "islamic", "pakistani")):
        return list(STYLE_ELEMENTS.get("jaali_courtyard", []))
    return list(STYLE_ELEMENTS.get("modern_cantilever", []))


@dataclass
class FacadeSpec:
    """The authoritative unified spatial and stylistic specification for building facades."""
    project_id: str
    plot_width: float
    plot_length: float
    storeys: int
    has_mumty: bool
    front_setback: float
    heights: FacadeHeights
    palette: MaterialPalette
    style: str
    sub_style: str
    recipe: StyleRecipe
    boundary_wall: BoundaryWallSpec
    front_solids: List[Dict[str, Any]] = field(default_factory=list)
    front_openings: List[OpeningSpec] = field(default_factory=list)
    cantilever_slabs: List[Dict[str, Any]] = field(default_factory=list)
    porch_columns: List[Dict[str, Any]] = field(default_factory=list)
    railings: List[Dict[str, Any]] = field(default_factory=list)
    facade_elements: List[FacadeElement] = field(default_factory=list)

    @classmethod
    def from_layout(cls, layout: Dict[str, Any], style: str = "modern_cantilever",
                     sub_style: Optional[str] = None,
                     project_id: str = "project") -> FacadeSpec:
        """Constructs a complete FacadeSpec by inspecting 2D plan geometry and style recipe."""
        pw = float(layout.get("plot_width_ft", 35.0))
        pl = float(layout.get("plot_length_ft", 65.0))
        fsb = float(layout.get("front_setback_ft", 10.0))

        # Resolve authoritative style recipe
        recipe = get_recipe(style, sub_style)
        pal_dict = recipe.colour_palette
        palette = MaterialPalette(
            wall_base=pal_dict.get("wall_base", "#FFFFFF"),
            wall_upper=pal_dict.get("wall_upper", "#F8FAFC"),
            wall_accent=pal_dict.get("wall_accent", "#1E293B"),
            slab_color=pal_dict.get("slab_color", "#E2E8F0"),
            frame_color=pal_dict.get("frame_color", "#0F172A"),
            glass_color=pal_dict.get("glass_color", "#BAE6FD"),
            roof_color=pal_dict.get("roof_color", "#1E293B"),
            wood_accent=pal_dict.get("wood_accent", "#B45309"),
            stone_accent=pal_dict.get("stone_accent", "#64748B"),
            gate_color=pal_dict.get("gate_color", "#1E293B"),
            plinth_color=pal_dict.get("plinth_color", "#94A3B8"),
        )

        bylaw_ctx = layout.get("bylaw_context")
        sec_prof = get_building_section_profile(bylaw_ctx)
        heights = FacadeHeights(
            plinth_h=sec_prof.plinth_height_ft,
            floor_to_floor_h=sec_prof.floor_to_floor_height_ft,
            slab_thickness=sec_prof.slab_thickness_ft,
            parapet_h=sec_prof.parapet_height_ft,
            mumty_h=sec_prof.mumty_height_ft,
        )

        floors = layout.get("floors", [])
        storeys = sum(1 for f in floors if not f.get("roof")) or 1
        has_mumty = any(f.get("roof") or any("MUMTY" in str(r.get("name", "")).upper() for r in f.get("rooms", [])) for f in floors)

        # Gate widths from porch / entrance
        gf_porch = next((r for r in floors[0].get("rooms", []) if r.get("category") == "porch"), None) if floors else None
        if gf_porch:
            gx0 = float(gf_porch.get("x_ft", 4.5))
            gw = float(gf_porch.get("w_ft", 11.0))
            b_wall = BoundaryWallSpec(
                height=6.0,
                main_gate_x0=round(gx0, 2),
                main_gate_x1=round(gx0 + gw, 2),
                wicket_gate_x0=round(gx0 + gw + 1.0, 2),
                wicket_gate_x1=round(gx0 + gw + 4.5, 2),
                piers=[
                    {"x": round(gx0, 2), "w": 1.2, "h": 7.0},
                    {"x": round(gx0 + gw, 2), "w": 1.2, "h": 7.0},
                    {"x": round(gx0 + gw + 4.5, 2), "w": 1.2, "h": 7.0},
                ]
            )
        else:
            b_wall = BoundaryWallSpec(
                height=6.0,
                main_gate_x0=round(0.15 * pw, 2),
                main_gate_x1=round(0.55 * pw, 2),
                wicket_gate_x0=round(0.58 * pw, 2),
                wicket_gate_x1=round(0.70 * pw, 2),
                piers=[
                    {"x": round(0.15 * pw, 2), "w": 1.2, "h": 7.0},
                    {"x": round(0.55 * pw, 2), "w": 1.2, "h": 7.0},
                    {"x": round(0.70 * pw, 2), "w": 1.2, "h": 7.0},
                ]
            )

        spec = cls(
            project_id=project_id,
            plot_width=pw,
            plot_length=pl,
            storeys=storeys,
            has_mumty=has_mumty,
            front_setback=fsb,
            heights=heights,
            palette=palette,
            style=style if style in ("modern_cantilever", "spanish_neoclassical", "brick_timber_sloped", "jaali_courtyard") else recipe.style,
            sub_style=recipe.sub_style,
            recipe=recipe,
            boundary_wall=b_wall,
        )

        # Extract features and compile the concrete facade element list
        spec._extract_front_features(floors)
        spec._build_concrete_facade_elements(floors, layout=layout)
        return spec

    def _extract_front_features(self, floors: List[Dict[str, Any]]):
        """Extracts street-visible features from the 2D floor plans."""
        for fl_idx, fl in enumerate(floors):
            if fl.get("roof"):
                continue
            lvl = int(fl.get("level", fl_idx))
            rooms = fl.get("rooms", [])
            z0 = self.heights.get_floor_base_z(lvl)
            z1 = z0 + self.heights.floor_to_floor_h

            # Find frontmost rooms (nearest to y = front_setback)
            enc_rooms = [r for r in rooms if r.get("category") not in ("lawn", "outdoor", "void", "ots")]
            if not enc_rooms:
                continue
            min_y = min(float(r.get("y_ft", 0.0)) for r in enc_rooms)
            front_rooms = [r for r in enc_rooms if abs(float(r.get("y_ft", 0.0)) - min_y) < 1.0]

            for r in front_rooms:
                rx0 = float(r.get("x_ft", 0.0))
                rw = float(r.get("w_ft", 10.0))
                rx1 = rx0 + rw
                cat = r.get("category", "")
                self.front_solids.append({
                    "level": lvl,
                    "room_id": r.get("id"),
                    "name": r.get("name", "ROOM"),
                    "category": cat,
                    "x0": round(rx0, 3),
                    "x1": round(rx1, 3),
                    "z0": round(z0, 3),
                    "z1": round(z1, 3),
                    "is_porch": (cat == "porch"),
                })

                if cat == "porch" and lvl == 0:
                    cw = 1.2
                    self.porch_columns.append({"x0": rx0 + 0.1, "x1": rx0 + 0.1 + cw, "z0": z0, "z1": z1})
                    self.porch_columns.append({"x0": rx1 - cw - 0.1, "x1": rx1 - 0.1, "z0": z0, "z1": z1})
                    self.cantilever_slabs.append({
                        "level": 0,
                        "x0": rx0 - 0.5,
                        "x1": rx1 + 0.5,
                        "z0": z1 - self.heights.slab_thickness,
                        "z1": z1,
                        "projection_ft": self.recipe.projections.slab_projection_ft,
                    })

            # Openings facing the front
            for w in fl.get("windows", []):
                if w.get("orient") == "h" and int(w.get("into", 1)) > 0:
                    wx0 = float(w["s"])
                    wx1 = float(w["e"])
                    ww = wx1 - wx0
                    is_vent = (w.get("kind") == "ventilator")
                    wz0 = z0 + (6.5 if is_vent else 3.0)
                    wz1 = wz0 + (1.5 if is_vent else 5.0)
                    self.front_openings.append(OpeningSpec(
                        id=w.get("id", f"W_FL{lvl}"),
                        level=lvl,
                        kind="ventilator" if is_vent else "window",
                        x0=wx0, x1=wx1, z0=wz0, z1=wz1,
                        width=ww, height=wz1 - wz0,
                        mullions_h=2 if not is_vent else 1,
                        mullions_v=2 if ww > 4.0 else 1,
                        has_arch=(self.recipe.opening_shape == "arched"),
                        has_keystone=(self.recipe.opening_shape == "arched"),
                        has_louver=(self.recipe.sub_style == "tropical_modern"),
                        has_shading_hood=self.recipe.projections.has_sunshades,
                    ))

            for d in fl.get("doors", []):
                if d.get("orient") == "h":
                    is_front_door = (
                        d.get("from_id") in ("STREET", "gf_car_porch", "PORCH")
                        or d.get("kind") in ("main", "balcony", "entrance")
                        or any(k in str(d.get("from_id", "")).lower() or k in str(d.get("room_id", "")).lower() for k in ("porch", "street", "balcony", "terrace", "front"))
                    )
                    if not is_front_door:
                        continue
                    if lvl >= 1:
                        by_id = {r.get("id"): r for r in fl.get("rooms", [])}
                        a, b = by_id.get(d.get("room_id")), by_id.get(d.get("from_id"))
                        outdoor_sp = b if (a and a.get("category") not in ("outdoor", "lawn")) else a
                        if outdoor_sp is not None:
                            ow = float(outdoor_sp.get("w_ft", 0.0))
                            ol = float(outdoor_sp.get("l_ft", 0.0))
                            if min(ow, ol) < 2.0:
                                continue
                        elif d.get("from_id") == "STREET":
                            continue                     # nothing to step out on: no door is drawn there

                    dx0 = float(d["s"])
                    dx1 = float(d["e"])
                    dw = dx1 - dx0
                    dz0 = z0
                    dz1 = z0 + 7.5
                    self.front_openings.append(OpeningSpec(
                        id=d.get("id", f"D_FL{lvl}"),
                        level=lvl,
                        kind="main_door" if lvl == 0 else "balcony_door",
                        x0=dx0, x1=dx1, z0=dz0, z1=dz1,
                        width=dw, height=7.5,
                        mullions_h=1, mullions_v=1,
                        has_arch=(self.recipe.opening_shape == "arched"),
                        has_keystone=(self.recipe.opening_shape == "arched"),
                    ))

            # Balconies & Railings
            if lvl >= 1:
                balconies = [r for r in rooms if r.get("category") == "outdoor" or any(k in str(r.get("name","")).upper() for k in ("BALCONY", "TERRACE"))]
                for b in balconies:
                    bx0 = float(b.get("x_ft", 0.0))
                    bw = float(b.get("w_ft", 10.0))
                    self.railings.append({
                        "level": lvl,
                        "x0": bx0, "x1": bx0 + bw,
                        "z0": z0, "z1": z0 + self.recipe.railings.height_ft,
                        "style": self.recipe.railings.type,
                    })

    def _build_concrete_facade_elements(self, floors: List[Dict[str, Any]], layout: Optional[Dict[str, Any]] = None):
        """Constructs concrete FacadeElements incorporating style recipe rules and signatures."""
        rec = self.recipe
        pal = self.palette
        h = self.heights
        min_x = min((s["x0"] for s in self.front_solids), default=0.0)
        max_x = max((s["x1"] for s in self.front_solids), default=self.plot_width)
        roof_z = h.get_roof_slab_z(self.storeys)
        front_y = self.front_setback

        # 1. GROUND PLINTH
        self.facade_elements.append(FacadeElement(
            id="facade_plinth",
            element_type="plinth",
            role="plinth",
            x0=0.0, x1=self.plot_width,
            z0=0.0, z1=h.plinth_h,
            y0=front_y, y1=front_y + 0.8,
            color=pal.plinth_color,
            material_type="stone",
        ))

        # 2. MAIN FRONT WALL SOLIDS
        for s in self.front_solids:
            lvl = s["level"]
            wall_col = pal.wall_upper if lvl >= 1 else pal.wall_base
            mat = "brick" if "brick" in rec.sub_style else ("stone" if "stone" in rec.sub_style else "plaster")
            self.facade_elements.append(FacadeElement(
                id=f"wall_fl{lvl}_{s['room_id']}",
                element_type="wall",
                role="wall",
                x0=s["x0"], x1=s["x1"],
                z0=s["z0"], z1=s["z1"],
                y0=front_y, y1=front_y + 0.75,
                color=wall_col,
                material_type=mat,
            ))

        # 3. INTERMEDIATE & ROOF FLOOR SLABS
        for lvl in range(self.storeys):
            z_slab = h.get_slab_top_z(lvl)
            self.facade_elements.append(FacadeElement(
                id=f"floor_slab_{lvl}",
                element_type="slab",
                role="slab",
                x0=min_x - 0.2, x1=max_x + 0.2,
                z0=z_slab - h.slab_thickness, z1=z_slab,
                y0=front_y, y1=front_y + 0.75,
                color=pal.slab_color,
                material_type="plaster",
            ))

        # 4. FRONT OPENINGS (WINDOWS & DOORS)
        for op in self.front_openings:
            # Glazing aperture
            self.facade_elements.append(FacadeElement(
                id=f"glazing_{op.id}",
                element_type="opening",
                role="glazing",
                x0=op.x0, x1=op.x1,
                z0=op.z0, z1=op.z1,
                y0=front_y + 0.1, y1=front_y + 0.2,
                color=pal.glass_color,
                material_type="glass",
            ))
            # Frame trim
            frame_type = (
                "slimline_black_frames" if rec.sub_style == "minimal_white" else (
                    "industrial_multipanel_windows" if rec.sub_style == "brick_and_steel_industrial" else "opening_frame"
                )
            )
            is_frame_sig = (frame_type in rec.signature_elements)
            self.facade_elements.append(FacadeElement(
                id=f"frame_{op.id}",
                element_type=frame_type,
                role="frame",
                x0=op.x0 - rec.window_frame.thickness_ft,
                x1=op.x1 + rec.window_frame.thickness_ft,
                z0=op.z0 - rec.window_frame.thickness_ft,
                z1=op.z1 + rec.window_frame.thickness_ft,
                y0=front_y + 0.05, y1=front_y + 0.25,
                color=rec.window_frame.color,
                material_type="metal" if "industrial" in rec.sub_style or "minimal" in rec.sub_style else "timber",
                signature=is_frame_sig,
            ))

            # Arched transom if recipe specifies arched or cusped openings
            if rec.opening_shape == "arched":
                arch_h = min(2.0, (op.x1 - op.x0) * 0.45)
                self.facade_elements.append(FacadeElement(
                    id=f"arch_{op.id}",
                    element_type="arched_transom",
                    role="arch",
                    x0=op.x0, x1=op.x1,
                    z0=op.z1, z1=op.z1 + arch_h,
                    y0=front_y + 0.05, y1=front_y + 0.3,
                    color=pal.glass_color,
                    material_type="glass",
                    details={"shape": "semicircular"},
                ))
            elif rec.opening_shape == "cusped":
                cusp_h = min(2.2, (op.x1 - op.x0) * 0.5)
                self.facade_elements.append(FacadeElement(
                    id=f"cusped_arch_{op.id}",
                    element_type="cusped_multifoil_arches",
                    role="arch",
                    x0=op.x0, x1=op.x1,
                    z0=op.z1, z1=op.z1 + cusp_h,
                    y0=front_y + 0.05, y1=front_y + 0.35,
                    color=pal.wall_accent,
                    material_type="marble",
                    signature=True,
                    details={"shape": "cusped_multifoil"},
                ))

        # 5. PORCH COLUMNS
        for col_idx, col in enumerate(self.porch_columns):
            c_rule = rec.columns
            if c_rule.type != "none":
                c_name = "fluted_tuscan_columns" if c_rule.type == "tuscan" else (
                    "tapered_round_columns" if rec.sub_style == "mediterranean" else (
                        "round_stucco_columns" if c_rule.type == "round" else "square_panelled_columns"
                    )
                )
                if "pakistani" in rec.sub_style:
                    c_name = "double_height_fluted_columns"
                elif "corbelled" in str(rec.signature_elements):
                    c_name = "corbelled_brick_piers"

                is_sig = any(c_name in sig for sig in rec.signature_elements)
                self.facade_elements.append(FacadeElement(
                    id=f"column_{col_idx}",
                    element_type=c_name,
                    role="column",
                    x0=col["x0"], x1=col["x1"],
                    z0=col["z0"], z1=col["z1"],
                    y0=front_y, y1=front_y + c_rule.width_ft,
                    color=c_rule.color,
                    material_type=c_rule.material,
                    signature=is_sig,
                    details={"type": c_rule.type, "has_fluting": c_rule.has_fluting, "has_capital": c_rule.has_capital},
                ))

        # 6. PORCH CANTILEVER SLAB
        for c_idx, c_slab in enumerate(self.cantilever_slabs):
            self.facade_elements.append(FacadeElement(
                id=f"cantilever_slab_{c_idx}",
                element_type="floating_cantilever_slab" if rec.sub_style == "box_frame" else "cantilever_slab",
                role="cantilever",
                x0=c_slab["x0"], x1=c_slab["x1"],
                z0=c_slab["z0"], z1=c_slab["z1"],
                y0=front_y - c_slab["projection_ft"], y1=front_y + 0.75,
                color=pal.slab_color,
                material_type="plaster",
                signature=(rec.sub_style == "box_frame"),
            ))

        # 7. BALCONY RAILINGS
        for r_idx, r in enumerate(self.railings):
            r_type = rec.railings.type
            r_elem_name = (
                "frameless_glass_balustrade" if r_type == "glass" and "minimal" in rec.sub_style else (
                    "bronze_glass_railing" if r_type == "glass" and "stone_wood" in rec.sub_style else (
                        "frameless_glass_railing" if r_type == "glass" else (
                            "wrought_iron_curved_grille" if r_type == "iron" and "spanish" in rec.style else (
                                "steel_rod_railing" if r_type == "iron" and "industrial" in rec.sub_style else (
                                    "stone_baluster_railing" if r_type == "balustrade" and "colonial" not in rec.sub_style else (
                                        "colonial_cross_brace_railing" if "colonial" in rec.sub_style else "geometric_jaali_screen"
                                    )
                                )
                            )
                        )
                    )
                )
            )
            is_sig = any(r_elem_name in sig for sig in rec.signature_elements)
            self.facade_elements.append(FacadeElement(
                id=f"railing_{r_idx}",
                element_type=r_elem_name,
                role="railing",
                x0=r["x0"], x1=r["x1"],
                z0=r["z0"], z1=r["z1"],
                y0=front_y, y1=front_y + 0.3,
                color=rec.railings.color,
                material_type=rec.railings.material,
                signature=is_sig,
            ))

        # 8. PARAPET / ROOF LINE
        par_rule = rec.parapet_roof
        par_top_z = roof_z + par_rule.height_ft
        p_elem_name = (
            "stepped_parapet_crown" if "pakistani" in rec.sub_style else (
                "stepped_coping_crown" if "jaali" in rec.sub_style else (
                    "dentil_cornice" if par_rule.dentil_cornice else (
                        "terracotta_mission_eaves" if "mission" in rec.sub_style else (
                            "barrel_tile_roof" if "revival" in rec.sub_style else (
                                "roman_tile_eaves_coping" if "mediterranean" in rec.sub_style else (
                                    "vernacular_sloped_tile_eaves" if "vernacular" in rec.sub_style else (
                                        "timber_soffit_fascia" if "tropical" in rec.sub_style else "monolithic_coping"
                                    )
                                )
                            )
                        )
                    )
                )
            )
        )
        is_par_sig = any(p_elem_name in sig for sig in rec.signature_elements)
        self.facade_elements.append(FacadeElement(
            id="roof_parapet_crown",
            element_type=p_elem_name,
            role="parapet",
            x0=min_x - 0.3, x1=max_x + 0.3,
            z0=roof_z, z1=par_top_z,
            y0=front_y, y1=front_y + 0.8,
            color=par_rule.color,
            material_type=par_rule.material,
            signature=is_par_sig,
        ))

        # Mumty tower (stair core penthouse)
        if self.storeys > 1 or self.has_mumty:
            mumty_z0 = roof_z
            mumty_z1 = h.get_mumty_top_z(self.storeys)
            planned_core = layout.get("planned_stair_core")
            if planned_core:
                m_x0 = float(planned_core.get("x_ft", min_x))
                m_w = float(planned_core.get("w_ft", 8.0))
                m_x1 = m_x0 + m_w
                m_y0 = float(planned_core.get("y_ft", front_y + 16.0))
                m_l = float(planned_core.get("l_ft", 12.0))
                m_y1 = m_y0 + m_l
            else:
                roof_fl = next((f for f in floors if f.get("roof")), None)
                roof_stair = [r for r in roof_fl.get("rooms", []) if r.get("category") == "stair" or any(k in str(r.get("name", "")).upper() for k in ("STAIR", "MUMTY"))] if roof_fl else []
                stair_rooms = roof_stair or [r for f in floors for r in f.get("rooms", []) if r.get("category") == "stair" or "STAIR" in str(r.get("name", "")).upper()]
                if stair_rooms:
                    m_x0 = float(stair_rooms[0].get("x_ft", min_x))
                    m_w = float(stair_rooms[0].get("w_ft", 8.0))
                    m_x1 = m_x0 + m_w
                    m_y0 = float(stair_rooms[0].get("y_ft", front_y + 16.0))
                    m_l = float(stair_rooms[0].get("l_ft", 12.0))
                    m_y1 = m_y0 + m_l
                else:
                    m_x0 = min_x
                    m_x1 = min_x + 8.0
                    m_y0 = front_y + 16.0
                    m_y1 = m_y0 + 12.0
            self.facade_elements.append(FacadeElement(
                id="roof_stair_mumty",
                element_type="mumty",
                role="mumty",
                x0=m_x0, x1=m_x1,
                z0=mumty_z0, z1=mumty_z1,
                y0=m_y0, y1=m_y1,
                color=self.palette.wall_upper,
                material_type="plaster",
                signature=False,
            ))

        # ---------------------------------------------------------------------
        # 9. SIGNATURE RECIPE-SPECIFIC ELEMENTS
        # ---------------------------------------------------------------------
        # (1) Modern Box Frame: Projecting Box Frame around upper window/balcony
        if rec.sub_style == "box_frame":
            up_win = next((o for o in self.front_openings if o.level >= 1), None)
            bx0 = (up_win.x0 - 0.8) if up_win else (min_x + 2.0)
            bx1 = (up_win.x1 + 0.8) if up_win else (bx0 + 10.0)
            bz0 = (up_win.z0 - 0.6) if up_win else (h.get_floor_base_z(1) + 1.0)
            bz1 = (up_win.z1 + 0.8) if up_win else (bz0 + 7.0)
            self.facade_elements.append(FacadeElement(
                id="box_frame_portal",
                element_type="projecting_box_frame",
                role="feature_frame",
                x0=bx0, x1=bx1,
                z0=bz0, z1=bz1,
                y0=front_y - 1.5, y1=front_y,
                color=pal.wall_accent,
                material_type="metal",
                signature=True,
            ))

        # (2) Stone & Wood: Split-face Stone Cladding Band & Vertical Timber Louvers
        elif rec.sub_style == "stone_wood_contemporary":
            sb_x0 = min_x + 1.0
            sb_w = max(5.0, (max_x - min_x) * 0.28)
            self.facade_elements.append(FacadeElement(
                id="stone_cladding_band_elem",
                element_type="stone_cladding_band",
                role="cladding",
                x0=sb_x0, x1=sb_x0 + sb_w,
                z0=h.plinth_h, z1=roof_z,
                y0=front_y + 0.05, y1=front_y + 0.3,
                color=pal.stone_accent,
                material_type="stone",
                signature=True,
            ))
            tl_x0 = sb_x0 + sb_w + 1.0
            tl_w = max(4.0, (max_x - min_x) * 0.22)
            self.facade_elements.append(FacadeElement(
                id="vertical_timber_louvers_elem",
                element_type="vertical_timber_louvers",
                role="feature_screen",
                x0=tl_x0, x1=tl_x0 + tl_w,
                z0=h.get_floor_base_z(1) + 1.0, z1=h.get_floor_base_z(1) + 7.5,
                y0=front_y - 0.3, y1=front_y + 0.1,
                color=pal.wood_accent,
                material_type="timber",
                signature=True,
            ))
            self.facade_elements.append(FacadeElement(
                id="timber_soffit_canopy_elem",
                element_type="timber_soffit_canopy",
                role="projection",
                x0=sb_x0 - 0.5, x1=tl_x0 + tl_w + 0.5,
                z0=h.get_slab_top_z(0) - 0.6, z1=h.get_slab_top_z(0),
                y0=front_y - 2.2, y1=front_y,
                color=pal.wood_accent,
                material_type="timber",
                signature=True,
            ))

        # (3) Minimal White: Monolithic White Envelope & Shadow Gap Reveals
        elif rec.sub_style == "minimal_white":
            self.facade_elements.append(FacadeElement(
                id="monolithic_white_envelope_elem",
                element_type="monolithic_white_envelope",
                role="cladding",
                x0=min_x, x1=max_x,
                z0=h.plinth_h, z1=roof_z,
                y0=front_y, y1=front_y + 0.2,
                color=pal.wall_base,
                material_type="stucco",
                signature=True,
            ))
            self.facade_elements.append(FacadeElement(
                id="shadow_gap_reveals_elem",
                element_type="shadow_gap_reveals",
                role="feature_trim",
                x0=min_x, x1=max_x,
                z0=h.get_floor_base_z(1) - 0.25, z1=h.get_floor_base_z(1),
                y0=front_y - 0.05, y1=front_y + 0.05,
                color=pal.frame_color,
                material_type="metal",
                signature=True,
            ))

        # (4) Brick & Steel Industrial: Exposed Brick Facing & Steel I-Beams
        elif rec.sub_style == "brick_and_steel_industrial":
            self.facade_elements.append(FacadeElement(
                id="exposed_brick_facade_elem",
                element_type="exposed_brick_facade",
                role="cladding",
                x0=min_x, x1=max_x,
                z0=h.plinth_h, z1=roof_z,
                y0=front_y, y1=front_y + 0.3,
                color=pal.wall_base,
                material_type="brick",
                signature=True,
            ))
            for op in self.front_openings:
                self.facade_elements.append(FacadeElement(
                    id=f"steel_beam_{op.id}",
                    element_type="steel_i_beam_lintels",
                    role="lintel",
                    x0=op.x0 - 0.5, x1=op.x1 + 0.5,
                    z0=op.z1, z1=op.z1 + 0.6,
                    y0=front_y - 0.4, y1=front_y + 0.2,
                    color=pal.wall_accent,
                    material_type="metal",
                    signature=True,
                ))

        # (5) Tropical Modern: Deep Cantilever Overhangs & Integrated Planter Boxes
        elif rec.sub_style == "tropical_modern":
            self.facade_elements.append(FacadeElement(
                id="deep_cantilever_overhangs_elem",
                element_type="deep_cantilever_overhangs",
                role="projection",
                x0=min_x - 1.5, x1=max_x + 1.5,
                z0=roof_z, z1=roof_z + 0.8,
                y0=front_y - 3.2, y1=front_y,
                color=pal.roof_color,
                material_type="timber",
                signature=True,
            ))
            up_win = next((o for o in self.front_openings if o.level >= 1), None)
            pl_x0 = (up_win.x0 - 0.5) if up_win else (min_x + 2.0)
            pl_x1 = (up_win.x1 + 0.5) if up_win else (pl_x0 + 7.0)
            pl_z0 = (up_win.z0 - 1.2) if up_win else (h.get_floor_base_z(1) + 1.5)
            self.facade_elements.append(FacadeElement(
                id="integrated_planter_boxes_elem",
                element_type="integrated_planter_boxes",
                role="projection",
                x0=pl_x0, x1=pl_x1,
                z0=pl_z0, z1=pl_z0 + 1.2,
                y0=front_y - 1.8, y1=front_y,
                color="#15803D",
                material_type="plaster",
                signature=True,
            ))
            self.facade_elements.append(FacadeElement(
                id="vertical_teak_screens_elem",
                element_type="vertical_teak_screens",
                role="feature_screen",
                x0=min_x + 1.0, x1=min_x + 5.5,
                z0=h.get_floor_base_z(1) + 1.0, z1=h.get_floor_base_z(1) + 7.5,
                y0=front_y - 0.2, y1=front_y + 0.1,
                color=pal.wood_accent,
                material_type="timber",
                signature=True,
            ))

        # (6) Spanish Mission: Arched Colonnade Loggia
        elif rec.sub_style == "mission":
            porch_sol = next((s for s in self.front_solids if s.get("is_porch")), None)
            px0 = porch_sol["x0"] if porch_sol else min_x
            px1 = porch_sol["x1"] if porch_sol else (px0 + 12.0)
            self.facade_elements.append(FacadeElement(
                id="semicircular_arched_loggia_elem",
                element_type="semicircular_arched_loggia",
                role="arch",
                x0=px0, x1=px1,
                z0=h.get_slab_top_z(0) - 3.5, z1=h.get_slab_top_z(0),
                y0=front_y - 0.2, y1=front_y + 0.3,
                color=pal.wall_accent,
                material_type="stucco",
                signature=True,
            ))

        # (7) Spanish Revival Villa: Rusticated Corner Quoins & Carved Stone Corbels
        elif rec.sub_style == "revival_villa":
            self.facade_elements.append(FacadeElement(
                id="rusticated_corner_quoins_left",
                element_type="rusticated_corner_quoins",
                role="quoin",
                x0=min_x, x1=min_x + 1.5,
                z0=h.plinth_h, z1=roof_z,
                y0=front_y - 0.1, y1=front_y + 0.4,
                color=pal.wall_accent,
                material_type="stone",
                signature=True,
            ))
            self.facade_elements.append(FacadeElement(
                id="rusticated_corner_quoins_right",
                element_type="rusticated_corner_quoins",
                role="quoin",
                x0=max_x - 1.5, x1=max_x,
                z0=h.plinth_h, z1=roof_z,
                y0=front_y - 0.1, y1=front_y + 0.4,
                color=pal.wall_accent,
                material_type="stone",
                signature=True,
            ))
            porch_sol = next((s for s in self.front_solids if s.get("is_porch")), None)
            px0 = porch_sol["x0"] if porch_sol else min_x
            px1 = porch_sol["x1"] if porch_sol else (px0 + 12.0)
            self.facade_elements.append(FacadeElement(
                id="arched_colonnade_loggia_elem",
                element_type="arched_colonnade_loggia",
                role="arch",
                x0=px0, x1=px1,
                z0=h.get_slab_top_z(0) - 3.2, z1=h.get_slab_top_z(0),
                y0=front_y - 0.2, y1=front_y + 0.3,
                color=pal.wall_accent,
                material_type="stucco",
                signature=True,
            ))
            for c_slab in self.cantilever_slabs:
                self.facade_elements.append(FacadeElement(
                    id=f"corbel_bracket_{c_slab['x0']}",
                    element_type="carved_stone_corbels",
                    role="bracket",
                    x0=c_slab["x0"] + 0.5, x1=c_slab["x0"] + 1.5,
                    z0=c_slab["z0"] - 1.2, z1=c_slab["z0"],
                    y0=front_y - 1.2, y1=front_y,
                    color=pal.slab_color,
                    material_type="stone",
                    signature=True,
                ))

        # (8) Spanish Mediterranean: Timber Rafter Pergola & Louvred Shutters
        elif rec.sub_style == "mediterranean":
            porch_sol = next((s for s in self.front_solids if s.get("is_porch")), None)
            px0 = porch_sol["x0"] if porch_sol else min_x
            px1 = porch_sol["x1"] if porch_sol else (px0 + 12.0)
            self.facade_elements.append(FacadeElement(
                id="timber_rafter_pergola_elem",
                element_type="timber_rafter_pergola",
                role="pergola",
                x0=px0 - 0.5, x1=px1 + 0.5,
                z0=h.get_slab_top_z(0), z1=h.get_slab_top_z(0) + 1.2,
                y0=front_y - 2.5, y1=front_y,
                color=pal.wood_accent,
                material_type="timber",
                signature=True,
            ))
            for op in self.front_openings:
                self.facade_elements.append(FacadeElement(
                    id=f"shutters_{op.id}",
                    element_type="timber_louvred_shutters",
                    role="shutter",
                    x0=op.x0 - 1.2, x1=op.x0,
                    z0=op.z0, z1=op.z1,
                    y0=front_y - 0.1, y1=front_y + 0.1,
                    color=pal.wall_accent,
                    material_type="timber",
                    signature=True,
                ))

        # (9) Classical Neoclassical: Pediment Portico
        elif rec.sub_style == "neoclassical":
            porch_sol = next((s for s in self.front_solids if s.get("is_porch")), None)
            px0 = porch_sol["x0"] if porch_sol else min_x
            px1 = porch_sol["x1"] if porch_sol else (px0 + 12.0)
            self.facade_elements.append(FacadeElement(
                id="pediment_portico_elem",
                element_type="pediment_portico",
                role="portico",
                x0=px0 - 0.5, x1=px1 + 0.5,
                z0=h.get_slab_top_z(0), z1=h.get_slab_top_z(0) + 2.5,
                y0=front_y - 3.0, y1=front_y,
                color=pal.wall_accent,
                material_type="stone",
                signature=True,
                details={"shape": "triangular_pediment"},
            ))

        # (10) Pakistani Classic: Moulded Plaster Architraves
        elif rec.sub_style == "pakistani_classic":
            for op in self.front_openings:
                self.facade_elements.append(FacadeElement(
                    id=f"architrave_{op.id}",
                    element_type="moulded_plaster_architrave",
                    role="architrave",
                    x0=op.x0 - 0.5, x1=op.x1 + 0.5,
                    z0=op.z0 - 0.4, z1=op.z1 + 0.6,
                    y0=front_y - 0.15, y1=front_y + 0.2,
                    color=pal.wall_accent,
                    material_type="plaster",
                    signature=True,
                ))

        # (11) Classical Colonial: Colonial Entablature Band & Shutter Blinds
        elif rec.sub_style == "colonial":
            self.facade_elements.append(FacadeElement(
                id="colonial_entablature_band",
                element_type="colonial_entablature",
                role="entablature",
                x0=min_x - 0.4, x1=max_x + 0.4,
                z0=h.get_floor_base_z(1) - 0.8, z1=h.get_floor_base_z(1),
                y0=front_y - 0.2, y1=front_y + 0.3,
                color=pal.slab_color,
                material_type="plaster",
                signature=True,
            ))
            for op in self.front_openings:
                self.facade_elements.append(FacadeElement(
                    id=f"colonial_shutters_{op.id}",
                    element_type="timber_louvred_shutters",
                    role="shutter",
                    x0=op.x0 - 1.2, x1=op.x0,
                    z0=op.z0, z1=op.z1,
                    y0=front_y - 0.1, y1=front_y + 0.1,
                    color=pal.wall_accent,
                    material_type="timber",
                    signature=True,
                ))

        # (12) Traditional Jaali: Geometric Jaali Screens, Bracketed Chhajja & Travertine Bands
        elif rec.sub_style == "jaali_courtyard":
            up_win = next((o for o in self.front_openings if o.level >= 1), None)
            jx0 = (up_win.x0 - 0.5) if up_win else (min_x + 3.0)
            jx1 = (up_win.x1 + 0.5) if up_win else (jx0 + 6.0)
            self.facade_elements.append(FacadeElement(
                id="geometric_jaali_screen_elem",
                element_type="geometric_jaali_screen",
                role="screen",
                x0=jx0, x1=jx1,
                z0=h.get_floor_base_z(1) + 1.0, z1=h.get_floor_base_z(1) + 7.5,
                y0=front_y - 0.4, y1=front_y + 0.1,
                color=pal.wall_accent,
                material_type="stone",
                signature=True,
            ))
            self.facade_elements.append(FacadeElement(
                id="bracketed_chhajja_elem",
                element_type="bracketed_chhajja",
                role="projection",
                x0=jx0 - 1.0, x1=jx1 + 1.0,
                z0=h.get_floor_base_z(1) + 7.5, z1=h.get_floor_base_z(1) + 8.2,
                y0=front_y - 2.2, y1=front_y,
                color=pal.wall_accent,
                material_type="stone",
                signature=True,
            ))
            self.facade_elements.append(FacadeElement(
                id="travertine_ashlar_band_elem",
                element_type="travertine_ashlar_band",
                role="cladding",
                x0=min_x, x1=max_x,
                z0=h.get_floor_base_z(1) - 0.6, z1=h.get_floor_base_z(1) + 0.6,
                y0=front_y - 0.05, y1=front_y + 0.25,
                color=pal.slab_color,
                material_type="stone",
                signature=True,
            ))

        # (13) Traditional Mughal: Rooftop Chhatri Pavilion, Stone Brackets & Marble Inlay
        elif rec.sub_style == "mughal":
            self.facade_elements.append(FacadeElement(
                id="rooftop_chhatri_pavilion_elem",
                element_type="rooftop_chhatri_pavilion",
                role="chhatri",
                x0=min_x + 1.5, x1=min_x + 6.0,
                z0=roof_z + 2.0, z1=roof_z + 7.0,
                y0=front_y - 0.5, y1=front_y + 4.0,
                color=pal.stone_accent,
                material_type="stone",
                signature=True,
            ))
            self.facade_elements.append(FacadeElement(
                id="stone_chhajja_brackets_elem",
                element_type="stone_chhajja_brackets",
                role="bracket",
                x0=min_x, x1=max_x,
                z0=roof_z - 0.8, z1=roof_z,
                y0=front_y - 2.4, y1=front_y,
                color=pal.slab_color,
                material_type="stone",
                signature=True,
            ))
            self.facade_elements.append(FacadeElement(
                id="white_marble_inlay_elem",
                element_type="white_marble_inlay",
                role="cladding",
                x0=min_x + 1.0, x1=min_x + 1.5,
                z0=h.plinth_h, z1=roof_z,
                y0=front_y - 0.05, y1=front_y + 0.2,
                color=pal.wall_accent,
                material_type="marble",
                signature=True,
            ))

        # (14) Traditional Brick Vernacular: Brick Jali Lattice & Heavy Timber Lintels
        elif rec.sub_style == "brick_vernacular":
            up_win = next((o for o in self.front_openings if o.level >= 1), None)
            jx0 = (up_win.x0 - 0.5) if up_win else (min_x + 3.0)
            jx1 = (up_win.x1 + 0.5) if up_win else (jx0 + 5.0)
            self.facade_elements.append(FacadeElement(
                id="exposed_brick_jali_lattice_elem",
                element_type="exposed_brick_jali_lattice",
                role="screen",
                x0=jx0, x1=jx1,
                z0=h.get_floor_base_z(1) + 1.0, z1=h.get_floor_base_z(1) + 6.5,
                y0=front_y - 0.2, y1=front_y + 0.2,
                color=pal.wall_accent,
                material_type="brick",
                signature=True,
            ))
            for op in self.front_openings:
                self.facade_elements.append(FacadeElement(
                    id=f"timber_lintel_{op.id}",
                    element_type="timber_beam_lintel",
                    role="lintel",
                    x0=op.x0 - 0.6, x1=op.x1 + 0.6,
                    z0=op.z1, z1=op.z1 + 0.6,
                    y0=front_y - 0.2, y1=front_y + 0.25,
                    color=pal.frame_color,
                    material_type="timber",
                    signature=True,
                ))

        # 10. BOUNDARY WALL & GATE
        bw = self.boundary_wall
        self.facade_elements.append(FacadeElement(
            id="boundary_wall_front",
            element_type="boundary_wall",
            role="boundary_wall",
            x0=0.0, x1=self.plot_width,
            z0=0.0, z1=bw.height,
            y0=0.0, y1=0.75,
            color=pal.wall_base,
            material_type="plaster",
        ))
        self.facade_elements.append(FacadeElement(
            id="boundary_main_gate",
            element_type="main_gate",
            role="gate",
            x0=bw.main_gate_x0, x1=bw.main_gate_x1,
            z0=0.0, z1=bw.main_gate_h,
            y0=0.0, y1=0.2,
            color=pal.gate_color,
            material_type="metal",
        ))

        # 11. STOREY SOLID VOLUMES (built from each level's actual room footprints)
        for fl_idx, fl in enumerate(floors):
            if fl.get("roof"):
                continue
            lvl = int(fl.get("level", fl_idx))
            lvl_enc = [r for r in fl.get("rooms", []) if r.get("category") not in ("lawn", "outdoor", "void", "ots")]
            if lvl_enc:
                vx0 = min(float(r.get("x_ft", 0.0)) for r in lvl_enc)
                vx1 = max(float(r.get("x_ft", 0.0)) + float(r.get("w_ft", 0.0)) for r in lvl_enc)
                vy0 = min(float(r.get("y_ft", 0.0)) for r in lvl_enc)
                vy1 = max(float(r.get("y_ft", 0.0)) + float(r.get("l_ft", 0.0)) for r in lvl_enc)
                vz0 = h.get_floor_base_z(lvl)
                vz1 = vz0 + h.floor_to_floor_h
                self.facade_elements.append(FacadeElement(
                    id=f"storey_volume_fl{lvl}",
                    element_type="storey_volume",
                    role="volume",
                    x0=vx0, x1=vx1,
                    z0=vz0, z1=vz1,
                    y0=vy0, y1=vy1,
                    color=pal.wall_base if lvl == 0 else pal.wall_upper,
                    material_type="plaster",
                ))

        # Clamp all building facade elements within building front width (+ max 3ft for declared projections)
        for el in self.facade_elements:
            if el.role in ("boundary_wall", "plinth", "gate", "volume", "mumty"):
                continue
            max_proj = 3.0 if el.role in ("projection", "cantilever", "balcony") else 0.5
            el.x0 = max(min_x - max_proj, el.x0)
            el.x1 = min(max_x + max_proj, el.x1)

    def get_signature_elements(self) -> List[str]:
        """Returns the signature element types present in this facade."""
        sigs = [el.element_type for el in self.facade_elements if el.signature]
        return list(dict.fromkeys(sigs))

    def get_three_d_nodes(self) -> List[Dict[str, Any]]:
        """Returns canonical Three.js nodes for all concrete facade elements."""
        return [el.to_three_d_node() for el in self.facade_elements]

    def to_svg(self) -> str:
        """Generates a complete, canonical 2D vector SVG elevation from the facade elements."""
        w_ft = self.plot_width + 4.0
        h_ft = self.heights.get_mumty_top_z(self.storeys) + 6.0
        scale = 20.0  # 20 pixels per foot

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w_ft * scale} {h_ft * scale}" width="{w_ft * scale}" height="{h_ft * scale}">',
            f'  <rect width="100%" height="100%" fill="#F8FAFC" />',
        ]

        # Invert Z for SVG Y-coordinates (SVG (0,0) is top-left)
        ground_y = (h_ft - 2.0) * scale

        for el in self.facade_elements:
            sx = (el.x0 + 2.0) * scale
            sw = (el.x1 - el.x0) * scale
            sz = ground_y - (el.z1 * scale)
            sh = (el.z1 - el.z0) * scale
            fill = el.color if el.color != "none" else "transparent"
            svg_lines.append(
                f'  <rect id="{el.id}" data-type="{el.element_type}" data-signature="{str(el.signature).lower()}" '
                f'x="{sx:.2f}" y="{sz:.2f}" width="{sw:.2f}" height="{sh:.2f}" '
                f'fill="{fill}" stroke="{self.palette.frame_color}" stroke-width="1.0" />'
            )

        svg_lines.append('</svg>')
        return "\n".join(svg_lines)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "plot_width": self.plot_width,
            "plot_length": self.plot_length,
            "storeys": self.storeys,
            "has_mumty": self.has_mumty,
            "front_setback": self.front_setback,
            "heights": self.heights.to_dict(),
            "palette": self.palette.to_dict(),
            "style": self.style,
            "sub_style": self.sub_style,
            "boundary_wall": self.boundary_wall.to_dict(),
            "front_solids": self.front_solids,
            "front_openings": [o.to_dict() for o in self.front_openings],
            "cantilever_slabs": self.cantilever_slabs,
            "porch_columns": self.porch_columns,
            "railings": self.railings,
            "facade_elements": [el.to_dict() for el in self.facade_elements],
            "signature_elements": self.get_signature_elements(),
        }
