"""Modern / luxury spaces the client asks for, added to the band solver's layouts by rules (no AI):

* basement      - a level under the house: stair (and lift) continue down, a lobby, home theatre, games room,
                  gym, library, steam room, powder room and store, as the brief asks
* lift          - the cell behind the stair on every floor becomes the lift shaft (one shaft, same place on
                  every level); layouts without that cell are skipped while a lift is asked
* swimming pool - cut out of the rear lawn (or the front lawn when the brief says so / the rear is too small),
                  with a paved deck around it
* no lawn       - "no front lawn" / "only setback": the front (or rear) open strip is paved, not grass
* drawing <-> lounge door - "door between drawing room and TV lounge": a second door in their shared wall;
                  layouts where the two rooms do not share a wall are skipped while it is asked

Rooms that need no special place (gym, prayer room, study, laundry) stay with the solver as before; a home
theatre / games room / library / steam room without a basement goes on the floor the solver gives its upper
service rooms (see program_solver.distribute)."""
from __future__ import annotations

import copy
import re
from typing import Any, Dict, List, Optional, Tuple

_NEG = r"(?:\bno\b|\bwithout\b|\bnot\b|don'?t|do not|\bnahi\b|\bna\b)[^.,;]{0,25}"

AMENITIES: Dict[str, str] = {
    "basement": r"basement|tah ?khana|underground floor|lower ground",
    "lift": r"\blift\b|elevator",
    "pool": r"swimming pool|plunge pool|\bpool\b",
    "cinema": r"cinema|movie room|home theat(?:re|er)|media room|theat(?:re|er) room",
    "games": r"games? room|snooker|billiard|play ?room|entertainment room",
    "library": r"library|reading room",
    "steam": r"steam room|sauna|jacuzzi|\bspa\b",
    "hall": r"party hall|family hall|hall room|multi[ -]?purpose hall",
    "gym": r"\bgym\b|fitness room|workout room",
}

LABELS = {"basement": "basement", "lift": "lift / elevator", "pool": "swimming pool",
          "cinema": "home theatre / cinema room", "games": "games room", "library": "library",
          "steam": "steam room / sauna", "hall": "family / party hall", "gym": "gym"}


def _asked(t: str, pat: str) -> bool:
    return bool(re.search(pat, t)) and not re.search(_NEG + "(?:" + pat + ")", t)


def wants(brief: str) -> set:
    t = (brief or "").lower()
    return {k for k, p in AMENITIES.items() if _asked(t, p)}


def no_front_lawn(brief: str) -> bool:
    t = (brief or "").lower()
    return bool(re.search(_NEG + r"(?:front\s+)?(?:lawn|garden|grass)", t) and not re.search(r"rear\s+(?:lawn|garden)", t)
                or re.search(_NEG + r"front\s+(?:lawn|garden|grass)", t)
                or re.search(r"\bonly\s+(?:the\s+)?(?:front\s+)?setback", t)
                or re.search(r"front\s+(?:area|setback)\s+(?:paved|tiled|concrete)", t))


def no_rear_lawn(brief: str) -> bool:
    t = (brief or "").lower()
    return bool(re.search(_NEG + r"(?:rear|back)\s+(?:lawn|garden|grass)", t)
                or re.search(r"(?:\bno\b|without)\s+(?:any\s+)?(?:lawns?|gardens?|grass)\b(?![^.,;]{0,15}front)", t))


def wants_drawing_lounge_door(brief: str) -> bool:
    t = (brief or "").lower()
    if separate_drawing(t):
        return False
    if re.search(_NEG + r"(?:door|connect)", t) and "drawing" in t and re.search(_NEG + r"(?:door|connect)[^.;]{0,40}drawing", t):
        return False
    return bool(re.search(r"(?:door|connect\w*|link\w*|opening|interconnect\w*)[^.;]{0,50}drawing[^.;]{0,50}(?:lounge|tv|living|family)", t)
                or re.search(r"drawing[^.;]{0,50}(?:door|connect\w*|link\w*|opening|interconnect\w*)[^.;]{0,50}(?:lounge|tv|living|family)", t)
                or re.search(r"(?:lounge|tv|living|family)[^.;]{0,50}(?:door|connect\w*|link\w*|opening)[^.;]{0,50}drawing", t))


