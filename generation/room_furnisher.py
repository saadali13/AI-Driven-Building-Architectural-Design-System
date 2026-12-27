"""
generation/room_furnisher.py
Rule-based furniture & fixture placement (one source of truth for validation, 2D drawing and 3D).

Every item is placed with its back against a wall (headboard, sofa back, counter splash, WC tank),
keeps door swings and walking clearances free, and stays inside the room's clear (inside-wall) area.
Symbol details come from furniture_catalog.get_symbol_primitives (back edge at local +y) and are
rotated here, so a bed on a side wall is drawn with its headboard on that wall.

Clearances are engineering defaults (Neufert / common practice, unverified).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple



class Polygon:
    """An axis-aligned rectangle. Everything furniture placement measures is one, and plain numbers are some twenty
    times faster than general polygons (furnishing was two thirds of the design search)."""
    __slots__ = ("bounds", "area")

    def __init__(self, x0: float, y0: float, x1: float, y1: float):
        self.bounds = (x0, y0, x1, y1) if x0 <= x1 and y0 <= y1 else (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        b = self.bounds
        self.area = (b[2] - b[0]) * (b[3] - b[1])

    def intersection(self, o: "Polygon") -> "Polygon":
        a, b = self.bounds, o.bounds
        x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
        return Polygon(x0, y0, x1, y1) if x1 > x0 and y1 > y0 else _NOTHING

    def difference(self, o: "Polygon") -> "_Area":
        return _Area(self.area - self.intersection(o).area)


class _Area:
    __slots__ = ("area",)

    def __init__(self, area: float):
        self.area = area


_NOTHING = Polygon(0.0, 0.0, 0.0, 0.0)
box = Polygon

from shapely.geometry import box as _sbox
from shapely.ops import unary_union

from generation import angled

from generation.furniture_catalog import get_symbol_primitives

EXT_HALF = 0.375     # half of a 9" wall
INT_HALF = 0.1875    # half of a 4.5" wall
STEP = 0.25

# side -> rotation (deg CCW) that turns the local back (+y) towards that wall
_ROT = {"top": 0, "left": 90, "bottom": 180, "right": 270}


# ---------------------------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------------------------
def _strips(poly, step: float = 0.5) -> List[Polygon]:
    """A slanted shape as rectangles that cover it (this module measures with rectangles only)."""
    out: List[Polygon] = []
    if poly.is_empty:
        return out
    x0, y0, x1, y1 = poly.bounds
    y = y0
    while y < y1 - 1e-6:
        part = poly.intersection(_sbox(x0, y, x1, min(y + step, y1)))
        if part.area > 0.01:
            out.append(Polygon(*part.bounds))
        y += step
    return out


def _rot_pt(x, y, deg):
    t = math.radians(deg)
    c, s = round(math.cos(t), 9), round(math.sin(t), 9)
    return [x * c - y * s, x * s + y * c]


def rotate_primitives(prims: Dict[str, Any], deg: int) -> Dict[str, Any]:
    if deg % 360 == 0:
        return prims
    out: Dict[str, Any] = {k: [] for k in ("detail_lines", "detail_arcs", "detail_circles", "detail_rects")}
    ob = prims.get("outer_box")
    if ob:
        a = _rot_pt(ob[0], ob[1], deg)
        b = _rot_pt(ob[2], ob[3], deg)
        out["outer_box"] = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
    for r in prims.get("detail_rects", []):
        a = _rot_pt(r[0], r[1], deg)
        b = _rot_pt(r[2], r[3], deg)
        out["detail_rects"].append([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])])
    for ln in prims.get("detail_lines", []):
        if len(ln) == 2:
            out["detail_lines"].append([_rot_pt(ln[0][0], ln[0][1], deg), _rot_pt(ln[1][0], ln[1][1], deg)])
    for c in prims.get("detail_circles", []):
        if len(c) == 3:
            p = _rot_pt(c[0], c[1], deg)
            out["detail_circles"].append([p[0], p[1], c[2]])
    for a in prims.get("detail_arcs", []):
        out["detail_arcs"].append(a)
    return out


def _clear_rect(room: Dict[str, Any], plot_w: float, plot_l: float, rooms: List[Dict[str, Any]]) -> Tuple[float, float, float, float]:
    x0, y0 = float(room["x_ft"]), float(room["y_ft"])
    x1, y1 = x0 + float(room["w_ft"]), y0 + float(room["l_ft"])

    def half(coord_side):
        # exterior wall if no enclosed neighbour shares that edge
        return EXT_HALF if coord_side == "ext" else INT_HALF

    def edge_kind(side):
        for o in rooms:
            if o is room or o.get("category") in ("outdoor", "ots", "porch", "pool"):
                continue
            ox0, oy0 = float(o["x_ft"]), float(o["y_ft"])
            ox1, oy1 = ox0 + float(o["w_ft"]), oy0 + float(o["l_ft"])
            if side == "left" and abs(ox1 - x0) < 0.02 and min(oy1, y1) - max(oy0, y0) > 0.5:
                return "int"
            if side == "right" and abs(ox0 - x1) < 0.02 and min(oy1, y1) - max(oy0, y0) > 0.5:
                return "int"
            if side == "bottom" and abs(oy1 - y0) < 0.02 and min(ox1, x1) - max(ox0, x0) > 0.5:
                return "int"
            if side == "top" and abs(oy0 - y1) < 0.02 and min(ox1, x1) - max(ox0, x0) > 0.5:
                return "int"
        return "ext"

    return (x0 + half(edge_kind("left")), y0 + half(edge_kind("bottom")),
            x1 - half(edge_kind("right")), y1 - half(edge_kind("top")))


class Placer:
    def __init__(self, room, doors, windows, rooms, plot_w, plot_l):
        self.room = room
        self.rid = room["id"]
        self.cx0, self.cy0, self.cx1, self.cy1 = _clear_rect(room, plot_w, plot_l, rooms)
        self.clear = box(self.cx0, self.cy0, self.cx1, self.cy1)
        self.items: List[Dict[str, Any]] = []
        self.solids: List[Polygon] = []          # placed furniture footprints
        self.keepout: List[Polygon] = []         # door swings / approach zones
        for cut in room.get("cuts") or []:       # nothing stands in a corner the room gave away
            self.keepout += _strips(angled.removed(room, cut).buffer(EXT_HALF, join_style=2))
        self.clear_zones: List[Polygon] = []     # use-clearances in front of placed items
        self.windows: List[Tuple[str, Polygon]] = []
        x0, y0 = float(room["x_ft"]), float(room["y_ft"])
        x1, y1 = x0 + float(room["w_ft"]), y0 + float(room["l_ft"])
        is_open = str(room.get("category", "")).lower() in ("porch", "outdoor")
        for d in doors:
            if self.rid not in (d.get("room_id"), d.get("from_id")):
                continue
            if d["orient"] == "d":
                from generation.plan_geometry_engine import door_approach_zones, door_swing_polygon
                for zone_ in [door_swing_polygon(d).buffer(0.15)] + door_approach_zones(d, 1.5 if is_open else 2.5):
                    self.keepout += _strips(zone_)
                continue
            s, e, c = float(d["s"]), float(d["e"]), float(d["coord"])
            w = e - s
            into = int(d.get("into", 1) or 1)
            swing = (w + 0.15) if str(room.get('category', '')).lower() == 'bath' else max(w, 2.8) + 0.4
            approach = 1.5 if is_open else 2.5
            if room.get("door_clear_full"):        # error fix: keep the full leaf depth clear on both sides
                approach = max(approach, max(w, 2.8) + 0.4)
            if d["orient"] == "h":
                if abs(c - y0) < 0.05:
                    dep = swing if into > 0 else approach
                    self.keepout.append(box(s - 0.2, y0, e + 0.2, y0 + dep))
                elif abs(c - y1) < 0.05:
                    dep = swing if into < 0 else approach
                    self.keepout.append(box(s - 0.2, y1 - dep, e + 0.2, y1))
            else:
                if abs(c - x0) < 0.05:
                    dep = swing if into > 0 else approach
                    self.keepout.append(box(x0, s - 0.2, x0 + dep, e + 0.2))
                elif abs(c - x1) < 0.05:
                    dep = swing if into < 0 else approach
                    self.keepout.append(box(x1 - dep, s - 0.2, x1, e + 0.2))
        for kc in room.get("keep_clear") or []:      # error fix: areas the client wants kept free
            self.keepout.append(box(*[float(v) for v in kc]))
        for wdw in windows:
            if wdw.get("room_id") != self.rid or wdw.get("orient") == "d":
                continue
            s, e, c = float(wdw["s"]), float(wdw["e"]), float(wdw["coord"])
            if wdw["orient"] == "h":
                side = "bottom" if abs(c - y0) < 0.05 else "top"
                yy = self.cy0 if side == "bottom" else self.cy1
                self.windows.append((side, box(s, min(yy, yy + (1.5 if side == "bottom" else -1.5)), e,
                                               max(yy, yy + (1.5 if side == "bottom" else -1.5)))))
            else:
                side = "left" if abs(c - x0) < 0.05 else "right"
                xx = self.cx0 if side == "left" else self.cx1
                self.windows.append((side, box(min(xx, xx + (1.5 if side == "left" else -1.5)), s,
                                               max(xx, xx + (1.5 if side == "left" else -1.5)), e)))

    # ------------------------------------------------------------------------------------------
    @property
    def W(self):
        return self.cx1 - self.cx0

    @property
    def L(self):
        return self.cy1 - self.cy0

    def wall_len(self, side):
        return self.W if side in ("top", "bottom") else self.L

    def footprint(self, side, along, w, d):
        """Item of width w (along the wall) and depth d with its back on wall `side`, starting at `along`."""
        if side == "bottom":
            return box(self.cx0 + along, self.cy0, self.cx0 + along + w, self.cy0 + d)
        if side == "top":
            return box(self.cx0 + along, self.cy1 - d, self.cx0 + along + w, self.cy1)
        if side == "left":
            return box(self.cx0, self.cy0 + along, self.cx0 + d, self.cy0 + along + w)
        return box(self.cx1 - d, self.cy0 + along, self.cx1, self.cy0 + along + w)

    def front_zone(self, side, along, w, d, clr):
        if clr <= 0:
            return None
        if side == "bottom":
            return box(self.cx0 + along, self.cy0 + d, self.cx0 + along + w, self.cy0 + d + clr)
        if side == "top":
            return box(self.cx0 + along, self.cy1 - d - clr, self.cx0 + along + w, self.cy1 - d)
        if side == "left":
            return box(self.cx0 + d, self.cy0 + along, self.cx0 + d + clr, self.cy0 + along + w)
        return box(self.cx1 - d - clr, self.cy0 + along, self.cx1 - d, self.cy0 + along + w)

    def free(self, poly, zone=None, allow_window=True, ignore_solids=False) -> bool:
        if poly.difference(self.clear).area > 0.02:
            return False
        for k in self.keepout:
            if poly.intersection(k).area > 0.02:
                return False
        if not ignore_solids:
            for s in self.solids:
                if poly.intersection(s).area > 0.02:
                    return False
        for z in self.clear_zones:
            if poly.intersection(z).area > 0.05:
                return False
        if not allow_window:
            for _, wz in self.windows:
                if poly.intersection(wz).area > 0.05:
                    return False
        if zone is not None:
            if zone.difference(self.clear).area > 0.3:
                return False
            for s in self.solids:
                if zone.intersection(s).area > 0.05:
                    return False
        return True

    def window_on(self, side) -> bool:
        return any(s == side for s, _ in self.windows)

    def put(self, typ, side, along, w, d, clr=0.0, name=None, solid=True, extra_zone=None) -> Dict[str, Any]:
        fp = self.footprint(side, along, w, d)
        x0, y0, x1, y1 = fp.bounds
        rot = _ROT[side]
        prims = rotate_primitives(get_symbol_primitives(typ, w, d), rot)
        it = {"id": f"{self.rid}_{typ}_{len(self.items) + 1}", "room_id": self.rid, "type": typ, "symbol_id": typ,
              "name": name or typ.replace("_", " ").title(), "category": self.room.get("category"),
              "x_ft": round(x0, 3), "y_ft": round(y0, 3), "w_ft": round(x1 - x0, 3), "l_ft": round(y1 - y0, 3),
              "rotation_deg": rot, "against_wall": side, "primitives": prims,
              "source": "room_furnisher (engineering defaults, unverified)"}
        self.items.append(it)
        if solid:
            self.solids.append(fp)
        z = self.front_zone(side, along, w, d, clr)
        if z is not None:
            self.clear_zones.append(z)
        if extra_zone is not None:
            self.clear_zones.append(extra_zone)
        return it

    def put_free(self, typ, x0, y0, w, d, rot=0, name=None, solid=True):
        prims = rotate_primitives(get_symbol_primitives(typ, w if rot in (0, 180) else d, d if rot in (0, 180) else w), rot)
        it = {"id": f"{self.rid}_{typ}_{len(self.items) + 1}", "room_id": self.rid, "type": typ, "symbol_id": typ,
              "name": name or typ.replace("_", " ").title(), "category": self.room.get("category"),
              "x_ft": round(x0, 3), "y_ft": round(y0, 3), "w_ft": round(w, 3), "l_ft": round(d, 3),
              "rotation_deg": rot, "primitives": prims, "source": "room_furnisher (engineering defaults, unverified)"}
        self.items.append(it)
        if solid:
            self.solids.append(box(x0, y0, x0 + w, y0 + d))
        return it

    def positions(self, side, w, centred_first=True):
        L = self.wall_len(side)
        if w > L + 1e-6:
            return []
        n = int((L - w) / STEP + 1e-6)
        pos = [i * STEP for i in range(n + 1)] + [L - w]
        if centred_first:
            mid = (L - w) / 2.0
            pos.sort(key=lambda p: abs(p - mid))
        return pos

    def try_wall(self, typ, w, d, clr, sides, allow_window=True, centred=True, prefer=None):
        best = None
        for side in sides:
            for a in self.positions(side, w, centred_first=centred):
                fp = self.footprint(side, a, w, d)
                z = self.front_zone(side, a, w, d, clr)
                if self.free(fp, z, allow_window=allow_window):
                    sc = prefer(side, a) if prefer else 0.0
                    if best is None or sc > best[0]:
                        best = (sc, side, a)
                    break
        if best is None:
            return None
        return self.put(typ, best[1], best[2], w, d, clr)

    def sides_by_length(self):
        return sorted(("top", "bottom", "left", "right"), key=lambda s: -self.wall_len(s))

    def opposite(self, side):
        return {"top": "bottom", "bottom": "top", "left": "right", "right": "left"}[side]


# ---------------------------------------------------------------------------------------------
# room recipes
# ---------------------------------------------------------------------------------------------
def _bedroom(p: Placer, servant=False) -> List[str]:
    miss = []
    W, L = p.W, p.L
    short = min(W, L)
    if servant or short < 9.5:
        sizes = [("bed_single", 3.25)]
    elif short >= 12.5:
        sizes = [("bed_king", 6.0), ("bed_queen", 5.0), ("bed_single", 3.25)]
    else:
        sizes = [("bed_queen", 5.0), ("bed_single", 3.25)]
    placed = False
    for typ, bw in sizes:
        for ns in ((1.5, True), (0.0, False)):
            group_w = bw + (2 * ns[0] if ns[1] else 0.0)
            # headboard wall: no door zone, prefer a solid wall (no window), and the longer walls
            def pref(side, a):
                sc = 0.0
                if not p.window_on(side):
                    sc += 2.0
                sc += p.wall_len(side) * 0.05
                return sc
            best = None
            for side in p.sides_by_length():
                for a in p.positions(side, group_w):
                    bed_fp = p.footprint(side, a + (ns[0] if ns[1] else 0.0), bw, 6.75)
                    grp = p.footprint(side, a, group_w, 6.75 if not ns[1] else 1.5)
                    z = p.front_zone(side, a + (ns[0] if ns[1] else 0.0), bw, 6.75, 2.0)
                    if p.free(bed_fp, z) and p.free(grp):
                        sc = pref(side, a)
                        if best is None or sc > best[0]:
                            best = (sc, side, a)
                        break
            if best:
                _, side, a = best
                off = ns[0] if ns[1] else 0.0
                p.put(typ, side, a + off, bw, 6.75, 2.0)
                if ns[1]:
                    p.put("nightstand", side, a, 1.5, 1.5)
                    p.put("nightstand", side, a + off + bw, 1.5, 1.5)
                placed = True
                break
        if placed:
            break
    if not placed:
        miss.append("bed")
    # wardrobe: 2 ft deep, as long as fits (4-8 ft) on a wall without a window
    ok = False
    for wl, ww_ok, clr in ((8.0, False, 2.5), (7.0, False, 2.5), (6.0, False, 2.5), (5.0, False, 2.5), (4.0, False, 2.5),
                           (3.0, False, 2.0), (4.0, True, 2.0), (3.0, True, 2.0), (2.5, True, 1.75)):
        if p.try_wall("wardrobe", wl, 2.0, clr, p.sides_by_length(), allow_window=ww_ok):
            ok = True
            break
    if not ok:
        miss.append("wardrobe")
    if not servant and short >= 11.0:
        # dresser / study desk if there is space
        p.try_wall("study_desk", 3.5, 2.0, 2.5, p.sides_by_length(), allow_window=True,
                   prefer=lambda s, a: 2.0 if p.window_on(s) else 0.0)
    return miss


def _bath(p: Placer, powder=False, compact=False) -> List[str]:
    miss = []
    sides = p.sides_by_length()
    if not powder:
        # shower in a corner first (it needs the most space)
        done = False
        for sz in ((3.25, 3.0, 2.75) if not compact else (3.0, 2.75, 2.5)):
            for side in sides:
                L = p.wall_len(side)
                for a in (0.0, L - sz):
                    fp = p.footprint(side, a, sz, sz)
                    if p.free(fp):
                        p.put("shower_tray", side, a, sz, sz, 0.0)
                        done = True
                        break
                if done:
                    break
            if done:
                break
        if not done:
            miss.append("shower")
    if not p.try_wall("water_closet", 1.4, 2.3, 1.6, sides, centred=False):
        if not p.try_wall("water_closet", 1.35, 2.1, 1.3, sides, centred=False):
            miss.append("wc")
    if not p.try_wall("wash_basin_vanity", 2.5, 1.6, 1.6, sides):
        if not p.try_wall("wash_basin_vanity", 1.8, 1.4, 1.3, sides):
            miss.append("basin")
    return miss


def _kitchen(p: Placer, dirty=False) -> List[str]:
    miss = []
    sides = p.sides_by_length()
    best = None
    for side in sides:
        L = p.wall_len(side)
        for run in [L - x * 0.5 for x in range(0, int(L * 2) - 8)]:
            if run < (4.0 if dirty else 6.0):
                break
            ok_any = False
            for a in p.positions(side, run, centred_first=False):
                fp = p.footprint(side, a, run, 2.0)
                z = p.front_zone(side, a, run, 2.0, 3.0)
                if p.free(fp, z):
                    sc = run + (2.0 if p.window_on(side) else 0.0)
                    if best is None or sc > best[0]:
                        best = (sc, side, a, run)
                    ok_any = True
                    break
            if ok_any:
                break
    if not best:
        return ["counter", "sink"]
    _, side, a, run = best
    p.put("kitchen_counter", side, a, run, 2.0, 3.0, name="Kitchen Counter")
    # sink and hob on the counter (inside the counter footprint)
    sw, hw = min(3.25, run * 0.4), min(2.25, run * 0.3)
    p.put("kitchen_sink_double", side, a + 0.25, sw, 1.75, solid=False)
    if run - sw - 0.75 >= hw:
        p.put("cooking_hob_4burner", side, a + run - hw - 0.25, hw, 1.75, solid=False)
    elif not dirty:
        miss.append("hob")
    if not dirty:
        # fridge on another wall or at the end of the run
        if not p.try_wall("refrigerator", 2.75, 2.5, 2.5, sides, centred=False):
            pass
    return miss


def _sitting(p: Placer, drawing=False, armchairs=True) -> List[str]:
    miss = []
    sides = p.sides_by_length()
    sofa = None
    for typ, w in (("sofa_3seater", 6.75), ("sofa_2seater", 4.75)):
        for side in sides:
            opp = p.opposite(side)
            for a in p.positions(side, w):
                fp = p.footprint(side, a, w, 3.0)
                z = p.front_zone(side, a, w, 3.0, 4.5)   # coffee table + walk
                if p.free(fp, z):
                    sofa = p.put(typ, side, a, w, 3.0, 0.0)
                    break
            if sofa:
                break
        if sofa:
            break
    if not sofa:
        return ["sofa"]
    side = sofa["against_wall"]
    opp = p.opposite(side)
    # coffee table centred in front of the sofa
    fx0, fy0 = sofa["x_ft"], sofa["y_ft"]
    fw, fl = sofa["w_ft"], sofa["l_ft"]
    if side in ("top", "bottom"):
        tw, td = 3.5, 2.0
        tx = fx0 + (fw - tw) / 2
        ty = fy0 + fl + 1.5 if side == "bottom" else fy0 - 1.5 - td
        if p.free(box(tx, ty, tx + tw, ty + td)):
            p.put_free("coffee_table", tx, ty, tw, td)
    else:
        tw, td = 2.0, 3.5
        ty = fy0 + (fl - td) / 2
        tx = fx0 + fw + 1.5 if side == "left" else fx0 - 1.5 - tw
        if p.free(box(tx, ty, tx + tw, ty + td)):
            p.put_free("coffee_table", tx, ty, tw, td, rot=90)
    # TV unit (lounge) or a second sofa (drawing) facing the sofa
    if not drawing:
        p.try_wall("tv_media_unit", 6.0, 1.5, 0.0, [opp], allow_window=False) or \
            p.try_wall("tv_media_unit", 4.5, 1.5, 0.0, [opp], allow_window=True)
    else:
        p.try_wall("sofa_2seater", 4.75, 3.0, 0.0, [opp]) or p.try_wall("armchair", 2.75, 2.75, 0.0, [opp])
    if not armchairs:
        return miss
    # armchairs on the side walls
    for s in [x for x in ("left", "right", "top", "bottom") if x not in (side, opp)]:
        p.try_wall("armchair", 2.75, 2.75, 0.0, [s])
    return miss


def _dining(p: Placer, scan: bool = False) -> List[str]:
    """Dining set: the largest table that fits with 1.6 ft chair/walk clearance all round.
    Dining rooms try the centre first; a lounge that doubles as dining (scan=True) also tries every spot on a
    1 ft grid, so the set goes in the free half of the room, away from the sofa and TV."""
    area = (p.cx1 - p.cx0) * (p.cy1 - p.cy0)
    opts = [("dining_table_8seat", 7.5, 3.5)] if area >= 190 and not scan else []
    opts += [("dining_table_6seat", 5.5, 3.25), ("dining_table_4seat", 4.0, 3.0)]
    for typ, w, d in opts:
        for rot in (0, 90):
            ww, dd = (w, d) if rot == 0 else (d, w)
            cands = [((p.cx0 + p.cx1) / 2 - ww / 2, (p.cy0 + p.cy1) / 2 - dd / 2)]
            if scan:
                xs = [p.cx0 + 1.6 + 1.0 * i for i in range(int(max(0, (p.cx1 - p.cx0) - ww - 3.2)) + 1)]
                ys = [p.cy0 + 1.6 + 1.0 * j for j in range(int(max(0, (p.cy1 - p.cy0) - dd - 3.2)) + 1)]
                cands += [(x, y) for x in xs for y in ys]
            for cx, cy in cands:
                if p.free(box(cx - 1.6, cy - 1.6, cx + ww + 1.6, cy + dd + 1.6)):
                    p.put_free(typ, cx, cy, ww, dd, rot=rot)
                    return []
    return ["dining table"]


def _lounge_dining(p: Placer) -> List[str]:
    """A lounge that is also the dining space. When the usual furnishing (sofa in the middle, armchairs) leaves no room for a
    table, the family table goes to one end first - free all round, or one side to a wall with chairs on three sides - and
    the sofa and TV take the other end."""
    keep = (list(p.items), list(p.solids), list(p.clear_zones))

    def reset():
        p.items[:], p.solids[:], p.clear_zones[:] = list(keep[0]), list(keep[1]), list(keep[2])

    miss = _sitting(p) + _dining(p, scan=True)
    if not miss:
        return miss
    first = (list(p.items), list(p.solids), list(p.clear_zones))
    reset()
    no_tv = None
    for typ, w, d in (("dining_table_6seat", 5.5, 3.25), ("dining_table_4seat", 4.0, 3.0)):
        for side in reversed(p.sides_by_length()):             # the short walls first: the table at the end of the room
            pos = sorted(set(p.positions(side, w + 3.2)))
            for a in pos[::4] + pos[-1:]:
                if not p.free(p.footprint(side, a, w + 3.2, d + 1.6)):
                    continue
                x0, y0, x1, y1 = p.footprint(side, a + 1.6, w, d).bounds
                p.put_free(typ, x0, y0, x1 - x0, y1 - y0, rot=0 if side in ("top", "bottom") else 90)
                p.clear_zones.append(p.footprint(side, a, w + 3.2, d + 1.6))
                if not _sitting(p, armchairs=False):
                    got = (list(p.items), list(p.solids), list(p.clear_zones))
                    if any(i["type"] == "tv_media_unit" for i in p.items):
                        return []
                    no_tv = no_tv or got
                reset()
    p.items[:], p.solids[:], p.clear_zones[:] = no_tv or first
    return [] if no_tv else miss


def _study(p: Placer) -> List[str]:
    if p.try_wall("study_desk", 4.0, 2.0, 2.5, p.sides_by_length(), prefer=lambda s, a: 2.0 if p.window_on(s) else 0.0) or \
            p.try_wall("study_desk", 3.5, 2.0, 2.0, p.sides_by_length()):
        p.try_wall("wardrobe", 4.0, 1.25, 2.0, p.sides_by_length(), allow_window=False)   # bookshelf
        return []
    return ["desk"]


def _bikes(p: Placer, n: int) -> List[str]:
    """Motorbikes in what the cars leave free: along a side wall first, nose to the street."""
    done = 0
    w, d = 2.7, 6.6
    for _ in range(n):
        spot = None
        ys = [p.cy0 + k * 0.5 for k in range(int(max(0.0, p.L - d) / 0.5) + 1)]
        xs = sorted((p.cx0 + k * 0.25 for k in range(int(max(0.0, p.W - w) / 0.25) + 1)),
                    key=lambda x: min(x - p.cx0, p.cx1 - w - x))
        for x in xs:
            y = next((y for y in ys if p.free(box(x, y, x + w, y + d))), None)
            if y is not None:
                spot = (x, y, w, d, 180)
                break
        if spot is None:                      # across the back of the porch, behind the car
            for y in reversed([p.cy0 + k * 0.25 for k in range(int(max(0.0, p.L - w) / 0.25) + 1)]):
                x = next((x for x in (p.cx0 + 0.2 + k * 0.5 for k in range(int(max(0.0, p.W - d) / 0.5) + 1))
                          if p.free(box(x, y, x + d, y + w))), None)
                if x is not None:
                    spot = (x, y, d, w, 90)
                    break
        if spot is None:
            break
        p.put_free("motorbike", *spot[:4], rot=spot[4], name="Motorbike")
        done += 1
    return [] if done >= n else [f"{n - done} motorbike(s)"]


def _porch(p: Placer, cars: int) -> List[str]:
    if cars <= 0:
        return []
    # cars side by side, nose towards the street (low y), centred in equal bays
    W, L = p.W, p.L
    along_x = True
    n = cars
    bay = W / n
    if bay < 7.0 or L < 12.5:
        # try the cars along the other axis
        if L / n >= 7.0 and W >= 12.5:
            along_x = False
            bay = L / n
        else:
            n = max(1, int(W // 7.0)) if L >= 12.5 else 0
            bay = W / max(n, 1)
    placed = 0
    for i in range(n):
        depth_avail = (L if along_x else W)
        if i % 2 == 1 and depth_avail >= 16.5:
            typ, cw, cl = "car_suv", 6.25, 16.0
        elif depth_avail >= 15.25:
            typ, cw, cl = "car_sedan", 5.8, 15.0
        else:
            typ, cw, cl = "car_compact", 5.5, max(11.5, min(13.5, depth_avail - 0.5))
        if along_x:
            y = p.cy0 + min(0.75, max(0.25, L - cl - 1.75))
            ok = False
            for typ_try, cw_t, cl_t in ((typ, cw, cl), ("car_sedan", 5.8, 15.0), ("car_compact", 5.5, max(11.5, min(13.5, L - 0.5)))):
                if cl_t > L - 0.25:
                    continue
                lo, hi = p.cx0 + i * bay, p.cx0 + (i + 1) * bay - cw_t
                xs = [p.cx0 + i * bay + (bay - cw_t) / 2] + [lo + k * 0.25 for k in range(int(max(0, hi - lo) / 0.25) + 1)]
                # then anywhere across the porch (a door clearance may sit in this car's own bay)
                xs += [p.cx0 + k * 0.25 for k in range(int(max(0, W - cw_t) / 0.25) + 1)]
                # nose 0.75 ft from the street edge, or right at it when a door needs the back of the porch
                for yy in (p.cy0 + min(0.75, max(0.25, L - cl_t - 1.75)), p.cy0 + 0.25):
                    for xx in xs:
                        if p.free(box(xx, yy, xx + cw_t, yy + cl_t)):
                            typ, cw, cl, x, y, ok = typ_try, cw_t, cl_t, xx, yy, True
                            break
                    if ok:
                        break
                if ok:
                    break
            if ok:
                p.put_free(typ, x, y, cw, cl, rot=180)
                placed += 1
        else:
            y = p.cy0 + i * bay + (bay - cw) / 2
            x = p.cx0 + max(0.5, (W - cl) / 2)
            if p.free(box(x, y, x + cl, y + cw)):
                p.put_free(typ, x, y, cl, cw, rot=90)
                placed += 1
    return [] if placed >= cars else [f"{cars - placed} car(s)"]


def _laundry(p: Placer) -> List[str]:
    miss = []
    for typ, w, d in (("laundry_washer", 2.25, 2.25), ("laundry_dryer", 2.25, 2.25), ("laundry_sink", 2.5, 2.0)):
        if not p.try_wall(typ, w, d, 3.0, p.sides_by_length(), centred=False):
            miss.append(typ.replace("laundry_", ""))
    return miss


def _dressing(p: Placer) -> List[str]:
    for wl in (6.0, 5.0, 4.0, 3.0):
        if p.try_wall("wardrobe", min(wl, max(p.W, p.L) - 0.5), 2.0, 2.0, p.sides_by_length(), allow_window=False):
            return []
    return []


def _prayer(p: Placer) -> List[str]:
    """Prayer room: mats in a row along the longest wall (qibla side in plan is not known here, so the head of
    each mat faces that wall), plus a low shelf; nothing placed in front of the mats."""
    side = p.sides_by_length()[0]
    n = 0
    for _ in range(4):
        if p.try_wall("prayer_mat", 2.25, 4.0, 0.0, [side], allow_window=True, centred=False):
            n += 1
    p.try_wall("low_shelf", 3.0, 1.0, 0.0, [p.opposite(side)], allow_window=False)
    return [] if n else ["prayer mat"]


def _store(p: Placer) -> List[str]:
    for s in p.sides_by_length()[:2]:
        p.try_wall("storage_shelving", min(6.0, max(p.W, p.L) - 1.0), 1.5, 0.0, [s], allow_window=False)
    return []


def _gym(p: Placer) -> List[str]:
    sides = p.sides_by_length()
    p.try_wall("treadmill", 3.0, 6.5, 2.0, sides, allow_window=True)
    p.try_wall("weight_bench", 2.0, 5.0, 2.0, sides, allow_window=True)
    p.try_wall("dumbbell_rack", 4.0, 1.5, 1.0, sides, allow_window=False)
    return []


# ---------------------------------------------------------------------------------------------
def _grid(p: Placer, typ: str, w: float, d: float, gap_x: float, gap_y: float, margin: float = 1.5,
          top_gap: float = 0.0, rot: int = 0, limit: int = 200) -> int:
    """Rows of identical items (desks, tables) on a grid inside the room, each kept clear of doors and walls."""
    ww, dd = (w, d) if rot == 0 else (d, w)
    n = 0
    y = p.cy0 + margin + top_gap
    while y + dd <= p.cy1 - margin + 0.01 and n < limit:
        x = p.cx0 + margin
        while x + ww <= p.cx1 - margin + 0.01 and n < limit:
            if p.free(box(x, y, x + ww, y + dd)):
                p.put_free(typ, x, y, ww, dd, rot=rot)
                n += 1
            x += ww + gap_x
        y += dd + gap_y
    return n


def _commercial(p: Placer, cat: str, name: str) -> List[str]:
    """Shops, offices, classrooms, labs, library, restaurant halls and reception (generation/commercial.py)."""
    sides = p.sides_by_length()
    if cat == "shop":
        ok = p.try_wall("kitchen_counter", min(6.0, max(3.0, p.W - 3.0)), 2.0, 3.0, sides, allow_window=True)
        for _ in range(2):
            p.try_wall("low_shelf_display", min(8.0, max(3.0, max(p.W, p.L) - 6.0)), 1.5, 2.5, sides, allow_window=False)
        return [] if ok else ["shop counter"]
    if cat == "reception":
        ok = p.try_wall("kitchen_counter", min(6.0, max(3.0, p.W - 2.0)), 2.0, 3.0, sides)
        _grid(p, "armchair", 2.5, 2.5, 1.0, 1.0, margin=2.0, limit=4)
        return [] if ok else ["reception counter"]
    if cat == "office":
        p.try_wall("wardrobe", min(5.0, max(3.0, p.W - 3.0)), 1.5, 2.0, sides, allow_window=False)   # filing
        n = _grid(p, "study_desk", 4.0, 2.0, 1.5, 3.0, margin=1.5)
        return [] if n else ["workstations"]
    if cat == "classroom":
        if "LAB" in name:
            n = _grid(p, "study_desk_lab", 6.0, 2.5, 2.0, 3.0, margin=1.5, top_gap=2.5)
            return [] if n else ["lab benches"]
        # teacher's desk at the board (front), students' desks in rows behind
        tx = (p.cx0 + p.cx1) / 2 - 2.5
        if p.free(box(tx, p.cy0 + 1.0, tx + 5.0, p.cy0 + 3.5)):
            p.put_free("study_desk", tx, p.cy0 + 1.0, 5.0, 2.5)
        n = _grid(p, "study_desk", 3.5, 2.0, 1.5, 1.5, margin=1.5, top_gap=4.5)
        return [] if n else ["desks"]
    if cat == "library":
        for _ in range(2):
            p.try_wall("wardrobe", min(10.0, max(3.0, max(p.W, p.L) - 6.0)), 1.25, 3.0, sides, allow_window=False)
        _grid(p, "dining_table_4seat", 4.0, 3.0, 4.0, 4.0, margin=3.0, limit=8)
        return []
    if cat == "restaurant":
        n = _grid(p, "dining_table_4seat", 4.0, 3.0, 3.5, 3.5, margin=2.0)
        return [] if n else ["dining tables"]
    return []


def furnish_room(room, doors, windows, rooms, plot_w, plot_l, cars: int = 0) -> Tuple[List[Dict[str, Any]], List[str]]:
    cat = str(room.get("category", "")).lower()
    name = str(room.get("name", "")).upper()
    if cat in ("outdoor", "ots", "stair", "pool", "circulation"):
        if "LAWN" in name and float(room["w_ft"]) >= 12 and float(room["l_ft"]) >= 7:
            # landscaping: trees along the far edge of the lawn, one per ~14 ft, kept off the house wall side
            p = Placer(room, [], [], rooms, plot_w, plot_l)
            sz = min(6.0, float(room["l_ft"]) - 2.0)
            if sz >= 3.0:
                along_x = p.W >= p.L
                span = p.W if along_x else p.L
                n = max(1, min(4, int(span // 14)))
                for k in range(n):
                    c = (k + 0.5) * span / n - sz / 2.0
                    if along_x:
                        x0, y0 = p.cx0 + c, (p.cy0 + 1.0 if "FRONT" in name else p.cy1 - sz - 1.0)
                    else:
                        x0, y0 = p.cx1 - sz - 1.0, p.cy0 + c
                    if p.free(box(x0, y0, x0 + sz, y0 + sz)):
                        p.put_free("landscape_tree", x0, y0, sz, sz)
            return p.items, []
        return [], []
    p = Placer(room, doors, windows, rooms, plot_w, plot_l)
    if p.W < 2.0 or p.L < 2.0:
        return [], []
    if str(room.get("type", "")) == "washroom_public":
        # public washroom: a row of WCs on the long wall and basins opposite (no shower)
        n = 0
        for _ in range(4):
            if not p.try_wall("water_closet", 2.0, 2.5, 2.5, p.sides_by_length(), allow_window=True):
                break
            n += 1
        for _ in range(2):
            p.try_wall("wash_basin_vanity", 2.0, 1.5, 2.5, p.sides_by_length())
        return p.items, ([] if n else ["WC"])
    if cat in ("shop", "office", "classroom", "library", "restaurant", "reception"):
        return p.items, _commercial(p, cat, name)
    if cat == "porch":
        miss = _porch(p, cars) + _bikes(p, int(room.get("bikes") or 0))
    elif cat == "bedroom":
        miss = _bedroom(p, servant="SERVANT" in name)
    elif cat == "bath":
        miss = _bath(p, powder="POWDER" in name, compact="SERVANT" in name or p.W * p.L < 35)
    elif cat == "kitchen":
        miss = _kitchen(p, dirty="DIRTY" in name or "MESS" in name)
    elif cat == "lounge":
        # "TV LOUNGE / DINING": Pakistani homes often eat in the lounge
        miss = _lounge_dining(p) if "DINING" in name else _sitting(p, drawing=False)
    elif cat == "drawing":
        miss = _sitting(p, drawing=True)
    elif cat == "dining":
        miss = _dining(p)
    elif cat == "study":
        miss = _study(p)
    elif "PRAYER" in name:
        miss = _prayer(p)
    elif "GYM" in name:
        miss = _gym(p)
    elif "STORE" in name or "PANTRY" in name:
        miss = _store(p)
    elif "LAUNDRY" in name:
        miss = _laundry(p)
    elif cat == "dressing":
        miss = _dressing(p) if "STORE" not in name else []
    else:
        miss = []
    return p.items, miss


def furnish_layout(layout: Dict[str, Any], cars: int = 0) -> List[Dict[str, Any]]:
    """Furnishes every floor in place (floor['furniture'] is replaced) and returns the list of
    missing key items as validation issues."""
    issues = []
    pw, pl = float(layout.get("plot_width_ft", 0)), float(layout.get("plot_length_ft", 0))
    for f in layout.get("floors", []):
        rooms = f.get("rooms", [])
        doors = f.get("doors", [])
        wins = f.get("windows", [])
        items_all = []
        for r in rooms:
            items, miss = furnish_room(r, doors, wins, rooms, pw, pl, cars=cars if r.get("category") == "porch" else 0)
            items_all.extend(items)
            for m in miss:
                issues.append({"code": "KEY_FURNITURE_MISSING", "level": "error", "floor": f.get("level"),
                               "room": r["id"], "message": f"{r['name']}: {m} does not fit (doors, windows and clearances respected)"})
        f["furniture"] = items_all
        f["furniture_source"] = "room_furnisher"
    return issues
