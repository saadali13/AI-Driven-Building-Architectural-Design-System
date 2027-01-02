"""
generation/front_compose.py - ONE street-front specification for a designed house, used by the front elevation,
the static 3D views, the 3D walkthrough scene and the cost estimate, so the four always agree.

Inputs: the checked floor plan (wall faces, openings, porch, terraces, stair, lawns), the plot width and storeys,
the brief's own words, and the chosen style + variation (generation.front_design).
Output: plain data in plan coordinates (feet; x across the plot, y from the street boundary to the rear, z up):

  colours   - ground / upper wall tones and the one accent (door, gates, boundary coping, pillars)
  boundary  - wall segments, car gate(s), wicket gate, pillars (x ranges, heights, gate types)
  planting  - trees (x, y, radius), hedges, planters, paving aprons
  boxes     - facade composition elements as boxes: box frame, vertical glass slot / fins / jaali screen,
              cantilever soffit, pergola, feature wall cladding, pilasters, hip-tile roof, boundary panels, lights
  composition / reasons - what was chosen and why (plot width, plan, brief words), for the user

The composition patterns come from studying real Pakistani house fronts (box frames, a full-height vertical
element at the stair, deep wooden soffits, roof pergolas, stone / marble feature walls, red hip-tile roofs,
ornamental cast gates, decorated boundary walls). Nothing here changes the plan: every element sits on a wall
face, slab, terrace or lawn the plan already has. Sizes are design choices, not bylaw numbers.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from generation.front_design import GATE_TYPES, FrontVariation, _lum, _mix, get_variation
from generation.style_recipes import STYLE_RECIPES

BOUNDARY_H = 4.5          # front boundary wall drawn height (design default, not a bylaw number)
WICKET_W = 3.5
PILLAR_W = 1.0

# brief words -> style (most specific first)
_STYLE_WORDS: List[Tuple[str, str]] = [
    (r"box[\s-]*frame", "modern_box_frame"),               # the full name of a style beats a room word ("rear courtyard")
    (r"\bmission\b", "spanish_mission"), (r"hacienda", "spanish_hacienda"), (r"andalus", "spanish_andalusian"),
    (r"mediterranean", "spanish_mediterranean"), (r"spanish", "spanish_revival_villa"),
    (r"pakistani\s*classic|classic(?:al)?\s*pakistani|desi\s*classic", "classical_pakistani_classic"),
    (r"colonial", "classical_colonial"), (r"georgian", "classical_georgian"), (r"palladian", "classical_palladian"),
    (r"neo-?classical|greek|roman|classic(?:al)?", "classical_pakistani_classic"),
    (r"mughal", "traditional_mughal"), (r"haveli", "traditional_haveli"), (r"multani|kashi", "traditional_multani_kashi"),
    (r"jaali|courtyard\s*style", "traditional_jaali_courtyard"),
    (r"vernacular|exposed\s*brick|brick\s*house", "traditional_brick_vernacular"),
    (r"industrial|steel\s*and\s*brick|brick\s*and\s*steel", "modern_brick_and_steel_industrial"),
    (r"tropical", "modern_tropical_modern"), (r"minimal|all\s*white|simple\s*white", "modern_minimal_white"),
    (r"\bwood(?:en)?\b|timber|\bstone\b|luxury|luxurious", "modern_stone_wood_contemporary"),
    (r"modern|contemporary", "modern_box_frame"),
    (r"courtyard", "traditional_jaali_courtyard"),         # only when the brief names no style at all
]

# brief words -> composition features the user asked for
_FEATURE_WORDS: List[Tuple[str, str]] = [
    (r"glass\s*railing|glass\s*balcony", "glass_railing"),
    (r"(?:wood(?:en)?|timber|wpc)\s*(?:cladding|panel|panelling|paneling|wall)", "wood_cladding"),
    (r"\bwood(?:en)?\b|timber|wpc", "wood"),
    (r"\bstone\b|stone\s*cladding", "stone"), (r"marble", "marble"), (r"pergola|louver|louvre", "pergola"),
    (r"\bfins?\b|vertical\s*(?:fins|louvers|slats)", "fins"), (r"jaali|jali|screen", "jaali_screen"),
    (r"red\s*tiles?|tiled\s*roof|clay\s*tiles?|khaprail", "tiled_roof"), (r"\barch(?:es|ed)?\b", "arches"),
    (r"\bframe\b|box\s*frame", "box_frame"), (r"light(?:s|ing)", "lights"), (r"planters?|plants?", "planters"),
    (r"recessed\s*balcony", "recessed_balcony"), (r"simple|low\s*budget|budget|minimal(?!\s*(?:ist\s*)?(?:white|style|design|look|modern))", "minimal"),
    (r"luxury|luxurious|grand|premium", "luxury"),
]

# per style family and variation: the composition (before plan / plot / brief adjustments)
_COMPOSITION = {
    "modern": {"v1": ["box_frame", "vertical_slot", "soffit", "lights"],
               "v2": ["fins", "feature_wall", "lights"],
               "v3": ["frame_bay", "pergola", "soffit"],
               "v4": ["feature_wall", "soffit", "planters", "lights"],
               "v5": ["box_frame", "vertical_slot"]},
    "industrial": {"v1": ["fins", "box_frame", "lights"], "v2": ["vertical_slot", "feature_wall"],
                   "v3": ["frame_bay", "pergola"], "v4": ["fins", "soffit", "planters"], "v5": ["box_frame"]},
    "spanish": {"v1": ["tiled_roof", "decor_boundary", "lights"], "v2": ["tiled_roof", "pilasters", "planters"],
                "v3": ["tiled_roof", "decor_boundary", "pilasters"], "v4": ["tiled_roof", "planters", "lights"],
                "v5": ["tiled_roof", "decor_boundary"]},
    "classical": {"v1": ["pilasters", "decor_boundary", "lights"], "v2": ["pilasters", "planters"],
                  "v3": ["decor_boundary", "lights"], "v4": ["pilasters", "decor_boundary", "planters"],
                  "v5": ["pilasters", "lights"]},
    "traditional": {"v1": ["jaali_screen", "decor_boundary"], "v2": ["jaali_screen", "lights"],
                    "v3": ["decor_boundary", "pilasters"], "v4": ["jaali_screen", "planters"],
                    "v5": ["decor_boundary", "lights"]},
}
_ORNATE_GATE_STYLES = {"classical_pakistani_classic", "spanish_revival_villa", "classical_palladian", "traditional_mughal"}
_MATERIAL_COLOUR = {"stone": "#8C8273", "marble": "#E8E2D6", "wood": "#8B5A2B", "brick": "#9A3F25", "glass": "#22303F"}


def _family(key: str) -> str:
    if "industrial" in key:
        return "industrial"
    st = STYLE_RECIPES[key].style
    return st if st in _COMPOSITION else "modern"


def brief_features(brief: str) -> List[str]:
    t = (brief or "").lower()
    return [f for pat, f in _FEATURE_WORDS if re.search(pat, t)]


def choose_style(brief: str, style: Optional[str] = None) -> Tuple[str, str]:
    """The front style the brief asks for (20 styles), with the reason shown to the user."""
    t = f"{brief or ''} {style or ''}".lower()
    for pat, key in _STYLE_WORDS:
        m = re.search(pat, t)
        if m:
            return key, f'"{m.group(0)}" in your brief -> {STYLE_RECIPES[key].name}'
    return "modern_box_frame", "no style named in the brief -> Modern Box-Frame (the most common front)"


def style_named(text: str) -> Optional[str]:
    """The style a text names, or None (choose_style falls back to the most common front)."""
    t = (text or "").lower()
    return next((key for pat, key in _STYLE_WORDS if re.search(pat, t)), None)


def brief_with_style(brief: str, key: str) -> str:
    """The brief with its old style taken out and `key` written in. The front is composed from the brief's words, so a style
    picked later ("make it minimal white" on a Pakistani classic brief) has to replace the first one there."""
    out, name = str(brief or ""), STYLE_RECIPES[key].name
    tail = r"(?:\s+(?:and|&)\s+wood(?:en)?)?(?:\s+villa)?(?:\s+(?:style|look|design|elevation|front|facade))?"
    for _ in range(12):
        hit = next((m for pat, _k in _STYLE_WORDS for m in [re.search(r"(?:\bmodern\s+)?(?:" + pat + ")" + tail, out, re.I)] if m), None)
        if hit is None:
            break
        out = out[:hit.start()] + out[hit.end():]
    out = re.sub(r"\b(?:in|with)\s+(?=[,.]|$)", "", out)
    out = re.sub(r"\s*,(?:\s*[,.])+", ",", re.sub(r"\s{2,}", " ", out)).strip(" ,.")
    return f"{out}, {name} style" if out else f"{name} style"


def _wall_minus_holes(x0, x1, z0, z1, holes):
    """Rectangles (x0, x1, z0, z1) covering a wall face except its openings."""
    xs = sorted({x0, x1, *[max(x0, min(x1, v)) for h in holes for v in (h[0], h[1])]})
    out = []
    for a, b in zip(xs, xs[1:]):
        if b - a < 0.15:
            continue
        m = (a + b) / 2.0
        cuts = sorted((max(z0, h[2]), min(z1, h[3])) for h in holes if h[0] <= m <= h[1])
        z = z0
        for c0, c1 in cuts:
            if c0 - z > 0.15:
                out.append((a, b, z, c0))
            z = max(z, c1)
        if z1 - z > 0.15:
            out.append((a, b, z, z1))
    return out


def _plot_class(w: float) -> str:
    return "narrow" if w <= 30.0 else ("medium" if w <= 45.0 else "wide")


def _box(kind, x0, x1, y0, y1, z0, z1, color, material="plaster", **kw):
    b = {"kind": kind, "x0": round(min(x0, x1), 3), "x1": round(max(x0, x1), 3), "y0": round(min(y0, y1), 3),
         "y1": round(max(y0, y1), 3), "z0": round(min(z0, z1), 3), "z1": round(max(z0, z1), 3), "color": color,
         "material": material}
    b.update(kw)
    return b


# ---------------------------------------------------------------------------------------------------------------
def compose(layout: Dict[str, Any], recipe_key: Optional[str] = None, variation: Optional[str] = None,
            balcony: Optional[str] = None, brief: Optional[str] = None, style: Optional[str] = None) -> Dict[str, Any]:
    from generation.plan_elevation import build_front_view, _rect

    brief = brief if brief is not None else str(layout.get("brief") or "")
    reasons: List[str] = []
    if not recipe_key or recipe_key not in STYLE_RECIPES:
        recipe_key, why = choose_style(brief, style or layout.get("style"))
        reasons.append(why)
    rec = STYLE_RECIPES[recipe_key]
    fam = _family(recipe_key)
    feats = brief_features(brief)
    if "recessed_balcony" in feats and not balcony:
        balcony = "recessed"
    # no front picked by the client: the one this layout was offered with (generation.variety), else the signature
    fv: FrontVariation = get_variation(recipe_key, variation or layout.get("front_variation"), balcony)
    if fv.balcony == "recessed" and not balcony and (recipe_key == "modern_minimal_white" or fam == "classical"):
        fv = get_variation(recipe_key, fv.id, "open")    # the balcony already stands under the portico or the white frame
    gate_type = fv.gate_type
    if recipe_key in _ORNATE_GATE_STYLES and fv.id in ("v1", "v5"):
        gate_type = "ornamental_cast"

    m = build_front_view(layout)
    H = m["heights"]
    W = float(m["plot_width"])
    storeys = int(m["storeys"])
    pclass = _plot_class(W)
    roof_z = H["plinth"] + storeys * H["ftf"]
    top_z = roof_z + H["parapet"]

    # ---- composition: style x variation, then the plan, the plot and the brief ------------------------------
    comp = list(_COMPOSITION[fam].get(fv.id, _COMPOSITION[fam]["v1"]))
    if storeys < 2:
        comp = [c for c in comp if c not in ("box_frame", "frame_bay", "vertical_slot")]
        if "feature_wall" not in comp and fam in ("modern", "industrial"):
            comp.append("feature_wall")
        reasons.append("single storey: no upper frame; a feature wall carries the front")
    if pclass == "narrow" and fam in ("modern", "industrial"):
        if "pergola" in comp and "vertical_slot" not in comp and "fins" not in comp:
            comp.append("vertical_slot")
        reasons.append(f"{W:g} ft narrow plot: vertical emphasis (frame + full-height element)")
    elif pclass == "wide" and fam in ("modern", "industrial"):
        for c in ("soffit", "feature_wall"):
            if c not in comp:
                comp.append(c)
        reasons.append(f"{W:g} ft wide plot: horizontal emphasis (deep soffit + feature wall)")
    for f in feats:     # what the user asked for in words
        add = {"pergola": "pergola", "fins": "fins", "jaali_screen": "jaali_screen", "box_frame": "box_frame",
               "lights": "lights", "planters": "planters", "stone": "feature_wall", "marble": "feature_wall",
               "wood": "soffit", "wood_cladding": "feature_wall"}.get(f)
        if add and add not in comp:
            comp.append(add)
            reasons.append(f'"{f.replace("_", " ")}" asked in the brief')
    plain = "minimal" in feats and fam in ("modern", "industrial") and recipe_key != "modern_minimal_white"
    if plain and "luxury" not in feats:
        comp = [c for c in comp if c in ("box_frame", "lights", "tiled_roof")]
        reasons.append("simple / budget brief: a restrained front")
    if "tiled_roof" in feats and rec.parapet_roof.type not in ("tiled_canopy", "sloped_tile"):
        reasons.append("red tiles asked, but this style has a flat parapet roof: choose a Spanish or tropical style "
                       "for a tiled roof")
    if rec.parapet_roof.type in ("tiled_canopy", "sloped_tile") and "tiled_roof" not in comp:
        comp.append("tiled_roof")
    if recipe_key == "modern_minimal_white":     # white planes only; stone, wood or a slot come when the brief asks for them
        asked = {"stone": "feature_wall", "marble": "feature_wall", "wood_cladding": "feature_wall", "wood": "soffit",
                 "pergola": "pergola", "fins": "fins", "box_frame": "box_frame", "planters": "planters", "jaali_screen": "jaali_screen"}
        comp = ["lights"] + [v for f, v in asked.items() if f in feats]
        reasons = [r for r in reasons if "emphasis" not in r and "feature wall carries" not in r]
        reasons.append("minimal white: white planes, deep shade and thin black frames only")
    cladding_mat = ("marble" if "marble" in feats else "wood" if "wood_cladding" in feats else
                    "stone" if "stone" in feats else
                    "wood" if ("wood" in feats and "stone" not in feats) else
                    {"modern": "stone", "industrial": "brick", "spanish": "stone", "classical": "stone",
                     "traditional": "brick"}[fam])
    soffit_mat = "wood" if ("wood" in feats or fam in ("modern",) or "tropical" in recipe_key) else "plaster"

    colours = {"ground": fv.wall_base, "upper": fv.wall_upper, "accent": fv.accent, "accent_name": fv.accent_name,
               "frame": rec.frames.color if abs(_lum(rec.frames.color) - _lum(fv.wall_upper)) > 0.2 else fv.accent,
               "tile": rec.parapet_roof.tile_color or "#B4532A", "coping": rec.parapet_roof.color or fv.accent}

    faces = m["faces"]
    gf = [f for f in faces if f["level"] == 0]
    up = [f for f in faces if f["level"] >= 1 and not f["roof_block"]]
    porch_x = [(p["x0"], p["x1"]) for p in m["porches"] if p["level"] == 0]
    openings = m["openings"]
    bx0, bx1 = m["build_x0"], m["build_x1"]
    boxes: List[Dict[str, Any]] = []
    skipped: List[str] = []

    def covered_faces(x0, x1):
        return [f for f in faces if f["x0"] <= x0 + 0.05 and f["x1"] >= x1 - 0.05 and not f["roof_block"]]

    stair_ids = {str(r.get("id")) for fl in layout.get("floors", []) or [] for r in fl.get("rooms", []) or []
                 if "STAIR" in str(r.get("name", "")).upper()}

    def free_strip(width, prefer: List[float], need_levels: int, over_windows: bool = False, over_stair: bool = False):
        """x0 of a strip `width` wide on wall faces of `need_levels` levels that blocks no door. Windows may be
        screened (fins / jaali stand in front of them) or, for the stair, become the glass slot itself."""
        cands = []
        x = bx0 + 0.5
        while x + width <= bx1 - 0.5:
            fs = covered_faces(x, x + width)
            lvls = {f["level"] for f in fs}
            hit = [o for o in openings if o["x0"] < x + width + 0.2 and o["x1"] > x - 0.2 and o["level"] in lvls]
            ok = len(lvls) >= need_levels and not any(o["kind"] in ("main_door", "balcony_door") for o in hit)
            if ok and hit:
                ok = (over_windows or (over_stair and all(str(o.get("room_id")) in stair_ids for o in hit)))
            if ok and any(a - 0.3 < x + width and b + 0.3 > x for a, b in porch_x) and need_levels > 1:
                ok = False
            if ok:
                cands.append((x, len(hit)))
            x += 0.5
        if not cands:
            return None
        return min(cands, key=lambda c: (c[1] > 0 and not over_stair,
                                         min(abs(c[0] + width / 2 - p) for p in prefer) if prefer else c[0]))[0]

    stair_x = []
    for fl in layout.get("floors", []) or []:
        if int(fl.get("level", 0)) in (1, storeys):
            for r in fl.get("rooms", []) or []:
                if "STAIR" in str(r.get("name", "")).upper():
                    a, _b, c, _d = _rect(r)
                    stair_x.append((a + c) / 2.0)
    ends = [bx0 + 2.0, bx1 - 2.0]

    for c in comp:
        if c in ("box_frame", "frame_bay") and up:
            if c == "frame_bay":
                terr = [p for p in m["parapets"] if p["kind"] == "terrace"]
                tgt = max(terr, key=lambda p: p["x1"] - p["x0"]) if terr else max(up, key=lambda f: f["x1"] - f["x0"])
                fx0, fx1, fy = tgt["x0"], tgt["x1"], tgt["y"]
            else:
                # the frame wraps the frontmost upper face only: a face set back behind a courtyard / terrace
                # would leave a post standing in the air
                fy = min(f["y"] for f in up)
                front_faces = [f for f in up if f["y"] <= fy + 1.0]
                fx0, fx1 = min(f["x0"] for f in front_faces), max(f["x1"] for f in front_faces)
            if fx1 - fx0 < 6.0:
                skipped.append(f"{c}: upper front too narrow")
                continue
            z0 = H["plinth"] + H["ftf"] - H["slab"]
            t, d = 1.0, 1.5
            col = colours["frame"]
            boxes += [_box("frame", fx0 - 0.3, fx0 + t - 0.3, fy - d, fy, z0, top_z + 0.6, col),
                      _box("frame", fx1 - t + 0.3, fx1 + 0.3, fy - d, fy, z0, top_z + 0.6, col),
                      _box("frame", fx0 - 0.3, fx1 + 0.3, fy - d, fy, top_z - 0.6, top_z + 0.6, col)]
        elif c in ("vertical_slot", "fins", "jaali_screen"):
            width = {"vertical_slot": 3.0, "fins": 4.0, "jaali_screen": 4.0}[c]
            x = free_strip(width, stair_x or ends, need_levels=min(2, storeys) if c != "vertical_slot" else 1,
                           over_windows=(c != "vertical_slot"), over_stair=(c == "vertical_slot"))
            if x is None and c == "vertical_slot":      # no stair on the front: a slot on blank wall only
                x = free_strip(2.5, ends, need_levels=1)
            if x is None:
                skipped.append(f"{c.replace('_', ' ')}: no wall strip on this front without blocking a door or a "
                               "room window")
                continue
            fs = covered_faces(x, x + width)
            fy = min(f["y"] for f in fs)
            z0 = min(f["z0"] for f in fs)
            z1 = max(f["z1"] for f in fs) + H["parapet"]
            if c == "vertical_slot":
                boxes.append(_box("glass_slot", x, x + width, fy - 0.35, fy, z0 + 0.6, z1 - 0.4, "#22303F", "glass"))
                boxes.append(_box("frame", x - 0.4, x + width + 0.4, fy - 0.6, fy, z1 - 0.4, z1 + 0.2, colours["frame"]))
            elif c == "fins":
                k = x + 0.2
                fin_col = _MATERIAL_COLOUR["wood"] if ("wood" in feats or fam == "modern") else colours["accent"]
                while k < x + width - 0.1:
                    boxes.append(_box("fin", k, k + 0.3, fy - 1.2, fy, z0 + 0.3, z1, fin_col,
                                      "wood" if fin_col == _MATERIAL_COLOUR["wood"] else "metal"))
                    k += 0.8
            else:
                boxes.append(_box("jaali", x, x + width, fy - 0.5, fy, z0 + 0.6, z1 - 0.3,
                                  _mix(colours["accent"], "#FFFFFF", 0.25), "jaali"))
        elif c == "soffit":
            n = 0
            for s in m["slabs"]:
                if s["level"] == 1 and s["x1"] - s["x0"] >= 4.0:
                    boxes.append(_box("soffit", s["x0"] - 0.4, s["x1"] + 0.4, s["y"] - 0.9, s["y"] + 0.3,
                                      s["z"] - H["slab"] - 1.0, s["z"] - H["slab"] - 0.25,
                                      _MATERIAL_COLOUR["wood"] if soffit_mat == "wood" else colours["frame"], soffit_mat))
                    n += 1
            if not n:
                skipped.append("soffit: no projecting first-floor slab on this front")
        elif c == "pergola":
            roof_fl = next((f for f in layout.get("floors", []) or [] if int(f.get("level", 0)) >= storeys), None)
            terr = [r for r in (roof_fl or {}).get("rooms", []) or [] if "TERRACE" in str(r.get("name", "")).upper()]
            if not terr:
                skipped.append("pergola: no open roof terrace on this plan")
                continue
            r0 = min(terr, key=lambda r: float(r["y_ft"]))
            a, b_, c2, d = _rect(r0)
            depth = min(8.0, d - b_)
            z0, z1 = roof_z, roof_z + 8.5
            col = _MATERIAL_COLOUR["wood"] if soffit_mat == "wood" else colours["frame"]
            for px in (a + 0.3, c2 - 0.9):
                boxes.append(_box("pergola_post", px, px + 0.6, b_ + 0.3, b_ + 0.9, z0, z1, colours["frame"]))
            boxes.append(_box("pergola_beam", a + 0.3, c2 - 0.3, b_ + 0.3, b_ + 0.9, z1 - 0.7, z1, col, soffit_mat))
            k = b_ + 1.5
            while k < b_ + depth:
                boxes.append(_box("pergola_slat", a + 0.3, c2 - 0.3, k, k + 0.35, z1 - 0.5, z1 - 0.2, col, soffit_mat))
                k += 1.2
        elif c == "feature_wall":
            width = 4.5 if pclass != "narrow" else 3.5
            x = free_strip(width, [bx1 - width / 2 - 0.5, bx0 + width / 2 + 0.5], need_levels=1)
            if x is None:
                x = free_strip(3.0, [bx1 - 2.0, bx0 + 2.0], need_levels=1)
            if x is not None and not covered_faces(x, x + width):
                x = None         # that strip is only open air beside the porch of a single-storey house: no wall to clad
            if x is None and any(f in feats for f in ("wood_cladding", "stone", "marble")):
                # asked for in words: clad the widest wall face around its windows (pieces tile the wall minus openings)
                tgt = max(up or gf, key=lambda f: f["x1"] - f["x0"])
                holes = [(o["x0"] - 0.25, o["x1"] + 0.25, o["z0"] - 0.25, o["z1"] + 0.25) for o in openings
                         if o["level"] == tgt["level"] and o["x0"] < tgt["x1"] and o["x1"] > tgt["x0"]]
                for (a, b2, z0_, z1_) in _wall_minus_holes(tgt["x0"], tgt["x1"], tgt["z0"], tgt["z1"], holes):
                    boxes.append(_box("cladding", a, b2, tgt["y"] - 0.2, tgt["y"], z0_, z1_,
                                      _MATERIAL_COLOUR[cladding_mat], cladding_mat))
                reasons.append(f"{cladding_mat} cladding asked: the {'upper' if tgt['level'] else 'ground'}-floor "
                               "front wall is clad around its windows")
                continue
            if x is None:
                skipped.append("feature wall: no blank wall strip without windows")
                continue
            fs = covered_faces(x, x + width)
            fy = min(f["y"] for f in fs)
            ztop = max(f["z1"] for f in fs) + (H["parapet"] if any(f["level"] >= 1 for f in fs) else 0.6)
            holes = [(o["x0"] - 0.2, o["x1"] + 0.2, o["z0"] - 0.2, o["z1"] + 0.2) for o in openings
                     if o["x0"] < x + width and o["x1"] > x]          # never across a window or a door
            for (a, b2, z0_, z1_) in _wall_minus_holes(x, x + width, H["plinth"], ztop, holes):
                boxes.append(_box("cladding", a, b2, fy - 0.35, fy, z0_, z1_, _MATERIAL_COLOUR[cladding_mat], cladding_mat))
        elif c == "pilasters" and faces:
            n_pil = 0
            for px in (bx0, bx1 - 1.2):      # on the wall that is nearest the street at each end of the house
                fs = covered_faces(px, px + 1.2)
                if not fs:
                    continue
                fy = min(f["y"] for f in fs)
                front_fs = [f for f in fs if abs(f["y"] - fy) < 0.3]
                boxes.append(_box("pilaster", px, px + 1.2, fy - 0.45, fy, min(f["z0"] for f in front_fs) - 0.0,
                                  max(f["z1"] for f in front_fs),
                                  "#E9DFCB" if fam == "spanish" else _mix(colours["coping"], "#FFFFFF", 0.2)))
                n_pil += 1
            if not n_pil:
                skipped.append("pilasters: no wall at the corners of the front")
        elif c == "tiled_roof":
            tops = [f for f in faces if f["level"] == storeys - 1 and not f["roof_block"]]
            if not tops:
                continue
            tx0, tx1 = min(f["x0"] for f in tops), max(f["x1"] for f in tops)
            ty0 = min(f["y"] for f in tops)
            encl = [_rect(r) for fl in layout.get("floors", []) or [] if int(fl.get("level", 0)) == storeys - 1
                    for r in fl.get("rooms", []) or [] if str(r.get("category", "")).lower() not in
                    ("outdoor", "lawn", "open", "void", "ots", "terrace", "balcony", "porch", "passage")]
            ty1 = max(r[3] for r in encl) if encl else ty0 + 20.0
            # Pakistani Spanish / classical houses keep a flat, usable roof with a sloping clay-tile EAVE
            # around the top floor's rooms (what the elevation draws), not a hip roof over the whole house:
            # the old "hip as 5 stepped boxes" over the bounding box read as a stack of slabs in 3D.
            # One strip along every outside edge of the enclosed top-floor rooms; two courses, outer lower.
            try:
                from shapely.geometry import box as _sb, Point as _Pt
                from shapely.ops import unary_union as _uu
                body = _uu([_sb(*r[:4]) for r in encl]).buffer(0.3, join_style=2).buffer(-0.3, join_style=2)
            except Exception:
                body = None
            if body is None or body.is_empty:
                continue
            depth = 2.0
            for g in (getattr(body, "geoms", None) or [body]):
                cs = list(g.exterior.coords)
                for (x0_, y0_), (x1_, y1_) in zip(cs, cs[1:]):
                    if abs(x1_ - x0_) < 0.5 and abs(y1_ - y0_) < 0.5:
                        continue
                    horiz = abs(y1_ - y0_) < 0.05
                    mx, my = (x0_ + x1_) / 2, (y0_ + y1_) / 2
                    # outward = the side of the edge that is not inside the rooms
                    sgn = 1.0 if not g.contains(_Pt(mx + (0 if horiz else 0.5), my + (0.5 if horiz else 0))) else -1.0
                    for i, (out, z0, z1) in enumerate(((0.9, roof_z - 0.2, roof_z + 0.45),
                                                       (-0.2, roof_z + 0.45, roof_z + 1.0))):
                        col = _mix(colours["tile"], "#3B1A0A" if i else "#FFFFFF", 0.08)
                        w_ = depth if i == 0 else depth * 0.55
                        if horiz:
                            ya, yb = sorted((my + sgn * out, my + sgn * (out - w_)))
                            boxes.append(_box("roof_tiles", min(x0_, x1_) - 0.9, max(x0_, x1_) + 0.9, ya, yb,
                                              z0, z1, col, "clay_tile"))
                        else:
                            xa, xb = sorted((mx + sgn * out, mx + sgn * (out - w_)))
                            boxes.append(_box("roof_tiles", xa, xb, min(y0_, y1_) - 0.9, max(y0_, y1_) + 0.9,
                                              z0, z1, col, "clay_tile"))
        elif c == "lights":
            door = next((o for o in openings if o["kind"] == "main_door" and o["level"] == 0 and not o.get("slant")), None)
            if door:
                for lx in (door["x0"] - 0.8, door["x1"] + 0.5):
                    boxes.append(_box("light", lx, lx + 0.3, door["y"] - 0.4, door["y"], door["z1"] - 0.9,
                                      door["z1"] - 0.3, "#FCD34D", "light"))

    # ---- boundary wall, gates, wicket gate, pillars ---------------------------------------------------------
    gates = [{"kind": "car", "x0": round(p["x0"] + 0.6, 2), "x1": round(p["x1"] - 0.6, 2), "h": BOUNDARY_H + 0.6,
              "type": gate_type} for p in m["porches"] if p["level"] == 0 and p["x1"] - p["x0"] > 4.0]
    door = next((o for o in openings if o["kind"] == "main_door" and o["level"] == 0), None)
    notes: List[str] = []
    if fv.wicket_gate:
        taken = [(g["x0"] - PILLAR_W, g["x1"] + PILLAR_W) for g in gates]

        def free(a, b):
            return a >= 0.6 and b <= W - 0.6 and all(b <= t0 or a >= t1 for t0, t1 in taken)

        cands = []
        if door is not None:
            cx = (door["x0"] + door["x1"]) / 2.0
            cands.append((cx - WICKET_W / 2, cx + WICKET_W / 2))
        for g in gates:
            cands += [(g["x1"] + 2 * PILLAR_W, g["x1"] + 2 * PILLAR_W + WICKET_W),
                      (g["x0"] - 2 * PILLAR_W - WICKET_W, g["x0"] - 2 * PILLAR_W)]
        if not gates:
            cands.append((W / 2 - WICKET_W / 2, W / 2 + WICKET_W / 2))
        wk = next(((a, b) for a, b in cands if free(a, b)), None)
        if wk:
            gates.append({"kind": "wicket", "x0": round(wk[0], 2), "x1": round(wk[1], 2), "h": BOUNDARY_H + 0.9,
                          "type": gate_type})
        else:
            notes.append("No room for a separate wicket gate on this frontage; people enter through the car gate.")
    gates.sort(key=lambda g: g["x0"])
    # an irregular plot meets the road only along its own front edge (a tapered plot's 30 ft, not the 40 ft
    # rectangle around it): the street wall runs there only
    _poly = (((layout.get("site_context") or {}).get("shape") or {}).get("polygon")) or None
    _fx = [float(x) for x, y in (_poly or []) if abs(float(y)) < 0.6]
    fx0, fx1 = (min(_fx), max(_fx)) if len(_fx) >= 2 else (0.0, W)
    segments, prev = [], fx0
    pillars = []
    for g in gates:
        if g["x0"] - PILLAR_W - prev > 0.2:
            segments.append([round(prev, 2), round(g["x0"] - PILLAR_W, 2)])
        ph = g["h"] + 0.4
        pillars += [{"x0": round(g["x0"] - PILLAR_W, 2), "x1": round(g["x0"], 2), "h": ph},
                    {"x0": round(g["x1"], 2), "x1": round(g["x1"] + PILLAR_W, 2), "h": ph}]
        prev = g["x1"] + PILLAR_W
    if fx1 - prev > 0.2:
        segments.append([round(prev, 2), round(fx1, 2)])
    if "decor_boundary" in comp:
        for a, b in segments:
            k = a + 0.8
            while k + 2.4 <= b - 0.6:
                boxes.append(_box("boundary_panel", k, k + 2.4, -0.05, 0.0, 1.0, BOUNDARY_H - 0.8,
                                  _mix(colours["ground"], "#000000", 0.08), "plaster"))
                k += 3.4
    if "lights" in comp:
        for p in pillars:
            boxes.append(_box("light", p["x0"] + 0.3, p["x1"] - 0.3, 0.1, 0.5, p["h"], p["h"] + 0.5, "#FCD34D", "light"))

    # ---- planting: trees in the plan's front lawns, hedges behind the wall, paving aprons ---------------------
    land = fv.landscaping
    lawns = []
    fl0 = next((f for f in layout.get("floors", []) or [] if int(f.get("level", 0)) == 0), None)
    for r in (fl0 or {}).get("rooms", []) or []:
        nm = str(r.get("name", "")).upper()
        if any(k in nm for k in ("LAWN", "GARDEN", "GREEN")) and "REAR" not in nm:
            a, b_, c2, d = _rect(r)
            if _poly:
                # the lawn as it lies inside the plot
                try:
                    from shapely.geometry import Polygon as _P, box as _b
                    g_ = _P(_poly).intersection(_b(a, b_, c2, d))
                    if g_.is_empty or g_.area < 6.0:
                        continue
                    a, b_, c2, d = g_.bounds
                    g_ = g_.buffer(-1.5)
                    if g_.is_empty:
                        continue
                    a, b_, c2, d = g_.bounds[0] - 1.5, g_.bounds[1] - 1.5, g_.bounds[2] + 1.5, g_.bounds[3] + 1.5
                except Exception:
                    pass
            if c2 - a >= 3.0:
                lawns.append((a, b_, c2, d))
    trees = []
    spots = [((a + c2) / 2.0, (b_ + d) / 2.0, c2 - a) for a, b_, c2, d in lawns]
    if not spots:
        spots = [((a + b) / 2.0, 1.8, b - a) for a, b in sorted(segments, key=lambda s: s[0] - s[1]) if b - a >= 3.0]
    for (cx, cy, wd) in spots[:max(0, land.trees)]:
        trees.append({"x": round(cx, 2), "y": round(cy, 2), "r": round(max(1.6, min(3.2, wd * 0.42)), 2), "trunk_h": 6.5})
    if land.trees and not spots:
        notes.append("No front lawn or free wall run for a tree on this frontage.")
    hedges = [{"x0": a + 0.3, "x1": b - 0.3, "y0": 0.8, "y1": 2.0, "h": BOUNDARY_H + 1.0} for a, b in segments
              if land.hedge and b - a > 1.5]
    planters = []
    if land.planters or "planters" in comp:
        planters = [{"x": round((p["x0"] + p["x1"]) / 2, 2), "z": p["h"] + 0.3} for p in pillars]
    paving = [{"x0": g["x0"] - PILLAR_W, "x1": g["x1"] + PILLAR_W, "y0": -3.0, "y1": 0.0,
               "kind": ("stone" if g["kind"] == "wicket" and land.paving == "pavers" else land.paving)} for g in gates]

    # balcony
    terraces = [p for p in m["parapets"] if p["kind"] == "terrace"]
    if fv.balcony == "recessed" and not terraces:
        notes.append("This plan has no first-floor front terrace, so the recessed balcony option does not apply.")

    commercial = str(layout.get("building_use") or "") in ("commercial", "plaza", "school", "restaurant")
    if commercial:
        # commercial frontage: open to the parking (no boundary wall or gates at the front), no house pergola,
        # glazed shop / hall fronts on the ground floor
        segments, gates, pillars, hedges, planters = [], [], [], [], []
        boxes = [b for b in boxes if b["kind"] not in ("pergola", "pergola_post", "planter", "jaali_screen")]
        gf = next((f for f in layout.get("floors", []) if int(f.get("level", 0)) == 0), {"rooms": []})
        fronts = [r for r in gf.get("rooms", []) if r.get("type") in ("shop", "dining_hall", "reception", "lobby",
                                                                       "classroom", "principal", "admin_office")]
        y_face = min((float(r["y_ft"]) for r in fronts), default=None)
        if y_face is not None:
            for r in fronts:
                if abs(float(r["y_ft"]) - y_face) > 0.1:
                    continue
                x0, x1 = float(r["x_ft"]) + 0.6, float(r["x_ft"]) + float(r["w_ft"]) - 0.6
                if x1 - x0 < 2.0:
                    continue
                top = H["plinth"] + (9.0 if r.get("type") in ("shop", "dining_hall", "lobby", "reception") else 7.0)
                boxes.append(_box("glass_slot", x0, x1, y_face - 0.2, y_face, H["plinth"] + (0.2 if r.get("type") in
                                  ("shop", "dining_hall", "lobby", "reception") else 3.0), top, "#8FB8C9", "glass"))
                boxes.append(_box("frame", x0 - 0.25, x1 + 0.25, y_face - 0.45, y_face, top, top + 0.6,
                                  colours.get("frame", "#1E293B")))
        reasons.append("commercial building: open frontage to the parking, glazed fronts on the ground floor")
    spec = {
        "version": 1, "recipe_key": recipe_key, "style_name": rec.name, "family": fam, "variation": fv.to_dict(),
        "plot_width_ft": W, "plot_class": pclass, "storeys": storeys, "brief_features": feats,
        "colours": colours, "composition": comp, "reasons": reasons, "skipped": skipped, "notes": notes,
        "boundary": {"h": BOUNDARY_H, "t": 0.75, "y": 0.0, "segments": segments, "gates": gates, "pillars": pillars,
                     "gate_label": GATE_TYPES.get(gate_type, gate_type)},
        "trees": trees, "hedges": hedges, "planters": planters, "paving": paving, "boxes": boxes,
        "recessed_balcony": [dict(x0=p["x0"], x1=p["x1"], y=p["y"], z0=p["z0"], z1=p["z0"] + H["ftf"],
                                  y_back=_terrace_back(layout, p)) for p in terraces] if fv.balcony == "recessed" else [],
        "heights": {"roof_z": roof_z, "top_z": top_z, "plinth": H["plinth"], "ftf": H["ftf"]},
    }
    if not commercial and not plain:       # "minimal" is the name of a style too: picking it must not switch the style off
        from generation.facade_detail import detail, feature_text
        spec["boxes"] = detail(layout, spec, m, _box, _wall_minus_holes)
        spec["facade_material"] = "plaster" if fam in ("classical", "spanish") and "georgian" not in recipe_key else None
        spec["signature"] = feature_text(spec)
    if not commercial:
        spec["boxes"] = spec["boxes"] + _link_road_face(layout, recipe_key, variation, balcony, brief, style)
    return spec


# elements of a composed front that can stand on the link-road wall of a corner house (plain boxes on a wall face)
_SIDE_KINDS = {"frame", "cladding", "fin", "jaali", "moulding", "light", "window_box", "soffit", "quoin", "dentil",
               "pilaster", "entablature", "shutter", "grille", "beam", "tile_band", "coping_band"}


def _link_road_face(layout, recipe_key, variation, balcony, brief, style) -> List[Dict[str, Any]]:
    """A corner house has two fronts: the wall on the link road is composed by the same rules as the street front, from its
    own windows, and turned back into plan coordinates. Every box carries side='left' / 'right'."""
    from generation.plan_elevation import corner_link_side, rotate_layout_to_side
    side = corner_link_side(layout)
    if side not in ("left", "right"):
        return []
    W, L = float(layout["plot_width_ft"]), float(layout["plot_length_ft"])
    rot = rotate_layout_to_side(layout, side)
    rot.pop("site_context", None)                        # the turned house has one front: no second turn
    try:
        turned = compose(rot, recipe_key, variation, balcony, brief=brief, style=style)
    except Exception as e:
        print(f"[front_compose] link-road face left plain: {e}")
        return []
    out = []
    for b in turned["boxes"]:
        if b["kind"] not in _SIDE_KINDS or b["y0"] < 1.0:
            continue
        if b["kind"] == "frame" and b["x1"] - b["x0"] < 4.5 and b["z1"] - b["z0"] < 1.0:
            continue                                     # the head of a glass slot, which this face does not get
        x0, x1, y0, y1 = (b["y0"], b["y1"], L - b["x1"], L - b["x0"]) if side == "left" else (W - b["y1"], W - b["y0"], b["x0"], b["x1"])
        out.append(dict(b, x0=round(x0, 3), x1=round(x1, 3), y0=round(y0, 3), y1=round(y1, 3), side=side))
    return out


def _terrace_back(layout: Dict[str, Any], p: Dict[str, Any]) -> float:
    """Depth of the plan's terrace behind a front railing (the recessed balcony's roof slab covers it)."""
    from generation.plan_elevation import _rect
    best = p["y"] + 4.0
    for fl in layout.get("floors", []) or []:
        for r in fl.get("rooms", []) or []:
            if str(r.get("category", "")).lower() in ("outdoor", "terrace", "balcony") and "OPEN" not in str(r.get("name", "")).upper():
                a, b, c, d = _rect(r)
                if abs(b - p["y"]) < 0.6 and a < p["x1"] - 0.5 and c > p["x0"] + 0.5:
                    best = max(best, d) if best == p["y"] + 4.0 else min(best, d)
    return round(best, 2)


def summary(spec: Dict[str, Any]) -> Dict[str, Any]:
    """What the user sees: style, variation, why, gate, colours, features."""
    v = spec["variation"]
    nice = {"box_frame": "box frame around the upper floor", "frame_bay": "frame around the balcony bay",
            "vertical_slot": "full-height glass slot", "fins": "vertical fins", "jaali_screen": "jaali screen",
            "soffit": "deep soffit under the first-floor slab", "pergola": "roof-terrace pergola",
            "feature_wall": "full-height feature wall", "pilasters": "corner pilasters", "tiled_roof": "hip tiled roof",
            "decor_boundary": "decorated boundary wall panels", "lights": "wall lights", "planters": "planters"}
    present = {b["kind"] for b in spec["boxes"]}
    kind_of = {"box_frame": "frame", "frame_bay": "frame", "vertical_slot": "glass_slot", "fins": "fin",
               "jaali_screen": "jaali", "soffit": "soffit", "pergola": "pergola_beam", "feature_wall": "cladding",
               "pilasters": "pilaster", "tiled_roof": "roof_tiles", "decor_boundary": "boundary_panel", "lights": "light"}
    feats = [nice[c] for c in spec["composition"] if c in nice and (kind_of.get(c) in present or c == "planters")]
    return {"style": spec["style_name"], "recipe_key": spec["recipe_key"], "variation": v["id"],
            "signature": spec.get("signature"),
            "variation_label": v["label"], "gate": spec["boundary"]["gate_label"],
            "wicket_gate": any(g["kind"] == "wicket" for g in spec["boundary"]["gates"]),
            "colours": spec["colours"], "features": feats, "why": spec["reasons"], "not_possible": spec["skipped"],
            "notes": spec["notes"], "trees": len(spec["trees"])}


def consistency(layout: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
    """Plan <-> elevation <-> 3D check: builds the elevation model, the 3D massing (static views) and the walkthrough
    scene from the plan + this spec and compares what each one contains."""
    from generation.plan_elevation import build_front_view
    from generation.massing_render import build_massing
    from generation.scene3d import build_scene
    checks: List[Dict[str, Any]] = []

    def chk(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    ev = build_front_view(layout)
    ms = build_massing(layout, front=spec)
    sc = build_scene(layout, spec["recipe_key"], front=spec)
    plan_storeys = int(layout.get("storeys") or 0) or ev["storeys"]
    chk("storeys", plan_storeys == ev["storeys"] == ms["storeys"] == sc["storeys"],
        f"plan {plan_storeys}, elevation {ev['storeys']}, 3D {ms['storeys']}, walkthrough {sc['storeys']}")
    house = [s for s in ms["solids"] if s["role"] in ("wall", "mumty", "parapet", "cap")]
    h3d = max((s["z1"] for s in house), default=0.0)
    chk("building height", abs(h3d - ev["top_z"]) <= 1.0,
        f"elevation {ev['top_z']:.1f} ft, 3D {h3d:.1f} ft (house only, without trees or pergola)")
    plan_ids = {str(o.get("id")) for fl in layout.get("floors", []) or []
                for o in (fl.get("windows", []) or []) + (fl.get("doors", []) or [])}
    elev_ids = {str(o["id"]) for o in ev["openings"]}
    scene_ids = {str(o.get("id")) for o in sc["openings"]}
    missing_plan = sorted(elev_ids - plan_ids)
    missing_scene = sorted(elev_ids - scene_ids)
    chk("street-facing doors and windows", not missing_plan and not missing_scene,
        f"{len(elev_ids)} openings on the front, all from the plan and all in the walkthrough"
        if not missing_plan and not missing_scene else f"not in plan: {missing_plan}; not in walkthrough: {missing_scene}")
    sg = sorted((round(g["x0"], 1), round(g["x1"], 1)) for g in spec["boundary"]["gates"])
    mg = sorted({(round(s["x0"], 1), round(s["x1"], 1)) for s in ms["solids"] if s["role"] == "gate"
                 and s["z0"] <= 0.25})          # bottom rail (barred gates) or the full panel (solid gates)
    scg = sorted((round(g["x0"], 1), round(g["x1"], 1)) for g in (sc.get("front") or {}).get("gates", []))
    chk("gates (car + wicket)", sg == mg == scg, f"elevation {sg}, 3D {mg}, walkthrough {scg}")
    walls0 = {s.get("color") for s in ms["solids"] if s["role"] == "wall" and int(s.get("level", 0)) == 0}
    chk("wall colours", spec["colours"]["ground"] in walls0 and sc["palette"]["wall_base"] == spec["colours"]["ground"]
        and sc["palette"]["wall_upper"] == spec["colours"]["upper"],
        f"ground {spec['colours']['ground']}, upper {spec['colours']['upper']}, accent {spec['colours']['accent']}")
    # roof tiles are laid by the massing and the viewer as one sloped eave round the roof, not box by box
    kinds = sorted(b["kind"] for b in spec["boxes"] if b["kind"] != "roof_tiles" and not b.get("side"))
    mk = sorted(s["spec_kind"] for s in ms["solids"] if s.get("spec_kind"))
    sk = sorted(b["kind"] for b in (sc.get("front") or {}).get("boxes", []) if b["kind"] in set(kinds))
    chk("facade elements", kinds == mk == sk, f"{len(kinds)} elements ({', '.join(sorted(set(kinds))) or 'none'}) "
        f"in elevation, 3D and walkthrough" if kinds == mk == sk else f"elevation {kinds}, 3D {mk}, walkthrough {sk}")
    chk("trees", len(spec["trees"]) == len((sc.get("front") or {}).get("trees", []))
        == len([s for s in ms["solids"] if s["role"] == "tree_trunk"]), f"{len(spec['trees'])} in every view")
    chk("style", (sc.get("front") or {}).get("recipe_key") == spec["recipe_key"],
        f"{spec['style_name']} {spec['variation']['id']} everywhere")
    return {"passed": all(c["ok"] for c in checks), "checks": checks}