def wants_powder(brief: str) -> bool:
    t = (brief or "").lower()
    return bool(re.search(r"powder|guest\s+(?:toilet|bath|bathroom|washroom|wc)", t)) and \
        not re.search(_NEG + r"(?:powder|guest\s+(?:toilet|bath|washroom))", t)


def _powder_under_stair(floors: List[Dict[str, Any]]) -> bool:
    """A guest powder room the solver could not place: the cell behind the ground-floor stair becomes it."""
    gf = next((f for f in floors if int(f.get("level", 0)) == 0), None)
    if gf is None:
        return False
    rooms = gf.get("rooms", [])
    if any(r.get("type") == "powder" or "POWDER" in str(r.get("name", "")).upper() for r in rooms):
        return True
    st = next((r for r in rooms if r.get("type") == "stair"), None)
    if st is None:
        return False
    cell = next((r for r in rooms if r.get("type") in ("store", "ots") and r.get("name") != "LIFT"
                 and abs(r["x_ft"] - st["x_ft"]) < 0.05 and abs(r["y_ft"] - (st["y_ft"] + st["l_ft"])) < 0.05
                 and r["l_ft"] >= 4.0 and r["w_ft"] >= 4.5), None)
    if cell is None:
        return False
    cell["name"] = "POWDER ROOM"
    cell["type"] = "powder"
    if not cell.get("door_from"):
        cell["door_from"] = st.get("door_from")
    return True


def pool_in_front(brief: str) -> bool:
    return bool(re.search(r"pool[^.,;]{0,25}\b(?:front|in front)\b|front[^.,;]{0,15}pool", (brief or "").lower()))


def strict_items(brief: str) -> List[str]:
    """Asked items that make the solver skip layouts which cannot hold them."""
    out = []
    if "lift" in wants(brief):
        out.append("lift")
    if wants_drawing_lounge_door(brief):
        out.append("drawing_door")
    return out


def relax_note(brief: str, items: Optional[List[str]] = None) -> str:
    items = list(items) if items is not None else strict_items(brief)
    parts = []
    if "lift" in items:
        parts.append("a lift shaft (it needs a 4 ft deep space behind the stair, or an air-well beside the lounge, "
                     "at the same place on every floor)")
    if "drawing_door" in items:
        parts.append("a door between the drawing room and the TV lounge (they do not share a wall in any valid layout)")
    return "No valid layout of this plot could also hold " + " and ".join(parts) + "; the house is designed without it."


# ---- raw layout changes (before the engine checks the layout) ------------------------------------------------
def _rid(rooms: List[Dict[str, Any]], base: str) -> str:
    rid, k = base, 2
    while any(r["id"] == rid for r in rooms):
        rid = f"{base}_{k}"
        k += 1
    return rid


def _shared(a: Dict[str, Any], b: Dict[str, Any]) -> float:
    ax0, ay0, ax1, ay1 = a["x_ft"], a["y_ft"], a["x_ft"] + a["w_ft"], a["y_ft"] + a["l_ft"]
    bx0, by0, bx1, by1 = b["x_ft"], b["y_ft"], b["x_ft"] + b["w_ft"], b["y_ft"] + b["l_ft"]
    if abs(ax1 - bx0) < 0.05 or abs(bx1 - ax0) < 0.05:
        return max(0.0, min(ay1, by1) - max(ay0, by0))
    if abs(ay1 - by0) < 0.05 or abs(by1 - ay0) < 0.05:
        return max(0.0, min(ax1, bx1) - max(ax0, bx0))
    return 0.0


def _place_lift(floors: List[Dict[str, Any]]) -> bool:
    cells = []
    for f in floors:
        rooms = f.get("rooms", [])
        if f.get("roof") or str(f.get("label", "")).upper() == "ROOF" or any(r.get("type") == "mumty" for r in rooms):
            continue                       # the lift stops at the top floor (its overrun sits under the mumty)
        st = next((r for r in rooms if r.get("type") == "stair"), None)
        if st is None:
            return False
        cell = next((r for r in rooms if r.get("type") in ("store", "ots") and abs(r["x_ft"] - st["x_ft"]) < 0.05
                     and abs(r["w_ft"] - st["w_ft"]) < 0.05 and abs(r["y_ft"] - (st["y_ft"] + st["l_ft"])) < 0.05
                     and r["l_ft"] >= 4.0 and r["w_ft"] >= 5.0), None)
        if cell is None:
            return _lift_in_airwell(floors)
        cells.append((cell, st))
    if not cells:
        return False
    for cell, st in cells:
        cell["name"] = "LIFT"
        cell["type"] = "store"
        cell["role"] = "lift"
        if not cell.get("door_from"):
            cell["door_from"] = st.get("door_from")
    return True


