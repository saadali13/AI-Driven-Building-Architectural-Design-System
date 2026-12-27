"""
generation/scene3d.py - 3D scene of the checked design, for the three.js viewer and walkthrough.

Everything comes from the same checked layout as the 2D plans and the front elevation:
* walls      - the 2D drawing model's wall polygons (door / window gaps already cut), extruded per storey
* openings   - the engine's own doors / windows: sill, lintel, glass, frame; door leaves open as in the plan
* floors     - every room's floor at its level, finish by room use; slabs over covered rooms
* stairs     - steps inside each stair room (dog-leg, two flights); the floor above is open over the flights
               (stair well) except the arrival strip, so the walkthrough can climb to the next level
* parapets   - wherever an open deck (terrace, balcony, roof) is not closed by rooms: the plan's own edges
* furniture  - the room_furnisher list (the one the 2D plan shows and the checks used)
* site       - lawns, driveway, passages, boundary wall, gate
* colours    - the elevation style recipe (same palette as the front elevation)
Units: feet. Plan x -> right, plan y -> away from the street, z -> up.  The viewer maps (x, y, z) to
three.js (x, z, -y).
"""

from __future__ import annotations

import json
import math
import os
from typing import Any, Dict, List, Optional, Tuple

from shapely.geometry import Polygon, box, LineString, MultiLineString
from shapely.ops import unary_union

OPEN = {"outdoor", "lawn", "open", "void", "ots", "pool", "terrace", "garden", "balcony"}
FLOOR_FINISH = {"bedroom": "wood", "dressing": "wood", "study": "wood", "drawing": "marble", "lounge": "marble",
                "dining": "marble", "kitchen": "tile", "bath": "bath_tile", "powder": "bath_tile",
                "stair": "stone", "porch": "paving", "laundry": "tile", "servant": "tile", "store": "tile",
                "corridor": "marble", "lobby": "marble"}


def _heights(layout):
    try:
        from generation.plan_elevation import _heights as h
        return h(layout)
    except Exception:
        return {"plinth": 1.5, "ftf": 10.0, "slab": 0.5, "parapet": 3.0, "mumty": 8.5}


def _palette(recipe_key: str) -> Dict[str, str]:
    try:
        from generation.style_recipes import STYLE_RECIPES
        from generation.plan_elevation import resolve_recipe_key
        rec = STYLE_RECIPES[resolve_recipe_key(recipe_key)]
        p = dict(rec.colour_palette)
        p.update(rail=rec.railings.color, rail_type=rec.railings.type, window_frame=rec.window_frame.color,
                 column=rec.columns.color, parapet=rec.parapet_roof.color or p.get("wall_accent", "#94A3B8"),
                 tile=rec.parapet_roof.tile_color or "", roof_type=rec.parapet_roof.type, recipe=rec.name,
                 opening_shape=rec.opening_shape)
        return p
    except Exception:
        return {"wall_base": "#F1EDE4", "wall_upper": "#F1EDE4", "frame_color": "#334155", "glass_color": "#BAE6FD",
                "slab_color": "#E2E8F0", "plinth_color": "#94A3B8", "rail": "#1E293B", "rail_type": "iron",
                "window_frame": "#334155", "column": "#E2E8F0", "parapet": "#CBD5E1", "wood_accent": "#92400E",
                "gate_color": "#1E293B", "recipe": "default"}


def _rect(r) -> Tuple[float, float, float, float]:
    x, y = float(r["x_ft"]), float(r["y_ft"])
    return x, y, x + float(r["w_ft"]), y + float(r["l_ft"])


def _cat(r) -> str:
    return str(r.get("category", "")).lower()


def _is_enclosed(r) -> bool:
    return _cat(r) not in OPEN and _cat(r) != "porch" and "PASSAGE" not in str(r.get("name", "")).upper()


def _lines(geom) -> List[List[List[float]]]:
    out = []
    if geom.is_empty:
        return out
    gs = [geom] if isinstance(geom, LineString) else list(getattr(geom, "geoms", []))
    for g in gs:
        if isinstance(g, LineString) and g.length > 0.3:
            out.append([[round(x, 3), round(y, 3)] for x, y in g.coords])
        elif hasattr(g, "geoms"):
            out.extend(_lines(g))
    return out


def _shape(r):
    from generation import angled
    return angled.shape(r)


