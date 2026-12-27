"""
generation/site_planner.py - where the house sits on the plot.

Reads the client's site instructions from the brief (their own setbacks, house size, position on the plot,
front / rear lawn) and turns them into the buildable rectangle the programme solver fills.

* A client setback is accepted when it is >= the bylaw minimum (10 ft asked where the rule says 5 ft = fine).
  Below the minimum it is a conflict: the client is asked, with the bylaw minimum as the offered option.
* Instructions that contradict each other (a 1 Marla front lawn but a 10 ft front setback; a 10 Marla house
  that does not fit inside the setbacks) are never silently dropped: they come back as questions, each
  with options this module has worked out (and the caller re-checks by designing them).
* Anything site-related the parser could not read is listed under not_understood, so the requirement
  report can say so instead of passing.

All numbers here are geometry of the client's own words plus the bylaw minimums from the rule layer.
"""

from __future__ import annotations

import copy
import math
import re
from typing import Any, Dict, List, Optional, Tuple

MARLA_SQFT = 225.0
MAX_HOUSE_DEPTH = 54.5      # deepest front+middle+rear band stack the programme solver builds (ft)
MIN_HOUSE_DEPTH = 24.0      # a 20x34 (3 Marla) plot with 5 ft front + 5 ft rear setback leaves 24 ft: must pass
MIN_HOUSE_W = 18.0         # a 5 marla corner plot (25 ft - 5 ft open along the link road) leaves 20 ft: must pass
FOOTPRINT_TOL = 0.10        # a house within 10 % of the asked size counts as that size

_NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
         "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "half": 0.5}
_NUM = r"(\d+(?:\.\d+)?|" + "|".join(_NUMW) + r")"


# "leave 15 ft front, 10 ft both sides" / "front 15 ft and sides 10 ft" say setbacks without the word
_OPEN_SPACE = re.compile(r"\b(?:leave|leaving|keep|keeping|left\s+open|open\s+space|gap|space|empty|khali|chh?or\w*|jagah)\b")
_FRONT_AND_SIDE = re.compile(r"\bfront\s*(?:side\s*)?(?:is\s*|of\s*|:\s*)?" + _NUM + r"\s*ft\b(?!\s*(?:x|wide|road|lawn)).{0,30}\bsides?\b|"
                             + _NUM + r"\s*ft\s*(?:on\s*|at\s*|in\s*)?(?:the\s*)?front\b(?!\s*(?:lawn|garden|road)).{0,30}\bsides?\b")
_PLOT_SIDES = re.compile(r"irregular|uneven|triang|taper|trapez|l[\s\-]?shaped?\s*plot|\bdiagonal\b|\bplot\s*(?:is\s*)?(?:with\s*)?front\b|\bfront\b.{0,60}\bleft\b.{0,30}\bright\b.{0,30}\bplot")


def _n(tok: str) -> float:
    tok = tok.strip().lower()
    return float(_NUMW[tok]) if tok in _NUMW else float(tok)


def _norm(brief: str) -> str:
    t = " " + (brief or "").lower().replace("’", "'") + " "
    t = re.sub(r"set[\s\-]*backs?", "setback", t)
    t = re.sub(r"\bcent(er|re)d?\b|\bmiddle\b|\bmid\b", "centre", t)
    t = re.sub(r"\bfeet\b|\bfoot\b|\bft\.?\b|'", " ft ", t)
    t = re.sub(r"\bsq\.?\s*ft\b|\bsquare\s*f(ee|oo)t\b|\bsft\b", " sqft ", t)
    t = re.sub(r"\s+", " ", t)
    return t


def _area_sqft(num: str, unit: str) -> float:
    unit = unit.lower()
    v = _n(num)
    if unit.startswith("kanal"):
        return v * 20 * MARLA_SQFT
    if unit.startswith("marla"):
        return v * MARLA_SQFT
    return v