def _lift_in_airwell(floors: List[Dict[str, Any]]) -> bool:
    """Second place for a lift: the air-well (OTS) of the service column, which stands at the same place on every
    floor. The lift opens onto the lounge the stair opens from; on the roof the shaft's overrun is a covered box."""
    levels = [f for f in floors if not (f.get("roof") or str(f.get("label", "")).upper() == "ROOF"
                                        or any(r.get("type") == "mumty" for r in f.get("rooms", [])))]
    if not levels:
        return False
    gf_ots = [r for r in levels[0].get("rooms", []) if r.get("type") == "ots" and r["w_ft"] >= 4.5 and r["l_ft"] >= 4.0]
    for cand in gf_ots:
        hits = []
        for f in levels:
            rooms = f.get("rooms", [])
            same = next((r for r in rooms if r.get("type") == "ots" and abs(r["x_ft"] - cand["x_ft"]) < 0.05
                         and abs(r["y_ft"] - cand["y_ft"]) < 0.05 and abs(r["w_ft"] - cand["w_ft"]) < 0.05
                         and abs(r["l_ft"] - cand["l_ft"]) < 0.05), None)
            hub = next((r for r in rooms if r.get("type") in ("lounge", "tv_lounge", "living", "lobby")
                        and same is not None and _shared(r, same) >= 3.0), None)
            if same is None or hub is None:
                hits = []
                break
            hits.append((same, hub))
        if not hits:
            continue
        for same, hub in hits:
            same.update(name="LIFT", type="store", role="lift", door_from=hub["id"])
        for f in floors:
            if f in levels:
                continue
            for r in f.get("rooms", []):
                if r.get("type") == "ots" and abs(r["x_ft"] - cand["x_ft"]) < 0.05 and abs(r["y_ft"] - cand["y_ft"]) < 0.05:
                    r.update(name="LIFT OVERRUN", type="shaft", role="lift_overrun")   # closed shaft top, no door
        return True
    return False


def separate_drawing(brief: str) -> bool:
    """'separate drawing room', 'no door between drawing and lounge', 'drawing only from outside': guests only."""
    t = (brief or "").lower()
    return bool(re.search(r"(?:separate|isolated|private|independent)\s+drawing|drawing[^.;]{0,30}(?:only\s+)?from\s+(?:outside|porch)"
                          r"|drawing[^.;]{0,20}(?:separate|isolated)", t)
                or re.search(_NEG + r"(?:door|connect\w*|link\w*|opening)[^.;]{0,40}drawing", t)
                or re.search(r"drawing[^.;]{0,30}" + _NEG + r"(?:door|connect\w*|link\w*)", t))


def _drawing_door(floors: List[Dict[str, Any]], allow_dining: bool = False) -> bool:
    gf = next((f for f in floors if int(f.get("level", 0)) == 0), None)
    if gf is None:
        return False
    rooms = gf.get("rooms", [])
    dr = next((r for r in rooms if r.get("type") in ("drawing", "drawing_room")), None)
    lo = next((r for r in rooms if r.get("type") in ("lounge", "tv_lounge", "living")), None)
    if dr is not None and (lo is None or _shared(dr, lo) < 3.5) and allow_dining:
        lo = next((r for r in rooms if r.get("type") in ("dining",) and _shared(dr, r) >= 3.5), lo)
    if dr is None or lo is None or _shared(dr, lo) < 3.5:
        return False
    extra = list(dr.get("extra_doors_from") or [])
    if lo["id"] not in extra and dr.get("door_from") != lo["id"]:
        extra.append(lo["id"])
    dr["extra_doors_from"] = extra
    return True


