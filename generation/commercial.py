"""Commercial buildings: shops + offices plaza, school and restaurant (0 AI calls).

The plan follows how these buildings are laid out on Pakistani commercial plots:

    road
    ---------------------------------------------------------------- front boundary
    PARKING / DROP-OFF (front setback)
    ---------------------------------------------------------------- building line
    FRONT ROW    shops (plaza GF) | offices | classrooms | dining hall  (+ entrance lobby / reception)
    CORRIDOR     6-8 ft, the whole width
    REAR ROW     offices / classrooms / kitchen + the CORE: stair, lift, men's and women's washrooms
    ---------------------------------------------------------------- rear building line
    REAR OPEN SPACE / PLAYGROUND (school)

Every room touches the corridor (or the parking for shops, which open to the road), and every room has an
outside wall on the front or the rear. The core is stacked on every floor. The raw plan goes through the same
engine as the houses (generation.plan_geometry_engine.analyse_layout: doors, windows, furniture, checks), so
drawings, the elevation, the 3D model and the cost estimate work the same way.

Setbacks and parking numbers for commercial plots are engineering defaults here (marked as such in the design):
check the commercial bylaws of your authority (LDA / CDA / RDA / DHA) before submitting a drawing.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

TYPOLOGIES = {
    "school": {"label": "School", "storeys": 2, "corridor": 8.0},
    "restaurant": {"label": "Restaurant", "storeys": 2, "corridor": 5.0},
    "plaza": {"label": "Shops + offices plaza", "storeys": 3, "corridor": 6.0},
}
_PATTERNS = [
    ("school", r"\b(?:school|academy|montessori|madrasa|madrassa|college|tuition cent(?:er|re))\b"),
    ("restaurant", r"\b(?:restaurant|cafe|café|dhaba|eatery|food court|diner|bakery|coffee shop|bbq)\b"),
    ("plaza", r"\b(?:plaza|shopping (?:centre|center|mall)|mall|commercial (?:building|plaza|block)|shops? and "
              r"offices|office (?:building|block|plaza)|corporate office|offices|shops)\b"),
]
_HOUSE = r"\b(?:house|home|ghar|bed ?rooms?|villa|bungalow|residence)\b"
_LABELS = ["GROUND FLOOR", "FIRST FLOOR", "SECOND FLOOR", "THIRD FLOOR", "FOURTH FLOOR", "FIFTH FLOOR"]
_PREFIX = ["gf", "ff", "sf", "tf", "fo", "fi"]
CAR_W, CAR_L = 9.0, 18.0


def detect(brief: str) -> Optional[str]:
    """'school' / 'restaurant' / 'plaza' when the brief is for a commercial building, else None.
    A house brief that mentions a shop (e.g. 'house with a shop in front') stays a house."""
    t = (brief or "").lower()
    for key, pat in _PATTERNS:
        if re.search(pat, t):
            # a house brief that only mentions a school / restaurant / shop nearby stays a house
            if re.search(_HOUSE, t) and not re.search(r"\b(?:plaza|mall)\b", t):
                return None
            return key
    return None


def storeys_from(brief: str, typology: str) -> int:
    t = (brief or "").lower()
    words = {"single": 1, "one": 1, "double": 2, "two": 2, "three": 3, "triple": 3, "four": 4, "five": 5, "six": 6}
    m = re.search(r"\b(?:g\s*\+\s*|ground\s*\+\s*|ground plus\s*)(\d)\b", t)
    if m:
        return max(1, min(6, int(m.group(1)) + 1))
    m = re.search(r"\b(\d|single|one|double|two|three|triple|four|five|six)[\s-]*(?:storey|story|storied|floors?)\b", t)
    if m:
        v = m.group(1)
        return max(1, min(6, int(v) if v.isdigit() else words[v]))
    return TYPOLOGIES[typology]["storeys"]


def _setbacks(typology: str, W: float, L: float) -> Tuple[float, float, float, float]:
    """(front, rear, left, right) in ft. Engineering defaults for commercial plots (unverified)."""
    area = W * L
    front = 10.0 if area <= 4600 else 15.0
    if typology == "school":
        front = max(front, 15.0)
    rear = 5.0
    side = 5.0 if (typology == "school" and W >= 60) else 0.0
    return front, rear, side, side


# ----------------------------------------------------------------------------------------------- room helpers
class _Floor:
    def __init__(self, level: int, label: str, prefix: str):
        self.level, self.label, self.prefix = level, label, prefix
        self.rooms: List[Dict[str, Any]] = []
        self._n: Dict[str, int] = {}

    def add(self, name: str, typ: str, x: float, y: float, w: float, l: float, door_from: Optional[str] = None,
            **extra) -> Optional[Dict[str, Any]]:
        if w < 0.5 or l < 0.5:
            return None
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        self._n[slug] = self._n.get(slug, 0) + 1
        rid = f"{self.prefix}_{slug}" + (f"_{self._n[slug]}" if self._n[slug] > 1 else "")
        r = {"id": rid, "name": name, "type": typ, "x_ft": round(x, 2), "y_ft": round(y, 2), "w_ft": round(w, 2),
             "l_ft": round(l, 2), "level": self.level}
        if door_from:
            r["door_from"] = door_from
        r.update(extra)
        self.rooms.append(r)
        return r

    def raw(self) -> Dict[str, Any]:
        return {"level": self.level, "label": self.label, "rooms": self.rooms}


def _bays(total: float, target: float, depth: float, min_w: float) -> List[float]:
    """Split a width into equal bays near `target` wide, never narrower than min_w or depth / 2.4 (proportion)."""
    if total <= 0.5:
        return []
    least = max(min_w, depth / 2.4)
    n = max(1, int(round(total / max(target, least))))
    while n > 1 and total / n < least:
        n -= 1
    return [total / n] * n


def _numbered(names: List[str]) -> List[str]:
    seen: Dict[str, int] = {}
    total = {n: names.count(n) for n in set(names)}
    out = []
    for n in names:
        if total[n] > 1:
            seen[n] = seen.get(n, 0) + 1
            out.append(f"{n} {seen[n]}")
        else:
            out.append(n)
    return out


# ----------------------------------------------------------------------------------------------- the plan
def plan(brief: str, W: float, L: float, typology: str, storeys: int, lift: Optional[bool] = None
         ) -> Dict[str, Any]:
    """Raw floors (rooms only) + what was placed. Raises ValueError with a plain reason when the plot is too small."""
    cfg = TYPOLOGIES[typology]
    f_sb, r_sb, s_l, s_r = _setbacks(typology, W, L)
    bx0, bx1 = s_l, W - s_r
    by0, by1 = f_sb, L - r_sb
    BW, BD = bx1 - bx0, by1 - by0
    c = cfg["corridor"]
    if BW < 20 or BD < 30:
        raise ValueError(f"A {cfg['label'].lower()} needs a buildable area of at least 20 x 30 ft; this plot leaves "
                         f"{BW:.0f} x {BD:.0f} ft after the setbacks. Choose a larger plot.")
    # row depths (a deep plot keeps the extra depth as open space / service yard / playground at the back)
    if typology == "school":
        front_d = min(24.0, (BD - c) / 2.0)
        rear_d = min(24.0, BD - c - front_d)
    elif typology == "restaurant":
        front_d = max(18.0, min(36.0, (BD - c) * 0.58))
        rear_d = min(26.0, BD - c - front_d)
    else:
        front_d = max(14.0, min(30.0, (BD - c) * 0.5))
        rear_d = min(30.0, BD - c - front_d)
    if rear_d < 10.0:
        raise ValueError(f"The plot is too shallow for a {cfg['label'].lower()} with a corridor and a stair core "
                         f"({BD:.0f} ft deep after setbacks, at least {front_d + c + 10:.0f} ft needed).")
    playground = (BD - c - front_d - rear_d + r_sb) if typology == "school" else 0.0
    y_front, y_corr = by0, by0 + front_d
    y_rear = y_corr + c
    y_back = y_rear + rear_d                # the rear building line
    if lift is None:
        lift = storeys >= 3 or bool(re.search(r"\b(lift|elevator)\b", (brief or "").lower()))

    # the core at the right end of the rear row: stair, lift, men's and women's washrooms
    notes: List[str] = []
    stair_w = 9.0 if typology != "restaurant" else 8.0
    wash_w = 7.5
    men = "WASHROOM (MEN)" if typology != "school" else "WASHROOMS (BOYS)"
    women = "WASHROOM (WOMEN)" if typology != "school" else "WASHROOMS (GIRLS)"

    def core_of(with_lift: bool, two_wash: bool, sw: float):
        cc = [("STAIR", "stair", sw)] + ([("LIFT", "store", 7.0)] if with_lift else [])
        cc += [(men, "washroom_public", wash_w), (women, "washroom_public", wash_w)] if two_wash else \
            [("WASHROOM", "washroom_public", wash_w)]
        return cc
    core = core_of(lift, True, stair_w)
    if BW - sum(w for _, _, w in core) < 12 and lift:
        lift = False
        notes.append("No lift: the plot is too narrow for a lift beside the stair and the washrooms.")
        core = core_of(False, True, stair_w)
    if BW - sum(w for _, _, w in core) < 12:
        notes.append("One shared washroom per floor: the plot is too narrow for separate men's and women's washrooms.")
        core = core_of(False, False, 8.0)
    core_w = sum(w for _, _, w in core)
    if BW - core_w < 4:
        raise ValueError(f"The plot is too narrow ({W:.0f} ft) for a stair and a washroom beside the rooms.")

    floors: List[_Floor] = []
    placed: Dict[str, int] = {}

    def count(k: str, n: int = 1) -> None:
        placed[k] = placed.get(k, 0) + n

    for lv in range(storeys):
        f = _Floor(lv, _LABELS[lv] if lv < len(_LABELS) else f"FLOOR {lv}", _PREFIX[lv] if lv < len(_PREFIX) else f"l{lv}")
        if lv == 0:
            n_cars = int(BW // CAR_W) if f_sb >= CAR_L else 0
            park = f.add("PARKING" if n_cars else "DROP-OFF / MOTORBIKE PARKING", "parking", 0.0, 0.0, W, f_sb,
                         cars=n_cars)
            count("parking_cars", n_cars)
        corr = f.add("CORRIDOR" if typology != "restaurant" else "PASSAGE", "public_corridor", bx0, y_corr, BW, c)
        # ---- rear row: units on the left, the core on the right
        xs = bx0
        last_unit = None
        units = _rear_units(typology, lv, BW - core_w, rear_d) if BW - core_w >= 10 else \
            [("STORE", "store", BW - core_w)]
        for nm, tp, w in units:
            last_unit = f.add(nm, tp, xs, y_rear, w, rear_d, door_from=corr["id"])
            count(tp)
            xs += w
        x = bx1
        wash_x0 = None
        wash_depth = min(rear_d, 15.0)
        for name, typ, w in core:
            x -= w
            if typ == "stair":
                st_d = _stair_depth(rear_d, w)
                st = f.add(name, typ, x, y_rear, w, st_d, door_from=corr["id"])
                if rear_d - st_d >= 0.5:
                    f.add("STORE", "store", x, y_rear + st_d, w, rear_d - st_d, door_from=st["id"])
            elif typ == "store":         # lift shaft at the corridor, a service shaft behind it
                f.add(name, typ, x, y_rear, w, min(rear_d, 7.0), door_from=corr["id"])
                if rear_d - 7.0 >= 0.5:
                    f.add("SERVICE SHAFT", "shaft", x, y_rear + 7.0, w, rear_d - 7.0)
            else:
                f.add(name, typ, x, y_rear, w, wash_depth, door_from=corr["id"])
                wash_x0 = x
            if lv == 0:
                count({"stair": "stair", "store": "lift", "washroom_public": "washrooms"}[typ])
        if wash_x0 is not None and rear_d - wash_depth >= 0.5:
            wash_w_all = (bx1 - wash_x0) - stair_w_of(core) - (7.0 if lift else 0.0)
            if rear_d - wash_depth >= 4.0 and last_unit is not None:
                f.add("STORE", "store", wash_x0, y_rear + wash_depth, wash_w_all, rear_d - wash_depth,
                      door_from=last_unit["id"])
            else:
                f.add("SERVICE SHAFT", "shaft", wash_x0, y_rear + wash_depth, wash_w_all, rear_d - wash_depth)
        # ---- front row
        _front_row(f, typology, lv, bx0, bx1, y_front, front_d, corr, park if lv == 0 else None, count)
        _link_corridor(f, corr)
        _renumber(f)
        if lv > 0:
            _open_air(f, W, L, f_sb, y_back, s_l, s_r, bx1)
        # ---- open space behind the building (ground floor)
        if lv == 0:
            back_d = L - y_back
            if back_d >= 0.5:
                if typology == "school" and back_d >= 15.0:
                    f.add("PLAYGROUND", "playground", 0.0, y_back, W, back_d)
                    count("playground_sqft", int(W * back_d))
                else:
                    f.add("REAR OPEN SPACE", "setback", 0.0, y_back, W, back_d)
            for side_x, side_w in ((0.0, s_l), (bx1, s_r)):
                if side_w >= 0.5:
                    f.add("SIDE OPEN SPACE", "side_setback", side_x, f_sb, side_w, y_back - f_sb)
        floors.append(f)

    # roof: stair room (mumty), lift machine room, open terrace (rooftop dining for a restaurant)
    roof = _Floor(storeys, "ROOF", "rf")
    terrace = "ROOFTOP DINING" if typology == "restaurant" else "ROOF TERRACE"
    _open_air(roof, W, L, f_sb, y_back, s_l, s_r, bx1)
    front_t = roof.add(terrace, "terrace", bx0, y_front, BW, front_d + c)
    x = bx1
    for name, typ, w in core:
        x -= w
        if typ == "stair":
            m_d = _stair_depth(rear_d, w)       # stair room on the roof (mumty), same size as the stair below
            roof.add("MUMTY", "mumty", x, y_rear, w, m_d, door_from=front_t["id"])
            if rear_d - m_d >= 0.5:
                roof.add(terrace, "terrace", x, y_rear + m_d, w, rear_d - m_d)
        elif typ == "store":
            roof.add("LIFT MACHINE ROOM", "shaft", x, y_rear, w, min(rear_d, 7.0))
            if rear_d - 7.0 >= 0.5:
                roof.add(terrace, "terrace", x, y_rear + 7.0, w, rear_d - 7.0)
        else:
            roof.add(terrace, "terrace", x, y_rear, w, rear_d)
    if x - bx0 >= 0.5:
        roof.add(terrace, "terrace", bx0, y_rear, x - bx0, rear_d)
    floors.append(roof)

    raw = {"project_title": f"{cfg['label']} on {W:g} x {L:g} ft plot", "plot_width_ft": W, "plot_length_ft": L,
           "storeys": storeys, "front_setback_ft": f_sb, "rear_setback_ft": r_sb, "side_setback_ft": max(s_l, s_r),
           "brief": brief, "building_use": typology, "floors": [x.raw() for x in floors]}
    return {"raw": raw, "placed": placed, "setbacks": (f_sb, r_sb, s_l, s_r), "rows": (front_d, c, rear_d),
            "playground_ft": playground, "lift": lift, "notes": notes}


def _stair_depth(rear_d: float, w: float) -> float:
    """A stair room at most 23 ft long (a standard beam span) and 2.6 x its width; a store fills the rest of a
    deep rear row (4 ft or more)."""
    d = min(rear_d, 2.6 * w, 23.0)
    return d if rear_d - d >= 4.0 else rear_d


def stair_w_of(core) -> float:
    return sum(w for _, t, w in core if t == "stair")


def _rear_units(typology: str, lv: int, width: float, depth: float) -> List[Tuple[str, str, float]]:
    """(name, type, width) of the rooms beside the core in the rear row."""
    prop = depth / 2.4                      # narrowest width that keeps a usable proportion
    if typology == "restaurant":
        if lv == 0:
            store_w, staff_w = max(8.0, depth / 3.0), max(9.0, prop)
            if width >= 14.0 + store_w + staff_w:
                return [("KITCHEN", "commercial_kitchen", width - store_w - staff_w), ("COLD STORE", "store", store_w),
                        ("STAFF ROOM", "staff_room", staff_w)]
            if width >= 14.0 + store_w:
                return [("KITCHEN", "commercial_kitchen", width - store_w), ("COLD STORE", "store", store_w)]
            return [("KITCHEN", "commercial_kitchen", width)]
        pantry_w = max(8.0, depth / 3.0)
        if width - pantry_w >= max(10.0, prop):
            ws = _bays(width - pantry_w, 16.0, depth, 10.0)
            return [("SERVING PANTRY", "serving", pantry_w)] + \
                [(nm, "party_hall", w) for nm, w in zip(_numbered(["PRIVATE DINING"] * len(ws)), ws)]
        return [("SERVING PANTRY", "serving", width)]
    target = {"plaza": 16.0, "school": 22.0}[typology]
    ws = _bays(width, target, depth, 10.0)
    if typology == "plaza":
        names = _numbered([("SHOP" if lv == 0 else "OFFICE")] * len(ws))
        return [(nm, "shop" if lv == 0 else "office_space", w) for nm, w in zip(names, ws)]
    special = {0: ("STAFF ROOM", "staff_room"), 1: ("COMPUTER LAB", "computer_lab"), 2: ("SCIENCE LAB", "lab")}
    kinds = [special[lv] if (i == 0 and len(ws) >= 2 and lv in special) else ("CLASSROOM", "classroom")
             for i in range(len(ws))]
    names = _numbered([k[0] for k in kinds])
    return [(nm, k[1], w) for nm, k, w in zip(names, kinds, ws)]


def _link_corridor(f: _Floor, corr: Dict[str, Any]) -> None:
    """The corridor opens from the entrance lobby (ground floor), the dining hall (restaurant ground floor) or
    the stair landing (upper floors): every room is reached from the entrance or the stair."""
    if any(r["type"] == "lobby" for r in f.rooms):
        return
    hall = next((r for r in f.rooms if r["type"] == "dining_hall"), None)
    stair = next((r for r in f.rooms if r["type"] == "stair"), None)
    src = hall if (hall is not None and f.level == 0) else stair
    if src is not None:
        corr["door_from"] = src["id"]
        if src is stair:
            stair.pop("door_from", None)


def _open_air(f: _Floor, W: float, L: float, f_sb: float, y_back: float, s_l: float, s_r: float, bx1: float) -> None:
    """Upper floors and the roof: the setbacks below are open to the sky."""
    f.add("OPEN TO SKY (FRONT)", "setback", 0.0, 0.0, W, f_sb)
    if L - y_back >= 0.5:
        f.add("OPEN TO SKY (REAR)", "setback", 0.0, y_back, W, L - y_back)
    for side_x, side_w in ((0.0, s_l), (bx1, s_r)):
        if side_w >= 0.5:
            f.add("OPEN TO SKY (SIDE)", "setback", side_x, f_sb, side_w, y_back - f_sb)


def _renumber(f: _Floor) -> None:
    """SHOP 1, SHOP 2 ... counted across the whole floor (front row left to right, then the rear row)."""
    for base in ("SHOP", "OFFICE", "CLASSROOM", "PRIVATE DINING", "DINING HALL", "FAMILY HALL"):
        rows = [r for r in f.rooms if re.fullmatch(re.escape(base) + r"( \d+)?", r["name"])]
        if len(rows) > 1:
            for i, r in enumerate(sorted(rows, key=lambda r: (r["y_ft"], r["x_ft"])), 1):
                r["name"] = f"{base} {i}"
        elif rows:
            rows[0]["name"] = base


def _front_row(f: _Floor, typology: str, lv: int, bx0: float, bx1: float, y: float, d: float,
               corr: Dict[str, Any], park: Optional[Dict[str, Any]], count) -> None:
    BW = bx1 - bx0
    if typology == "plaza":
        if lv == 0:
            lob_w = 9.0
            f.add("ENTRANCE LOBBY", "lobby", bx1 - lob_w, y, lob_w, d, door_from=park["id"],
                  extra_doors_from=[corr["id"]])
            ws = _bays(BW - lob_w, 13.0, d, 10.0)
            x = bx0
            for nm, w in zip(_numbered(["SHOP"] * len(ws)), ws):
                f.add(nm, "shop", x, y, w, d, door_from=park["id"])
                count("shop")
                x += w
        else:
            ws = _bays(BW, 16.0, d, 10.0)
            x = bx0
            for nm, w in zip(_numbered(["OFFICE"] * len(ws)), ws):
                f.add(nm, "office_space", x, y, w, d, door_from=corr["id"])
                count("office_space")
                x += w
        return
    if typology == "school":
        x = bx0
        if lv == 0:
            lob_w = 10.0
            f.add("ENTRANCE LOBBY", "lobby", bx1 - lob_w, y, lob_w, d, door_from=park["id"],
                  extra_doors_from=[corr["id"]])
            rest = BW - lob_w
            first = [("PRINCIPAL OFFICE", "principal", 13.0), ("ADMIN / RECEPTION", "admin_office", 12.0)]
            for nm, tp, w in first:
                if rest - w >= 0:
                    w2 = max(w, d / 2.4)
                    if rest - w2 < 0:
                        break
                    f.add(nm, tp, x, y, w2, d, door_from=corr["id"])
                    count(tp)
                    x += w2
                    rest -= w2
            ws = _bays(rest, 22.0, d, 14.0) if rest >= 10 else []
            if rest > 0.5 and not ws:
                f.add("STORE", "store", x, y, rest, d, door_from=corr["id"])
            for nm, w in zip(_numbered(["CLASSROOM"] * len(ws)), ws):
                f.add(nm, "classroom", x, y, w, d, door_from=corr["id"])
                count("classroom")
                x += w
        else:
            ws = _bays(BW, 22.0, d, 14.0)
            names = ["LIBRARY" if (lv == 1 and i == 0 and len(ws) >= 2) else "CLASSROOM" for i in range(len(ws))]
            for nm, w in zip(_numbered(names), ws):
                tp = "library" if nm == "LIBRARY" else "classroom"
                f.add(nm, tp, x, y, w, d, door_from=corr["id"])
                count(tp)
                x += w
        return
    # restaurant: one or two halls + reception / cash counter at the entrance
    x = bx0
    if lv == 0:
        rec_w = max(9.0, d / 2.4)
        f.add("RECEPTION / CASH", "reception", bx1 - rec_w, y, rec_w, d, door_from=park["id"])
        hall_w = BW - rec_w
        name = "DINING HALL"
    else:
        hall_w = BW
        name = "FAMILY HALL"
    n = max(1, math.ceil(hall_w / (d * 2.4)))
    for i, nm in enumerate(_numbered([name] * n)):
        w = hall_w / n
        f.add(nm, "dining_hall" if lv == 0 else "family_hall", x, y, w, d,
              door_from=park["id"] if lv == 0 else corr["id"])
        count("dining_hall")
        x += w


# ----------------------------------------------------------------------------------------------- solve
# house rules that do not apply to a commercial building (a ground-floor house kitchen, porch and stair size limits)
_HOUSE_ONLY = {"KITCHEN_FLOOR", "OVERSIZED_PORCH", "OVERSIZED_STAIR", "OVERSIZED_KITCHEN", "OVERSIZED_DINING", "MISSING_BEDROOMS", "BEDROOM_COUNT",
               "BATHROOM_COUNT", "NO_KITCHEN", "NO_LOUNGE", "MISSING_KITCHEN", "MISSING_LOUNGE"}


def _commercial_checks(lay: Dict[str, Any]) -> None:
    v = lay.get("validation") or {}
    keep, moved = [], []
    rooms = {r["id"]: r for f in lay.get("floors", []) for r in f.get("rooms", [])}
    for e in v.get("errors", []) or []:
        rid = e.get("room")
        typ = (rooms.get(rid) or {}).get("type")
        code = str(e.get("code") or "")
        if code in _HOUSE_ONLY or (code == "BAD_ASPECT_RATIO" and typ in ("parking", "public_corridor", "lobby", "stair")) \
                or (code.startswith("OVERSIZED") and typ in ("washroom_public", "commercial_kitchen", "parking", "stair",
                                                            "dining_hall", "family_hall", "party_hall")):
            moved.append(dict(e, level="info", note="house rule, not applied to a commercial building"))
        else:
            keep.append(e)
    v["errors"] = keep
    v["not_applied"] = moved
    v["valid"] = not keep
    lay["validation"] = v


def solve(brief: str, plot_w: float, plot_l: float, storeys: Optional[int] = None, authority: str = "LDA",
          typology: Optional[str] = None, **_ignored) -> Dict[str, Any]:
    """A checked commercial layout in the same shape as program_solver.solve (success, floors, validation,
    requirements_report, assumptions...), ready for render_design_package."""
    from generation.plan_geometry_engine import analyse_layout
    typology = typology or detect(brief) or "plaza"
    n = int(storeys or 0) or storeys_from(brief, typology)
    try:
        p = plan(brief, float(plot_w), float(plot_l), typology, n)
    except ValueError as e:
        return {"success": False, "status": "FAIL", "problems": [str(e)], "typology": typology,
                "suggestions": ["Use a larger or deeper plot, or fewer floors."], "message": str(e)}
    f_sb, r_sb, s_l, s_r = p["setbacks"]
    washrooms = sum(1 for fl in p["raw"]["floors"] for r in fl["rooms"] if r["type"] == "washroom_public")
    lay = analyse_layout(p["raw"], plot_w=float(plot_w), plot_l=float(plot_l), front_sb=f_sb, rear_sb=r_sb,
                         bedrooms=0, bathrooms=washrooms, side_sb=max(s_l, s_r))
    _commercial_checks(lay)
    try:        # the furniture the drawings show: desks, counters, tables (generation/room_furnisher.py)
        from generation.room_furnisher import furnish_layout
        missing = furnish_layout(lay)
        if missing:
            lay["validation"].setdefault("warnings", []).extend(dict(m, level="warning") for m in missing)
    except Exception as e_f:
        print(f"[commercial] furniture skipped: {e_f}")
    label = TYPOLOGIES[typology]["label"]
    pl = p["placed"]
    rep = []

    def line(item: str, ok: bool, detail: str) -> None:
        # same shape as program_solver.requirement_report (asked / met / where / placed)
        rep.append({"asked": item, "item": item, "met": ok, "status": "OK" if ok else "NOT MET", "detail": detail,
                    "where": [detail], "placed": detail})

    if typology == "plaza":
        line("shops on the ground floor", pl.get("shop", 0) > 0, f"{pl.get('shop', 0)} shops")
        line("offices on the upper floors", n == 1 or pl.get("office_space", 0) > 0, f"{pl.get('office_space', 0)} offices")
    elif typology == "school":
        line("classrooms", pl.get("classroom", 0) > 0, f"{pl.get('classroom', 0)} classrooms (about 30 students each)")
        line("principal office and staff room", pl.get("principal", 0) > 0 and pl.get("staff_room", 0) > 0,
             "principal office, admin / reception, staff room")
        line("playground", p["playground_ft"] > 0, f"{p['playground_ft']:.0f} ft deep at the rear"
             if p["playground_ft"] > 0 else "the plot is not deep enough for a playground behind the building")
    else:
        line("dining halls", pl.get("dining_hall", 0) > 0, f"{pl.get('dining_hall', 0)} halls")
        line("kitchen at the back with its own store", pl.get("commercial_kitchen", 0) > 0, "kitchen, cold store")
    line("stair core with washrooms on every floor", True, f"stair + men's and women's washrooms x {n} floors")
    asked_lift = bool(re.search(r"\b(lift|elevator)\b", (brief or "").lower()))
    line("lift", p["lift"] or not asked_lift, "lift beside the stair" if p["lift"] else
         ("no lift (under 3 floors)" if n < 3 else "no lift: the plot is too narrow for one beside the stair"))
    asked_parking = bool(re.search(r"\bparking\b", (brief or "").lower()))
    line("parking in the front setback", pl.get("parking_cars", 0) > 0 or not asked_parking,
         f"{pl.get('parking_cars', 0)} cars" if pl.get("parking_cars") else
         "drop-off and motorbike parking only (front setback under 18 ft)")
    lay["requirements_report"] = rep
    lay["assumptions"] = [
        f"Building type: {label} ({n} floor{'s' if n > 1 else ''}).",
        f"Commercial setbacks used: front {f_sb:g} ft, rear {r_sb:g} ft, sides {s_l:g} / {s_r:g} ft - engineering "
        f"defaults, not verified bylaw values. Check the commercial rules of {authority} before you submit.",
        "Parking shown is what fits in the front setback; authorities usually ask for more parking for "
        "commercial buildings (basement or a nearby lot).",
        "A structural engineer must design the frame (columns, beams, foundations) of a commercial building.",
    ] + p.get("notes", [])
    lay["typology"] = typology
    lay["building_use"] = "commercial" if typology == "plaza" else typology
    lay["concept"] = {"id": f"commercial_{typology}", "label": label}
    lay["authority"] = authority
    lay["style"] = lay.get("style") or "Modern Contemporary"
    lay["site_plan"] = {"front_sb": f_sb, "rear_sb": r_sb, "side_left": s_l, "side_right": s_r,
                        "rows_ft": {"front": p["rows"][0], "corridor": p["rows"][1], "rear": p["rows"][2]}}
    lay["success"] = True
    return lay
