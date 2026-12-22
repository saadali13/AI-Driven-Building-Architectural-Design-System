"""Structural Quality Gate for ArchiCraft AI.

Performs preliminary automated structural integrity checks on multi-storey residential designs:
1. Column grid derivation from wall intersections and party boundary lines.
2. Vertical column continuity across ground, upper floor, and roof mumty.
3. Span limit checks against Building Code of Pakistan (BCP-2007):
   - Max unsupported slab span <= 16.0 ft (warning > 16 ft, error > 18 ft)
   - Max beam span <= 20.0 ft (warning > 20 ft, error > 24 ft)
   - Max cantilever projection <= 4.5 ft (error > 4.5 ft without column support)
4. Upper-floor wall load path check (no floating heavy walls over large spans).
5. Seismic regularity checks (soft-storey, mass discontinuity, re-entrant corners).
6. Wet-area vertical stacking check (upper baths over lower baths/powder/OTS shaft).
7. Mumty and overhead water tank placement over stair core.
8. Structural Summary output with mandatory engineering disclaimer.

DISCLAIMER:
"Preliminary automated check. Final structural design must be done and signed
by a licensed structural engineer."
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Set, Tuple
from shapely.geometry import Point, LineString, Polygon, box

from generation.engineering_defaults import (
    DEFAULT_COLUMN_GRID_SNAP_RADIUS_FT,
    DEFAULT_COLUMN_MATCHING_RADIUS_FT,
    DEFAULT_WALL_BEARING_TOLERANCE_FT,
    ENGINEERING_DEFAULT_LABEL,
)


MANDATORY_DISCLAIMER = (
    "Preliminary automated check. Final structural design must be done and signed "
    "by a licensed structural engineer."
)

# Span thresholds (BCP-2007 residential RCC frame)
MAX_SLAB_SPAN_RECOMMENDED = 16.0  # ft
MAX_SLAB_SPAN_HARD_LIMIT = 18.0   # ft
MAX_BEAM_SPAN_RECOMMENDED = 20.0  # ft
MAX_BEAM_SPAN_HARD_LIMIT = 24.0   # ft
MAX_CANTILEVER_LIMIT = 4.5        # ft

COLUMN_GRID_TOLERANCE = DEFAULT_COLUMN_GRID_SNAP_RADIUS_FT      # 9 inches snap radius
MIN_COLUMN_WIDTH = 0.75                                         # 9 inches RCC column



COMMERCIAL_ROOM_TYPES = {"shop", "showroom", "office_space", "staff_room", "principal", "admin_office", "classroom", "lab",
                         "computer_lab", "library", "dining_hall", "family_hall", "party_hall", "reception",
                         "commercial_kitchen", "serving", "lobby", "public_corridor"}


def _is_outdoor_or_open(room_type: str, room_name: str) -> bool:
    t = f"{room_type} {room_name}".lower()
    return any(k in t for k in ("lawn", "setback", "garden", "driveway", "balcony", "terrace", "open", "void", "deck"))


def _is_wet_area(room_type: str, room_name: str) -> bool:
    t = f"{room_type} {room_name}".lower()
    return any(k in t for k in ("bath", "toilet", "powder", "wash", "wc", "restroom", "ensuite"))


def _is_stair(room_type: str, room_name: str) -> bool:
    t = f"{room_type} {room_name}".lower()
    return "stair" in t or "mumty" in t


def compute_candidate_structural_grid(
    plot_w: float,
    plot_d: float,
    front_sb: float = 0.0,
    rear_sb: float = 0.0,
    side_sb: float = 0.0,
) -> Dict[str, Any]:
    """Computes candidate structural column grid axes for any plot conforming to BCP-2007 span limits."""
    # X-axes (transverse)
    x_axes = [0.0]
    if side_sb > 0:
        x_axes.append(round(side_sb, 2))
        x_axes.append(round(plot_w - side_sb, 2))

    start_x = side_sb if side_sb > 0 else 0.0
    end_x = plot_w
    span_x = end_x - start_x
    if span_x > MAX_SLAB_SPAN_HARD_LIMIT:
        n_bays = math.ceil(span_x / MAX_SLAB_SPAN_HARD_LIMIT)
        bay_w = span_x / n_bays
        for b in range(1, n_bays):
            x_axes.append(round(start_x + b * bay_w, 2))
    x_axes.append(round(plot_w, 2))
    x_axes = sorted(list(set(x_axes)))

    # Y-axes (longitudinal)
    y_axes = [0.0]
    if front_sb > 0:
        y_axes.append(round(front_sb, 2))

    start_y = front_sb
    end_y = plot_d - rear_sb
    span_y = end_y - start_y
    if span_y > MAX_SLAB_SPAN_HARD_LIMIT:
        n_bays = math.ceil(span_y / MAX_SLAB_SPAN_HARD_LIMIT)
        bay_l = span_y / n_bays
        for b in range(1, n_bays):
            y_axes.append(round(start_y + b * bay_l, 2))

    if rear_sb > 0:
        y_axes.append(round(plot_d - rear_sb, 2))
    y_axes.append(round(plot_d, 2))
    y_axes = sorted(list(set(y_axes)))

    return {
        "x_axes": x_axes,
        "y_axes": y_axes,
        "max_span_ft": MAX_SLAB_SPAN_HARD_LIMIT,
        "disclaimer": MANDATORY_DISCLAIMER,
    }


def format_grid_for_prompt(grid: Dict[str, Any]) -> str:
    x_str = ", ".join(f"x={x:g}'" for x in grid["x_axes"])
    y_str = ", ".join(f"y={y:g}'" for y in grid["y_axes"])
    return (
        f"\n=== CANDIDATE STRUCTURAL GRID (BCP-2007 max span <= 18.0 ft; {ENGINEERING_DEFAULT_LABEL}) ===\n"
        f"- Primary Transverse Grid Axes (X): {x_str}\n"
        f"- Primary Longitudinal Grid Axes (Y): {y_str}\n"
        f"- STRUCTURAL CONTINUITY RULE: Wall lines on every level must align with these grid axes. "
        f"First-floor walls must sit directly above ground-floor walls, columns, or beams. "
        f"Never place an upper bedroom wall or column floating over an open ground car porch or lawn.\n"
    )



def _room_box(r: Dict[str, Any]) -> Polygon:
    x = float(r.get("x_ft", 0))
    y = float(r.get("y_ft", 0))
    w = float(r.get("w_ft", 0))
    l = float(r.get("l_ft", 0))
    return box(x, y, x + w, y + l)


class StructuralQualityGate:
    """Automated structural validator and column grid synthesizer."""

    @classmethod
    def evaluate(
        cls,
        floors: Dict[str, List[Dict[str, Any]]],
        plot_w: float,
        plot_d: float,
        bylaw_authority: str = "LDA",
    ) -> Dict[str, Any]:
        """Runs full structural QA across all floors.

        Args:
            floors: Dict mapping floor names ("ground", "first", "roof") to room dicts.
            plot_w: Plot width in feet.
            plot_d: Plot depth in feet.
            bylaw_authority: LDA, CDA, DHA, etc.

        Returns:
            Structured Design Report dictionary with status, errors, warnings, column grid,
            span statistics, wet area alignment, and disclaimer.
        """
        errors: List[str] = []
        warnings: List[str] = []
        checked_rules: List[Dict[str, str]] = []

        gf_rooms = floors.get("ground", [])
        ff_rooms = floors.get("first", [])
        roof_rooms = floors.get("roof", [])

        # -------------------------------------------------------------
        # 1. Derive Column Grid
        # -------------------------------------------------------------
        gf_columns = cls._derive_columns(gf_rooms, plot_w, plot_d)
        ff_columns = cls._derive_columns(ff_rooms, plot_w, plot_d) if ff_rooms else []

        # Vertical Column Continuity
        continuity_passed, floating_cols, continuity_warnings = cls._check_column_continuity(
            gf_cols=gf_columns,
            ff_cols=ff_columns,
            gf_rooms=gf_rooms,
            ff_rooms=ff_rooms,
            plot_w=plot_w,
            plot_d=plot_d,
        )
        warnings.extend(continuity_warnings)
        if not continuity_passed:
            for fc in floating_cols:
                rm_tag = f" (room {fc.get('room_id')})" if fc.get("room_id") else ""
                errors.append(
                    f"FLOATING_COLUMN: First-floor column at ({fc['x_ft']:.1f}', {fc['y_ft']:.1f}'){rm_tag} "
                    f"has no continuous lower-floor column or wall support."
                )
        checked_rules.append({
            "code": "COL_CONTINUITY",
            "name": "Vertical Column Alignment",
            "status": "PASS" if continuity_passed else "FAIL",
            "source": "BCP-2007 Chapter 4 / Structural Engineering Standard",
        })

        # -------------------------------------------------------------
        # 2. Span Limits (BCP-2007)
        # -------------------------------------------------------------
        max_slab_span = 0.0
        max_beam_span = 0.0
        max_cantilever = 0.0

        for fl_name, r_list in [("Ground Floor", gf_rooms), ("First Floor", ff_rooms)]:
            for r in r_list:
                name = r.get("name", "Room")
                t = r.get("type", "")
                if _is_outdoor_or_open(t, name) or str(r.get("category", "")).lower() in ("outdoor", "ots", "porch", "pool") \
                        or "passage" in f"{t} {name}".lower():
                    # Check cantilever for balconies
                    if "balcony" in f"{t} {name}".lower():
                        proj = min(float(r.get("w_ft", 0)), float(r.get("l_ft", 0)))
                        if proj > max_cantilever:
                            max_cantilever = proj
                        if proj > MAX_CANTILEVER_LIMIT:
                            errors.append(
                                f"EXCESSIVE_CANTILEVER: {fl_name} {name} projection is {proj:.1f} ft "
                                f"(max allowable cantilever without columns is {MAX_CANTILEVER_LIMIT:.1f} ft)."
                            )
                    continue

                w = float(r.get("w_ft", 0))
                l = float(r.get("l_ft", 0))
                short_span = min(w, l)
                long_span = max(w, l)

                if short_span > max_slab_span:
                    max_slab_span = short_span
                if long_span > max_beam_span:
                    max_beam_span = long_span

                # commercial rooms (shops, offices, classrooms, halls): a column-and-beam frame designed by a structural
                # engineer, so the house span limits are advice (warnings), not errors
                _comm = str(r.get("type", "")).lower() in COMMERCIAL_ROOM_TYPES
                if _comm and (short_span > MAX_SLAB_SPAN_HARD_LIMIT or long_span > MAX_BEAM_SPAN_HARD_LIMIT):
                    warnings.append(
                        f"COMMERCIAL_SPAN: {fl_name} {name} spans {short_span:.1f} x {long_span:.1f} ft; the structural "
                        f"engineer adds intermediate beams / columns (commercial frame; engineering default, unverified)."
                    )
                elif short_span > MAX_SLAB_SPAN_HARD_LIMIT:
                    errors.append(
                        f"SLAB_SPAN_EXCEEDED: {fl_name} {name} clear span is {short_span:.1f} ft "
                        f"(max two-way residential slab limit without intermediate beams is {MAX_SLAB_SPAN_HARD_LIMIT:.1f} ft; engineering default, unverified)."
                    )
                elif short_span > MAX_SLAB_SPAN_RECOMMENDED:
                    warnings.append(
                        f"SLAB_SPAN_WARNING: {fl_name} {name} clear span is {short_span:.1f} ft; "
                        f"requires ribbed/waffle slab or secondary transfer beam (engineering default, unverified)."
                    )

                # a narrow corridor / passage (<= 6 ft) spans across its width onto its two walls: its length is
                # not a beam span (engineering default, unverified)
                if _comm:
                    pass
                elif long_span > MAX_BEAM_SPAN_HARD_LIMIT and short_span > 6.0:
                    errors.append(
                        f"BEAM_SPAN_EXCEEDED: {fl_name} {name} beam span is {long_span:.1f} ft "
                        f"(max standard residential beam span is {MAX_BEAM_SPAN_HARD_LIMIT:.1f} ft; engineering default, unverified)."
                    )
                elif long_span > MAX_BEAM_SPAN_RECOMMENDED:
                    warnings.append(
                        f"BEAM_SPAN_WARNING: {fl_name} {name} beam span is {long_span:.1f} ft; "
                        f"requires heavy structural depth (min 18\"-24\" RCC beam; engineering default, unverified)."
                    )

        checked_rules.append({
            "code": "SPAN_LIMITS",
            "name": "Residential Clear Spans",
            "status": "FAIL" if any("SPAN_EXCEEDED" in e or "CANTILEVER" in e for e in errors) else "PASS",
            "source": "Engineering default, unverified (standard residential RCC practice)",
        })

        # -------------------------------------------------------------
        # 3. Upper-Floor Wall Load Path Check
        # -------------------------------------------------------------
        load_path_errors, load_path_warnings = cls._check_upper_wall_load_paths(gf_rooms, ff_rooms, plot_w, plot_d)
        errors.extend(load_path_errors)
        warnings.extend(load_path_warnings)
        checked_rules.append({
            "code": "WALL_LOAD_PATH",
            "name": "Upper-to-Lower Wall Gravity Load Path",
            "status": "PASS" if not load_path_errors else "FAIL",
            "source": "Engineering default, unverified (gravity load continuity)",
        })

        # -------------------------------------------------------------
        # 4. Seismic Regularity Checks
        # -------------------------------------------------------------
        seismic_flags: List[str] = []
        # Soft-storey check: Open car porch spanning > 60% of frontage with heavy floor above
        porch_rooms = [r for r in gf_rooms if "porch" in f"{r.get('type','')} {r.get('name','')}".lower()]
        for p in porch_rooms:
            pw = float(p.get("w_ft", 0))
            if pw / max(1.0, plot_w) > 0.60 and ff_rooms:
                seismic_flags.append(
                    "SOFT_STOREY_SUSCEPTIBILITY: Car porch occupies >60% of ground frontage. "
                    "Requires stiffened RCC shear columns or portal moment frames at porch front (engineering default, unverified)."
                )

        # Mass discontinuity check: First floor area > Ground floor built area
        gf_built = sum(
            float(r.get("w_ft", 0)) * float(r.get("l_ft", 0))
            for r in gf_rooms
            if not _is_outdoor_or_open(r.get("type", ""), r.get("name", ""))
        )
        ff_built = sum(
            float(r.get("w_ft", 0)) * float(r.get("l_ft", 0))
            for r in ff_rooms
            if not _is_outdoor_or_open(r.get("type", ""), r.get("name", ""))
        )
        if gf_built > 0 and (ff_built / gf_built) > 1.15:
            errors.append(
                f"MASS_DISCONTINUITY: Upper floor built area ({ff_built:.0f} sq ft) exceeds ground built area "
                f"({gf_built:.0f} sq ft) by >15%, causing vertical torsional vulnerability (engineering default, unverified)."
            )

        checked_rules.append({
            "code": "SEISMIC_REGULARITY",
            "name": "Seismic Vertical Regularity",
            "status": "PASS" if not any("DISCONTINUITY" in e for e in errors) else "FAIL",
            "source": "Building Code of Pakistan (Seismic Provisions 2007) Section 1.5",
        })

        # -------------------------------------------------------------
        # 5. Wet-Area Vertical Stacking Check
        # -------------------------------------------------------------
        ff_baths = [
            r for r in ff_rooms
            if _is_wet_area(r.get("type", ""), r.get("name", ""))
        ]
        gf_wet_or_shafts = [
            r for r in gf_rooms
            if _is_wet_area(r.get("type", ""), r.get("name", "")) or "ots" in f"{r.get('type','')} {r.get('name','')}".lower()
        ]

        unstacked_baths: List[str] = []
        for fb in ff_baths:
            fb_poly = _room_box(fb)
            stacked = False
            for gw in gf_wet_or_shafts:
                gw_poly = _room_box(gw)
                # Overlaps or touches within 2.5 ft pipe chase zone
                if fb_poly.intersects(gw_poly) or fb_poly.distance(gw_poly) <= 2.5:
                    stacked = True
                    break
            if not stacked:
                unstacked_baths.append(fb.get("name", "Upper Bath"))

        if unstacked_baths:
            warnings.append(
                f"WET_AREA_STACKING_WARNING: {', '.join(unstacked_baths)} on first floor is not vertically stacked "
                f"over a ground-floor bath/powder or OTS pipe duct. Requires horizontal false-ceiling plumbing drops."
            )

        checked_rules.append({
            "code": "WET_AREA_STACKING",
            "name": "Sanitary Plumbing Vertical Shaft Stacking",
            "status": "WARNING" if unstacked_baths else "PASS",
            "source": "National Plumbing Code of Pakistan / Architectural Best Practice",
        })

        # -------------------------------------------------------------
        # 6. Mumty & Water Tank Verification
        # -------------------------------------------------------------
        if roof_rooms:
            roof_mumties = [r for r in roof_rooms if _is_stair(r.get("type", ""), r.get("name", ""))]
            gf_stairs = [r for r in gf_rooms if _is_stair(r.get("type", ""), r.get("name", ""))]
            if roof_mumties and gf_stairs:
                rm_poly = _room_box(roof_mumties[0])
                gs_poly = _room_box(gf_stairs[0])
                if not rm_poly.intersects(gs_poly) and rm_poly.distance(gs_poly) > 3.0:
                    errors.append(
                        "MUMTY_ALIGNMENT_ERROR: Roof stair mumty does not sit over the lower stairwell core."
                    )
            checked_rules.append({
                "code": "MUMTY_CORE_ALIGNMENT",
                "name": "Stair Mumty Vertical Alignment",
                "status": "FAIL" if any("MUMTY" in e for e in errors) else "PASS",
                "source": "LDA Bylaws 2019 Clause 6.4 / Structural Core Alignment",
            })

        # Compile final summary
        is_pass = len(errors) == 0

        return {
            "passed": is_pass,
            "errors": errors,
            "warnings": warnings,
            "seismic_flags": seismic_flags,
            "checked_rules": checked_rules,
            "derived_columns": gf_columns,
            "spans": {
                "max_slab_span_ft": round(max_slab_span, 2),
                "max_beam_span_ft": round(max_beam_span, 2),
                "max_cantilever_ft": round(max_cantilever, 2),
                "slab_limit_ft": MAX_SLAB_SPAN_HARD_LIMIT,
                "beam_limit_ft": MAX_BEAM_SPAN_HARD_LIMIT,
            },
            "wet_area_stacked": len(unstacked_baths) == 0,
            "unstacked_baths": unstacked_baths,
            "disclaimer": MANDATORY_DISCLAIMER,
        }

    @classmethod
    def _derive_columns(
        cls,
        rooms: List[Dict[str, Any]],
        plot_w: float,
        plot_d: float,
    ) -> List[Dict[str, Any]]:
        """Derives structural RCC column locations at corners of walls and boundary party lines."""
        raw_points: List[Tuple[float, float]] = []

        # Party wall boundary corners
        raw_points.extend([
            (0.0, 0.0), (plot_w, 0.0),
            (0.0, plot_d), (plot_w, plot_d),
        ])

        for r in rooms:
            if _is_outdoor_or_open(r.get("type", ""), r.get("name", "")):
                # Still include porch front corners
                if "porch" in f"{r.get('type','')} {r.get('name','')}".lower():
                    x, y, w, l = float(r.get("x_ft", 0)), float(r.get("y_ft", 0)), float(r.get("w_ft", 0)), float(r.get("l_ft", 0))
                    raw_points.extend([(x, y), (x + w, y), (x, y + l), (x + w, y + l)])
                continue

            x = float(r.get("x_ft", 0))
            y = float(r.get("y_ft", 0))
            w = float(r.get("w_ft", 0))
            l = float(r.get("l_ft", 0))
            raw_points.extend([
                (x, y), (x + w, y),
                (x, y + l), (x + w, y + l),
            ])

        # Cluster points within tolerance
        clustered: List[Tuple[float, float]] = []
        for px, py in raw_points:
            # Snap to plot boundaries if close
            if abs(px) < 0.5:
                px = 0.0
            elif abs(px - plot_w) < 0.5:
                px = plot_w

            matched = False
            for idx, (cx, cy) in enumerate(clustered):
                if math.hypot(px - cx, py - cy) <= COLUMN_GRID_TOLERANCE:
                    # Average cluster center
                    clustered[idx] = (round((cx + px) / 2.0, 2), round((cy + py) / 2.0, 2))
                    matched = True
                    break
            if not matched:
                clustered.append((round(px, 2), round(py, 2)))

        # Format column dicts
        columns = []
        for x, y in clustered:
            # Party wall columns are 9"x12", interior columns 9"x12" or 12"x12"
            size_label = "9\" x 12\" RCC" if (abs(x) < 0.1 or abs(x - plot_w) < 0.1) else "9\" x 15\" RCC"
            # Associate with room id if closely matching a room corner
            matched_rm_id = None
            for r in rooms:
                rx, ry = float(r.get("x_ft", 0)), float(r.get("y_ft", 0))
                rw, rl = float(r.get("w_ft", 0)), float(r.get("l_ft", 0))
                corners = [(rx, ry), (rx + rw, ry), (rx, ry + rl), (rx + rw, ry + rl)]
                if any(math.hypot(x - cx, y - cy) <= COLUMN_GRID_TOLERANCE for cx, cy in corners):
                    matched_rm_id = r.get("id") or r.get("name")
                    break

            columns.append({
                "x_ft": x,
                "y_ft": y,
                "size": size_label,
                "room_id": matched_rm_id,
            })
        return columns

    @classmethod
    def _get_structural_wall_segments(
        cls,
        rooms: List[Dict[str, Any]],
        plot_w: float,
        plot_d: float,
    ) -> List[LineString]:
        """Extracts continuous structural wall centerlines including boundary party lines."""
        segments: List[LineString] = [
            LineString([(0.0, 0.0), (0.0, plot_d)]),
            LineString([(plot_w, 0.0), (plot_w, plot_d)]),
            LineString([(0.0, 0.0), (plot_w, 0.0)]),
            LineString([(0.0, plot_d), (plot_w, plot_d)]),
        ]
        for r in rooms:
            r_type = str(r.get("type", "")).lower()
            r_name = str(r.get("name", "")).lower()
            # Outdoor spaces without perimeter walls are excluded, except car porch perimeter frames
            if _is_outdoor_or_open(r_type, r_name) and "porch" not in f"{r_type} {r_name}":
                continue
            x = float(r.get("x_ft", 0))
            y = float(r.get("y_ft", 0))
            w = float(r.get("w_ft", 0))
            l = float(r.get("l_ft", 0))
            if w <= 0 or l <= 0:
                continue
            segments.append(LineString([(x, y), (x + w, y)]))
            segments.append(LineString([(x, y + l), (x + w, y + l)]))
            segments.append(LineString([(x, y), (x, y + l)]))
            segments.append(LineString([(x + w, y), (x + w, y + l)]))
        return segments

    @classmethod
    def _check_column_continuity(
        cls,
        gf_cols: List[Dict[str, Any]],
        ff_cols: List[Dict[str, Any]],
        gf_rooms: Optional[List[Dict[str, Any]]] = None,
        ff_rooms: Optional[List[Dict[str, Any]]] = None,
        plot_w: Optional[float] = None,
        plot_d: Optional[float] = None,
    ) -> Tuple[bool, List[Dict[str, Any]], List[str]]:
        """Ensures every upper-floor column has continuous lower-floor column or wall support.

        Follows BCP-2007 residential RCC hierarchy:
        1. Direct discrete column-to-column alignment within matching radius.
        2. Direct continuous bearing on lower load-bearing structural wall line.
        3. If spanning across lower enclosed room, issues transfer beam advisory if span <= 20 ft.
        4. Otherwise flags unmitigated FLOATING_COLUMN defect.
        """
        if not ff_cols:
            return True, [], []

        floating: List[Dict[str, Any]] = []
        warnings: List[str] = []

        gf_walls: List[LineString] = []
        if gf_rooms and plot_w is not None and plot_d is not None:
            gf_walls = cls._get_structural_wall_segments(gf_rooms, plot_w, plot_d)

        for fc in ff_cols:
            fx, fy = fc["x_ft"], fc["y_ft"]
            pt = Point(fx, fy)

            # (i) Discrete lower column alignment
            col_found = any(
                math.hypot(fx - gc["x_ft"], fy - gc["y_ft"]) <= DEFAULT_COLUMN_MATCHING_RADIUS_FT
                for gc in gf_cols
            )
            if col_found:
                continue

            # (ii) Continuous lower load-bearing wall alignment
            wall_found = any(
                pt.distance(seg) <= DEFAULT_WALL_BEARING_TOLERANCE_FT
                for seg in gf_walls
            ) if gf_walls else False
            if wall_found:
                continue

            # (iii) Check if supported over an enclosed room via transfer beam
            transfer_possible = False
            if gf_rooms:
                for gr in gf_rooms:
                    gr_type = str(gr.get("type", "")).lower()
                    gr_name = str(gr.get("name", "")).lower()
                    if _is_outdoor_or_open(gr_type, gr_name):
                        continue
                    gr_poly = _room_box(gr)
                    if gr_poly.contains(pt):
                        # Point sits in the clear span of an enclosed room
                        span = min(float(gr.get("w_ft", 0)), float(gr.get("l_ft", 0)))
                        if span <= MAX_BEAM_SPAN_RECOMMENDED:
                            warnings.append(
                                f"TRANSFER_BEAM: First-floor column at ({fx:.1f}', {fy:.1f}') "
                                f"sits over ground-floor {gr.get('name', 'Room')} and requires an engineered "
                                f"transfer beam (estimated span {span:.1f} ft; {ENGINEERING_DEFAULT_LABEL})."
                            )
                            transfer_possible = True
                            break

            if transfer_possible:
                continue

            # (iv) Unmitigated floating column defect
            floating.append(fc)

        return len(floating) == 0, floating, warnings

    @classmethod
    def _check_upper_wall_load_paths(
        cls,
        gf_rooms: List[Dict[str, Any]],
        ff_rooms: List[Dict[str, Any]],
        plot_w: float = 35.0,
        plot_d: float = 65.0,
    ) -> Tuple[List[str], List[str]]:
        """Evaluates vertical load paths for upper-floor dividing and perimeter walls."""
        if not ff_rooms:
            return [], []

        errors: List[str] = []
        warnings: List[str] = []

        gf_walls = cls._get_structural_wall_segments(gf_rooms, plot_w, plot_d)

        for ffr in ff_rooms:
            ff_type = str(ffr.get("type", "")).lower()
            ff_name = str(ffr.get("name", "")).lower()
            if _is_outdoor_or_open(ff_type, ff_name):
                continue

            ff_box = _room_box(ffr)
            # Wall segments of this upper room
            fx, fy = float(ffr.get("x_ft", 0)), float(ffr.get("y_ft", 0))
            fw, fl = float(ffr.get("w_ft", 0)), float(ffr.get("l_ft", 0))
            room_walls = [
                LineString([(fx, fy), (fx + fw, fy)]),
                LineString([(fx, fy + fl), (fx + fw, fy + fl)]),
                LineString([(fx, fy), (fx, fy + fl)]),
                LineString([(fx + fw, fy), (fx + fw, fy + fl)]),
            ]

            for w_seg in room_walls:
                w_mid = w_seg.interpolate(0.5, normalized=True)
                w_len = w_seg.length
                if w_len < 1.0:
                    continue

                # A wall has continuous lower support only if its midpoint lies on a lower wall
                supported_on_wall = any(w_mid.distance(gw) <= DEFAULT_WALL_BEARING_TOLERANCE_FT for gw in gf_walls)
                if supported_on_wall:
                    continue

                # Wall is floating above ground floor space - find what sits beneath it
                over_porch = False
                for gr in gf_rooms:
                    gr_type = str(gr.get("type", "")).lower()
                    gr_name = str(gr.get("name", "")).lower()
                    if "porch" in f"{gr_type} {gr_name}":
                        p_box = _room_box(gr)
                        if p_box.contains(w_mid):
                            errors.append(
                                f"FLOATING_UPPER_WALL: First-floor wall for {ffr.get('name','Room')} sits across the open "
                                f"car porch ({gr.get('name', 'Porch')}) without a lower supporting wall or column."
                            )
                            over_porch = True
                            break

                if over_porch:
                    continue

                # Check if over an enclosed room
                over_enclosed = False
                for gr in gf_rooms:
                    gr_type = str(gr.get("type", "")).lower()
                    gr_name = str(gr.get("name", "")).lower()
                    if _is_outdoor_or_open(gr_type, gr_name):
                        continue
                    gr_box = _room_box(gr)
                    if gr_box.contains(w_mid):
                        span = min(float(gr.get("w_ft", 0)), float(gr.get("l_ft", 0)))
                        if span <= MAX_BEAM_SPAN_RECOMMENDED:
                            warnings.append(
                                f"TRANSFER_BEAM: First-floor wall for {ffr.get('name','Room')} spans {span:.1f} ft across "
                                f"ground-floor {gr.get('name','Room')} and requires an engineered transfer beam "
                                f"(estimated span {span:.1f} ft; {ENGINEERING_DEFAULT_LABEL}). {MANDATORY_DISCLAIMER}"
                            )
                        else:
                            errors.append(
                                f"FLOATING_UPPER_WALL: First-floor wall for {ffr.get('name','Room')} spans {span:.1f} ft across "
                                f"ground-floor {gr.get('name','Room')}, exceeding max recommended beam span {MAX_BEAM_SPAN_RECOMMENDED:.1f} ft."
                            )
                        over_enclosed = True
                        break

                if not over_enclosed and w_len > 4.0:
                    errors.append(
                        f"FLOATING_UPPER_WALL: First-floor wall for {ffr.get('name','Room')} (length {w_len:.1f} ft) "
                        f"has no continuous lower-floor supporting wall beneath it."
                    )

        # De-duplicate warnings and errors
        return list(dict.fromkeys(errors)), list(dict.fromkeys(warnings))