def _split_out(lawn: Dict[str, Any], hole: Tuple[float, float, float, float], rooms: List[Dict[str, Any]],
               deck_max: float = 3.6) -> None:
    """Replaces `lawn` by the pieces around `hole` (x0, y0, x1, y1): thin pieces are paved deck, the rest lawn."""
    x0, y0 = lawn["x_ft"], lawn["y_ft"]
    x1, y1 = x0 + lawn["w_ft"], y0 + lawn["l_ft"]
    hx0, hy0, hx1, hy1 = hole
    pieces = [(x0, y0, x1, hy0), (x0, hy1, x1, y1), (x0, hy0, hx0, hy1), (hx1, hy0, x1, hy1)]
    rooms.remove(lawn)
    pre = lawn["id"].split("_")[0]
    for (a, b, c, d) in pieces:
        if c - a < 0.4 or d - b < 0.4:
            continue
        thin = min(c - a, d - b) <= deck_max
        name = "POOL DECK" if thin else lawn["name"]
        rooms.append({"id": _rid(rooms, f"{pre}_{name.lower().replace(' ', '_')}"), "name": name,
                      "type": "deck" if thin else lawn.get("type", "lawn"), "x_ft": round(a, 3), "y_ft": round(b, 3),
                      "w_ft": round(c - a, 3), "l_ft": round(d - b, 3), "level": lawn.get("level", 0)})


def _place_pool(floors: List[Dict[str, Any]], front_first: bool) -> Optional[str]:
    gf = next((f for f in floors if int(f.get("level", 0)) == 0), None)
    if gf is None:
        return "no ground floor"
    rooms = gf["rooms"]
    lawns = [r for r in rooms if r.get("type") == "lawn" and "SIDE" not in r["name"]]
    order = sorted(lawns, key=lambda r: (("FRONT" in r["name"]) != front_first, -(r["w_ft"] * r["l_ft"])))
    deck = 2.5
    for lw in order:
        long_x = lw["w_ft"] >= lw["l_ft"]
        a_long = (lw["w_ft"] if long_x else lw["l_ft"]) - 2 * deck
        a_short = (lw["l_ft"] if long_x else lw["w_ft"]) - 2 * deck
        if a_long < 14.0 or a_short < 8.0:
            continue
        p_long, p_short = min(a_long, 30.0), min(a_short, 14.0)
        cx = lw["x_ft"] + lw["w_ft"] / 2.0
        cy = lw["y_ft"] + lw["l_ft"] / 2.0
        pw, pl = (p_long, p_short) if long_x else (p_short, p_long)
        hx0, hy0 = round(cx - pw / 2.0, 3), round(cy - pl / 2.0, 3)
        hole = (hx0, hy0, round(hx0 + pw, 3), round(hy0 + pl, 3))
        _split_out(lw, hole, rooms)
        rooms.append({"id": _rid(rooms, "gf_swimming_pool"), "name": "SWIMMING POOL", "type": "pool",
                      "x_ft": hole[0], "y_ft": hole[1], "w_ft": round(pw, 3), "l_ft": round(pl, 3), "level": 0})
        return None
    biggest = max(lawns, key=lambda r: r["w_ft"] * r["l_ft"], default=None)
    have = f"{biggest['w_ft']:.0f} x {biggest['l_ft']:.0f} ft" if biggest else "no lawn"
    return (f"the swimming pool did not fit: it needs a lawn of at least 13 x 19 ft (an 8 x 14 ft pool with a "
            f"2'-6\" deck); the largest lawn here is {have}")


def _pave(floors: List[Dict[str, Any]], which: str) -> bool:
    gf = next((f for f in floors if int(f.get("level", 0)) == 0), None)
    done = False
    for r in (gf or {}).get("rooms", []):
        if r.get("type") == "lawn" and r["name"] == f"{which} LAWN":
            r["name"] = f"{which} SETBACK (PAVED)"
            r["type"] = "setback"
            done = True
    return done


def apply_raw(floors: List[Dict[str, Any]], brief: str, relax=False) -> Tuple[bool, List[str]]:
    """Changes one candidate's raw floors in place. Returns (keep this candidate, notes).
    relax: True (nothing strict) or a set of strict items that may be missing ("lift", "drawing_door")."""
    notes: List[str] = []
    w = wants(brief)
    rx = set(strict_items(brief)) if relax is True else set(relax or ())
    if "lift" in w and not _place_lift(floors) and "lift" not in rx:
        return False, notes
    if wants_drawing_lounge_door(brief) and not _drawing_door(floors) and "drawing_door" not in rx:
        return False, notes
    if no_front_lawn(brief) and _pave(floors, "FRONT"):
        notes.append("No front lawn, as asked: the front setback is paved.")
    if no_rear_lawn(brief) and _pave(floors, "REAR"):
        notes.append("No rear lawn, as asked: the rear setback is paved.")
    if wants_powder(brief):
        if not _powder_under_stair(floors) and "powder" not in rx and relax is not True:
            pass        # the solver's own powder room (front band / service column) or none: reported normally
    if "pool" in w:
        why = _place_pool(floors, pool_in_front(brief))
        if why:
            notes.append(why[:1].upper() + why[1:] + ".")
    return True, notes


