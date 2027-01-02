"""
generation/facade_detail.py - the architecture of each style's street front.

generation.front_compose picks a style, colours and the main elements; this module gives each style family its own
construction, so two houses with the same plan do not share a front:

  modern       floating canopy / stone tower / slatted frame / layered bands, metal window boxes, full cladding
  minimal      white planes only: deep frame / thin slabs / fins / roof slab that turns down, shaded wall behind
  classical    portico with round columns (through two floors on a 3-storey house), arches with keystones, cornices with dentils, quoins, moulded window surrounds, pediments
  spanish      arched loggia over the balcony with a tiled lean-to, shutters, iron window grilles, beam ends
  traditional  carved jaali lattice, deep chajja on brackets, jharokha bay, brick string courses

Every piece is a solid in plan coordinates (feet), so the front elevation, the still pictures, the DXF and the
browser 3D all show the same thing. Nothing blocks a door or a window, and the floor plan is never changed.
Sizes are design choices, not by-law numbers; nothing passes the front of the balcony by more than 1 ft.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

WOOD, STONE, DARK, WHITE, IRON = "#8B5A2B", "#B8A88F", "#33373C", "#F2EFE8", "#24221F"
_SCHEMES = ("canopy", "tower", "slats", "bands")
_BASE = {"modern_tropical_modern": 0, "modern_stone_wood_contemporary": 1, "modern_box_frame": 2,
         "modern_minimal_white": 3, "modern_brick_and_steel_industrial": 0}


def scheme_of(recipe_key: str, variation: str) -> str:
    """Which modern front: the style's own for its first version, the others in turn for its other versions."""
    n = int("".join(ch for ch in str(variation) if ch.isdigit()) or 1) - 1
    return _SCHEMES[(_BASE.get(recipe_key, 0) + n) % 4]


def _outline(layout: Dict[str, Any], level: int):
    from generation import angled
    from shapely.ops import unary_union
    shut = ("outdoor", "lawn", "open", "void", "ots", "terrace", "balcony", "porch", "passage", "garden", "pool")
    rs = []
    for f in layout.get("floors") or []:
        if int(f.get("level", 0)) == level:
            for r in f.get("rooms") or []:
                if str(r.get("category", "")).lower() not in shut and "PASSAGE" not in str(r.get("name", "")).upper():
                    rs.append(angled.shape(r))
    return unary_union(rs).buffer(0.3, join_style=2).buffer(-0.3, join_style=2) if rs else None


def decks_of(layout: Dict[str, Any], level: int) -> List[Dict[str, float]]:
    """The balconies and front terraces of a floor, read from the plan's own rooms. build_front_view lists a terrace only
    where the floor below carries it, so a balcony that stands above another balcony (the second floor of a 3-storey
    house) was missing there, and the top floor lost its columns."""
    out = []
    for f in layout.get("floors") or []:
        if int(f.get("level", 0)) != level:
            continue
        for r in f.get("rooms") or []:
            nm = str(r.get("name", "")).upper()
            if str(r.get("category", "")).lower() in ("outdoor", "terrace", "balcony") and "ROOF" not in nm \
                    and ("BALCONY" in nm or "TERRACE" in nm):
                x, y = float(r["x_ft"]), float(r["y_ft"])
                out.append({"x0": x, "x1": x + float(r["w_ft"]), "y": y, "y1": y + float(r["l_ft"])})
    return out


