"""
generation/variety.py - different designs, not the same house again.

The solver is deterministic: the same brief used to give the same plan and the same front every time. This module

* offers up to four checked layouts per brief that really differ (rooms, sizes, positions), each with its own front
  variation and its real plan, so the client chooses between drawings and not between names;
* keeps the chosen layout on the server and builds exactly that one (`take`);
* remembers what a client was already given for a brief (`used`), so the next "generate" gives something new;
* remembers which plans went out for each kind of house (`given`), so two clients with the same brief get two houses.

Files live under output/variety (JSON, no personal data: owners and briefs are stored as hashes).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from generation import angled

KEEP_OPTIONS_S = 3 * 24 * 3600
FRONTS = ("v1", "v2", "v3", "v4", "v5")
_OPEN = ("outdoor", "lawn", "open", "void", "ots", "pool", "terrace", "garden", "balcony")


def _dir() -> str:
    from generation.gemini_cad_engine import get_output_dir
    d = os.path.join(os.path.dirname(os.path.abspath(get_output_dir())), "variety")
    os.makedirs(d, exist_ok=True)
    return d


def _sha(*parts: Any) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:24]


def brief_key(brief: str, w: float, l_: float) -> str:
    words = sorted(set(re.findall(r"[a-z0-9]+", (brief or "").lower())))
    return _sha(round(float(w), 1), round(float(l_), 1), " ".join(words))


def layout_key(layout: Dict[str, Any]) -> str:
    """Same rooms at the same sizes and places (to 3 ft) = the same design to a client."""
    return _sha(repr(sorted((k, round(x / 3), round(y / 3), round(a / 12)) for k, (x, y, a) in _spots(layout).items())))


def _write(path: str, data: Any) -> None:
    tmp = f"{path}.{uuid.uuid4().hex[:6]}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, default=str)
    os.replace(tmp, path)


def _read(path: str) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _used_path(owner: Any, bkey: str) -> str:
    return os.path.join(_dir(), f"used_{_sha(owner, bkey)}.json")


def used(owner: Any, bkey: str) -> Dict[str, Any]:
    d = _read(_used_path(owner, bkey))
    return d if isinstance(d, dict) and isinstance(d.get("keys"), list) else {"keys": [], "count": 0}


def remember(owner: Any, bkey: str, layout: Dict[str, Any]) -> None:
    d = used(owner, bkey)
    d["keys"] = (d["keys"] + [layout_key(layout)])[-60:]
    d["plans"] = (list(d.get("plans") or []) + [_bare(layout)])[-12:]
    d["count"] = int(d.get("count") or 0) + 1
    _write(_used_path(owner, bkey), d)
    g = given(layout)
    path = _given_path(layout)
    _write(path, {"plans": (g + [{"who": _sha(owner), "plan": _bare(layout)}])[-40:]})


def front_for(owner: Any, bkey: str, offset: int = 0) -> str:
    """The next of the style's five fronts for this client and brief."""
    return FRONTS[(int(used(owner, bkey).get("count") or 0) + offset) % len(FRONTS)]


def _bare(layout: Dict[str, Any]) -> Dict[str, Any]:
    """Room names, places and sizes only: enough to compare two plans, nothing about the client."""
    return {"plot_width_ft": layout.get("plot_width_ft"), "floors": [
        {"level": f.get("level", 0), "rooms": [{k: r.get(k) for k in ("name", "category", "x_ft", "y_ft", "w_ft", "l_ft")}
                                               for r in f.get("rooms", [])]} for f in layout.get("floors", [])]}


def _given_path(layout: Dict[str, Any]) -> str:
    """One file for each kind of house (plot size, storeys, bedrooms), whoever asked for it."""
    beds = sum(1 for f in layout.get("floors", []) for r in f.get("rooms", []) if str(r.get("category")) == "bedroom")
    return os.path.join(_dir(), "given_" + _sha(round(float(layout.get("plot_width_ft") or 0), 1),
                                                round(float(layout.get("plot_length_ft") or 0), 1), len(layout.get("floors", [])), beds) + ".json")