def default_doors(floors: List[Dict[str, Any]], brief: str) -> bool:
    """Every house: the drawing room also opens into the TV lounge (or the dining) inside the house, as Pakistani
    houses are built, unless the brief keeps the drawing room separate. Best effort: never rejects a layout."""
    if separate_drawing(brief):
        return False
    return _drawing_door(floors, allow_dining=True)


def needed(brief: str) -> bool:
    w = wants(brief)
    return bool(w & {"lift", "pool"}) or wants_drawing_lounge_door(brief) or no_front_lawn(brief) or \
        no_rear_lawn(brief) or wants_powder(brief)


# ---- basement (after the layout is checked) ---------------------------------------------------------------------
def basement_bedrooms(brief: str) -> int:
    """'basement with 2 bedrooms', '1 bedroom in the basement': bedroom suites asked for in the basement."""
    t = (brief or "").lower()
    words = {"one": 1, "a": 1, "an": 1, "two": 2, "three": 3, "four": 4}
    num = r"(\d+|one|two|three|four|a|an)"
    m = re.search(r"(?:basement|tah ?khana)[^.;]{0,50}?\b" + num + r"\s+(?:guest\s+|master\s+)?bed\s*rooms?", t) or \
        re.search(r"\b" + num + r"\s+(?:guest\s+)?bed\s*rooms?[^.;]{0,20}\b(?:in|at)\s+(?:the\s+)?(?:basement|tah ?khana)", t)
    if not m:
        return 1 if re.search(r"bed\s*room[^.;]{0,20}\b(?:in|at)\s+(?:the\s+)?basement|basement\s+bed\s*room", t) else 0
    g = m.group(1)
    return min(4, int(g) if g.isdigit() else words.get(g, 1))


_B_ROOMS = {
    # key: (name, type, min width, preferred width)
    "cinema": ("HOME THEATRE", "lounge", 11.0, 16.0),
    "games": ("GAMES ROOM", "room", 10.0, 14.0),
    "hall": ("FAMILY HALL", "lounge", 12.0, 18.0),
    "gym": ("GYM", "gym", 9.0, 12.0),
    "library": ("LIBRARY", "study", 8.5, 11.0),
    "steam": ("STEAM ROOM", "room", 6.5, 8.0),
    "powder": ("POWDER ROOM", "powder", 5.0, 5.5),
    "store": ("STORE", "store", 5.0, 6.0),
    "bed": ("BEDROOM", "bedroom", 12.0, 13.5),
}


def _basement_rooms(lay: Dict[str, Any], w: set, n_beds: int = 0) -> List[str]:
    upper_names = {str(r.get("name", "")).upper() for f in lay.get("floors", []) for r in f.get("rooms", [])}
    keys = ["bed"] * n_beds + [k for k in ("cinema", "games", "hall", "gym", "library", "steam") if k in w]
    keys = [k for k in keys if not (k == "gym" and "GYM" in upper_names)]
    if not keys:
        keys = ["cinema", "games"]          # "a basement" alone: the usual Pakistani basement programme
    return keys + ["powder", "store"]