def _ring(g):
    return [[round(x, 3), round(y, 3)] for x, y in g.exterior.coords[:-1]]


def _is_outside_door(o, rooms) -> bool:
    by_id = {r.get("id"): r for r in rooms}
    a, b = by_id.get(o.get("room_id")), by_id.get(o.get("from_id"))
    if a is None and b is None:
        return False
    return (a is not None and _is_enclosed(a)) != (b is not None and _is_enclosed(b))


def _door_of_leaf(lf, doors):
    """The outside door whose opening the leaf is hinged in, or None."""
    hx, hy = lf["hinge"]
    for o in doors:
        band = o.get("band") or (float(o["coord"]) - 0.375, float(o["coord"]) + 0.375)
        if o["orient"] == "d":
            if min((hx - p[0]) ** 2 + (hy - p[1]) ** 2 for p in (o["p0"], o["p1"])) < 0.3:
                return o
            continue
        along, across = (hx, hy) if o["orient"] == "h" else (hy, hx)
        if min(abs(along - float(o["s"])), abs(along - float(o["e"]))) < 0.4 and \
                min(band) - 0.4 <= across <= max(band) + 0.4:
            return o
    return None


STAIR_ARRIVAL_FT = 3.0   # strip kept as floor where the upper flight arrives (engineering default, unverified)


def _rect_minus(a, b):
    """Axis-aligned rectangle a minus rectangle b, as up to four rectangles."""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = max(ax0, b[0]), max(ay0, b[1]), min(ax1, b[2]), min(ay1, b[3])
    if bx0 >= bx1 - 1e-6 or by0 >= by1 - 1e-6:
        return [a]
    out = []
    if by0 > ay0 + 1e-6:
        out.append((ax0, ay0, ax1, by0))
    if by1 < ay1 - 1e-6:
        out.append((ax0, by1, ax1, ay1))
    if bx0 > ax0 + 1e-6:
        out.append((ax0, by0, bx0, by1))
    if bx1 < ax1 - 1e-6:
        out.append((bx1, by0, ax1, by1))
    return out


def _stair_wells(floors) -> Dict[int, List[Tuple[float, float, float, float]]]:
    """Plan rectangles left open at level lv+1 over each stair room of level lv (all but the arrival strip,
    which is at the start side of the room, where the second flight tops out). Only where a level above exists."""
    levels = {int(f.get("level", i)) for i, f in enumerate(floors)}
    wells: Dict[int, List[Tuple[float, float, float, float]]] = {}
    for i, f in enumerate(floors):
        lv = int(f.get("level", i))
        if lv + 1 not in levels:
            continue
        for r in f.get("rooms", []):
            if _cat(r) != "stair":
                continue
            x0, y0, x1, y1 = _rect(r)
            if (y1 - y0) >= (x1 - x0):
                arr = min(STAIR_ARRIVAL_FT, max(0.0, (y1 - y0 - 3.5) / 2.0))
                wells.setdefault(lv + 1, []).append((x0, y0 + arr, x1, y1))
            else:
                arr = min(STAIR_ARRIVAL_FT, max(0.0, (x1 - x0 - 3.5) / 2.0))
                wells.setdefault(lv + 1, []).append((x0 + arr, y0, x1, y1))
    return wells


def _cut(rect, holes):
    parts = [rect]
    for h in holes or []:
        parts = [q for p in parts for q in _rect_minus(p, h)]
    return [p for p in parts if (p[2] - p[0]) > 0.05 and (p[3] - p[1]) > 0.05]