def parse_site_constraints(brief: str, plot_w: float = 0.0, plot_l: float = 0.0) -> Dict[str, Any]:
    """Client's own site instructions. Empty dict values mean 'not said' (bylaw / solver defaults apply)."""
    # the lengths of an uneven plot's own sides ("front 35 ft, back 42 ft, left 65 ft ...") are not open spaces
    t = _norm(re.sub(r"(?:irregular|uneven)\s+plot\s+with\s+front[^.;]*?right\s*(?:side\s*)?\d+(?:\.\d+)?\s*(?:ft|feet)?", "irregular plot", brief or "", flags=re.I))
    c: Dict[str, Any] = {"setbacks": {}, "footprint_sqft": None, "placement": None, "front_lawn_ft": None,
                         "rear_lawn_ft": None, "understood": [], "not_understood": []}
    sb = c["setbacks"]
    plot_area = (plot_w or 0) * (plot_l or 0)

    # ---- setbacks ---------------------------------------------------------------------------
    all_pat = [r"setback\s*(?:is|of|=|:)?\s*" + _NUM + r"\s*ft\s*(?:in|on|at|from|to)?\s*(?:all|every|each)\s*(?:the\s*)?sides?",
               _NUM + r"\s*ft\s*setback\s*(?:in|on|at|from)?\s*(?:all|every|each)\s*(?:the\s*)?sides?",
               r"setback\s*(?:in|on|at|from)?\s*(?:all|every|each)\s*(?:the\s*)?sides?\s*(?:is|of|=|:)?\s*" + _NUM,
               r"setback\s*(?:is|of|=|:)?\s*" + _NUM + r"\s*ft\s*all\s*(?:a)?round",
               r"(?:all|every|each)\s*sides?\s*setback\s*(?:is|of|=|:)?\s*" + _NUM]
    for p in all_pat:
        mm = re.search(p, t)
        if mm:
            v = _n(mm.group(1))
            sb.update(front=v, rear=v, left=v, right=v)
            c["understood"].append(f"setback {v:g} ft on all sides")
            break
    for side, words in (("front", "front"), ("rear", "rear|back"), ("left", "left(?:\\s*side)?"),
                        ("right", "right(?:\\s*side)?"), ("sides", "sides?")):
        mm = re.search(r"\b(?:" + words + r")\s*setback\s*(?:is|of|=|:)?\s*" + _NUM, t) or \
            re.search(_NUM + r"\s*ft\s*(?:" + words + r")\s*setback", t)
        if mm:
            v = _n(mm.group(1))
            if side == "sides":
                if "left" not in sb or not any("all sides" in u for u in c["understood"]):
                    sb.update(left=v, right=v)
                    c["understood"].append(f"side setbacks {v:g} ft")
            else:
                sb[side] = v
                c["understood"].append(f"{side} setback {v:g} ft")
    # "setback front 15 ft and sides 10 ft", "15 ft front and 10 ft sides setback": every side named with a figure in a
    # sentence about setbacks
    for sent in re.split(r"[;\n]|\.(?!\d)", t):
        open_words = "setback" not in sent
        if open_words:                     # "drawing room 15 ft front side" is a room, not an open space
            sent = ",".join(p_ for p_ in sent.split(",") if not re.search(r"room|lounge|kitchen|porch|bath|store|balcon|terrace|road|street|lawn\s*" + _NUM, p_))
        if open_words and not _OPEN_SPACE.search(sent) and not _FRONT_AND_SIDE.search(sent):
            continue
        if open_words and _PLOT_SIDES.search(sent):
            continue                       # these figures are the edges of the plot itself
        side_w = r"\b(front|rear|back|left|right|both\s*sides?|sides?)\b"
        hits = [(m_.start(), m_.group(1), m_.group(2)) for m_ in re.finditer(
            side_w + r"\s*(?:side\s*)?(?:setback\s*)?(?:is|of|=|:|to|should be|par|pe|se)?\s*" + _NUM + r"\s*ft(?!\s*(?:wide|road|deep|lawn|x))", sent)]
        hits += [(m_.start(), m_.group(2), m_.group(1)) for m_ in re.finditer(
            _NUM + r"\s*ft\s*(?:setback\s*)?(?:on|at|in|from|for|to)?\s*(?:the\s*)?" + side_w + r"(?!\s*(?:lawn|garden|road|yard|\d))", sent)]
        if open_words and any(_n(num) > (0.4 * plot_l if plot_l and "side" not in word else 0.4 * plot_w if plot_w else 30.0) for _, word, num in hits):
            continue                       # "front 35 ft, side 65 ft" are the plot's own sizes
        for _, word, num in sorted(hits):
            v = _n(num)
            keys = ("left", "right") if "side" in word else ("rear",) if word in ("rear", "back") else (word,)
            if any(k in sb for k in keys):
                continue
            for k in keys:
                sb[k] = v
            c["understood"].append(f"{'side setbacks' if len(keys) == 2 else keys[0] + ' setback'} {v:g} ft")
    if not sb:
        mm = re.search(r"setback\s*(?:is|of|=|:|to)?\s*" + _NUM + r"\s*ft", t) or re.search(_NUM + r"\s*ft\s*setback", t)
        if mm and plot_w and plot_w - 2 * _n(mm.group(1)) < 26.0:
            # 12 ft kept open on every side of a 35 ft plot would leave no house: people mean the front
            sb["front"] = _n(mm.group(1))
            c["understood"].append(f"front setback {sb['front']:g} ft (one figure given, read as the front)")
        elif mm:
            v = _n(mm.group(1))
            sb.update(front=v, rear=v, left=v, right=v)
            c["understood"].append(f"setback {v:g} ft (read as all sides)")

    # ---- house size (only when it is not the plot itself) -------------------------------------
    fp = None
    pats = [r"(?:house|home|building|villa|bungalow|construction)\s*(?:size\s*)?(?:in|of|on|=|:|is|with|for)?\s*(?:a\s*|an\s*|about\s*|around\s*)?"
            + _NUM + r"\s*(marla|kanal|sqft)",
            _NUM + r"\s*(marla|kanal|sqft)\s*(?:house|home|building|villa|bungalow|covered)",
            r"covered\s*area\s*(?:of|is|=|:)?\s*" + _NUM + r"\s*(marla|kanal|sqft)"]
    for p in pats:
        mm = re.search(p, t)
        if mm:
            a = _area_sqft(mm.group(1), mm.group(2))
            if not plot_area or a < 0.9 * plot_area:
                fp = a
                c["understood"].append(f"house ground-floor size {a:,.0f} sq ft ({a / MARLA_SQFT:g} marla)")
            break
    c["footprint_sqft"] = fp

    # ---- position -----------------------------------------------------------------------------
    if re.search(r"centre\s*(?:of|in)\s*(?:the\s*)?plot|\bin\s*the\s*centre\b|\bcentre\b.{0,20}\bplot\b|\bplot\b.{0,12}\bcentre\b", t):
        c["placement"] = "centre"
        c["understood"].append("house in the centre of the plot")
    elif re.search(r"(?:at|to)\s*the\s*(?:back|rear)\s*(?:of|side of)\s*(?:the\s*)?plot", t):
        c["placement"] = "rear"
        c["understood"].append("house at the back of the plot")

    # ---- lawns --------------------------------------------------------------------------------
    for key, words in (("front_lawn_ft", "front\\s*(?:lawn|garden|yard)"), ("rear_lawn_ft", "(?:rear|back)\\s*(?:lawn|garden|yard)")):
        mm = re.search(words + r"\s*(?:is|of|=|:|size|area)?\s*(?:about\s*|around\s*)?" + _NUM + r"\s*(marla|kanal|sqft|ft)", t) or \
            re.search(_NUM + r"\s*(marla|kanal|sqft|ft)\s*(?:of\s*)?" + words, t)
        if mm and plot_w:
            unit = mm.group(2)
            if unit == "ft":
                d = _n(mm.group(1))
                c[key] = d
                c["understood"].append(f"{key[:-3].replace('_', ' ')} {d:g} ft deep")
            else:
                a = _area_sqft(mm.group(1), unit)
                d = round(a / plot_w, 2)
                c[key] = d
                c["understood"].append(f"{key[:-3].replace('_', ' ')} {a:,.0f} sq ft = {d:g} ft deep across the {plot_w:g} ft plot")
        elif re.search(words + r"[^.;,]{0,25}(?:remaining|rest|balance|left over|leftover)", t) or \
                re.search(r"(?:remaining|rest|balance|left\s*over|leftover)[^.;]{0,40}" + words, t):
            c["understood"].append(f"{key[:-3].replace('_', ' ')}: the remaining space")
    # a lawn / garden wished for without a size ("a small lawn in front", "garden at the back"): kept as a wish,
    # checked against the designed plan in the requirement report
    c["lawn_wish"] = []
    for side, pat in (("front", r"(?:front\s*(?:lawn|garden|yard)|(?:lawn|garden|greenery|grass)\s*(?:area\s*)?(?:in|at|on)\s*(?:the\s*)?front)"),
                      ("rear", r"(?:(?:rear|back)\s*(?:lawn|garden|yard)|(?:lawn|garden|greenery|grass)\s*(?:area\s*)?(?:in|at|on)\s*(?:the\s*)?(?:back|rear))")):
        sized = re.search(_NUM + r"\s*(?:marla|kanal|sqft|sq\s*ft|ft|feet)[^.;,]{0,15}(?:lawn|garden|yard)", t)
        negated = re.search(r"(?:\bno\b|\bwithout\b|don'?t\s+(?:want|need)|\bnot\b|\bnahi\b)[^.;,]{0,12}" + pat, t)
        if re.search(pat, t) and not negated and not c[f"{side}_lawn_ft"] and not sized:   # a size we could not read stays flagged
            c["lawn_wish"].append(side)
            c["understood"].append(f"a {side} lawn (no size given)")

    # ---- facing, corner plot, plot shape (generation.plot_context) -----------------------------
    from generation.plot_context import parse_plot_context
    c["plot_context"] = parse_plot_context(brief, plot_w, plot_l)
    c["understood"].extend(c["plot_context"]["understood"])

    # ---- site words we could not turn into numbers -----------------------------------------------
    for sent in re.split(r"[.;\n]| and also | and |, ", t):
        if re.search(r"setback|\blawn\b|\bcentre\b|covered area|\bfootprint\b", sent):
            got = any(k in sent for k in ("setback",) if sb) or ("lawn" in sent and (c["front_lawn_ft"] or c["rear_lawn_ft"] or c["lawn_wish"] or "remaining" in sent or "rest" in sent)) \
                or ("centre" in sent and c["placement"]) or (("covered" in sent or "footprint" in sent) and fp)
            if not got and sent.strip():
                c["not_understood"].append(sent.strip())
    return c