def detail(layout: Dict[str, Any], spec: Dict[str, Any], m: Dict[str, Any], mk: Callable[..., Dict[str, Any]],
           minus_holes: Callable[..., List[Tuple[float, float, float, float]]]) -> List[Dict[str, Any]]:
    """The complete box list of the front: spec["boxes"] with the family's construction added."""
    fam, key, var = spec["family"], spec["recipe_key"], spec["variation"]["id"]
    vn = int("".join(ch for ch in str(var) if ch.isdigit()) or 1)
    H, storeys = m["heights"], int(m["storeys"])
    zr = H["plinth"] + storeys * H["ftf"]              # roof slab top of the upper floor
    zt = zr + H["parapet"]
    boxes = list(spec["boxes"])
    faces = [f for f in m["faces"] if not f["roof_block"]]
    ups = [f for f in faces if f["level"] == storeys - 1]
    if not ups:
        return boxes
    yf = min(f["y"] for f in ups)
    front = [f for f in ups if f["y"] <= yf + 0.3]
    U = max(front, key=lambda f: f["x1"] - f["x0"])     # the main upper wall on the street
    G = [f for f in faces if f["level"] == 0 and f["y"] <= min(q["y"] for q in faces if q["level"] == 0) + 0.3]
    ops = m["openings"]
    z_dk = H["plinth"] + (storeys - 1) * H["ftf"]
    deck = next((p for p in m["parapets"] if p["kind"] == "terrace" and p["level"] == storeys - 1
                 and p["x0"] < U["x1"] - 2 and p["x1"] > U["x0"] + 2 and 2.5 <= U["y"] - p["y"] <= 9.0), None) \
        if storeys > 1 else None
    def on_wall(level: int):
        return next((d for d in sorted(decks_of(layout, level), key=lambda d: d["y"]) if d["x0"] < U["x1"] - 2
                     and d["x1"] > U["x0"] + 2 and 2.5 <= U["y"] - d["y"] <= 9.0 and abs(d["y1"] - U["y"]) < 0.6), None)
    if deck is None and storeys > 1:
        deck = on_wall(storeys - 1)
    yb = deck["y"] if deck else None
    # the lowest floor from which the balconies stand straight above each other: tall columns start there
    lv0 = storeys - 1
    while yb is not None and lv0 > 1 and abs((on_wall(lv0 - 1) or {"y": 1e9})["y"] - yb) < 0.3 \
            and any(f["level"] == lv0 - 1 and abs(f["y"] - U["y"]) < 0.4 and f["x0"] <= U["x0"] + 0.6
                    and f["x1"] >= U["x1"] - 0.6 for f in faces):
        lv0 -= 1
    z_lo = H["plinth"] + lv0 * H["ftf"]
    col = spec["colours"]

    def holes(f, pad=0.3):
        return [(o["x0"] - pad, o["x1"] + pad, o["z0"] - pad, o["z1"] + pad) for o in ops
                if o["level"] == f["level"] and abs(o["y"] - f["y"]) < 0.4 and o["x0"] < f["x1"] and o["x1"] > f["x0"]]

    def clad(f, color, material, z0=None, z1=None, x0=None, x1=None, out=0.18, kind="cladding", pad=0.3):
        for a, b, c, d in minus_holes(x0 if x0 is not None else f["x0"], x1 if x1 is not None else f["x1"],
                                      z0 if z0 is not None else f["z0"], z1 if z1 is not None else f["z1"], holes(f, pad)):
            if b - a > 0.05 and d - c > 0.05:
                boxes.append(mk(kind, a, b, f["y"] - out, f["y"], c, d, color, material))

    def windows(kinds=("window",), min_w=2.4):
        return [o for o in ops if o["kind"] in kinds and o["x1"] - o["x0"] >= min_w and not o.get("roof_block")
                and any(abs(o["y"] - f["y"]) < 0.4 and o["level"] == f["level"] for f in faces)]

    def band(level, z0, z1, out, color, material="plaster", kind="moulding"):
        """A moulding right round the enclosed rooms of a floor."""
        from shapely.geometry import Point
        body = _outline(layout, level)
        for g in (getattr(body, "geoms", None) or [body]) if body is not None and not body.is_empty else []:
            cs = list(g.exterior.coords)
            for (xa, ya), (xb, yb_) in zip(cs, cs[1:]):
                if abs(xa - xb) < 0.4 and abs(ya - yb_) < 0.4:
                    continue
                if abs(xa - xb) > 0.05 and abs(ya - yb_) > 0.05:
                    continue                             # a slanted wall stays plain
                if abs(ya - yb_) < 0.05:
                    s = -1 if not g.contains(Point((xa + xb) / 2, ya - 0.4)) else 1
                    boxes.append(mk(kind, min(xa, xb) - out, max(xa, xb) + out, min(ya, ya + s * out), max(ya, ya + s * out),
                                    z0, z1, color, material))
                else:
                    s = -1 if not g.contains(Point(xa - 0.4, (ya + yb_) / 2)) else 1
                    boxes.append(mk(kind, min(xa, xa + s * out), max(xa, xa + s * out), min(ya, yb_) - out,
                                    max(ya, yb_) + out, z0, z1, color, material))

    def free_end(f, want):
        """(side, x0, x1) of the longer blank run at an end of a wall, at most `want` ft wide."""
        hs = holes(f, 0.35)
        left = min([h[0] for h in hs] + [f["x1"]]) - f["x0"]
        right = f["x1"] - max([h[1] for h in hs] + [f["x0"]])
        if max(left, right) < 1.2:
            return None
        return ("left", f["x0"], f["x0"] + min(left, want)) if left > right else ("right", f["x1"] - min(right, want), f["x1"])

    def downlights(x0, x1, y, z):
        n = max(2, int((x1 - x0) / 4.0))
        for k in range(n):
            cx = x0 + (k + 0.5) * (x1 - x0) / n
            boxes.append(mk("light", cx - 0.14, cx + 0.14, y - 0.14, y + 0.14, z - 0.05, z, "#FFE2A8", "light"))

    # ------------------------------------------------------------------------------------------- minimal white
    if key == "modern_minimal_white":
        return boxes + _minimal_white(spec, m, mk, U=U, G=G, yb=yb, z_lo=z_lo, zr=zr, zt=zt, vn=vn, band=band,
                                      windows=windows, clad=clad, downlights=downlights, faces=faces)
    # ------------------------------------------------------------------------------------------------ modern
    if fam in ("modern", "industrial"):
        sch = scheme_of(key, var)
        steel = fam == "industrial"
        trim = DARK if spec["heights"].get("plinth") is not None else col["frame"]
        if sch != "slats":                      # the plain frame belongs to one version only
            boxes = [b for b in boxes if not (b["kind"] == "frame" and b["z1"] >= zt)]
        if sch == "canopy" and yb is not None:
            x0, x1 = U["x0"] - 0.6, max(U["x1"] + 0.9, min(deck["x1"], U["x1"] + 5.0))
            boxes += [mk("canopy", x0, x1, yb - 0.6, U["y"], zr - 0.35, zr + 0.55, trim if steel else WHITE, "metal" if steel else "plaster"),
                      mk("soffit", x0 + 0.25, x1 - 0.25, yb - 0.35, U["y"], zr - 0.52, zr - 0.35, WOOD, "wood"),
                      mk("blade", x0, x0 + 0.95, yb - 0.6, U["y"], z_dk, zr - 0.35, STONE, "brick" if steel else "stone"),
                      mk("post", x1 - 0.75, x1 - 0.45, yb + 0.1, yb + 0.4, z_dk + 0.9, zr - 0.5, trim, "metal")]
            downlights(x0 + 1.2, x1 - 0.8, (yb + U["y"]) / 2, zr - 0.52)
            if not steel:
                clad(U, WOOD, "wood", z1=zr - 0.35)
        elif sch == "tower":
            e = free_end(U, 6.0)
            if e:
                side, a, b = e
                a, b = (a - 0.5, b) if side == "left" else (a, b + 0.5)
                boxes.append(mk("tower", a, b, U["y"] - 1.1, U["y"] + 0.2, z_dk + 0.02, zt + 1.6, STONE, "stone"))
                zc = z_dk + 1.2
                while zc < zt + 1.0:            # dark recessed joints
                    boxes.append(mk("groove", a - 0.02, b + 0.02, U["y"] - 1.13, U["y"] - 1.08, zc, zc + 0.09, DARK, "metal"))
                    zc += 2.4
            if yb is not None:
                xa, xb = U["x0"] - 0.4, U["x1"] + 0.4
                if e:
                    xa, xb = (e[2], xb) if e[0] == "left" else (xa, e[1])
                boxes += [mk("canopy", xa, xb, U["y"] - 3.2, U["y"], zr - 0.2, zr + 0.35, trim, "metal"),
                          mk("soffit", xa + 0.2, xb - 0.2, U["y"] - 3.0, U["y"], zr - 0.35, zr - 0.2, WOOD, "wood")]
                downlights(xa + 0.5, xb - 0.5, U["y"] - 1.6, zr - 0.35)
                clad(U, WOOD, "wood", z1=zr - 0.35, x0=xa + 0.4, x1=xb - 0.4)
        elif sch == "slats":
            z0_, z1_ = z_dk + 0.1, zt - 0.6
            clad(U, DARK, "plaster", z0=z0_, z1=z1_, x0=U["x0"] + 0.7, x1=U["x1"] - 0.7, out=0.08)
            hs = [(a - 0.02, b + 0.02, c, d) for a, b, c, d in holes(U)]
            x = U["x0"] + 0.85
            while x < U["x1"] - 0.95:           # timber battens, cut round the openings
                z = z0_
                for _, _, c, d in sorted((h for h in hs if h[0] < x + 0.2 and h[1] > x), key=lambda h: h[2]):
                    if c - z > 0.1:
                        boxes.append(mk("fin", x, x + 0.2, U["y"] - 0.38, U["y"] - 0.05, z, c, WOOD, "wood"))
                    z = max(z, d)
                if z1_ - z > 0.1:
                    boxes.append(mk("fin", x, x + 0.2, U["y"] - 0.38, U["y"] - 0.05, z, z1_, WOOD, "wood"))
                x += 0.5
            boxes.append(mk("light", U["x0"] + 0.8, U["x1"] - 0.8, U["y"] - 0.35, U["y"] - 0.2, zt - 0.72, zt - 0.62, "#FFE2A8", "light"))
        else:                                   # layered bands
            x0, x1 = U["x0"], U["x1"]
            boxes += [mk("canopy", x0 - 0.7, x1 + 0.7, U["y"] - 1.7, U["y"], zr - 0.5, zr + 0.6, WHITE, "plaster"),
                      mk("canopy", x0 - 0.35, x1 + 2.4, U["y"] - 1.0, U["y"] + 0.1, zr + 1.2, zt + 0.3, DARK, "metal"),
                      mk("blade", x1 - 0.2, x1 + 0.7, U["y"] - 1.7, U["y"], z_dk, zr - 0.5, WHITE, "plaster")]
            clad(U, "#C9B79C", "stone", z1=zr - 0.5, x1=x1 - 0.2)
            boxes.append(mk("light", x0, x1, U["y"] - 1.5, U["y"] - 1.35, zr - 0.56, zr - 0.5, "#FFE2A8", "light"))
        for o in windows():                     # metal window boxes
            a, b, y, z0, z1 = o["x0"] - 0.22, o["x1"] + 0.22, o["y"], o["z0"] - 0.2, o["z1"] + 0.22
            for q in ((a, b, z1 - 0.16, z1), (a, b, z0, z0 + 0.16), (a, a + 0.16, z0, z1), (b - 0.16, b, z0, z1)):
                boxes.append(mk("window_box", q[0], q[1], y - 0.75, y, q[2], q[3], trim, "metal"))
        for f in G:                             # the ground-floor room on the street
            if f["x1"] - f["x0"] > 5 and sch in ("canopy", "slats"):
                clad(f, STONE if not steel else DARK, "stone" if not steel else "metal", z0=H["plinth"], z1=f["z1"] - 1.3, pad=0.3)

    # ------------------------------------------------------------------------------------------------ classical
    elif fam == "classical":
        boxes = [b for b in boxes if b["kind"] not in ("pilaster", "cladding", "frame")]
        tone = "#F4F0E6"
        band(storeys - 1, zr - 0.75, zr - 0.3, 0.45, tone)
        band(storeys - 1, zr - 0.3, zr + 0.2, 0.95, tone)
        band(storeys - 1, zt - 0.35, zt + 0.1, 0.35, tone)
        for lv in range(1, storeys):
            for f in [f for f in faces if f["level"] == lv - 1]:
                boxes.append(mk("moulding", f["x0"], f["x1"], f["y"] - 0.4, f["y"], f["z1"] - 1.0, f["z1"] - 0.6, tone, "plaster"))
        x = U["x0"] + 0.2                        # dentils under the main cornice
        while x < U["x1"] - 0.3:
            boxes.append(mk("dentil", x, x + 0.36, U["y"] - 0.75, U["y"] - 0.42, zr - 0.62, zr - 0.3, tone, "plaster"))
            x += 0.85
        for f in [U] + G:                       # corner stones
            hs = holes(f, 0.1)
            for end in ("x0", "x1"):
                z, k = f["z0"] + 0.1, 0
                while z < f["z1"] - 1.2:
                    w = 1.5 if k % 2 == 0 else 0.95
                    a, b = (f["x0"], f["x0"] + w) if end == "x0" else (f["x1"] - w, f["x1"])
                    if not any(a < h[1] and b > h[0] and z < h[3] and z + 0.8 > h[2] for h in hs):
                        boxes.append(mk("quoin", a, b, f["y"] - 0.16, f["y"], z, z + 0.8, tone, "stone"))
                    z += 0.92
                    k += 1
        for f in G:
            clad(f, "#D9D2C2", "stone", z0=H["plinth"], z1=H["plinth"] + 1.6, out=0.14)
        for o in windows():
            a, b, y, z0, z1 = o["x0"], o["x1"], o["y"], o["z0"], o["z1"]
            boxes += [mk("moulding", a - 0.45, a - 0.05, y - 0.2, y, z0, z1 + 0.1, tone, "plaster"),
                      mk("moulding", b + 0.05, b + 0.45, y - 0.2, y, z0, z1 + 0.1, tone, "plaster"),
                      mk("moulding", a - 0.6, b + 0.6, y - 0.3, y, z0 - 0.35, z0 - 0.05, tone, "plaster")]
            if key not in ("classical_palladian",) or o["level"] == 0:
                boxes += [mk("moulding", a - 0.6, b + 0.6, y - 0.42, y, z1 + 0.1, z1 + 0.5, tone, "plaster")]
                if (vn + o["level"]) % 2 and z1 + 1.5 < z_dk + H["ftf"] - 0.8:
                    boxes.append(mk("pediment", a - 0.6, b + 0.6, y - 0.4, y, z1 + 0.5, z1 + 0.5 + min(1.1, (b - a) * 0.18), tone, "plaster"))
        # an arch with a keystone over the large windows that carry no pediment
        for o in windows(min_w=3.4):
            a, b, y, z1 = o["x0"], o["x1"], o["y"], o["z1"]
            top = H["plinth"] + (o["level"] + 1) * H["ftf"] - 1.05
            if (vn + o["level"]) % 2 == 0 and top - z1 - 0.5 > 0.9:
                h = min(1.45, top - z1 - 0.5)
                boxes += [mk("arcade", a - 0.55, b + 0.55, y - 0.32, y, z1 + 0.5, z1 + 0.5 + h, tone, "plaster", jamb=0.4,
                             rise=round(h - 0.32, 2)),
                          mk("dentil", (a + b) / 2 - 0.22, (a + b) / 2 + 0.22, y - 0.5, y, z1 + 0.4 + h - 0.45, z1 + 0.6 + h, tone, "plaster")]
        # flat pilasters through all floors beside the wall that stands back, and balusters along its roof wall
        for f in ups:
            if f is U or f["x1"] - f["x0"] < 7:
                continue
            col_f = [q for q in faces if q["level"] >= min(1, storeys - 1) and abs(q["y"] - f["y"]) < 0.4 and q["x0"] <= f["x0"] + 0.6 and q["x1"] >= f["x1"] - 0.6]
            z0_ = min(q["z0"] for q in col_f)
            hs = [h for q in col_f for h in holes(q, 0.5)]
            n_ = max(2, round((f["x1"] - f["x0"]) / 8.0) + 1)
            for k in range(n_):
                want = f["x0"] + 0.15 + k * (f["x1"] - f["x0"] - 1.3) / (n_ - 1)
                spots = [want + d * 0.25 for d in range(-10, 11) if f["x0"] + 0.1 <= want + d * 0.25 <= f["x1"] - 1.1]
                spots = [x for x in spots if not any(x - 0.15 < h[1] and x + 1.15 > h[0] for h in hs)]
                if not spots:
                    continue
                x = min(spots, key=lambda v: abs(v - want))
                boxes += [mk("moulding", x, x + 1.0, f["y"] - 0.28, f["y"], z0_ + 0.9, zr - 1.15, tone, "plaster"),
                          mk("moulding", x - 0.15, x + 1.15, f["y"] - 0.4, f["y"], z0_, z0_ + 0.9, tone, "plaster"),
                          mk("moulding", x - 0.15, x + 1.15, f["y"] - 0.42, f["y"], zr - 1.15, zr - 0.75, tone, "plaster")]
            x = f["x0"] + 0.5
            while x < f["x1"] - 0.6:
                boxes.append(mk("dentil", x, x + 0.3, f["y"] - 0.16, f["y"], zr + 0.55, zt - 0.4, tone, "plaster"))
                x += 0.75
        # a moulded cornice with dentils along the porch roof
        for p in [p for p in m["porches"] if p["level"] == 0][:1]:
            zs = H["plinth"] + H["ftf"]
            boxes.append(mk("entablature", p["x0"], p["x1"], p["y"] - 0.25, p["y"] + 0.05, zs - 1.5, zs - 0.55, tone, "plaster"))
            boxes.append(mk("moulding", p["x0"] - 0.1, p["x1"] + 0.35, p["y"] - 0.6, p["y"] + 0.05, zs - 0.55, zs - 0.15, tone, "plaster"))
            x = p["x0"] + 0.2
            while x < p["x1"] - 0.3:
                boxes.append(mk("dentil", x, x + 0.34, p["y"] - 0.48, p["y"] - 0.2, zs - 0.85, zs - 0.55, tone, "plaster"))
                x += 0.8
        if yb is not None and U["x1"] - U["x0"] >= 9:
            wide = vn % 2 == 1
            x0, x1 = (U["x0"], U["x1"]) if wide else (U["x0"], U["x0"] + max(9.0, (U["x1"] - U["x0"]) * 0.62))
            n = 3 if vn == 3 and x1 - x0 <= 24 else 4 if x1 - x0 > 15 else 3 if x1 - x0 > 11 else 2
            tall = lv0 < storeys - 1                # columns through two floors, as on the large houses of Lahore
            d = 1.5 if tall else 1.15
            yc = yb - 0.3 if tall else yb + 0.15    # tall ones pass in front of the balcony between them
            ped = 2.9 if tall else 0.0
            for k in range(n):
                cx = x0 + 0.8 + k * (x1 - x0 - 1.6) / (n - 1)
                if vn == 5 and n == 4:           # columns in pairs at both ends
                    gap = 2.3 if tall else 1.8
                    cx = (x0 + 0.8, x0 + 0.8 + gap, x1 - 0.8 - gap, x1 - 0.8)[k]
                if tall:
                    boxes += [mk("moulding", cx - d / 2 - 0.15, cx + d / 2 + 0.15, yc - 0.15, yc + d + 0.15, z_lo, z_lo + ped - 0.3, tone, "plaster"),
                              mk("moulding", cx - d / 2 - 0.3, cx + d / 2 + 0.3, yc - 0.3, yc + d + 0.3, z_lo + ped - 0.3, z_lo + ped, tone, "plaster")]
                    g = next((f for f in faces if f["level"] == lv0 - 1 and abs(f["y"] - yb) < 0.4 and f["x0"] <= cx - 0.6 and f["x1"] >= cx + 0.6), None)
                    if g and not any(cx - 0.75 < h[1] and cx + 0.75 > h[0] for h in holes(g, 0.1)):
                        boxes.append(mk("moulding", cx - 0.75, cx + 0.75, yb - 0.45, yb, g["z0"], g["z1"] - 1.0, tone, "plaster"))
                boxes.append(mk("round_column", cx - d / 2, cx + d / 2, yc, yc + d, z_lo + ped, zr - 1.3, tone, "plaster"))
            y_f = min(yb - 0.1, yc - 0.05)
            boxes += [mk("entablature", x0 - 0.2, x1 + 0.2, y_f, U["y"], zr - 1.3, zr - 0.1, tone, "plaster"),
                      mk("moulding", x0 - 0.7, x1 + 0.7, y_f - 0.5, U["y"], zr - 0.1, zr + 0.35, tone, "plaster")]
            x = x0
            while x < x1 - 0.2:                      # dentils under the cornice of the portico
                boxes.append(mk("dentil", x, x + 0.36, y_f - 0.3, y_f, zr - 0.5, zr - 0.1, tone, "plaster"))
                x += 0.85
            if key != "classical_neoclassical" or wide:       # the triangular gable is what people know this style by
                boxes.append(mk("pediment", x0 - 0.7, x1 + 0.7, y_f - 0.5, U["y"] + 0.3, zr + 0.35, zr + 0.35 + max(3.1, (x1 - x0) * 0.22), tone, "plaster"))
            else:
                x = x0
                while x < x1 - 0.2:              # roof balustrade over the portico
                    boxes.append(mk("dentil", x, x + 0.34, yb - 0.2, yb + 0.14, zr + 0.35, zr + 2.3, tone, "plaster"))
                    x += 0.8
                boxes.append(mk("moulding", x0 - 0.2, x1 + 0.2, yb - 0.35, yb + 0.3, zr + 2.3, zr + 2.6, tone, "plaster"))
        elif U["x1"] - U["x0"] >= 9:                # no balcony on this wall: half columns and a pediment on the wall itself
            hs = holes(U, 0.2)
            for cx in (U["x0"] + 0.75, U["x1"] - 0.75):
                if not any(cx - 0.6 < h[1] and cx + 0.6 > h[0] for h in hs):
                    boxes.append(mk("round_column", cx - 0.55, cx + 0.55, U["y"] - 0.8, U["y"] + 0.3, z_dk + 0.1, zr - 0.8, tone, "plaster"))
            boxes.append(mk("pediment", U["x0"] - 0.6, U["x1"] + 0.6, U["y"] - 0.95, U["y"] + 0.3, zr + 0.2, zr + 0.2 + max(3.0, (U["x1"] - U["x0"]) * 0.2), tone, "plaster"))

    # ------------------------------------------------------------------------------------------------ spanish
    elif fam == "spanish":
        boxes = [b for b in boxes if b["kind"] not in ("pilaster", "cladding")]
        cream = "#EFE6D4"
        if yb is not None and U["x1"] - U["x0"] >= 8:
            full = vn % 2 == 1
            x0, x1 = U["x0"], (U["x1"] if full else U["x0"] + max(8.0, (U["x1"] - U["x0"]) * 0.55))
            n = max(1, round((x1 - x0) / (6.6 if key in ("spanish_andalusian", "spanish_mediterranean") else 9.0)))
            bw = (x1 - x0) / n
            rise = min(2.0, bw * 0.30)
            z_sp = z_dk + 5.6
            for k in range(n):
                boxes.append(mk("arcade", x0 + k * bw, x0 + (k + 1) * bw, yb + 0.02, yb + 0.92, z_sp, zr - 0.35, cream, "plaster",
                                jamb=0.5, rise=rise))
            for k in range(n + 1):
                cx = min(max(x0 + k * bw, x0 + 0.5), x1 - 0.5)
                boxes.append(mk("round_column", cx - 0.42, cx + 0.42, yb + 0.05, yb + 0.89, z_dk, z_sp, cream, "plaster"))
            boxes += [mk("eave", x0 - 0.7, x1 + 0.7, yb - 0.95, U["y"] - 0.05, zr - 0.35, zr + 1.35, col["tile"], "clay_tile"),
                      mk("soffit", x0, x1, yb + 0.9, U["y"], zr - 0.6, zr - 0.42, WOOD, "wood")]
            k = x0 + 0.6
            while k < x1 - 0.3:                 # beam ends under the tiles
                boxes.append(mk("beam", k, k + 0.3, yb - 0.75, yb + 0.05, zr - 0.72, zr - 0.38, "#6B4423", "wood"))
                k += 1.9
        for o in windows():
            a, b, y, z0, z1 = o["x0"], o["x1"], o["y"], o["z0"], o["z1"]
            sw = min(1.15, (b - a) * 0.28)
            f = next((f for f in faces if f["level"] == o["level"] and abs(f["y"] - y) < 0.4 and f["x0"] <= a and f["x1"] >= b), None)
            if f and o["level"] == storeys - 1 and storeys > 1:
                others = [q for q in holes(f, 0.1) if not (q[0] < a and q[1] > b)]
                for sa, sb in ((a - sw - 0.05, a - 0.05), (b + 0.05, b + sw + 0.05)):
                    if sa >= f["x0"] + 0.1 and sb <= f["x1"] - 0.1 and not any(sa < q[1] and sb > q[0] for q in others):
                        boxes.append(mk("shutter", sa, sb, y - 0.16, y, z0, z1, "#5A3B22" if key != "spanish_mediterranean" else "#3E6A86", "wood"))
                        zz = z0 + 0.3
                        while zz < z1 - 0.2:
                            boxes.append(mk("shutter", sa + 0.12, sb - 0.12, y - 0.21, y - 0.15, zz, zz + 0.07, "#40291A", "wood"))
                            zz += 0.34
            elif o["level"] == 0:               # iron window grille
                x = a + 0.35
                while x < b - 0.1:
                    boxes.append(mk("grille", x, x + 0.07, y - 0.42, y - 0.35, z0 - 0.1, z1 + 0.1, IRON, "metal"))
                    x += 0.48
                for zz in (z0 - 0.1, (z0 + z1) / 2, z1 + 0.05):
                    boxes.append(mk("grille", a + 0.1, b - 0.1, y - 0.44, y - 0.33, zz, zz + 0.09, IRON, "metal"))
            boxes.append(mk("tile_band", a - 0.1, b + 0.1, y - 0.08, y, z0 - 1.0, z0 - 0.35,
                            "#2F6690" if key in ("spanish_andalusian", "spanish_mediterranean") else "#A8512F", "plaster"))
        for f in [U] + G:
            boxes.append(mk("moulding", f["x0"], f["x1"], f["y"] - 0.2, f["y"], f["z0"] + 0.02, f["z0"] + (1.2 if f["level"] == 0 else 0.5), "#CDBB9C", "stone"))

    # ------------------------------------------------------------------------------------------------ traditional
    else:
        out: List[Dict[str, Any]] = []
        for b in boxes:
            if b["kind"] != "jaali":
                out.append(b)
                continue
            x0, x1, y0, y1, z0, z1 = b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"]
            # a screen stands on blank wall beside the windows, not across one
            holes = [(o["x0"], o["x1"]) for o in m.get("openings", []) if o["level"] < m["storeys"]]
            hit = lambda q, w: sum(max(0.0, min(q + w, h1) - max(q, h0)) for h0, h1 in holes)      # noqa: E731
            spots = []
            for w in (x1 - x0, 3.0, 2.2):
                q = U["x0"] + 0.3
                while q + w <= U["x1"] - 0.3:
                    spots.append((round(hit(q, w), 2), x1 - x0 - w, abs(q - x0), q, w))
                    q += 0.25
            if spots:
                _h, _n, _d, q, w = min(spots)
                if _h > 0.6:
                    continue                          # no blank wall on this front
                x0, x1 = q, q + w
            c = WHITE if "brick" in key or "haveli" in key else "#D8C3A0"
            for q in ((x0, x0 + 0.35, z0, z1), (x1 - 0.35, x1, z0, z1), (x0, x1, z0, z0 + 0.35), (x0, x1, z1 - 0.35, z1)):
                out.append(mk("lattice", q[0], q[1], y0 - 0.05, y1, q[2], q[3], c, "plaster"))
            x = x0 + 0.62
            while x < x1 - 0.4:
                out.append(mk("lattice", x, x + 0.13, y0 + 0.08, y0 + 0.24, z0 + 0.3, z1 - 0.3, c, "plaster"))
                x += 0.42
            z, k = z0 + 0.62, 0
            while z < z1 - 0.4:
                out.append(mk("lattice", x0 + 0.3, x1 - 0.3, y0 + 0.08, y0 + 0.24, z, z + (0.32 if k % 7 == 6 else 0.13), c, "plaster"))
                z += 0.42
                k += 1
        boxes = out
        stone = "#C9A27A" if "mughal" in key else WHITE if "kashi" in key else "#D9CDB8"
        zc = z_dk + H["ftf"] - 1.55
        boxes.append(mk("chajja", U["x0"] - 0.8, U["x1"] + 0.8, U["y"] - 2.0, U["y"], zc, zc + 0.28, stone, "plaster"))
        x = U["x0"] + 0.2
        while x < U["x1"] - 0.2:                 # stepped brackets
            for i, (o_, z_) in enumerate(((1.5, 0.28), (1.0, 0.56), (0.5, 0.84))):
                boxes.append(mk("bracket", x, x + 0.3, U["y"] - o_, U["y"], zc - z_, zc - z_ + 0.29, stone, "plaster"))
            x += 2.4
        band(storeys - 1, zr - 0.4, zr + 0.1, 0.35, stone)
        band(storeys - 1, zt - 0.3, zt + 0.1, 0.3, stone)
        for f in [f for f in faces if f["level"] < storeys - 1]:
            boxes.append(mk("moulding", f["x0"], f["x1"], f["y"] - 0.25, f["y"], f["z1"] - 0.9, f["z1"] - 0.55, stone, "plaster"))
        if "kashi" in key:
            boxes.append(mk("tile_band", U["x0"], U["x1"], U["y"] - 0.1, U["y"], zr + 0.6, zr + 1.9, "#1F5FA8", "plaster"))
        for o in windows():
            a, b, y, z0, z1 = o["x0"] - 0.5, o["x1"] + 0.5, o["y"], o["z0"], o["z1"]
            if o["level"] == storeys - 1 and abs(y - U["y"]) < 0.4 and storeys > 1 and "brick" not in key:   # jharokha
                boxes += [mk("jharokha", a, b, y - 1.4, y, z0 - 1.0, z0 - 0.35, stone, "stone"),
                          mk("jharokha", a + 0.3, b - 0.3, y - 1.0, y, z0 - 1.5, z0 - 1.0, stone, "stone"),
                          mk("arcade", a, b, y - 1.4, y - 1.1, z1 - 1.1, z1 + 0.25, stone, "plaster", jamb=0.35, rise=1.0)]
                for cx in (a + 0.02, b - 0.37):
                    boxes.append(mk("jharokha", cx, cx + 0.35, y - 1.42, y - 1.07, z0 - 0.35, z1 - 1.1, stone, "stone"))
            else:
                for q in ((a, a + 0.4, z0 - 0.3, z1 + 0.3), (b - 0.4, b, z0 - 0.3, z1 + 0.3), (a, b, z1 + 0.05, z1 + 0.5),
                          (a, b, z0 - 0.5, z0 - 0.15)):
                    boxes.append(mk("moulding", q[0], q[1], y - 0.2, y, q[2], q[3], stone, "plaster"))
    return boxes


