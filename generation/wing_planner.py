"""
generation/wing_planner.py - a second family of house plans: a private wing.

The band plans of generation.program_solver open every room off one lounge in the middle of the house. Here the bedrooms
stand one behind the other along one side, each reached from a gallery, and the living rooms run down the other side to
the back garden: the arrangement of many bungalows and large Pakistani houses.

    rear garden
    +----------+--+-----------+
    | BED 2    |  | KITCHEN   |
    +----------+ g+-----------+
    | BED 1    | a| DINING    |
    +----------+ l+-----------+
    | STAIR    | l| LOUNGE    |
    +----------+--+-----------+
    | DRAWING      | CAR PORCH |
    +--------------+-----------+
    street

Only rectangles in, checked by the same rules as every other plan (doors, daylight, room sizes, furniture, setbacks);
a plan that fails any of them is never shown. Sizes are design choices in feet.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

GALLERY_W = 4.0
MAX_W = 40.0                    # widest house planned this way
STAIR_D = 7.5
WING = ((0.44, 19.5, 16.0), (0.40, 18.0, 17.5), (0.47, 20.0, 15.0))      # wing share, front depth, lounge depth


def _supported(prog) -> bool:
    return not ((prog.servant and prog.storeys < 2) or prog.gym or prog.guest or prog.luxury or prog.upper_kitchen or prog.servant_gf_rear or
                prog.stair_from_porch or prog.gf_extras or prog.powder or prog.dirty_kitchen or prog.round_stair)


def _minus(rect, blocks):
    """the rectangle without the blocks, as rectangles."""
    out = [rect]
    for bx, by, bw, bl in blocks:
        nxt = []
        for x, y, w, l in out:
            ax0, ay0, ax1, ay1 = max(x, bx), max(y, by), min(x + w, bx + bw), min(y + l, by + bl)
            if ax1 - ax0 < 0.05 or ay1 - ay0 < 0.05:
                nxt.append((x, y, w, l))
                continue
            for q in ((x, y, w, ay0 - y), (x, ay1, w, y + l - ay1), (x, ay0, ax0 - x, ay1 - ay0), (ax1, ay0, x + w - ax1, ay1 - ay0)):
                if q[2] > 0.05 and q[3] > 0.05:
                    nxt.append(q)
        out = nxt
    return out


def variants(prog, site) -> List[Tuple[bool, int]]:
    if prog.storeys == 1 and prog.beds_total < 2:
        return []                                        # a gallery for one bedroom is only a passage
    if not _supported(prog) or site.build_w < 29.0:
        return []
    return [(m, k) for k in range(len(WING)) for m in (False, True)]


def build(prog, site, spec: Dict[int, Dict[str, Any]], mirror: bool, k: int) -> Optional[Dict[str, Any]]:
    from generation.program_solver import BIKE_BAY_W, CAR_BAY_MIN_W, Bands, FloorBuilder, _add_driveway, _merge_pieces, _outdoor_frame, _r, _roof_fill
    share, dP, dL = WING[k]
    W, X0, X1 = site.build_w, site.x0, site.x1
    if W > 60:
        return None
    opens = [side for side, x in ((0, X0), (1, X1)) if any(abs(a - x) < 0.1 or abs(b - x) < 0.1 for a, b in site.passages)]
    garden = None
    if W > MAX_W + 0.01:
        # a wide plot: the house keeps to a width its rooms can fill, the rest is a garden along its open side
        g = _r(W - MAX_W)
        garden = (_r(X1 - g), g) if (1 in opens or not opens) else (X0, g)
        if garden[0] > X0:
            X1 = _r(X1 - g)
        else:
            X0 = _r(X0 + g)
        W = MAX_W
        opens = sorted(set(opens) | {1 if garden[0] > X0 else 0})
    C = GALLERY_W
    L = _r(min(18.5, max(11.5, (W - C) * share)))
    R = _r(W - L - C)
    if R < 13.0 or R > 24.0:
        return None
    y0 = site.y0
    avail = site.y_end_max - y0
    two = prog.storeys >= 2
    st = STAIR_D if two else 0.0
    total = sum(int(spec[lv]["beds"]) for lv in range(prog.storeys))
    one3 = not two and total in (3, 4)                   # a bungalow: one bedroom goes behind the kitchen
    D = _r(min(avail, 66.0 if one3 else 58.0))
    if 32.0 <= D - 17.0 - st and D - dP - st < 32.0:
        dP = _r(D - st - 32.0)                           # a slightly shorter front lets two bedrooms stand in the wing
    need_pw = (prog.cars * CAR_BAY_MIN_W + 0.5 + (BIKE_BAY_W * prog.bikes if prog.bikes else 0.0)) if prog.cars else 8.0
    if need_pw > 24.0:
        return None
    draw = prog.drawing
    if not two and total == 4 and D - 17.0 >= 46.5 > D - dP:
        dP = _r(D - 46.5)                                # three bedrooms in the wing
    dr = _r(min(L + C, 18.0, W - need_pw)) if draw else 0.0
    front_bed = not draw and one3      # a bungalow without a drawing room: a bedroom takes its place
    if front_bed:
        dr = _r(min(L + C, W - need_pw))
        if dr < L + C - 0.01:
            return None
    if draw and dr < 11.0:
        return None
    rest = D - dP
    y1, yS = _r(y0 + dP), _r(y0 + dP + st)
    room_l = rest - st                                   # what the wing has left for bedroom suites
    cap0 = 3 if not two and total == 4 and room_l >= 46.5 else 2 if room_l >= 32.0 else 1 if room_l >= 16.0 else 0
    if front_bed and total == 4 and cap0 < 3:
        cap0 = min(cap0, 2)
    beds = {lv: int(spec[lv]["beds"]) for lv in range(prog.storeys)}
    if prog.beds_pinned and beds[0] > cap0:
        return None
    er = rest - dL                                       # living side behind the lounge
    gb = min(beds[0], cap0) if not prog.beds_pinned else beds[0]
    if front_bed and gb == total:
        gb -= 1
    rear_bed = one3 and gb + (1 if front_bed else 0) == total - 1
    if not two and gb + (1 if front_bed else 0) + (1 if rear_bed else 0) < total:
        return None
    if rear_bed and er < 27.0:
        return None
    ns = cap0
    if (1 if mirror else 0) not in opens and ns >= 2:
        return None                                      # bedrooms along the neighbour's wall would have no window
    if ns == 0 or er < 9.0:
        return None
    sd = _r(min(19.5, room_l / ns)) if gb or two else 0.0
    if sd < 15.5:
        return None
    strip = 6.0 if sd >= 17.0 else 5.5
    extras = [(n, t) for n, t, f in (("STUDY", "study", prog.study), ("PRAYER ROOM", "room", prog.prayer), ("LAUNDRY", "laundry", prog.laundry),
                                     ("STORE", "store", prog.store)) if f]
    cap_up_l, cap_up = ns, ns + 1 + (1 if dL + er >= 26.5 else 0)
    ups = [beds[lv] for lv in range(1, prog.storeys)]
    left = total - gb - sum(ups)                         # beds the ground floor could not take go up
    for i in range(len(ups)):
        add = min(left, max(0, cap_up - ups[i]))
        ups[i] += add
        left -= add
    if (left > 0 and two) or any(u > cap_up for u in ups):
        return None
    yE = _r(y0 + D)
    bands = Bands(y0, dP, y1, _r(rest), yE, 0.0, yE)
    n_bed = [0]
    floors: List[Dict[str, Any]] = []

    def flip(fb) -> None:
        if mirror:
            for r in fb.rooms:
                r["x_ft"] = _r(X0 + X1 - r["x_ft"] - r["w_ft"])
        if garden:
            fb.add("SIDE LAWN" if fb.level == 0 else "OPEN", "lawn" if fb.level == 0 else "open", garden[0], y0, garden[1], D)

    def suite(fb, x, y, w, d, door, strip_first: bool) -> None:
        """bedroom w x (d - strip) and its bath + dressing strip; the bath on the outer wall (it needs a window)."""
        n_bed[0] += 1
        n = n_bed[0]
        by, sy = (y + strip, y) if strip_first else (y, y + d - strip)
        bed = fb.add(f"BEDROOM {n}", "bedroom", x, by, w, d - strip, door_from=door)
        bw = 7.0 if w >= 11.5 else 6.0
        out_left = x < X0 + W / 2
        if w - bw >= 4.5:
            fb.add(f"BATH {n}", "bath", x if out_left else x + w - bw, sy, bw, strip, door_from=bed["id"])
            fb.add("DRESSING", "dressing", x + bw if out_left else x, sy, w - bw, strip, door_from=bed["id"])
        else:
            fb.add(f"BATH {n}", "bath", x, sy, w, strip, door_from=bed["id"])

    xg, xr = _r(X0 + L), _r(X0 + L + C)

    def front_suite(fb, gal, bal: float) -> None:
        """a bedroom across the wing and the gallery at the street, its bath and dressing behind it."""
        n_bed[0] += 1
        i = n_bed[0]
        bed = fb.add(f"BEDROOM {i}", "bedroom", X0, _r(y0 + bal), L + C, _r(dP - strip - bal), door_from=gal["id"])
        if bal:
            fb.add("BALCONY", "balcony", X0, y0, L + C, bal, door_from=bed["id"])
        if L - 7.0 >= 4.0:
            fb.add(f"BATH {i}", "bath", X0, _r(y1 - strip), 7.0, strip, door_from=bed["id"])
            fb.add("DRESSING", "dressing", _r(X0 + 7.0), _r(y1 - strip), _r(L - 7.0), strip, door_from=bed["id"])
        else:
            fb.add(f"BATH {i}", "bath", X0, _r(y1 - strip), L, strip, door_from=bed["id"])

    gal_end = [yE]

    def trim_gallery(fb, gal) -> None:
        """the gallery stops with the last room it serves instead of running on as a dead end into the garden."""
        used = [r["y_ft"] + r["l_ft"] for r in fb.rooms if r is not gal and r["type"] not in ("lawn", "open")
                and (abs(r["x_ft"] + r["w_ft"] - xg) < 0.05 or abs(r["x_ft"] - xr) < 0.05)]
        end = _r(min(gal_end[0], max(used))) if used else yE
        gal_end[0] = end
        if yE - end > 0.4:
            gal["l_ft"] = _r(end - gal["y_ft"])
            fb.add("REAR COURT" if fb.level == 0 else "OPEN", "lawn" if fb.level == 0 else "open", xg, end, C, _r(yE - end))

    # ---- ground floor
    fb = FloorBuilder(0, "gf")
    lounge = fb.add("TV LOUNGE", "lounge", xr, y1, R, dL)
    gy = _r(y1 - strip) if front_bed else y1
    gal = fb.add("GALLERY", "corridor", xg, gy, C, _r(yE - gy), door_from=lounge["id"])
    pname = "CAR PORCH" if prog.cars else "BIKE PORCH" if prog.bikes else "VERANDAH"
    pw = _r(W - dr)
    if not prog.cars and pw > 16.0:
        pw = 14.0
    porch = fb.add(pname, "car_porch" if prog.cars else "porch", _r(X1 - pw), y0, pw, dP)
    if prog.cars:
        porch["cars"] = prog.cars
    elif prog.bikes:
        porch["cars"] = 0
    if prog.bikes:
        porch["bikes"] = prog.bikes
    lounge["door_from"] = porch["id"]
    if front_bed:
        front_suite(fb, gal, 0.0)
        if W - pw - L - C > 0.4:
            return None
    elif draw:
        fb.add("DRAWING ROOM", "drawing", X0, y0, _r(W - pw), dP, door_from=porch["id"])
    elif W - pw > 0.5:
        fb.add("SIDE LAWN", "lawn", X0, y0, _r(W - pw), dP)
    if two:
        fb.add("STAIRWELL", "stair", X0, y1, L, STAIR_D, door_from=gal["id"])
    y = yS
    for i in range(ns):
        if i < gb:
            suite(fb, X0, y, L, sd, gal["id"], strip_first=(i < ns - 1 or ns == 1))
        else:
            nm, tp = (extras.pop(0) if extras else ("STUDY", "study")) if two else ("REAR COURT", "lawn")
            if tp == "lawn":
                fb.add(nm, tp, X0, y, L, sd)
            else:
                fb.add(nm, tp, X0, y, L, sd, door_from=gal["id"])
        y = _r(y + sd)
    if yE - y > 0.4:
        fb.add("REAR COURT", "lawn", X0, y, L, _r(yE - y))
    # living side: lounge, dining, kitchen to the garden
    if rear_bed:
        if prog.dining:
            lounge["name"] = "TV LOUNGE / DINING"
        sr0 = _r(min(19.0, er - 11.0))
        er = _r(er - sr0)
    kd = _r(min(14.0, er)) if er < 18.5 else _r(min(13.0, er * 0.52))
    y = _r(y1 + dL)
    dd = _r(er - kd)
    # is the living side open to the air along its length, or built against the neighbour's wall?
    open_side = (0 if mirror else 1) in opens
    if dd >= 8.5 and not open_side:
        # no window for a dining room there: the lounge runs deeper as lounge and dining, the kitchen keeps the garden
        kd, dd = _r(min(14.0, er)), 0.0
        if er - kd > 0.4:
            grow = _r(max(0.0, min(er - kd, 18.0 - dL)))
            lounge["l_ft"] = _r(dL + grow)
            y = _r(y + grow)
        lounge["name"] = "TV LOUNGE / DINING" if prog.dining else "TV LOUNGE"
    if dd >= 8.5:
        dd = min(dd, 13.0)          # anything deeper is garden
        fb.add("DINING", "dining", xr, y, R, dd, door_from=lounge["id"])
        y = _r(y + dd)
    else:
        if prog.dining:
            lounge["name"] = "TV LOUNGE / DINING"      # no strip left for a dining room of its own
        if 0 < dd <= 2.0:
            kd = er
    kit = fb.add("KITCHEN", "kitchen", xr, y, R, kd, door_from=gal["id"])
    y = _r(y + kd)
    if rear_bed:
        suite(fb, xr, y, R, sr0, gal["id"], strip_first=False)
        y = _r(y + sr0)
    if yE - y > 0.4:
        fb.add("REAR COURT", "lawn", xr, y, R, _r(yE - y))
    del kit
    trim_gallery(fb, gal)
    flip(fb)
    _outdoor_frame(fb, site, bands, 0)
    _add_driveway(fb, porch, bool(prog.cars))
    floors.append({"level": 0, "label": "GROUND FLOOR", "rooms": fb.rooms})

    # ---- upper floors
    top_rooms: List[Dict[str, Any]] = []
    for lv in range(1, prog.storeys):
        n = ups[lv - 1]
        fb = FloorBuilder(lv, ["gf", "ff", "sf"][lv])
        nl = min(n, cap_up_l)
        front = n > nl
        rear_r = n > nl + 1
        built_to = _r(y1 + dL + (dd if dd >= 8.5 else 0.0) + kd)
        # the lounge upstairs gives way to a third bedroom at the back when one is needed there
        sr = _r(min(19.5, built_to - y1 - 10.5)) if rear_r else 0.0
        dLu = _r(min(18.0, built_to - y1 - sr)) if rear_r and built_to - y1 - sr < dL else dL
        if rear_r and sr < 15.5:
            return None
        lou = fb.add("UPPER LOUNGE", "lounge", xr, y1, R, dLu)
        gy = _r(y1 - strip) if front else y1
        gal = fb.add("GALLERY", "corridor", xg, gy, C, _r(yE - gy), door_from=lou["id"])
        fb.add("STAIRWELL", "stair", X0, y1, L, STAIR_D, door_from=gal["id"])
        if front:
            bal = 4.5 if dP - strip - 4.5 >= 9.5 else 0.0
            front_suite(fb, gal, bal)
            fb.add("FRONT TERRACE", "terrace", xr, y0, R, dP, door_from=lou["id"])
        else:
            fb.add("FRONT TERRACE", "terrace", X0, y0, W, dP, door_from=lou["id"])
        y = yS
        for i in range(ns):
            if i < nl:
                suite(fb, X0, y, L, sd, gal["id"], strip_first=(i < ns - 1 or ns == 1))
            else:
                fb.add("REAR TERRACE", "terrace", X0, y, L, sd, door_from=gal["id"])
            y = _r(y + sd)
        if yE - y > 0.4:
            fb.add("OPEN", "open", X0, y, L, _r(yE - y))
        y = _r(y1 + dLu)
        if rear_r:
            suite(fb, xr, y, R, sr, gal["id"], strip_first=False)
            y = _r(y + sr)
        elif extras:
            nm, tp = extras.pop(0)
            de = _r(min(11.0, built_to - y))
            fb.add(nm, tp, xr, y, R, de, door_from=gal["id"])
            y = _r(y + de)
        if built_to - y > 0.4:
            wide = built_to - y >= 4.0
            fb.add("REAR TERRACE" if wide else "OPEN", "terrace" if wide else "open", xr, y, R, _r(built_to - y),
                   door_from=gal["id"] if wide else None)
        if yE - built_to > 0.4:
            fb.add("OPEN", "open", xr, built_to, R, _r(yE - built_to))
        trim_gallery(fb, gal)
        flip(fb)
        top_rooms = [dict(r) for r in fb.rooms]      # the garden strip too: it stays open above
        _outdoor_frame(fb, site, bands, lv)
        floors.append({"level": lv, "label": ["GROUND FLOOR", "FIRST FLOOR", "SECOND FLOOR"][lv], "rooms": fb.rooms})
    if extras:
        return None

    if two:
        fb = FloorBuilder(prog.storeys, "rf")
        gal = next(r for r in top_rooms if r["name"] == "GALLERY")
        ter = fb.add("ROOF TERRACE", "terrace", gal["x_ft"], gal["y_ft"], gal["w_ft"], gal["l_ft"])
        str_ = next(r for r in top_rooms if r["type"] == "stair")
        fb.add("STAIR MUMTY", "mumty", str_["x_ft"], str_["y_ft"], str_["w_ft"], str_["l_ft"], door_from=ter["id"])
        if prog.servant:
            # the servant room stands over the back of the wing, its door on the roof terrace
            sw, sl, bw_ = 10.5, 11.0, 6.0
            sy = yS
            if ns < 1 or ups[-1] < 1 or sd < sl or L < sw:
                return None
            sx = _r(X0 + X1 - xg) if mirror else _r(xg - sw)
            fb.add("SERVANT QUARTER", "servant_quarter", sx, sy, sw, sl, door_from=ter["id"])
            if prog.servant_bath:
                if sd < sl + 5.75:
                    return None
                fb.add("SERVANT BATH", "bath", sx, _r(sy + sl), bw_, 5.75, door_from="rf_servant_quarter")
        blocks = [(r["x_ft"], r["y_ft"], r["w_ft"], r["l_ft"]) for r in fb.rooms if r["name"].startswith("SERVANT")]
        for r in top_rooms:
            if r is gal or r is str_:
                continue
            for x, y, w, l in _minus((r["x_ft"], r["y_ft"], r["w_ft"], r["l_ft"]), blocks):
                _roof_fill(fb, x, y, w, l, [r])
        _outdoor_frame(fb, site, bands, prog.storeys)
        floors.append({"level": prog.storeys, "label": "ROOF", "rooms": _merge_pieces(fb.rooms)})
    return {"floors": floors, "hub_x": (xr, X1), "stair": (X0, y1, L, STAIR_D) if two else None}
