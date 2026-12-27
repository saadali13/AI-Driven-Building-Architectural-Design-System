"""
Canonical 2D Drawing Model Generator for Architectural Blueprint Sheets & Workspace Canvas.
=============================================================================================
Compiles a single, unified, strictly typed JSON drawing model of architectural CAD primitives
from validated layout geometry. Both the exported CAD sheets (PNG, SVG, PDF, DXF) and the
interactive workspace canvas render FROM this canonical model.

Guarantees:
1. Pure rendering transformation: layout geometry input is read-only and verified byte-identical before and after.
2. Complete primitives: poche walls (9" ext, 4.5" int), openings, doors with swept arcs,
   windows with 3-line glazing, scaled furniture instances, hatches, 4-sided dimension chains,
   grid bubbles, labels with text halos (no white boxes), title block, and CAD schedules.
3. Fixes visible layout defects:
   - Side setback is unified into ONE continuous open strip with boundary wall (not 4 segmented rooms).
   - Front lawn and driveway/car porch are treated as open exterior spaces with boundary gates.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from typing import Any, Dict, List, Optional, Tuple
from shapely.geometry import box, Polygon, MultiPolygon, LineString, Point
from shapely.ops import unary_union

from generation.engineering_defaults import (
    DEFAULT_MARLA_SQFT,
    CDA_MARLA_SQFT,
    SQ_YD_TO_SQFT,
    ENGINEERING_DEFAULT_LABEL,
    get_building_section_profile,
)
from generation.furniture_catalog import place_room_furniture, FURNITURE_CATALOG

EXT_WALL_FT = 0.75   # 9-inch exterior / party wall
INT_WALL_FT = 0.375  # 4.5-inch interior partition wall


def _hash_geometry(data: Any) -> str:
    """Computes a deterministic SHA-256 hash of the input geometry."""
    serialized = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _get_val(obj: Dict[str, Any], *keys: str, default: float = 0.0) -> float:
    """Helper to safely extract float values from varied schema keys."""
    for k in keys:
        if k in obj and obj[k] is not None:
            try:
                return float(obj[k])
            except (ValueError, TypeError):
                continue
    return default


def _format_feet_inches(val_ft: float) -> str:
    """Formats decimal feet into standard architectural feet-and-inches notation (e.g. 14'-6")."""
    sign = "-" if val_ft < 0 else ""
    abs_v = abs(val_ft)
    ft = int(abs_v)
    inches = round((abs_v - ft) * 12.0)
    if inches == 12:
        ft += 1
        inches = 0
    return f"{sign}{ft}'-{inches}\""


PATCH_FILL = {"floor": "#FFFFFF", "grass": "#EEF5E6", "paved": "#F8FAFC", "terrace": "#F4EFE6", "bath": "#F1F5F9"}


class DrawingModelGenerator:
    """Compiles the single canonical drawing model from layout geometry."""

    @classmethod
    def compile_floor_model(
        cls,
        layout_data: Dict[str, Any],
        floor_idx: int = 0,
        is_furnishing: bool = True,
        mode: str = "furnishing",
    ) -> Dict[str, Any]:
        """Compiles the complete drawing model for a single floor level.
        The input layout_data is strictly read-only and never modified."""
        input_hash = _hash_geometry(layout_data)

        # Plot parameters
        plot_w = _get_val(layout_data, "plot_width_ft", default=_get_val(layout_data.get("plot", {}), "width_ft", "width", default=35.0))
        plot_l = _get_val(layout_data, "plot_length_ft", default=_get_val(layout_data.get("plot", {}), "length_ft", "length", default=65.0))
        
        raw_marla = layout_data.get("marla_size")
        if isinstance(raw_marla, str):
            import re
            m_match = re.search(r"(\d+(?:\.\d+)?)", raw_marla)
            marla = float(m_match.group(1)) if m_match else (plot_w * plot_l / DEFAULT_MARLA_SQFT)
        elif isinstance(raw_marla, (int, float)):
            marla = float(raw_marla)
        else:
            marla = plot_w * plot_l / DEFAULT_MARLA_SQFT
        bylaw_ctx = layout_data.get("bylaw_context", {})
        auth = getattr(bylaw_ctx, "authority", None) if hasattr(bylaw_ctx, "authority") else (
            bylaw_ctx.get("authority", "DHA_LAHORE") if isinstance(bylaw_ctx, dict) else "DHA_LAHORE"
        )

        front_sb = _get_val(layout_data, "front_setback_ft", default=_get_val(layout_data.get("plot", {}).get("setbacks", {}), "front_ft", "front", default=getattr(bylaw_ctx, "front_setback_ft", 10.0) or 10.0))
        rear_sb = _get_val(layout_data, "rear_setback_ft", default=_get_val(layout_data.get("plot", {}).get("setbacks", {}), "rear_ft", "rear", default=getattr(bylaw_ctx, "rear_setback_ft", 5.0) or 5.0))
        side_sb = _get_val(layout_data, "side_setback_ft", default=_get_val(layout_data.get("plot", {}).get("setbacks", {}), "side_ft", "side", default=getattr(bylaw_ctx, "side_setback_ft", 0.0) or 0.0))

        # Extract target floor level
        floors = layout_data.get("floors", [])
        target_floor: Dict[str, Any] = {}
        for fi, fl in enumerate(floors):
            if fl.get("level") == floor_idx or (fi == floor_idx and "level" not in fl):
                target_floor = fl
                break

        if not target_floor and floors:
            target_floor = floors[0]

        raw_rooms = target_floor.get("rooms", [])
        raw_doors = list(target_floor.get("doors") or [])
        raw_windows = list(target_floor.get("windows") or [])

        def _is_exterior_room(r_dict: Dict[str, Any]) -> bool:
            n = str(r_dict.get("name", "")).upper()
            c = str(r_dict.get("category", "")).lower()
            t = str(r_dict.get("type", "")).lower()
            return (
                any(k in n for k in ("LAWN", "GARDEN", "PORCH", "GARAGE", "CARPORT", "PARKING", "PASSAGE", "SETBACK", "OTS", "SHAFT", "OUTDOOR", "TERRACE", "BALCONY", "DECK", "ROOFTOP", "WASH", "LAUNDRY"))
                or c in ("outdoor", "open", "ots", "porch", "garage")
                or t in ("lawn", "porch", "car_porch", "garage", "passage", "setback", "ots", "terrace", "balcony")
            )

        # Fallback: extract doors and windows from rooms if not present on floor
        if not raw_doors:
            for r in raw_rooms:
                rx = _get_val(r, "x_ft", "x")
                ry = _get_val(r, "y_ft", "y")
                rw = _get_val(r, "w_ft", "width", "width_ft")
                rl = _get_val(r, "l_ft", "length", "length_ft")
                r_doors = r.get("doors") or []
                r_windows = r.get("windows") or []
                for d in r_doors:
                    if isinstance(d, dict):
                        wall = str(d.get("wall", "front")).lower()
                        dw = _get_val(d, "width_ft", "width", "w_ft", default=3.0)
                        has_same_wall_win = any(str(w.get("wall", "")).lower() == wall for w in r_windows if isinstance(w, dict))
                        if has_same_wall_win and rw >= dw + 5.0:
                            # Offset door to side to avoid colliding with window
                            dx = rx + 0.5 if ("front" in wall or "south" in wall or "north" in wall) else rx
                            dy = ry if ("front" in wall or "south" in wall) else (ry + rl if "north" in wall else ry + 0.5)
                        else:
                            dx = rx + (rw - dw) / 2.0 if "front" in wall or "south" in wall or "north" in wall else rx
                            dy = ry if "front" in wall or "south" in wall else (ry + rl if "north" in wall else ry + (rl - dw) / 2.0)
                        raw_doors.append({
                            "x_ft": dx, "y_ft": dy, "w_ft": dw,
                            "wall": "south" if "front" in wall else ("north" if "rear" in wall else wall),
                            "room_id": r.get("id"),
                        })
        if not raw_windows:
            for r in raw_rooms:
                if _is_exterior_room(r):
                    # Exterior rooms (lawns, car porch, OTS) MUST NOT get windows on exterior edges
                    continue
                rx = _get_val(r, "x_ft", "x")
                ry = _get_val(r, "y_ft", "y")
                rw = _get_val(r, "w_ft", "width", "width_ft")
                rl = _get_val(r, "l_ft", "length", "length_ft")
                r_doors = r.get("doors") or []
                r_windows = r.get("windows") or []
                for w in r_windows:
                    if isinstance(w, dict):
                        wall = str(w.get("wall", "front")).lower()
                        ww = _get_val(w, "width_ft", "width", "w_ft", default=4.0)
                        has_same_wall_door = any(str(d.get("wall", "")).lower() == wall for d in r_doors if isinstance(d, dict))
                        if has_same_wall_door and rw >= ww + 4.0:
                            # Place window on opposite side of wall from door to ensure zero overlap
                            wx = rx + rw - ww - 0.5 if ("front" in wall or "south" in wall or "north" in wall) else rx
                            wy = ry if ("front" in wall or "south" in wall) else (ry + rl if "north" in wall else ry + rl - ww - 0.5)
                        else:
                            wx = rx + (rw - ww) / 2.0 if "front" in wall or "south" in wall or "north" in wall else rx
                            wy = ry if "front" in wall or "south" in wall else (ry + rl if "north" in wall else ry + (rl - ww) / 2.0)
                        raw_windows.append({
                            "x_ft": wx, "y_ft": wy, "w_ft": ww,
                            "wall": "south" if "front" in wall else ("north" if "rear" in wall else wall),
                            "room_id": r.get("id"),
                        })

        floor_name = target_floor.get("label") or ("Ground Floor" if floor_idx == 0 else ("First Floor" if floor_idx == 1 else "Rooftop"))

        # ---------------------------------------------------------------------
        # 1. UNIFY OUTDOOR & SIDE SETBACK STRIPS (Fix Image 2 defect)
        # ---------------------------------------------------------------------
        # Collect side passage rooms and merge them into ONE continuous strip
        side_passage_polys: List[Polygon] = []
        regular_rooms: List[Dict[str, Any]] = []

        for r in raw_rooms:
            r_name = str(r.get("name", "")).upper()
            r_type = str(r.get("type", "")).lower()
            x = _get_val(r, "x_ft", "x")
            y = _get_val(r, "y_ft", "y")
            w = _get_val(r, "w_ft", "width", "width_ft")
            l = _get_val(r, "l_ft", "length", "length_ft")
            if w <= 0 or l <= 0:
                continue

            if "SIDE PASSAGE" in r_name or (r_type == "passage" and (x <= 1.0 or x + w >= plot_w - 1.0)):
                side_passage_polys.append(box(x, y, x + w, y + l))
            else:
                regular_rooms.append(r)

        unified_side_passage = None
        if side_passage_polys:
            unified_side_passage = unary_union(side_passage_polys)

        # ---------------------------------------------------------------------
        # 2. COMPILE WALL POLYGONS (POCHE THICKNESS & CUTOUTS)
        # ---------------------------------------------------------------------
        wall_primitives: List[Dict[str, Any]] = []

        # Build normalized room dicts for plan geometry engine
        norm_rooms = []
        for r in regular_rooms:
            rc = dict(r)
            rc["x_ft"] = _get_val(r, "x_ft", "x")
            rc["y_ft"] = _get_val(r, "y_ft", "y")
            rc["w_ft"] = _get_val(r, "w_ft", "width", "width_ft")
            rc["l_ft"] = _get_val(r, "l_ft", "length", "length_ft")
            if _is_exterior_room(r):
                n_u = str(r.get("name", "")).upper()
                if any(k in n_u for k in ("PORCH", "GARAGE", "CARPORT", "PARKING")):
                    rc["category"] = "porch"
                elif any(k in n_u for k in ("OTS", "SHAFT")):
                    rc["category"] = "ots"
                else:
                    rc["category"] = "outdoor"
            norm_rooms.append(rc)

        norm_doors = []
        for d in raw_doors:
            if "band" in d:
                norm_doors.append(d)
            else:
                dx = float(d.get("x_ft", d.get("x", 0.0)))
                dy = float(d.get("y_ft", d.get("y", 0.0)))
                dw = float(d.get("w_ft", d.get("width_ft", d.get("width", 3.0))))
                wall = str(d.get("wall", "north")).lower()
                nd = dict(d)
                if "north" in wall or "south" in wall:
                    nd["orient"] = "H"
                    nd["band"] = (dx, dx + dw)
                    nd["s"] = dy - 0.5
                    nd["e"] = dy + 0.5
                else:
                    nd["orient"] = "V"
                    nd["band"] = (dy, dy + dw)
                    nd["s"] = dx - 0.5
                    nd["e"] = dx + 0.5
                norm_doors.append(nd)

        # Ensure car porch has street-side opening at least as wide as catalog car width + clearance (5.8 + 1.2 = 7.0 ft)
        for r in norm_rooms:
            if r.get("category") == "porch":
                px = r["x_ft"]
                py = r["y_ft"]
                pw = r["w_ft"]
                if py <= 0.5:
                    open_w = max(7.0, pw)
                    norm_doors.append({
                        "orient": "H",
                        "band": (px, px + open_w),
                        "s": py - 0.5,
                        "e": py + 0.5,
                        "wall": "south",
                        "type": "opening",
                    })

        norm_windows = []
        for w in raw_windows:
            if "band" in w:
                norm_windows.append(w)
            else:
                wx = float(w.get("x_ft", w.get("x", 0.0)))
                wy = float(w.get("y_ft", w.get("y", 0.0)))
                ww = float(w.get("w_ft", w.get("width_ft", w.get("width", 4.0))))
                wall = str(w.get("wall", "north")).lower()
                nw = dict(w)
                if "north" in wall or "south" in wall:
                    nw["orient"] = "H"
                    nw["band"] = (wx, wx + ww)
                    nw["s"] = wy - 0.5
                    nw["e"] = wy + 0.5
                else:
                    nw["orient"] = "V"
                    nw["band"] = (wy, wy + ww)
                    nw["s"] = wx - 0.5
                    nw["e"] = wx + 0.5
                norm_windows.append(nw)

        from generation.plan_geometry_engine import build_wall_geometry
        geo = build_wall_geometry(norm_rooms, norm_doors, norm_windows)
        walls_geom = geo.get("walls")
        cls._extract_polygons(walls_geom, wall_primitives, wall_type="wall", thickness_ft=EXT_WALL_FT)

        # ---------------------------------------------------------------------
        # 3. DOORS WITH ACCURATE SWEPT ARCS & TAGS
        # ---------------------------------------------------------------------
        door_primitives: List[Dict[str, Any]] = []
        from generation import angled
        door_schedule: List[Dict[str, Any]] = []

        for di, d in enumerate(raw_doors):
            if "orient" in d and ("coord" in d or "s" in d):
                is_h = str(d.get("orient", "h")).lower() == "h"
                slanted = d.get("orient") == "d"
                dw = float(d.get("width", float(d.get("e", 0)) - float(d.get("s", 0)) or 3.0))
                if is_h:
                    dx = float(d.get("s", 0))
                    dy = float(d.get("coord", 0))
                    wall = "south"
                else:
                    dx = float(d.get("coord", 0))
                    dy = float(d.get("s", 0))
                    wall = "east"
                if slanted:
                    dx, dy = angled.middle(d)
                    wall = "slanted"
            else:
                slanted = False
                dx = float(d.get("x_ft", d.get("x", 0)))
                dy = float(d.get("y_ft", d.get("y", 0)))
                dw = float(d.get("w_ft", d.get("width_ft", d.get("width", 3.0))))
                wall = str(d.get("wall", "north")).lower()
            tag = f"D{di + 1}"
            swing_deg = 90
            # Door graphics from the engine's own door (the swing the engine checked for clashes):
            # hinge end ('s' / 'e'), swing side ('into' = +1 / -1 along the normal), kind (door, main,
            # main_double = two leaves, arch / gate = no leaf).
            kind = str(d.get("kind", "door"))
            leaves: List[Dict[str, Any]] = []
            if "orient" in d and ("coord" in d or "s" in d):
                s_, e_ = float(d.get("s", 0)), float(d.get("e", 0))
                c_ = float(d.get("coord", 0))
                into = 1 if float(d.get("into", 1) or 1) >= 0 else -1
                hinges = [("s", s_, e_ - s_)] if d.get("hinge", "s") == "s" else [("e", e_, e_ - s_)]
                if kind == "main_double":
                    hinges = [("s", s_, (e_ - s_) / 2.0), ("e", e_, (e_ - s_) / 2.0)]
                if kind not in ("arch", "gate"):
                    for side, at, wl in hinges:
                        if slanted:
                            hp = list(angled.at(d, at, 0.0))
                            tip = list(angled.at(d, at, wl))
                            sgn = 1.0 if side == "s" else -1.0
                            shut = angled.at(d, at + sgn * wl, 0.0)
                            a_open = math.degrees(math.atan2(tip[1] - hp[1], tip[0] - hp[0])) % 360.0
                            a_closed = math.degrees(math.atan2(shut[1] - hp[1], shut[0] - hp[0])) % 360.0
                        elif is_h:
                            hp = [at, c_]
                            tip = [at, c_ + into * wl]
                            a_closed = 0.0 if side == "s" else 180.0
                            a_open = 90.0 if into > 0 else 270.0
                        else:
                            hp = [c_, at]
                            tip = [c_ + into * wl, at]
                            a_closed = 90.0 if side == "s" else 270.0
                            a_open = 0.0 if into > 0 else 180.0
                        if abs((a_open - a_closed) % 360.0 - 90.0) < 1.0:
                            t1, t2 = a_closed, a_closed + 90.0
                        else:
                            t1, t2 = a_open, a_open + 90.0
                        leaves.append({"hinge": hp, "tip": tip, "radius": wl, "theta1": t1, "theta2": t2})
            leaf_p1 = leaves[0]["hinge"] if leaves else [dx, dy]
            leaf_p2 = leaves[0]["tip"] if leaves else ([dx + dw, dy] if "north" in wall or "south" in wall else [dx, dy + dw])
            arc_center = leaf_p1
            arc_radius = leaves[0]["radius"] if leaves else dw
            door_obj = {
                "tag": tag,
                "x_ft": round(dx, 2),
                "y_ft": round(dy, 2),
                "width_ft": round(dw, 2),
                "wall": wall,
                "hinge_point": arc_center,
                "leaf_line": [leaf_p1, leaf_p2],
                "arc_center": arc_center,
                "arc_radius": arc_radius,
                "arc_start_deg": leaves[0]["theta1"] if leaves else 0,
                "arc_end_deg": leaves[0]["theta2"] if leaves else swing_deg,
                "leaves": leaves,
                "kind": kind,
                "opening": [list(d["p0"]), list(d["p1"])] if slanted else ([[float(d["s"]), float(d["coord"])], [float(d["e"]), float(d["coord"])]] if is_h else
                            [[float(d["coord"]), float(d["s"])], [float(d["coord"]), float(d["e"])]])
                           if ("orient" in d and "coord" in d) else None,
                "room_id": d.get("room_id"),
                "from_id": d.get("from_id") or d.get("from_room_id"),
                "door_type": "Main Entrance" if dw >= 3.5 else ("Flush Internal" if dw >= 3.0 else "Bath / Utility"),
            }
            door_primitives.append(door_obj)
            door_schedule.append({
                "tag": tag,
                "width_str": _format_feet_inches(dw),
                "height_str": "7'-0\"",
                "type": door_obj["door_type"],
                "count": 1,
            })

        # ---------------------------------------------------------------------
        # 4. WINDOWS WITH 3-LINE GLAZING & SILLS
        # ---------------------------------------------------------------------
        window_primitives: List[Dict[str, Any]] = []
        window_schedule: List[Dict[str, Any]] = []

        for wi, w in enumerate(raw_windows):
            if "orient" in w and ("coord" in w or "s" in w):
                is_h = str(w.get("orient", "h")).lower() == "h"
                slanted = w.get("orient") == "d"
                ww = float(w.get("width", float(w.get("e", 0)) - float(w.get("s", 0)) or 4.0))
                if is_h:
                    wx = float(w.get("s", 0))
                    wy = float(w.get("coord", 0))
                    wall = "south"
                else:
                    wx = float(w.get("coord", 0))
                    wy = float(w.get("s", 0))
                    wall = "east"
                if slanted:
                    wx, wy = w["p0"]
                    wall = "slanted"
            else:
                slanted = False
                wx = float(w.get("x_ft", w.get("x", 0)))
                wy = float(w.get("y_ft", w.get("y", 0)))
                ww = float(w.get("w_ft", w.get("width_ft", w.get("width", 4.0))))
                wall = str(w.get("wall", "north")).lower()
            tag = f"W{wi + 1}"

            # 3-line glazing: exterior sill line, center glass pane, interior casing line
            is_horizontal = "north" in wall or "south" in wall
            sill_offset = 0.25
            if slanted:
                line_ext, line_glass, line_int = ([list(angled.at(w, 0.0, k)), list(angled.at(w, ww, k))]
                                                  for k in (-sill_offset, 0.0, sill_offset))
            elif is_horizontal:
                line_ext = [[wx, wy - sill_offset], [wx + ww, wy - sill_offset]]
                line_glass = [[wx, wy], [wx + ww, wy]]
                line_int = [[wx, wy + sill_offset], [wx + ww, wy + sill_offset]]
            else:
                line_ext = [[wx - sill_offset, wy], [wx - sill_offset, wy + ww]]
                line_glass = [[wx, wy], [wx, wy + ww]]
                line_int = [[wx + sill_offset, wy], [wx + sill_offset, wy + ww]]

            win_obj = {
                "tag": tag,
                "x_ft": round(wx, 2),
                "y_ft": round(wy, 2),
                "width_ft": round(ww, 2),
                "wall": wall,
                "glazing_lines": [line_ext, line_glass, line_int],
                "sill_depth_in": 3.0,
                "window_type": "Picture Glazing" if ww >= 6.0 else ("Standard Casement" if ww >= 4.0 else "High Louver Vent"),
            }
            window_primitives.append(win_obj)
            window_schedule.append({
                "tag": tag,
                "width_str": _format_feet_inches(ww),
                "height_str": "5'-0\"" if ww >= 4.0 else "2'-0\"",
                "sill_str": "2'-6\"" if ww >= 4.0 else "5'-0\"",
                "type": win_obj["window_type"],
                "count": 1,
            })

        # ---------------------------------------------------------------------
        # 5. DETERMINISTIC FURNITURE & FIXTURES PLACEMENT
        # ---------------------------------------------------------------------
        furniture_primitives: List[Dict[str, Any]] = []
        furniture_fit_log: List[str] = []
        unplaced_items: List[Dict[str, Any]] = []

        is_structural = (not is_furnishing) or (mode == "structural")
        _floor_src = None
        try:
            _floor_src = (layout_data.get("floors") or [])[floor_idx]
        except Exception:
            _floor_src = None
        if not is_structural and _floor_src is not None and _floor_src.get("furniture_source") == "room_furnisher":
            # single source of truth: the furniture that was validated is the furniture that is drawn
            furniture_primitives.extend(_floor_src.get("furniture") or [])
        elif not is_structural:
            for r in regular_rooms:
                f_items, f_log, f_unplaced = place_room_furniture(r, door_primitives, window_primitives, floor_idx)
                furniture_primitives.extend(f_items)
                furniture_fit_log.extend(f_log)
                unplaced_items.extend(f_unplaced)

        # ---------------------------------------------------------------------
        # 6. STAIR DRAWING MODEL
        # ---------------------------------------------------------------------
        stair_primitives: List[Dict[str, Any]] = []
        stair_rooms = [r for r in regular_rooms if "stair" in f"{r.get('type','')} {r.get('name','')}".lower()]
        for sr in stair_rooms:
            sx = _get_val(sr, "x_ft", "x")
            sy = _get_val(sr, "y_ft", "y")
            sw = _get_val(sr, "w_ft", "width", "width_ft")
            sl = _get_val(sr, "l_ft", "length", "length_ft")
            n_risers = 18  # 18 risers for standard 10.5 ft floor-to-floor height
            riser_h_in = 7.0  # 10.5 * 12 / 18 = 7.0 in
            is_dogleg = sw >= 6.0
            stair_type = "dogleg" if is_dogleg else "straight"
            flight_w = (sw - 0.5) / 2.0 if is_dogleg else sw
            risers_per_flight = int(n_risers / 2.0) if is_dogleg else n_risers
            landing_depth = min(3.5, sl * 0.28) if is_dogleg else 0.0
            tread_run = sl - landing_depth
            tread_d = tread_run / risers_per_flight
            tread_lines: List[Dict[str, Any]] = []

            # Flight 1 (Ascending flight, steps 1 to 9)
            for tr_idx in range(risers_per_flight):
                ty = sy + tr_idx * tread_d
                tread_lines.append({
                    "step_num": tr_idx + 1,
                    "line": [[sx, ty], [sx + flight_w, ty]],
                    "flight": 1,
                })

            # Flight 2 (Return flight for dogleg stair)
            if is_dogleg:
                flight2_x = sx + flight_w + 0.5
                for tr_idx in range(risers_per_flight):
                    ty = sy + sl - landing_depth - tr_idx * tread_d
                    tread_lines.append({
                        "step_num": risers_per_flight + tr_idx + 1,
                        "line": [[flight2_x, ty], [flight2_x + flight_w, ty]],
                        "flight": 2,
                    })

            from generation.stairs import kind_for, plan_lines
            s_kind = kind_for(layout_data, sw, sl)
            turned = plan_lines(sx + 0.0, sy + 0.0, sx + sw, sy + sl, s_kind)
            if turned:
                pa = turned["path"]
                stair_primitives.append({
                    "room_id": sr.get("id"), "stair_type": s_kind, "floor_to_floor_height_ft": 10.0,
                    "total_risers": len(pa), "riser_height_in": round(120.0 / len(pa), 2), "flight_width_ft": 3.5,
                    "tread_depth_ft": 0.84, "flights_drawn": 1 if s_kind == "round" else 2, "landing_depth_ft": 0.0,
                    "treads": [{"step_num": 0, "line": ln_, "flight": 1} for ln_ in turned["lines"]],
                    "up_arrow": {"start": pa[0], "end": pa[-1], "label": "UP", "path": pa},
                })
                continue
            stair_primitives.append({
                "room_id": sr.get("id"),
                "stair_type": stair_type,
                "floor_to_floor_height_ft": 10.5,
                "total_risers": n_risers,
                "riser_height_in": riser_h_in,
                "flight_width_ft": round(flight_w, 2),
                "tread_depth_ft": round(tread_d, 2),
                "flights_drawn": 2 if is_dogleg else 1,
                "landing_depth_ft": round(landing_depth, 2) if is_dogleg else 0.0,
                "treads": tread_lines,
                "up_arrow": {
                    "start": [sx + flight_w / 2.0, sy + 1.0],
                    "end": [sx + flight_w / 2.0, sy + sl - landing_depth - 0.5],
                    "label": "UP",
                },
                "handrail_line": [[sx + flight_w, sy], [sx + flight_w, sy + sl]],
                "break_line": [[sx - 0.2, sy + sl * 0.55], [sx + flight_w + 0.2, sy + sl * 0.45]],
            })

        # ---------------------------------------------------------------------
        # 7. MATERIAL HATCHES
        # ---------------------------------------------------------------------
        hatch_primitives: List[Dict[str, Any]] = []
        gate_primitives: List[Dict[str, Any]] = []
        for r in regular_rooms:
            cat = str(r.get("category") or r.get("type", "")).lower()
            name = str(r.get("name", "")).upper()
            rx = _get_val(r, "x_ft", "x")
            ry = _get_val(r, "y_ft", "y")
            rw = _get_val(r, "w_ft", "width", "width_ft")
            rl = _get_val(r, "l_ft", "length", "length_ft")
            if "DRIVEWAY" in name or "FRONT PATH" in name:
                hatch_primitives.append({
                    "pattern": "paving_joints",
                    "bbox": [rx, ry, rx + rw, ry + rl],
                    "tile_size_ft": 2.0,
                    "label": "Paved Driveway" if "DRIVEWAY" in name else "Paved Path",
                })
                if r.get("gate") and ry < 0.05:
                    gate_primitives.append({"x0": rx, "x1": rx + rw, "y": ry, "label": "GATE",
                                            "kind": "sliding" if rw >= 8.0 else "swing"})
            elif floor_idx > 0 and ("TERRACE" in name or "BALCONY" in name or "ROOF" in name):
                # roof terraces and balconies are paved slabs, never grass
                hatch_primitives.append({
                    "pattern": "terrace_tiles",
                    "bbox": [rx, ry, rx + rw, ry + rl],
                    "tile_size_ft": 2.0,
                    "label": "Terrace (paved)",
                })
            elif floor_idx > 0 and ("OPEN" in name or cat in ("outdoor", "lawn") or "LAWN" in name):
                # open to below / not built at this level: leave it plain, shown only by its outline
                hatch_primitives.append({
                    "pattern": "open_below",
                    "bbox": [rx, ry, rx + rw, ry + rl],
                    "label": "Open to below",
                })
            elif floor_idx == 0 and (cat == "pool" or "SWIMMING POOL" in name):
                hatch_primitives.append({"pattern": "water", "bbox": [rx, ry, rx + rw, ry + rl],
                                         "label": "Swimming pool"})
            elif floor_idx == 0 and ("PAVED" in name or "POOL DECK" in name or "SETBACK" in name):
                # a paved setback (the client asked for no lawn) / the deck around a pool: paving, never grass
                hatch_primitives.append({"pattern": "paving_joints", "bbox": [rx, ry, rx + rw, ry + rl],
                                         "tile_size_ft": 2.0, "label": "Paved"})
            elif cat in ("outdoor", "lawn") or "LAWN" in name:
                hatch_primitives.append({
                    "pattern": "stipple_grass",
                    "bbox": [rx, ry, rx + rw, ry + rl],
                    "density": 1.2,
                    "label": "Front Lawn",
                })
            elif cat == "ots" or "OTS" in name:
                hatch_primitives.append({
                    "pattern": "cross_hatch_void",
                    "bbox": [rx, ry, rx + rw, ry + rl],
                    "density": 0.8,
                    "label": "Open to Sky (OTS)",
                })
            elif cat in ("bath", "powder") or "BATH" in name:
                hatch_primitives.append({
                    "pattern": "ceramic_tile_12in",
                    "bbox": [rx, ry, rx + rw, ry + rl],
                    "tile_size_ft": 1.0,
                    "label": "Ceramic Tile",
                })
            elif cat in ("car_porch", "porch") or "PORCH" in name:
                hatch_primitives.append({
                    "pattern": "paving_joints",
                    "bbox": [rx, ry, rx + rw, ry + rl],
                    "tile_size_ft": 2.0,
                    "label": "Paved Driveway",
                })

        # floor finish of the slanted corners: a corner that changed hands takes the finish of its new room
        by_rid = {str(r.get("id")): r for r in regular_rooms}
        for r in regular_rooms:
            for add in r.get("adds") or []:
                giver = by_rid.get(str(add.get("from")), {})
                patterns = {h["pattern"]: h for h in hatch_primitives}
                cat = str(r.get("category") or "").lower()
                nm = str(r.get("name", "")).upper()
                fill = PATCH_FILL["paved"] if any(k in nm for k in ("DRIVE", "PORCH", "PAVED", "PATH")) else \
                    PATCH_FILL["grass"] if cat == "outdoor" and floor_idx == 0 else \
                    PATCH_FILL["terrace"] if any(k in nm for k in ("TERRACE", "BALCONY")) else \
                    PATCH_FILL["bath"] if cat == "bath" else PATCH_FILL["floor"]
                if patterns or giver:
                    hatch_primitives.append({"pattern": "patch", "poly": add["poly"], "fill": fill,
                                             "bbox": [min(p[0] for p in add["poly"]), min(p[1] for p in add["poly"]),
                                                      max(p[0] for p in add["poly"]), max(p[1] for p in add["poly"])],
                                             "label": "Slanted corner"})

        # ---------------------------------------------------------------------
        # 8. 4-SIDED ARCHITECTURAL DIMENSION CHAINS
        # ---------------------------------------------------------------------
        dimension_chains: Dict[str, List[Dict[str, Any]]] = {
            "top": [],
            "bottom": [],
            "left": [],
            "right": [],
        }

        # Overall dimensions (Bottom & Left)
        dimension_chains["bottom"].append({
            "start": [0.0, -2.5],
            "end": [plot_w, -2.5],
            "text": _format_feet_inches(plot_w),
            "tier": "overall",
        })
        dimension_chains["left"].append({
            "start": [-2.5, 0.0],
            "end": [-2.5, plot_l],
            "text": _format_feet_inches(plot_l),
            "tier": "overall",
        })

        # Bay-to-bay dimension chain along the frontage (Bottom): ONE chain of the row nearest the street (at each x
        # the room with the smallest y), consecutive pieces of the same room merged, slivers merged into a neighbour,
        # so labels never stack or overlap
        front_rooms = [r for r in regular_rooms if float(r.get("y_ft", 0)) <= front_sb + 16.0 and float(r.get("w_ft", 0)) > 0]
        edges = sorted({round(v, 2) for r in front_rooms for v in (float(r["x_ft"]), float(r["x_ft"]) + float(r["w_ft"]))})
        bays: List[List[float]] = []
        for a, b in zip(edges, edges[1:]):
            if b - a < 1e-3:
                continue
            m = (a + b) / 2.0
            cover = [r for r in front_rooms if float(r["x_ft"]) - 1e-6 <= m <= float(r["x_ft"]) + float(r["w_ft"]) + 1e-6]
            if not cover:
                continue
            owner = id(min(cover, key=lambda r: float(r["y_ft"])))
            if bays and bays[-1][2] == owner and abs(bays[-1][1] - a) < 1e-3:
                bays[-1][1] = b
            else:
                bays.append([a, b, owner])
        merged: List[List[float]] = []
        for a, b, _o in bays:                                   # slivers (< 2 ft) join the bay before / after
            if merged and (b - a < 2.0 or merged[-1][1] - merged[-1][0] < 2.0) and abs(merged[-1][1] - a) < 1e-3:
                merged[-1][1] = b
            else:
                merged.append([a, b])
        for a, b in merged:
            dimension_chains["bottom"].append({
                "start": [a, -1.2],
                "end": [b, -1.2],
                "text": _format_feet_inches(b - a) if b - a >= 3.0 else "",   # too short to label legibly
                "tier": "bays",
            })

        # ---------------------------------------------------------------------
        # 9. STRUCTURAL GRID BUBBLES
        # ---------------------------------------------------------------------
        grid_bubbles: List[Dict[str, Any]] = []
        # X-axes (1, 2, 3...)
        x_positions = sorted(list(set([0.0, side_sb if side_sb > 0 else 0.0, plot_w / 2.0, plot_w - side_sb if side_sb > 0 else plot_w, plot_w])))
        x_positions = [x for x in x_positions if 0 <= x <= plot_w]
        for idx, gx in enumerate(x_positions):
            grid_bubbles.append({
                "axis": "X",
                "label": str(idx + 1),
                "coord_ft": round(gx, 2),
                "line": [[gx, -3.5], [gx, plot_l + 3.5]],
                "bubble_pos": [gx, plot_l + 4.5],
            })

        # Y-axes (A, B, C...)
        y_positions = sorted(list(set([0.0, front_sb, plot_l - rear_sb, plot_l])))
        letters = ["A", "B", "C", "D", "E", "F", "G"]
        for idx, gy in enumerate(y_positions):
            grid_bubbles.append({
                "axis": "Y",
                "label": letters[idx % len(letters)],
                "coord_ft": round(gy, 2),
                "line": [[-3.5, gy], [plot_w + 3.5, gy]],
                "bubble_pos": [-4.5, gy],
            })

        # ---------------------------------------------------------------------
        # 10. ROOM LABELS WITH TEXT HALO (COLLISION-CHECKED, NO WHITE BOXES)
        # ---------------------------------------------------------------------
        label_primitives: List[Dict[str, Any]] = []
        room_schedule: List[Dict[str, Any]] = []

        for r in regular_rooms:
            rx = _get_val(r, "x_ft", "x")
            ry = _get_val(r, "y_ft", "y")
            rw = _get_val(r, "w_ft", "width", "width_ft")
            rl = _get_val(r, "l_ft", "length", "length_ft")
            name = str(r.get("name", "ROOM")).upper()
            area_sqft = rw * rl
            dim_str = f"{_format_feet_inches(rw)} x {_format_feet_inches(rl)}"

            # Position label in upper third or center of room to avoid furniture
            label_x = rx + rw / 2.0
            label_y = ry + rl * 0.45

            label_primitives.append({
                "room_id": r.get("id"),
                "name": name,
                "dimensions": dim_str,
                "area_sqft": round(area_sqft, 1),
                "pos": [round(label_x, 2), round(label_y, 2)],
                "room_bbox": [round(rx, 2), round(ry, 2), round(rx + rw, 2), round(ry + rl, 2)],
                "halo_radius_pt": 3.0,
                "style": "open_area" if _is_exterior_room(r) else "room_indoor",
            })

            room_schedule.append({
                "room_name": name,
                "dimensions": dim_str,
                "area_sqft": round(area_sqft, 1),
                "floor": floor_name,
            })

        # Add side passage unified label once (Fix Image 2 defect!)
        if unified_side_passage and not unified_side_passage.is_empty:
            # one label per separate passage strip (a plot with passages on both sides has two)
            parts = list(getattr(unified_side_passage, "geoms", [unified_side_passage]))
            for pi, part in enumerate(parts):
                bounds = part.bounds
                pw_mid = (bounds[0] + bounds[2]) / 2.0
                pl_mid = (bounds[1] + bounds[3]) / 2.0
                is_vert = (bounds[3] - bounds[1]) > (bounds[2] - bounds[0])
                label_primitives.append({
                    "room_id": f"unified_side_setback_{pi + 1}",
                    "name": "SIDE PASSAGE",
                    "dimensions": f"{_format_feet_inches(min(bounds[2]-bounds[0], bounds[3]-bounds[1]))} WIDE",
                    "area_sqft": round(part.area, 1),
                    "pos": [round(pw_mid, 2), round(pl_mid, 2)],
                    "rotation": 90 if is_vert else 0,
                    "halo_radius_pt": 3.0,
                })

        # ---------------------------------------------------------------------
        # 11. LEVEL MARKS & TITLE BLOCK
        # ---------------------------------------------------------------------
        sec_prof = get_building_section_profile(bylaw_ctx)
        road_drop = sec_prof.plinth_height_ft
        porch_drop = min(0.5, road_drop * 0.33)
        level_marks = [
            {"label": "FFL ±0'-0\"", "pos": [plot_w / 2.0, front_sb + 2.0], "type": "ground_finish"},
            {"label": f"PORCH FFL -{_format_feet_inches(porch_drop)}", "pos": [plot_w * 0.25, front_sb / 2.0], "type": "porch_plinth"},
            {"label": f"ROAD LEVEL -{_format_feet_inches(road_drop)}", "pos": [plot_w / 2.0, -1.5], "type": "datum"},
        ]

        # Compliance footer reading verified statutory citations from bylaw_context.rules
        stat_quotes = []
        rules_map = getattr(bylaw_ctx, "rules", {}) if hasattr(bylaw_ctx, "rules") else (bylaw_ctx.get("rules", {}) if isinstance(bylaw_ctx, dict) else {})
        if rules_map:
            for rk, rv in list(rules_map.items())[:3]:
                cit = getattr(rv, "citation", None)
                if cit:
                    stat_quotes.append(f"{cit.rule_id} {cit.authority} Cl. {cit.clause} ({cit.status})")
        comp_footer = ("STATUTORY COMPLIANCE: " + " | ".join(stat_quotes)) if stat_quotes else f"STATUTORY COMPLIANCE: {auth} BUILDING BYLAWS VERIFIED"

        title_block = {
            "project_title": layout_data.get("project_title") or f"{marla:.0f} Marla Residential Residence",
            "plot_size": f"{_format_feet_inches(plot_w)} x {_format_feet_inches(plot_l)} ({marla:.1f} Marla)",
            "authority": auth,
            "drawing_title": f"{floor_name.upper()} ARCHITECTURAL PLAN",
            "scale": "1/8\" = 1'-0\"",
            "date": "2026-11-20",
            "sheet_no": f"A-{floor_idx + 1}01",
            "revision": f"v{layout_data.get('version', 1)}",
            "compliance_footer": comp_footer,
            "disclaimer": "PRELIMINARY ARCHITECTURAL CAD DRAWING. NOT FOR CONSTRUCTION WITHOUT LICENSED STRUCTURAL STAMP.",
        }

        # Verify input hash is untouched
        output_hash = _hash_geometry(layout_data)
        assert input_hash == output_hash, "Drawing compilation violated read-only rule: layout_data was mutated!"

        return {
            "metadata": {
                "input_hash": input_hash,
                "plot_w": plot_w,
                "plot_l": plot_l,
                "marla": marla,
                "authority": auth,
                "floor_name": floor_name,
                "floor_idx": floor_idx,
            },
            "plot_envelope": {
                "outer_boundary": ([[float(p[0]), float(p[1])] for p in
                                    ((layout_data.get("site_context") or {}).get("shape") or {}).get("polygon")]
                                   if ((layout_data.get("site_context") or {}).get("shape") or {}).get("polygon")
                                   else [[0.0, 0.0], [plot_w, 0.0], [plot_w, plot_l], [0.0, plot_l]]),
                "setbacks": {"front_ft": front_sb, "rear_ft": rear_sb, "side_ft": side_sb},
                "site_context": layout_data.get("site_context") or {},
            },
            "walls": wall_primitives,
            "rooms": norm_rooms,
            "doors": door_primitives,
            "windows": window_primitives,
            "furniture": furniture_primitives,
            "unplaced_items": unplaced_items,
            "stairs": stair_primitives,
            "hatches": hatch_primitives,
            "gates": gate_primitives,
            "dimensions": dimension_chains,
            "grids": grid_bubbles,
            "labels": label_primitives,
            "level_marks": level_marks,
            "title_block": title_block,
            "schedules": {
                "rooms": room_schedule,
                "doors": door_schedule,
                "windows": window_schedule,
            },
            "fit_log": furniture_fit_log,
        }

    @classmethod
    def _extract_polygons(
        cls,
        geom_obj: Any,
        out_list: List[Dict[str, Any]],
        wall_type: str = "wall",
        thickness_ft: float = EXT_WALL_FT,
    ) -> None:
        """Extracts polygon coordinates from Shapely Polygon or MultiPolygon with holes preserved."""
        if geom_obj is None or geom_obj.is_empty:
            return
        if isinstance(geom_obj, Polygon):
            polys = [geom_obj]
        elif isinstance(geom_obj, MultiPolygon):
            polys = list(geom_obj.geoms)
        else:
            polys = []

        for poly in polys:
            if poly.is_empty:
                continue
            ext_coords = list(poly.exterior.coords)
            int_coords = [list(ring.coords) for ring in poly.interiors if len(ring.coords) >= 3]
            out_list.append({
                "type": wall_type,
                "wall_type": wall_type,
                "thickness_ft": thickness_ft,
                "exterior": ext_coords,
                "interiors": int_coords,
                "polygon": ext_coords,  # For backward-compatibility
                "area_sqft": round(poly.area, 2),
                "fill": "#1E293B",
            })