def _minimal_white(spec, m, mk, U, G, yb, z_lo, zr, zt, vn, band, windows, clad, downlights, faces):
    """White planes, deep shade and thin black frames: nothing else. Four forms, one for each version of the style."""
    H, storeys = m["heights"], int(m["storeys"])
    W_, SHADE, BLACK = "#FFFFFF", "#CFCBC3", "#1B1D20"
    x0, x1 = U["x0"], U["x1"]
    y_out = (yb if yb is not None else U["y"] - 1.9) - 0.5
    z_b = z_lo - H["slab"] - 0.35 if yb is not None else zr - H["ftf"] - 0.2
    sch = ("portal", "shelves", "screen", "corner", "twin")[(vn - 1) % 5]
    out: List[Dict[str, Any]] = []
    tops = [f for f in faces if f["level"] >= 1 and abs(f["y"] - U["y"]) < 0.4 and f["x0"] >= x0 - 0.6 and f["x1"] <= x1 + 0.6]

    def slab(a, b, y0, z, t=0.55):
        out.append(mk("canopy", a, b, y0, U["y"], z, z + t, W_, "plaster"))

    if sch == "portal":                     # one deep white frame round all upper floors
        t = 0.85
        out += [mk("blade", x0 - 0.45, x0 - 0.45 + t, y_out, U["y"] + 0.1, z_b, zt - 0.55, W_, "plaster"),
                mk("blade", x1 + 0.45 - t, x1 + 0.45, y_out, U["y"] + 0.1, z_b, zt - 0.55, W_, "plaster"),
                mk("canopy", x0 - 0.45, x1 + 0.45, y_out, U["y"] + 0.1, zt - 0.55, zt + 0.35, W_, "plaster"),
                mk("canopy", x0 - 0.45, x1 + 0.45, y_out, y_out + 0.6, z_b, z_b + 0.9, W_, "plaster")]
        downlights(x0 + 1.0, x1 - 1.0, (y_out + U["y"]) / 2, zt - 0.55)
    elif sch == "shelves":                  # every floor ends in one thin white slab; a tall wall holds them
        for lv in range(1, storeys + 1):
            z = H["plinth"] + lv * H["ftf"]
            slab(x0 - 0.3, x1 + 1.6, y_out - (0.5 if lv == storeys else 0.1), z - 0.45 if lv < storeys else z - 0.2)
        out.append(mk("blade", x0 - 0.9, x0 - 0.1, y_out - 0.5, U["y"] + 0.1, H["plinth"], zt + 0.4, W_, "plaster"))
        downlights(x0 + 1.0, x1 - 1.0, (y_out + U["y"]) / 2, zr - 0.2)
    elif sch == "screen":                   # thin white fins over the quiet half of the wall
        slab(x0 - 0.4, x1 + 0.4, y_out, zr - 0.1, 0.7)
        out.append(mk("blade", x1 - 0.35, x1 + 0.4, y_out, U["y"] + 0.1, z_b, zr - 0.1, W_, "plaster"))
        doors = [o for o in m["openings"] if o["kind"] == "balcony_door" and abs(o["y"] - U["y"]) < 0.4]
        wins = [o for o in windows(("window",), 2.0) if abs(o["y"] - U["y"]) < 0.4 and o["level"] >= 1]
        stop = min([o["x0"] for o in doors + wins] + [x0 + (x1 - x0) * 0.45]) - 0.35
        k = x0
        while k < stop:
            out.append(mk("fin", k, k + 0.16, y_out + 0.1, y_out + 0.9, z_lo, zr - 0.1, W_, "plaster"))
            k += 0.62
    elif sch == "twin":                     # a thin frame for each floor; every second one is pushed aside
        first = storeys - 1 if yb is None else max(1, round((z_lo - H["plinth"]) / H["ftf"]))
        for lv in range(first, storeys):
            z0, z1, dx = H["plinth"] + lv * H["ftf"] - 0.75, H["plinth"] + (lv + 1) * H["ftf"] - 0.05, 0.9 if (lv - first) % 2 else 0.0
            a, b = x0 - 0.5 - dx, x1 + 0.5 - dx * 0.6
            out += [mk("blade", a, a + 0.5, y_out - dx * 0.5, U["y"] + 0.1, z0, z1, W_, "plaster"),
                    mk("blade", b - 0.5, b, y_out - dx * 0.5, U["y"] + 0.1, z0, z1, W_, "plaster"),
                    mk("canopy", a, b, y_out - dx * 0.5, U["y"] + 0.1, z1 - 0.5, z1, W_, "plaster"),
                    mk("canopy", a, b, y_out - dx * 0.5, y_out - dx * 0.5 + 0.55, z0, z0 + 0.6, W_, "plaster")]
            downlights(a + 1.0, b - 1.0, (y_out + U["y"]) / 2, z1 - 0.5)
    else:                                   # an L: the roof slab turns down on one side
        out += [mk("canopy", x0 - 0.45, x1 + 1.2, y_out - 0.3, U["y"], zr - 0.15, zr + 0.75, W_, "plaster"),
                mk("blade", x0 - 0.45, x0 + 0.45, y_out - 0.3, U["y"] + 0.1, H["plinth"], zr - 0.15, W_, "plaster")]
        downlights(x0 + 1.2, x1 - 0.6, (y_out + U["y"]) / 2, zr - 0.15)
    for f in tops:                          # the wall behind stands in soft shade, so the white form reads
        clad(f, SHADE, "plaster", z0=f["z0"] + 0.02, z1=(zt - 0.55 if sch == "portal" and f["level"] == storeys - 1 else f["z1"] - 0.25),
             x0=f["x0"] + 0.45, x1=f["x1"] - 0.45, out=0.06, pad=0.05)
    band(storeys - 1, zt - 0.52, zt - 0.38, 0.05, BLACK, "metal", "groove")      # one shadow line under the roof edge
    for lv in range(1, storeys):
        band(lv, H["plinth"] + lv * H["ftf"] + 0.02, H["plinth"] + lv * H["ftf"] + 0.14, 0.04, BLACK, "metal", "groove")
    for o in windows():                     # white reveals, so the glass sits deep in the wall
        a, b, y, z0, z1 = o["x0"] - 0.28, o["x1"] + 0.28, o["y"], o["z0"] - 0.28, o["z1"] + 0.28
        for q in ((a, b, z1 - 0.26, z1), (a, b, z0, z0 + 0.26), (a, a + 0.26, z0, z1), (b - 0.26, b, z0, z1)):
            out.append(mk("window_box", q[0], q[1], y - 0.6, y, q[2], q[3], W_, "plaster"))
    return out


FEATURES = {
    "modern": {"canopy": "floating roof canopy with timber soffit and downlights", "tower": "stone-clad tower with a shaded balcony",
               "slats": "timber slat screen inside a box frame", "bands": "layered roof bands over a travertine wall"},
    "classical": "columned portico, cornices with dentils and corner stones",
    "spanish": "arched loggia with clay tiles, shutters and iron window grilles",
    "traditional": "jaali lattice, deep chajja on brackets and moulded window bays",
}


def feature_text(spec: Dict[str, Any]) -> str:
    if spec["recipe_key"] == "modern_minimal_white":
        n = int("".join(ch for ch in str(spec["variation"]["id"]) if ch.isdigit()) or 1)
        return ("one deep white frame round the upper floors", "thin white slabs held by a tall white wall",
                "white fins beside deep openings", "a white roof slab that turns down on one side", "a white frame for every floor, one pushed aside")[(n - 1) % 5] \
            + ", shaded walls and thin black window frames"
    fam = "modern" if spec["family"] == "industrial" else spec["family"]
    f = FEATURES.get(fam, "")
    return f[scheme_of(spec["recipe_key"], spec["variation"]["id"])] if isinstance(f, dict) else str(f)