def given(layout: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The plans every client got lately for the same kind of house."""
    d = _read(_given_path(layout))
    return list(d["plans"]) if isinstance(d, dict) and isinstance(d.get("plans"), list) else []


def twin(a: Dict[str, Any], b: Dict[str, Any]) -> float:
    """Likeness, also counting the same plan turned left to right as the same plan."""
    return max(likeness(a, b), likeness(_turned(a), b))


def _unmet(layout: Dict[str, Any]) -> int:
    return sum(1 for r in (layout.get("requirements_report") or []) if isinstance(r, dict) and r.get("met") is False)


ALIKE = 0.6                                              # above this a client says "that is the same house"


def choose_new(first: Dict[str, Any], alternative: Callable[[int], Dict[str, Any]], owner: Any, bkey: str,
               budget_s: float = 7.0) -> Dict[str, Any]:
    """`first`, or another checked plan when `first` looks like one this client, or another client, already has.

    `alternative(i)` designs variant i (i = 1, 2, ...) for the same brief. A plan that misses more of the brief than
    `first`, or has a blank street face, is never taken for the sake of being different.
    """
    mine = list(used(owner, bkey).get("plans") or [])
    others = [g["plan"] for g in given(first)]           # other clients, and this one under other words
    if not mine and not others:
        return first

    def rate(lay: Dict[str, Any]) -> Tuple[float, float, float]:
        m = max((twin(lay, p) for p in mine), default=0.0)
        o = max((twin(lay, p) for p in others), default=0.0)
        return max(m, 0.8 * o), m, o                     # the client's own earlier plans weigh more

    misses = _unmet(first)
    best, best_r = first, rate(first)
    t0 = time.monotonic()
    turn = len(mine) + len(others) - 1                   # another house shape each time
    for j in range(5):
        i = 1 + (turn + j) % 5
        if best_r[1] <= ALIKE and best_r[2] <= ALIKE or time.monotonic() - t0 > budget_s:
            break
        res = alternative(i)
        if not res.get("success"):
            continue
        pool = [res] + [lay for _q, lay in (res.pop("_pool", None) or [])]
        for lay in pool:
            r = rate(lay)
            if r[0] < best_r[0] - 0.02 and _unmet(lay) <= misses and _street_glass(lay) >= 3.0:
                best, best_r = lay, r
    if best_r[1] > 0.8:
        best.setdefault("assumptions", []).append(
            "This plot and room list allow only a few different plans, and you already have most of them. For a clearly "
            "different house, change the rooms, the storeys or the setbacks.")
    return best


# ------------------------------------------------------------------------------------------------ how alike two are
def _spots(layout: Dict[str, Any]) -> Dict[Tuple[int, str], Tuple[float, float, float]]:
    out = {}
    for f in layout.get("floors", []):
        for r in f.get("rooms", []):
            if str(r.get("category")) in _OPEN and "COURT" not in str(r.get("name", "")).upper():
                continue
            w, l_ = float(r["w_ft"]), float(r["l_ft"])
            out[(int(f.get("level", 0)), str(r.get("name", "")).upper())] = \
                (float(r["x_ft"]) + w / 2, float(r["y_ft"]) + l_ / 2, w * l_)
    return out


def _turned(layout: Dict[str, Any]) -> Dict[str, Any]:
    """The same plan mirrored left to right (room places only)."""
    w = float(layout.get("plot_width_ft") or max((r["x_ft"] + r["w_ft"] for f in layout.get("floors", []) for r in f.get("rooms", [])), default=0))
    return {**layout, "floors": [{**f, "rooms": [{**r, "x_ft": w - r["x_ft"] - r["w_ft"]} for r in f.get("rooms", [])]} for f in layout.get("floors", [])]}


def likeness(a: Dict[str, Any], b: Dict[str, Any]) -> float:
    """0 = nothing in common, 1 = the same plan: the share of rooms that sit in the same place at the same size."""
    sa, sb = _spots(a), _spots(b)
    names = set(sa) | set(sb)
    if not names:
        return 1.0
    same = 0.0
    for n in names:
        if n in sa and n in sb:
            (xa, ya, qa), (xb, yb, qb) = sa[n], sb[n]
            near = abs(xa - xb) < 3.0 and abs(ya - yb) < 3.0
            size = abs(qa - qb) <= 0.08 * max(qa, qb)
            same += 1.0 if near and size else 0.5 if near else 0.0
    return same / len(names)


# ------------------------------------------------------------------------------------------------ what the client sees
def _plan(layout: Dict[str, Any]) -> List[Dict[str, Any]]:
    floors = []
    for f in layout.get("floors", []):
        rooms = [{"n": str(r.get("name", "")), "c": str(r.get("category", "")), "x": round(float(r["x_ft"]), 2),
                  "y": round(float(r["y_ft"]), 2), "w": round(float(r["w_ft"]), 2), "l": round(float(r["l_ft"]), 2), **({"p": r["poly"]} if r.get("poly") else {})}
                 for r in f.get("rooms", [])]
        floors.append({"level": int(f.get("level", 0)), "label": f.get("label"), "rooms": rooms})
    return floors


def _facts(layout: Dict[str, Any]) -> Dict[str, Any]:
    W = float(layout.get("plot_width_ft") or 0)
    covered, beds, lounge = 0.0, [], []
    where = {}
    for f in layout.get("floors", []):
        for r in f.get("rooms", []):
            c, nm = str(r.get("category")), str(r.get("name", "")).upper()
            w, l_ = float(r["w_ft"]), float(r["l_ft"])
            if c not in _OPEN and "PASSAGE" not in nm:
                covered += angled.area(r)
            if c == "bedroom":
                beds.append((w * l_, w, l_))
            if c == "lounge":
                lounge.append((w * l_, w, l_))
            if int(f.get("level", 0)) == 0 and c in ("stair", "porch", "kitchen", "drawing") and c not in where:
                mid = (float(r["x_ft"]) + w / 2) / max(W, 1.0)
                where[c] = "left" if mid < 0.42 else "right" if mid > 0.58 else "centre"

    def dim(t):
        return f"{int(round(min(t[1], t[2])))} x {int(round(max(t[1], t[2])))} ft"
    return {"covered_sqft": int(round(covered)), "largest_bedroom": dim(max(beds)) if beds else None,
            "lounge": dim(max(lounge)) if lounge else None, "where": where,
            "bedrooms": len(beds)}


def _points(layout: Dict[str, Any], facts: Dict[str, Any], others: List[Dict[str, Any]]) -> List[str]:
    """What sets this layout apart from the others on offer: measured from the plan, never invented."""
    pts = []
    concept = (layout.get("concept") or {}).get("id")
    if concept in ("front_court", "twin_court"):
        pts.append("Garden court at the front")
    if concept in ("rear_court", "twin_court"):
        pts.append("Private court at the back")
    if concept == "wing":
        pts.append("Bedrooms in their own wing")
    if layout.get("angles"):
        pts.append("Round corners" if layout["angles"].get("mode") == "round" else "Slanted walls, with an angled entrance" if layout["angles"].get("entrance") else "Slanted walls")

    def area(s):
        a, b = s.split(" ft")[0].split(" x ")
        return int(a) * int(b)
    for key, label in (("lounge", "Largest lounge"), ("largest_bedroom", "Largest master bedroom")):
        mine = facts.get(key)
        if mine and others and all(not o.get(key) or area(mine) > area(o[key]) for o in others):
            pts.append(f"{label}, {mine}")
    if others and all(facts["covered_sqft"] > o["covered_sqft"] + 20 for o in others):
        pts.append("Most covered area")
    if others and all(facts["covered_sqft"] < o["covered_sqft"] - 20 for o in others):
        pts.append("Least to build")
    for c, nm in (("porch", "Porch"), ("stair", "Stairs"), ("kitchen", "Kitchen")):
        if c in facts["where"] and (not others or any(o["where"].get(c) != facts["where"][c] for o in others)):
            pts.append(f"{nm} on the {facts['where'][c]}" if facts["where"][c] != "centre" else f"{nm} in the centre")
    return pts[:4]


def _street_glass(layout: Dict[str, Any]) -> float:
    """Feet of real windows (not ventilators) on the street face of the upper floor, or of the only floor."""
    from generation.plan_elevation import build_front_view
    try:
        m = build_front_view(layout)
        lv = 1 if int(m["storeys"]) > 1 else 0
        return sum(o["x1"] - o["x0"] for o in m["openings"] if o["kind"] == "window" and o["level"] == lv and o["x1"] - o["x0"] > 2.5)
    except Exception:
        return 0.0


def options(brief: str, w: float, l_: float, storeys: Optional[int], authority: str, style: str,
            req: Optional[Dict[str, Any]] = None, owner: Any = None, want: int = 4, budget_s: float = 24.0,
            exclude_concepts: Optional[List[str]] = None, exclude_keys: Optional[List[str]] = None) -> Dict[str, Any]:
    """Up to `want` checked layouts that differ as much as this plot allows, new ones for this client first."""
    from generation.program_solver import solve
    bkey = brief_key(brief, w, l_)
    before = used(owner, bkey)
    done = set(before["keys"])
    mine = list(before.get("plans") or [])
    t0 = time.monotonic()
    pool: List[Tuple[int, float, Dict[str, Any]]] = []
    seen = set()
    first = None
    for vi in (0, 1, 2, 3, 4):
        if vi and time.monotonic() - t0 > budget_s * (0.55 if len(pool) >= want + 2 else 0.8):
            break
        res = solve(brief, w, l_, storeys=storeys, authority=authority, variant_index=vi, style=style, req=req,
                    explore_alternatives=False, keep_pool=True)
        if first is None:
            first = res
            if not res.get("success"):
                return {"success": False, "status": res.get("status", "NO_VALID_DESIGN"),
                        "message": res.get("message", "No valid layout fits this brief."),
                        "questions": res.get("questions"), "options": []}
        if not res.get("success"):
            continue
        for q, lay in [(1e9, {k: v for k, v in res.items() if k != "_pool"})] + list(res.get("_pool") or []):
            if exclude_concepts and str((lay.get("concept") or {}).get("id")) in exclude_concepts:
                continue
            k = layout_key(lay)
            if k in seen:
                continue
            seen.add(k)
            pool.append((1 if k in done or any(twin(lay, p) > 0.8 for p in mine) else 0, q, lay))
        res.pop("_pool", None)
    skip = set(exclude_keys or [])
    fresh = [p for p in pool if not p[0] and layout_key(p[2]) not in skip]
    if len(fresh) < 2:
        fresh = [p for p in pool if layout_key(p[2]) not in skip] or pool     # all of them were built before
    # a blank street face makes a poor front: those layouts come last
    face = {id(p[2]): _street_glass(p[2]) >= 3.0 for p in fresh}
    fresh.sort(key=lambda p: not face[id(p[2])])
    chosen: List[Dict[str, Any]] = [fresh[0][2]]
    # another house shape first, as different as possible, then a little closer if nothing else is left; near-twins
    # are never offered
    def shape(lay: Dict[str, Any]) -> str:
        return str((lay.get("concept") or {}).get("id"))

    turned: List[int] = []                               # options that are an earlier plan turned round, offered last
    for limit, need_face, new_shape, flips in ((0.6, True, True, False), (0.45, True, False, False), (0.6, True, False, False), (0.45, False, False, False),
                                               (0.7, True, False, False), (0.7, False, False, False), (0.6, False, False, True)):
        while len(chosen) < want:
            best = None
            for _, q, lay in fresh:
                if any(lay is c for c in chosen) or (need_face and not face[id(lay)]):
                    continue
                if new_shape and shape(lay) in {shape(c) for c in chosen}:
                    continue
                near = max(likeness(lay, c) if flips else max(likeness(lay, c), likeness(_turned(lay), c)) for c in chosen)
                if near <= limit and (best is None or near < best[0]):
                    best = (near, lay)
            if best is None:
                break
            chosen.append(best[1])
            if flips:
                turned.append(len(chosen) - 1)
    # every second option shows the plan with slanted corners, unless the client wants them everywhere or nowhere
    from generation import angle_planner
    mode = angle_planner.wish(brief)
    for i, lay in enumerate(chosen):
        if mode in ("angle", "round") or (mode is None and (i % 2 == 0 or angle_planner.corner_house(lay))):
            try:
                chosen[i] = angle_planner.apply(lay, mode or "angle", budget_s=3.0)
            except Exception as e:
                print(f"[variety] straight plan kept: {e}")
    facts = [_facts(c) for c in chosen]
    out = []
    token = uuid.uuid4().hex
    shelf = {"owner": _sha(owner), "brief_key": bkey, "made": time.time(), "layouts": []}
    names = ("Layout A", "Layout B", "Layout C", "Layout D")
    from generation.program_solver import _layout_fingerprint
    from generation.front_compose import choose_style
    from generation.front_design import get_variation
    recipe, _why = choose_style(brief, style)
    for i, lay in enumerate(chosen):
        fid = FRONTS[(int(before.get("count") or 0) + i) % len(FRONTS)]
        lay["front_variation"] = fid
        fv = get_variation(recipe, fid)
        others = facts[:i] + facts[i + 1:]
        out.append({"label": names[i], "variant_index": i, "option_id": f"{token}.{i}", "concept": lay.get("concept"),
                    "key": layout_key(lay),
                    "corridor_fallback": bool(lay.get("corridor_fallback")), "plan": _plan(lay),
                    "plot": {"w": float(w), "l": float(l_)}, "facts": facts[i], "points": (["The same plan turned round, porch on the other side"] if i in turned else []) + _points(lay, facts[i], others)[: 3 if i in turned else 4],
                    "front": {"id": fid, "label": fv.label, "wall": fv.wall_upper, "base": fv.wall_base, "accent": fv.accent},
                    **_layout_fingerprint(lay)})
        shelf["layouts"].append(lay)
    _write(os.path.join(_dir(), f"opt_{token}.json"), shelf)
    _tidy()
    res = {"success": True, "options": out, "already_made": len(done)}
    if len(out) < want:
        res["note"] = f"This plot and room list allow {len(out)} clearly different layout{'s' if len(out) != 1 else ''}."
    return res


def take(option_id: Any, owner: Any) -> Optional[Dict[str, Any]]:
    """The stored layout of an option this same client was offered."""
    m = re.fullmatch(r"([0-9a-f]{32})\.([0-3])", str(option_id or ""))
    if not m:
        return None
    shelf = _read(os.path.join(_dir(), f"opt_{m.group(1)}.json"))
    if not isinstance(shelf, dict) or shelf.get("owner") != _sha(owner):
        return None
    i = int(m.group(2))
    return shelf["layouts"][i] if i < len(shelf.get("layouts", [])) else None


def _tidy() -> None:
    now = time.time()
    try:
        for f in os.listdir(_dir()):
            p = os.path.join(_dir(), f)
            if f.startswith("opt_") and now - os.path.getmtime(p) > KEEP_OPTIONS_S:
                os.remove(p)
    except OSError:
        pass