def merge_constraints(base: Dict[str, Any], patch: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    out = copy.deepcopy(base or {})
    for k, v in (patch or {}).items():
        if k == "setbacks":
            out.setdefault("setbacks", {}).update(v or {})
        else:
            out[k] = v
    return out


def _r(v: float) -> float:
    return round(v * 2) / 2.0


def _fmt_area(a: float) -> str:
    return f"{a:,.0f} sq ft ({a / MARLA_SQFT:.1f} marla)"


def plan_site(c: Dict[str, Any], plot_w: float, plot_l: float, bylaw: Dict[str, Any]) -> Dict[str, Any]:
    """bylaw: {front, rear, side, one_side(bool), authority}.  Returns
    {ok: True, x0, x1, y0, y1, passages, front_sb, rear_sb, notes} or {ok: False, questions: [...]}"""
    W, L = float(plot_w), float(plot_l)
    bf, br, bs = float(bylaw.get("front", 0)), float(bylaw.get("rear", 0)), float(bylaw.get("side", 0))
    one = bool(bylaw.get("one_side"))
    auth = bylaw.get("authority", "the bylaw")
    sb = dict((c or {}).get("setbacks") or {})
    questions: List[Dict[str, Any]] = []
    notes: List[str] = []

    # 1. client setbacks vs bylaw minimums ------------------------------------------------------
    for side, minimum in (("front", bf), ("rear", br)):
        if side in sb and sb[side] + 1e-6 < minimum:
            questions.append({
                "id": f"{side}_setback_below_bylaw",
                "question": f"You asked for a {sb[side]:g} ft {side} setback, but {auth} requires at least {minimum:g} ft. "
                            f"Shall I use {minimum:g} ft?",
                "options": [{"id": "bylaw", "label": f"Use the {auth} minimum: {minimum:g} ft {side} setback",
                             "patch": {"setbacks": {side: minimum}}}]})
    if "left" in sb or "right" in sb:
        l_, r_ = sb.get("left", 0.0), sb.get("right", 0.0)
        need_both = bs > 0 and not one
        bad = (need_both and min(l_, r_) + 1e-6 < bs) or (one and bs > 0 and max(l_, r_) + 1e-6 < bs)
        if bad:
            fix = {"left": max(l_, bs), "right": max(r_, bs)} if need_both else {"left": l_, "right": max(r_, bs)}
            if (c or {}).get("placement") == "centre":      # a centred house keeps equal sides
                eq = max(l_, r_, bs)
                fix = {"left": eq, "right": eq}
            questions.append({
                "id": "side_setback_below_bylaw",
                "question": f"Your side setbacks ({l_:g} / {r_:g} ft) are below the {auth} minimum of {bs:g} ft"
                            f"{' on each side' if need_both else ' on one side'}. Shall I use the minimum?",
                "options": [{"id": "bylaw", "label": f"Use {fix['left']:g} ft left / {fix['right']:g} ft right",
                             "patch": {"setbacks": fix}}]})

    front = max(sb.get("front", bf), bf)
    rear = max(sb.get("rear", br), br)
    if "left" in sb or "right" in sb:
        left, right = sb.get("left", 0.0), sb.get("right", 0.0)
        if bs > 0 and not one:
            left, right = max(left, bs), max(right, bs)
        elif bs > 0 and max(left, right) < bs:
            right = bs
        sides_given = True
    else:
        left, right = (0.0, bs) if one else (bs, bs)
        if (c or {}).get("placement") == "centre":     # centred: equal open strips on both sides
            left = right = max(bs, 3.0)
        sides_given = False
    for k, v, m in (("front", front, bf), ("rear", rear, br)):
        if k in sb and sb[k] > m:
            notes.append(f"{k} setback {sb[k]:g} ft (bylaw minimum {m:g} ft) - met, larger than required")
    if sides_given and bs > 0:
        notes.append(f"side setbacks {left:g} / {right:g} ft (bylaw minimum {bs:g} ft{' one side' if one else ''}) - met")

    # 2. front lawn vs front setback ----------------------------------------------------------------
    fl = (c or {}).get("front_lawn_ft")
    if fl:
        if fl + 0.25 < front:
            opts = [{"id": "keep_setback", "label": f"Keep the {front:g} ft front setback; the front lawn becomes "
                                                    f"{_fmt_area(front * W)}",
                     "patch": {"front_lawn_ft": front}}]
            if sb.get("front", bf) > bf + 1e-6 and fl + 1e-6 >= bf:
                opts.append({"id": "lawn_size", "label": f"Keep the lawn size: front setback {fl:g} ft "
                                                         f"({auth} minimum {bf:g} ft)",
                             "patch": {"setbacks": {"front": fl}}})
            questions.append({
                "id": "front_lawn_vs_setback",
                "question": f"A front lawn of {_fmt_area(fl * W)} is only {fl:g} ft deep across the {W:g} ft plot, but the "
                            f"front setback is {front:g} ft, so the open space in front of the house is at least "
                            f"{_fmt_area(front * W)}. Which one should I keep?",
                "options": opts})
            fl_eff = front
        else:
            fl_eff = fl
    else:
        fl_eff = None
    y_min = max(front, fl_eff or 0.0)
    rl = (c or {}).get("rear_lawn_ft")
    y_max = L - max(rear, rl or 0.0)

    # 3. house size and position ------------------------------------------------------------------
    env_w = W - left - right
    env_d = y_max - y_min
    if env_w < MIN_HOUSE_W or env_d < MIN_HOUSE_DEPTH:
        questions.append({"id": "envelope_too_small",
                          "question": f"With these setbacks and lawns only {env_w:g} x {env_d:g} ft is left for the house, "
                                      f"which is too small for a house. Shall I use the {auth} minimum setbacks?",
                          "options": [{"id": "bylaw", "label": "Use the bylaw minimum setbacks and no fixed lawn sizes",
                                       "patch": {"setbacks": {}, "front_lawn_ft": None, "rear_lawn_ft": None,
                                                 "_reset_setbacks": True}}]})
        return {"ok": False, "questions": questions}
    max_fp = env_w * min(env_d, MAX_HOUSE_DEPTH)
    A = (c or {}).get("footprint_sqft")
    if A and A > max_fp * (1 + FOOTPRINT_TOL) and sb and not questions and max_fp >= 0.6 * A:
        # his own setbacks come first: a "10 marla house" is then as large as they allow, and he is told
        notes.append(f"you asked for a {_fmt_area(A)} house; your setbacks leave {env_w:g} x {min(env_d, MAX_HOUSE_DEPTH):g} ft, so the "
                     f"ground floor is planned at up to {_fmt_area(max_fp)}")
        A = max_fp
    elif A and A > max_fp * (1 + FOOTPRINT_TOL):
        opts = [{"id": "keep_setbacks", "label": f"Keep your setbacks; the house becomes about {_fmt_area(max_fp)}",
                 "patch": {"footprint_sqft": round(max_fp)}}]
        # widen by bringing client side setbacks down towards the bylaw minimum
        if sides_given and env_w < W - (0 if one else 2 * bs) - (bs if one else 0):
            need_w = A / min(env_d, MAX_HOUSE_DEPTH)
            min_l = 0.0 if one else bs
            min_r = bs
            s_each = max((W - need_w) / 2.0, 0.0)
            if (c or {}).get("placement") == "centre":          # a centred house keeps equal sides
                min_l = min_r = bs
            nl, nr = math.ceil(max(s_each, min_l) * 2) / 2, math.ceil(max(s_each, min_r) * 2) / 2
            new_fp = (W - nl - nr) * min(env_d, MAX_HOUSE_DEPTH)
            if new_fp > max_fp * 1.03:
                opts.append({"id": "smaller_sides", "label": f"Side setbacks {nl:g} / {nr:g} ft ({auth} minimum {bs:g} ft): "
                                                             f"house about {_fmt_area(min(new_fp, A))}",
                             "patch": {"setbacks": {"left": nl, "right": nr}}})
        questions.append({
            "id": "house_too_big_for_setbacks",
            "question": f"A {_fmt_area(A)} house does not fit: after the setbacks the largest ground floor I can "
                        f"plan is about {_fmt_area(max_fp)} ({env_w:g} ft wide, at most {min(env_d, MAX_HOUSE_DEPTH):g} ft deep). "
                        f"What should I change?",
            "options": opts})
    if questions:
        return {"ok": False, "questions": questions}

    # house rectangle
    if A:
        A = min(A, max_fp)
        # not a narrow strip on a wide plot: about 1.7 times as deep as wide; the solver may ask for another width
        w = max(MIN_HOUSE_W + 6, A / MAX_HOUSE_DEPTH, float((c or {}).get("_house_w") or 0) or math.sqrt(A / 1.7))
        w = _r(min(env_w, w))
        d = _r(min(env_d, MAX_HOUSE_DEPTH, max(MIN_HOUSE_DEPTH, A / w)))
    else:
        w = min(env_w, _r(float((c or {}).get("_house_w") or env_w)))
        d = min(env_d, MAX_HOUSE_DEPTH) if (c or {}).get("placement") else env_d
    placement = (c or {}).get("placement")
    if placement == "centre" or (A and w < env_w - 0.25):
        x0 = (W - w) / 2.0
        x0 = min(max(x0, left), W - right - w)
    else:
        x0 = left
    x0 = _r(x0)
    x1 = x0 + w
    if W - x1 > 0.25:
        x1 = math.floor(x1 * 2 + 1e-6) / 2.0        # half feet, like every wall: the open strip starts exactly at the house
    if fl:
        y0 = y_min
    elif placement == "centre":
        y0 = min(max((L - d) / 2.0, y_min), y_max - d)
    elif placement == "rear":
        y0 = y_max - d
    else:
        y0 = y_min
    y0 = _r(y0)
    y1 = min(y_max, y0 + d) if A or placement else y_max
    passages = []
    if x0 > 0.25:
        passages.append((0.0, x0))
    if W - x1 > 0.25:
        passages.append((x1, W))
    if A:
        notes.append(f"house planned at about {w:g} x {min(d, y1 - y0):g} ft (asked {_fmt_area((c or {})['footprint_sqft'])})")
    if placement == "centre":
        notes.append(f"house centred: {x0:g} ft open on the left, {W - x1:g} ft on the right")
    return {"ok": True, "x0": x0, "x1": round(x1, 3), "y0": y0, "y1": round(y1, 3), "passages": passages,
            "front_sb": front, "rear_sb": rear, "left_sb": left, "right_sb": right, "notes": notes,
            "fixed": bool(A or placement or fl or sb), "target_footprint": A}


def is_custom(c: Optional[Dict[str, Any]]) -> bool:
    c = c or {}
    return bool(c.get("setbacks") or c.get("footprint_sqft") or c.get("placement") or c.get("front_lawn_ft")
                or c.get("rear_lawn_ft"))


def measure_site(layout: Dict[str, Any]) -> Dict[str, float]:
    """Actual distances from the built ground floor to the plot edges, and its footprint."""
    W, L = float(layout["plot_width_ft"]), float(layout["plot_length_ft"])
    gf = layout["floors"][0]
    built = [r for r in gf["rooms"] if str(r.get("category", "")).lower() not in
             ("outdoor", "lawn", "open", "void", "pool", "terrace", "garden", "passage")
             and "PASSAGE" not in str(r.get("name", "")).upper()]
    if not built:
        return {}
    x0 = min(float(r["x_ft"]) for r in built)
    x1 = max(float(r["x_ft"]) + float(r["w_ft"]) for r in built)
    y0 = min(float(r["y_ft"]) for r in built)
    y1 = max(float(r["y_ft"]) + float(r["l_ft"]) for r in built)
    area = sum(float(r["w_ft"]) * float(r["l_ft"]) for r in built if str(r.get("category", "")).lower() != "ots")
    return {"front": round(y0, 2), "rear": round(L - y1, 2), "left": round(x0, 2), "right": round(W - x1, 2),
            "footprint_sqft": round(area, 1), "house_w": round(x1 - x0, 2), "house_d": round(y1 - y0, 2)}