def build_scene(layout: Dict[str, Any], recipe_key: str = "modern_box_frame",
                front: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The three.js scene. With `front` (generation.front_compose spec) the walls take the front's two tones and the
    scene carries the same gates, pillars, boundary, planting and facade elements as the elevation."""
    from generation.drawing_model import DrawingModelGenerator
    H = _heights(layout)
    if front is not None:
        recipe_key = front["recipe_key"]
    pal = _palette(recipe_key)
    if front is not None:
        c = front["colours"]
        pal.update(wall_base=c["ground"], wall_upper=c["upper"], gate_color=c["accent"], wall_accent=c["accent"])
    W, L = float(layout["plot_width_ft"]), float(layout["plot_length_ft"])
    floors = sorted(layout.get("floors", []), key=lambda f: int(f.get("level", 0)))
    storeys = int(layout.get("storeys") or len(floors))
    dmg = DrawingModelGenerator()
    scene: Dict[str, Any] = {"units": "ft", "plot": {"w": W, "l": L}, "palette": pal, "heights": H,
                             "storeys": storeys, "levels": [], "walls": [], "openings": [], "leaves": [],
                             "floors": [], "slabs": [], "stairs": [], "parapets": [], "columns": [],
                             "furniture": [], "site": [], "rooms": [], "boundary": {}, "wells": []}
    wells = _stair_wells(floors)
    for wl, rs in wells.items():
        for w in rs:
            scene["wells"].append({"level": wl, "x0": w[0], "y0": w[1], "x1": w[2], "y1": w[3]})

    def z0_of(lv):
        return H["plinth"] + lv * H["ftf"]

    # the car porch sits a little below the house floor (same rule as the 2D drawing's "PORCH FFL -0'-6"")
    # and the driveway ramps up to it from the gate, so a car can drive in
    porch_z = round(H["plinth"] - min(0.5, H["plinth"] * 0.33), 3)
    gf_rooms = (floors[0].get("rooms") or []) if floors else []
    porch_ids = {r.get("id") for r in gf_rooms if _cat(r) == "porch"}
    porch_rects = [_rect(r) for r in gf_rooms if _cat(r) == "porch"]
    scene["porch_base"] = []

    built_by_level: Dict[int, Any] = {}
    plinth_parts: Dict[int, List[Any]] = {}
    for fi, f in enumerate(floors):
        lv = int(f.get("level", fi))
        roof = lv >= storeys
        z0 = z0_of(lv)
        wall_h = H["mumty"] if roof else H["ftf"] - H["slab"]
        scene["levels"].append({"level": lv, "z0": round(z0, 3), "wall_h": round(wall_h, 3), "roof": roof,
                                "label": f.get("label") or ("Roof" if roof else ["Ground floor", "First floor",
                                                                                 "Second floor", "Third floor"][min(lv, 3)])})
        rooms = f.get("rooms", [])
        # ---- walls (2D drawing model polygons, gaps for doors and windows already cut) ----
        try:
            dm = dmg.compile_floor_model(layout, floor_idx=fi, is_furnishing=True)
        except Exception:
            dm = {"walls": [], "doors": []}
        for w in dm.get("walls", []):
            ext = w.get("exterior") or []
            if len(ext) < 3:
                continue
            scene["walls"].append({"level": lv, "z0": round(z0, 3), "h": round(wall_h, 3),
                                   "outer": [[round(x, 3), round(y, 3)] for x, y in ext],
                                   "holes": [[[round(x, 3), round(y, 3)] for x, y in h] for h in (w.get("interiors") or [])],
                                   "color": pal.get("wall_upper" if lv >= 1 else "wall_base")})
        # ---- openings: sill / lintel / glass / frame from the engine's own doors and windows ----
        for kind, items in (("door", f.get("doors") or []), ("window", f.get("windows") or [])):
            for o in items:
                if "orient" not in o:
                    continue
                band = o.get("band") or (float(o["coord"]) - 0.375, float(o["coord"]) + 0.375)
                okind = kind if kind == "window" else str(o.get("kind", "door"))
                if kind == "window" and str(o.get("kind", "")) == "ventilator":
                    okind = "ventilator"
                if okind in ("window",):
                    sill, head = 3.0, 7.0
                elif okind == "ventilator":
                    sill, head = 6.0, 7.5
                elif okind == "gate":
                    continue
                else:
                    sill, head = 0.0, 7.5 if okind.startswith("main") else 7.0
                head = min(head, wall_h - 0.4)
                scene["openings"].append({"id": o.get("id"), "level": lv, "kind": okind, "orient": o["orient"],
                                          "s": float(o["s"]), "e": float(o["e"]),
                                          "t0": float(min(band)), "t1": float(max(band)),
                                          "z0": round(z0, 3), "sill": sill, "head": head, "top": round(wall_h, 3),
                                          **({"p0": o["p0"], "p1": o["p1"]} if o["orient"] == "d" else {})})
        outside = [o for o in (f.get("doors") or []) if "orient" in o and _is_outside_door(o, rooms)]
        for d in dm.get("doors", []):
            leaves = d.get("leaves") or []
            for lf in leaves:
                o = _door_of_leaf(lf, outside)
                if o is None:
                    scene["leaves"].append({"level": lv, "z0": round(z0, 3), "hinge": lf["hinge"], "tip": lf["tip"],
                                            "h": 7.0})
                    continue
                # a door in an outside wall is shown closed, as a house stands (the walkthrough opens it)
                hx, hy = lf["hinge"]
                if o["orient"] == "d":
                    p0_, p1_ = o["p0"], o["p1"]
                    far = p1_ if (hx - p0_[0]) ** 2 + (hy - p0_[1]) ** 2 < (hx - p1_[0]) ** 2 + (hy - p1_[1]) ** 2 else p0_
                    shut = far if len(leaves) == 1 else [(p0_[0] + p1_[0]) / 2.0, (p0_[1] + p1_[1]) / 2.0]
                    scene["leaves"].append({"level": lv, "z0": round(z0, 3), "hinge": lf["hinge"], "tip": [round(v, 3) for v in shut],
                                            "h": 7.5 if str(o.get("kind", "")).startswith("main") else 7.0, "ext": True, "open_tip": lf["tip"]})
                    continue
                s_, e_ = float(o["s"]), float(o["e"])
                along = hx if o["orient"] == "h" else hy
                end = (e_ if abs(along - s_) <= abs(along - e_) else s_) if len(leaves) == 1 else (s_ + e_) / 2.0
                tip = [end, hy] if o["orient"] == "h" else [hx, end]
                scene["leaves"].append({"level": lv, "z0": round(z0, 3), "hinge": lf["hinge"],
                                        "tip": [round(tip[0], 3), round(tip[1], 3)],
                                        "h": 7.5 if str(o.get("kind", "")).startswith("main") else 7.0,
                                        "ext": True, "open_tip": lf["tip"],
                                        **({"glazed": True} if lv >= 1 and not roof and any(
                                            r.get("id") in (o.get("room_id"), o.get("from_id")) and _cat(r) in
                                            ("bedroom", "lounge", "study", "drawing", "dining", "lobby") for r in rooms) else {})})
        # ---- floors and slabs ----
        built = []
        for r in rooms:
            c = _cat(r)
            x0, y0, x1, y1 = _rect(r)
            nm = str(r.get("name", "")).upper()
            if c in ("void", "ots") or nm == "OPEN" or (lv == 0 and c in ("outdoor", "lawn", "garden")):
                continue
            if lv >= 1 and ("PASSAGE" in nm or "LAWN" in nm or nm == "OPEN"):
                continue
            finish = FLOOR_FINISH.get(c, "terrace_tile" if c in ("outdoor", "terrace", "balcony") else "marble")
            pieces = _cut((x0, y0, x1, y1), wells.get(lv))      # open over a stair below
            if r.get("poly"):                                      # slanted or round corners: the floor follows the walls
                g_ = _shape(r).difference(unary_union([box(*w) for w in wells.get(lv) or []]))
                pieces = []
                for p_ in getattr(g_, "geoms", [g_]):
                    if p_.area > 0.05:
                        b_ = p_.bounds
                        scene["floors"].append({"level": lv, "x0": b_[0], "y0": b_[1], "x1": b_[2], "y1": b_[3], "poly": _ring(p_),
                                                "z": porch_z if (lv == 0 and c == "porch") else round(z0, 3),
                                                "finish": finish, "room": r.get("name")})
            for (px0, py0, px1, py1) in pieces:
                scene["floors"].append({"level": lv, "x0": px0, "y0": py0, "x1": px1, "y1": py1,
                                        "z": porch_z if (lv == 0 and c == "porch") else round(z0, 3),
                                        "finish": finish, "room": r.get("name")})
            if _is_enclosed(r) or c == "porch":
                if lv == 0 and c == "porch":
                    ring = _ring(_shape(r))
                    scene["porch_base"].append({"poly": ring + ring[:1], "h": porch_z})
                else:
                    plinth_parts.setdefault(lv, []).append(_shape(r))
                built.append(_shape(r))
                top = z0 + (H["mumty"] if roof else H["ftf"])
                for (px0, py0, px1, py1) in _cut((x0 - 0.2, y0 - 0.2, x1 + 0.2, y1 + 0.2), wells.get(lv + 1)):
                    scene["slabs"].append({"level": lv, "x0": px0, "y0": py0, "x1": px1, "y1": py1,
                                           "z": round(top - H["slab"], 3), "t": H["slab"]})
            scene["rooms"].append({"level": lv, "name": r.get("name"), "x0": x0, "y0": y0, "x1": x1, "y1": y1,
                                   "enclosed": _is_enclosed(r), "category": c, **({"poly": r["poly"]} if r.get("poly") else {})})
        built_by_level[lv] = unary_union(built) if built else None
        # porch columns at the open corners
        for r in rooms:
            if _cat(r) == "porch" and lv == 0:
                x0, y0, x1, y1 = _rect(r)
                for cx in (x0 + 0.5, x1 - 0.5):
                    scene["columns"].append({"x": cx, "y": y0 + 0.5, "z0": porch_z, "z1": round(z0 + H["ftf"] - H["slab"], 3),
                                             "w": 1.0})
        # ---- stairs: dog-leg in each stair room that rises to the next level ----
        if not roof:
            for r in rooms:
                if _cat(r) != "stair":
                    continue
                x0, y0, x1, y1 = _rect(r)
                from generation.stairs import build as _stair, finish_for, kind_for
                g = _stair(x0, y0, x1, y1, z0, H["ftf"], kind_for(layout, x1 - x0, y1 - y0))
                st_ = {"level": lv, "z0": round(z0, 3), "steps": g["steps"], "kind": g["kind"],
                       "finish": finish_for(recipe_key)}
                if g["wedges"]:
                    st_["wedges"] = g["wedges"]
                if g["landing"]:
                    st_["landing"] = [round(v, 3) for v in g["landing"]]
                for k in ("centre", "hub"):
                    if k in g:
                        st_[k] = g[k]
                scene["stairs"].append(st_)
        # ---- furniture (room_furnisher: the list the 2D plan and the checks use) ----
        for it in f.get("furniture") or []:
            on_porch = lv == 0 and it.get("room_id") in porch_ids
            scene["furniture"].append({"level": lv, "z": porch_z if on_porch else round(z0, 3), "type": it.get("type"),
                                       "room": it.get("room_id"),
                                       "x": float(it["x_ft"]), "y": float(it["y_ft"]), "w": float(it["w_ft"]),
                                       "l": float(it["l_ft"]), "rot": int(it.get("rotation_deg", 0)) % 360})

    # ---- parapets / railings around open decks (terraces, balconies, roof) ----
    for fi, f in enumerate(floors):
        lv = int(f.get("level", fi))
        if lv < 1:
            continue
        z0 = z0_of(lv)
        rooms = f.get("rooms", [])
        decks = [_shape(r) for r in rooms if _cat(r) in ("outdoor", "terrace", "balcony")
                 and str(r.get("name", "")).upper() != "OPEN" and "PASSAGE" not in str(r.get("name", "")).upper()
                 and "LAWN" not in str(r.get("name", "")).upper()]
        encl = [_shape(r) for r in rooms if _is_enclosed(r)]
        if not decks:
            continue
        deck = unary_union(decks)
        edge = deck.boundary
        if encl:
            edge = edge.difference(unary_union(encl).buffer(0.1))
        kind = "parapet" if lv >= storeys else "railing"
        for ln in _lines(edge):
            scene["parapets"].append({"level": lv, "z0": round(z0, 3), "h": 3.0 if kind == "parapet" else 3.5,
                                      "kind": kind, "line": ln})
    if not any(int(f.get("level", 0)) >= storeys for f in floors):
        top = built_by_level.get(storeys - 1)
        if top is not None:
            zt = z0_of(storeys)
            for ln in _lines(top.boundary):
                scene["parapets"].append({"level": storeys, "z0": round(zt, 3), "h": 3.0, "kind": "parapet",
                                          "line": ln})
    # mumty / roof-block parapet tops are their slab edges (already in slabs)

    # ---- roofs over rear terraces, spiral stair to the mumty top, water tank (generation.roof_extras) ----
    from generation.roof_extras import COVER_CLEAR_FT, spiral_stair, tank_place, terrace_covers
    zr = z0_of(storeys)
    tiled = pal.get("roof_type") in ("tiled_canopy", "sloped_tile")
    scene["covers"] = [{"level": c["level"], "x0": c["x0"], "y0": c["y0"], "x1": c["x1"], "y1": c["y1"],
                        "z0": round(z0_of(c["level"]), 3), "z": round(z0_of(c["level"]) + COVER_CLEAR_FT, 3), "t": 0.45,
                        "posts": [list(p) for p in c["posts"]]} for c in terrace_covers(layout)]
    if any(int(f.get("level", 0)) >= storeys for f in floors):
        sp = spiral_stair(layout)
        tk = tank_place(layout, tiled, zr, H["mumty"] - 0.5)
        if sp is not None and (not tiled or tk is not None):
            scene["spiral"] = dict(sp, z0=round(zr, 3), z1=round(tk["z0"] if tiled else zr + H["mumty"], 3))
        if tk is not None:
            tk.pop("spiral", None)
            scene["tank"] = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in tk.items()}

    # ---- site: lawns, driveway, passages, boundary wall and gate ----
    gf = floors[0] if floors else {"rooms": []}
    gate = None
    for r in gf.get("rooms", []):
        c = _cat(r)
        nm = str(r.get("name", "")).upper()
        if c in ("outdoor", "lawn", "garden", "pool") or "PASSAGE" in nm:
            x0, y0, x1, y1 = _rect(r)
            kind = "paving" if ("DRIVE" in nm or "PATH" in nm or "PASSAGE" in nm or "COURT" in nm or "PAVED" in nm
                                or "DECK" in nm or "SETBACK" in nm) else "lawn"
            if c == "pool" or "SWIMMING POOL" in nm:
                kind = "pool"
            item = {"kind": kind, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "name": r.get("name")}
            if "DRIVE" in nm and any(abs(y1 - py0) < 0.1 and min(x1, px1) - max(x0, px0) > 1.0
                                     for px0, py0, px1, py1 in porch_rects):
                item.update(kind="ramp", z0=0.12, z1=porch_z)     # street end (y0) low, porch end (y1) at porch level
            scene["site"].append(item)
            if r.get("gate"):
                gate = [x0, x1]
    gf_built = unary_union(plinth_parts[0]) if plinth_parts.get(0) else None
    if gf_built is not None:
        scene["plinth"] = [[[round(x, 3), round(y, 3)] for x, y in p.exterior.coords]
                           for p in (getattr(gf_built, "geoms", None) or [gf_built])]
    scene["boundary"] = {"h_front": 4.5, "h": 6.0, "t": 0.75, "gate": gate}
    if str(layout.get("building_use") or "") in ("commercial", "plaza", "school", "restaurant"):
        scene["boundary"]["h_front"] = 0.0          # commercial frontage is open to the parking
    if front is not None:
        from generation.massing_render import front_solids
        solids = [s for s in front_solids(front) if s["role"] not in ("tree", "tree_trunk")]
        scene["front"] = {
            "recipe_key": front["recipe_key"], "style": front["style_name"], "variation": front["variation"]["id"],
            "colours": front["colours"],
            "boxes": [{"kind": s.get("front_box") or s["role"], **{k: s[k] for k in ("material", "jamb", "rise") if s.get(k) is not None}, "x0": round(s["x0"], 3), "y0": round(s["y0"], 3), "x1": round(s["x1"], 3),
                       "y1": round(s["y1"], 3), "z0": round(s["z0"], 3), "z1": round(s["z1"], 3), "color": s["color"]}
                      for s in solids],
            "trees": front.get("trees", []),
            "gates": front["boundary"]["gates"],
        }
        bg = [g for g in front["boundary"]["gates"] if g["kind"] == "car"]
        scene["boundary"]["gate"] = [bg[0]["x0"], bg[0]["x1"]] if bg else scene["boundary"]["gate"]
    # facing, roads (main + link road on a corner plot) and the plot outline for shaped plots
    _sc = layout.get("site_context") or {}
    scene["site_context"] = {
        "facing": _sc.get("facing"), "compass": _sc.get("compass") or {}, "north_angle_deg": _sc.get("north_angle_deg"),
        "corner": bool(_sc.get("corner")), "roads": _sc.get("roads") or [{"side": "front", "kind": "main", "width_ft": 40.0}],
        "plot_polygon": ((_sc.get("shape") or {}).get("polygon")) or None,
    }
    try:
        scene["slabs"] = _cut_slabs(_merge_slabs(scene["slabs"]), floors, storeys)
    except Exception as e_ms:   # never lose the scene over a merge
        print(f"[scene3d] slabs not merged: {e_ms}")
    return scene



def _cut_slabs(slabs: List[Dict[str, Any]], floors, storeys: int) -> List[Dict[str, Any]]:
    """The slab over a floor follows its slanted and round corners: the corner square is taken out of the rectangles and
    put back in its true shape. A corner that the house gained from the open air is added."""
    from generation import angled
    for f in floors:
        lv = int(f.get("level", 0))
        rooms = f.get("rooms", [])
        by_id = {str(r.get("id")): r for r in rooms}
        here = [s for s in slabs if s["level"] == lv]
        if not here or not any(r.get("cuts") for r in rooms):
            continue
        for r in rooms:
            for c in r.get("cuts") or []:
                to = by_id.get(str(c["to"]), {})
                a_, b_ = _is_enclosed(r) or _cat(r) == "porch", _is_enclosed(to) or _cat(to) == "porch"
                if a_ == b_:
                    continue
                piece = angled.removed(r, c)
                sq = piece.bounds
                keep = box(*sq).difference(piece) if a_ else piece
                like = here[0]
                if a_:
                    out = []
                    for s in slabs:
                        if s["level"] != lv or s.get("poly"):
                            out.append(s)
                            continue
                        grown = (sq[0] - 0.25, sq[1] - 0.25, sq[2] + 0.25, sq[3] + 0.25)
                        p = angled.corner_point(r, c["corner"])
                        hole = (sq[0] if p[0] > sq[0] + 0.01 else grown[0], sq[1] if p[1] > sq[1] + 0.01 else grown[1],
                                sq[2] if p[0] < sq[2] - 0.01 else grown[2], sq[3] if p[1] < sq[3] - 0.01 else grown[3])
                        out += [dict(s, x0=q[0], y0=q[1], x1=q[2], y1=q[3]) for q in _rect_minus((s["x0"], s["y0"], s["x1"], s["y1"]), hole)]
                    slabs = out
                if keep.is_empty:
                    continue
                b = keep.bounds
                slabs.append({"level": lv, "x0": b[0], "y0": b[1], "x1": b[2], "y1": b[3], "z": like["z"], "t": like["t"], "poly": _ring(keep)})
    return slabs


def _merge_slabs(slabs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """One slab per room left slivers (wall-thickness strips) and overlaps, which the viewer drew as a
    stack of stepped roofs.  Per level and height: union the pieces and cut the union into as few
    rectangles as possible (horizontal strips, equal neighbouring strips joined)."""
    from collections import defaultdict
    groups = defaultdict(list)
    for sl in slabs:
        groups[(sl["level"], round(sl["z"], 3), round(sl.get("t", 0.5), 3))].append(sl)
    out: List[Dict[str, Any]] = []
    for (lv, z, t), items in sorted(groups.items()):
        def _g(v):
            return round(round(v / 0.05) * 0.05, 3)
        u = unary_union([box(_g(i["x0"]), _g(i["y0"]), _g(i["x1"]), _g(i["y1"])) for i in items])
        u = u.buffer(0.06, join_style=2).buffer(-0.06, join_style=2)    # close hairline gaps, square corners
        ys = sorted({_g(y) for g in (getattr(u, "geoms", None) or [u])
                     for ring in [g.exterior, *g.interiors] for _, y in ring.coords})
        prev = None
        for ya, yb in zip(ys, ys[1:]):
            if yb - ya < 1e-6:
                continue
            ym = (ya + yb) / 2.0          # the x-intervals along the middle of the strip (holes stay holes)
            cut = u.intersection(LineString([(-1e4, ym), (1e4, ym)]))
            xs = []
            for g in (getattr(cut, "geoms", None) or [cut]):
                if g.is_empty or g.length < 0.05 or g.geom_type != "LineString":
                    continue
                b = g.bounds
                xs.append((_g(b[0]), _g(b[2])))
            xs.sort()
            if prev and prev[0] == xs:
                for r in prev[1]:
                    r["y1"] = yb
                continue
            rects = [{"level": lv, "x0": a, "y0": ya, "x1": b, "y1": yb, "z": z, "t": t} for a, b in xs]
            out.extend(rects)
            prev = (xs, rects)
    return out


def write_scene(layout: Dict[str, Any], out_path: str, recipe_key: str = "modern_box_frame",
                front: Optional[Dict[str, Any]] = None) -> str:
    sc = build_scene(layout, recipe_key, front=front)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(sc, fh, separators=(",", ":"))
    return out_path