def add_basement(lay: Dict[str, Any], brief: str) -> Optional[str]:
    """Adds lay['basement_floor'] (rooms, doors, furniture) under the house. Returns a note."""
    w = wants(brief)
    gf = next((f for f in lay.get("floors", []) if int(f.get("level", 0)) == 0), None)
    if gf is None:
        return None
    rooms_gf = gf.get("rooms", [])
    body = [r for r in rooms_gf if str(r.get("category")) not in ("outdoor", "pool")]
    st = next((r for r in rooms_gf if str(r.get("category")) == "stair" or r.get("type") == "stair"), None)
    if not body or st is None:
        return "The basement was not added: the ground floor has no stair to continue down."
    x0 = min(r["x_ft"] for r in body)
    x1 = max(r["x_ft"] + r["w_ft"] for r in body)
    y0 = min(r["y_ft"] for r in body)
    y1 = max(r["y_ft"] + r["l_ft"] for r in body)
    lift = next((r for r in rooms_gf if r.get("name") == "LIFT"), None)
    sx0, sx1, sy0 = st["x_ft"], st["x_ft"] + st["w_ft"], st["y_ft"]
    col_end = st["y_ft"] + st["l_ft"] + (lift["l_ft"] if lift else 0.0)
    rooms: List[Dict[str, Any]] = []

    def add(name, typ, a, b, c, d, door_from=None, **kw):
        if c - a < 0.4 or d - b < 0.4:
            return None
        r = {"id": _rid(rooms, "bs_" + name.lower().replace(" ", "_").replace("/", "_")), "name": name, "type": typ,
             "x_ft": round(a, 3), "y_ft": round(b, 3), "w_ft": round(c - a, 3), "l_ft": round(d - b, 3), "level": -1}
        if door_from:
            r["door_from"] = door_from
        r.update(kw)
        rooms.append(r)
        return r

    front_d = sy0 - y0
    lobby_d = 5.0 if front_d >= 14.0 else (4.0 if front_d >= 13.0 else front_d)
    ly0 = sy0 - lobby_d
    lobby = add("BASEMENT LOBBY", "lobby", x0, ly0, x1, sy0)
    stair = add("STAIRWELL", "stair", sx0, sy0, sx1, st["y_ft"] + st["l_ft"], door_from=lobby["id"])
    lift_r = None
    if lift:
        lift_r = add("LIFT", "store", sx0, st["y_ft"] + st["l_ft"], sx1, col_end, role="lift")
    regions = []                                       # (x0, y0, x1, y1, side the lobby is on)
    if ly0 - y0 >= 8.5:
        regions.append((x0, y0, x1, ly0))
    if sx0 - x0 >= 4.5:
        regions.append((x0, sy0, sx0, y1))
    if x1 - sx1 >= 4.5:
        regions.append((sx1, sy0, x1, y1))
    n_beds = basement_bedrooms(brief)
    keys = _basement_rooms(lay, w, n_beds)
    flex = [k for k in keys if k not in ("powder", "store")]
    # every region gets at least one main room (extra basement rooms fill regions the brief left empty)
    regions.sort(key=lambda g: -((g[2] - g[0]) * (g[3] - g[1])))
    want_n = sum(max(1, int((g[2] - g[0]) // 16.0)) for g in regions)
    upper_names = {str(r.get("name", "")).upper() for f in lay.get("floors", []) for r in f.get("rooms", [])}
    for extra in ("games", "hall", "gym", "library", "cinema", "steam"):
        if len(flex) >= want_n:
            break
        if extra == "gym" and "GYM" in upper_names:
            continue
        if extra not in flex:
            flex.append(extra)
    slots: List[List[str]] = [[] for _ in regions]
    for i_k, k in enumerate(flex):
        if not regions:
            break
        # round-robin over the regions, largest first, skipping regions too narrow for the room
        order = sorted(range(len(regions)), key=lambda i: (len(slots[i]), -((regions[i][2] - regions[i][0]) *
                                                                             (regions[i][3] - regions[i][1]))))
        for i in order:
            used = sum(_B_ROOMS[x][2] for x in slots[i])
            if regions[i][2] - regions[i][0] - used >= _B_ROOMS[k][2]:
                slots[i].append(k)
                break
    # the powder room and store go into the region with the most width to spare
    for k in ("powder", "store"):
        cand = [i for i in range(len(regions)) if slots[i]]
        if not cand:
            continue
        i = max(cand, key=lambda i: (regions[i][2] - regions[i][0]) - sum(_B_ROOMS[x][2] for x in slots[i]))
        if (regions[i][2] - regions[i][0]) - sum(_B_ROOMS[x][2] for x in slots[i]) >= _B_ROOMS[k][3]:
            slots[i].append(k)
    placed = []
    for g, ks in zip(regions, slots):
        gx0, gy0, gx1, gy1 = g
        lobby_at_low_y = abs(gy0 - sy0) < 0.05          # rear regions: the lobby is on their low-y edge
        if not ks:
            add("STORE", "store", gx0, gy0, gx1, gy1, door_from=lobby["id"])
            continue
        fl = [k for k in ks if k not in ("powder", "store")]
        svc = [k for k in ks if k in ("powder", "store")]
        col_w = 6.0 if svc else 0.0
        span = gx1 - gx0 - col_w
        pref = sum(_B_ROOMS[k][3] for k in fl) or 1.0
        x = gx0
        last_flex = None
        for i, k in enumerate(fl):
            nm, tp, mn, pw = _B_ROOMS[k]
            wd = span * pw / pref if i < len(fl) - 1 else gx1 - col_w - x
            if k == "bed":
                nb_ = sum(1 for r in rooms if r["type"] == "bedroom") + 1
                dep_all = gy1 - gy0
                bed = None
                if dep_all >= 19.0 or wd < 18.0:
                    # deep slot: the bedroom at the lobby, its bath and a dressing area behind it
                    bath_d = 7.0 if dep_all >= 19.0 else min(7.0, max(5.0, dep_all - 10.5))
                    bed_d = dep_all - bath_d
                    by0, by1 = (gy0, gy0 + bed_d) if lobby_at_low_y else (gy1 - bed_d, gy1)
                    sy0, sy1 = (by1, gy1) if lobby_at_low_y else (gy0, by0)
                    bed = add(f"BEDROOM {nb_}", "bedroom", x, by0, x + wd, by1, door_from=lobby["id"])
                    if bed:
                        bw_ = min(6.0, wd)
                        add(f"BATH {nb_}", "bath", x, sy0, x + bw_, sy1, door_from=bed["id"])
                        if wd - bw_ >= 3.5:
                            add("DRESSING", "dressing", x + bw_, sy0, x + wd, sy1, door_from=bed["id"])
                else:
                    # shallow but wide slot: bedroom full depth, a 6 ft column beside it with the bath at the far
                    # end and a dressing area at the lobby end, both opening from the bedroom
                    bed = add(f"BEDROOM {nb_}", "bedroom", x, gy0, x + wd - 6.0, gy1, door_from=lobby["id"])
                    if bed:
                        bath_d = min(7.5, dep_all * 0.55)
                        cx0, cx1 = x + wd - 6.0, x + wd
                        if lobby_at_low_y:
                            add("DRESSING", "dressing", cx0, gy0, cx1, gy1 - bath_d, door_from=bed["id"])
                            add(f"BATH {nb_}", "bath", cx0, gy1 - bath_d, cx1, gy1, door_from=bed["id"])
                        else:
                            add(f"BATH {nb_}", "bath", cx0, gy0, cx1, gy0 + bath_d, door_from=bed["id"])
                            add("DRESSING", "dressing", cx0, gy0 + bath_d, cx1, gy1, door_from=bed["id"])
                if bed:
                    placed.append(f"BEDROOM {nb_}")
                    last_flex = bed
                x += wd
                continue
            last_flex = add(nm, tp, x, gy0, x + wd, gy1, door_from=lobby["id"]) or last_flex
            if last_flex and last_flex["name"] == nm:
                placed.append(nm)
            x += wd
        if svc:
            # service column: the powder room at the lobby, the store behind it (opens from the room beside it)
            dep = min(7.0, gy1 - gy0)
            if lobby_at_low_y:
                pw_r = add("POWDER ROOM", "powder", x, gy0, gx1, gy0 + dep, door_from=lobby["id"])
                st_r = add("STORE", "store", x, gy0 + dep, gx1, gy1,
                           door_from=(last_flex or {}).get("id") or (pw_r or {}).get("id"))
            else:
                pw_r = add("POWDER ROOM", "powder", x, gy1 - dep, gx1, gy1, door_from=lobby["id"])
                st_r = add("STORE", "store", x, gy0, gx1, gy1 - dep,
                           door_from=(last_flex or {}).get("id") or (pw_r or {}).get("id"))
            placed += [r["name"] for r in (pw_r, st_r) if r]
    # behind the stair / lift: a pump & UPS room opening from the room beside it
    if y1 - col_end >= 3.5:
        nb = next((r for r in rooms if r is not lobby and abs((r["x_ft"] + r["w_ft"]) - sx0) < 0.05
                   and r["y_ft"] <= col_end + 0.05 and r["y_ft"] + r["l_ft"] >= y1 - 0.05), None) or \
            next((r for r in rooms if r is not lobby and abs(r["x_ft"] - sx1) < 0.05
                  and r["y_ft"] <= col_end + 0.05 and r["y_ft"] + r["l_ft"] >= y1 - 0.05), None)
        add("PUMP / UPS ROOM", "store", sx0, col_end, sx1, y1, door_from=nb["id"] if nb else None)
    if lift_r is not None:
        nb = next((r for r in rooms if r not in (lobby, stair, lift_r) and _shared(r, lift_r) >= 3.0), None)
        if nb:
            lift_r["door_from"] = nb["id"]
    mini = {"plot_width_ft": lay.get("plot_width_ft"), "plot_length_ft": lay.get("plot_length_ft"), "storeys": 1,
            "brief": lay.get("brief"), "style": lay.get("style"),
            "floors": [{"level": -1, "label": "BASEMENT", "rooms": rooms}]}
    try:
        from generation.plan_geometry_engine import analyse_layout
        out = analyse_layout(mini, float(lay.get("plot_width_ft") or 0), float(lay.get("plot_length_ft") or 0),
                             float(lay.get("front_setback_ft") or 0), float(lay.get("rear_setback_ft") or 0),
                             side_sb=float(lay.get("side_setback_ft") or 0))
        bf = out["floors"][0]
    except Exception as e:  # the basement must never break the house design
        return f"The basement could not be drawn ({type(e).__name__})."
    bf["windows"] = []                         # below ground: no windows, mechanical ventilation
    for r in bf.get("rooms", []):
        r["windows"] = []
    bf["level"] = -1
    bf["label"] = "BASEMENT"
    bf["area_sqft"] = round((x1 - x0) * (y1 - y0), 1)
    lay["basement_floor"] = bf
    bed_note = (" Basement bedrooms need a light well or an egress window and mechanical ventilation to meet the "
                "building rules." if any(n.startswith("BEDROOM") for n in placed) else "")
    return (f"Basement of {bf['area_sqft']:,.0f} sq ft under the house ({', '.join(n.lower() for n in placed)}); the "
            f"{'stair and lift continue' if lift_r else 'stair continues'} down. Below-ground rooms need mechanical ventilation and "
            f"waterproofing (tanking) - a structural engineer must design the retaining walls." + bed_note)


# ---- requirement report -------------------------------------------------------------------------------------
def report(lay: Dict[str, Any], brief: str, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Removes the 'not designed' rows for items this layout now has and adds what was placed."""
    names = [str(r.get("name", "")).upper() for f in lay.get("floors", []) for r in f.get("rooms", [])]
    bnames = [str(r.get("name", "")).upper() for r in (lay.get("basement_floor") or {}).get("rooms", [])]
    have = {
        "swimming pool": any("SWIMMING POOL" in n for n in names),
        "home theatre / cinema room": any("THEATRE" in n or "MEDIA" in n for n in names + bnames),
        "basement": bool(bnames),
        "lift / elevator": any(n == "LIFT" for n in names),
    }
    out = [r for r in rows if not (r.get("status") == "NOT_DESIGNED" and have.get(r.get("asked")))]
    w = wants(brief)
    for key, label in (("pool", "swimming pool"), ("basement", "basement"), ("lift", "lift / elevator")):
        if key in w and have.get(LABELS[key] if key != "lift" else "lift / elevator"):
            out.append({"asked": label, "placed": 1, "met": True, "status": "MET",
                        "where": ["basement"] if key == "basement" else ["ground floor"], "note": f"{label} designed"})
    for key in ("cinema", "games", "library", "steam", "hall"):
        if key in w:
            nm = _B_ROOMS[key][0]
            hit = [n for n in names + bnames if nm in n or (key == "cinema" and "MEDIA" in n)]
            out = [r for r in out if not (r.get("asked") == LABELS[key] and r.get("status") == "NOT_DESIGNED")]     # said once
            out.append({"asked": LABELS[key], "placed": len(hit), "met": bool(hit),
                        "status": "MET" if hit else "NOT_DESIGNED", "where": ["basement"] if nm in bnames else [],
                        "note": f"{LABELS[key]} designed" if hit else
                        f"{LABELS[key]} needs a basement or a free upper-floor room; add 'basement' to the brief"})
    return out
