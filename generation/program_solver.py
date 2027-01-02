"""
generation/program_solver.py
Requirement-driven deterministic floor-plan solver (0 LLM calls).

The brief is parsed into a programme (rooms per floor). The plot is cut into three bands
(front / middle / rear) inside the buildable envelope; the middle band holds the vertical cores
(service column, family lounge "hub", stair column) that stay in the same place on every level.
Many variants (mirroring, porch side, passage side, service stack, suite types, room order) are
built and each one is checked by plan_geometry_engine.analyse_layout. The best PASS variant is
returned; "regenerate" returns the next distinct PASS variant.

When the programme cannot fit, NO_VALID_DESIGN is returned with the items that did not fit and
concrete, feasible suggestions (fewer rooms, one more storey, room moved to the roof, ...).

Sizes used here are engineering defaults (unverified); legal minimums are enforced by the
validation engine from the rule layer.
"""
from __future__ import annotations

import copy
import re
import time as _time
import itertools
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from generation.brief_parser import parse_brief
from generation.pakistan_rag import get_bylaw_context
from generation.plan_geometry_engine import analyse_layout, is_one_side_condition
from generation.site_planner import (parse_site_constraints, plan_site, is_custom, merge_constraints,
                                     measure_site, MARLA_SQFT as _MARLA)

import collections as _collections
import os as _os
import threading as _threading
import inspect as _inspect
FAILS = _collections.Counter()


def _fail(why: str = ""):
    FAILS[f"{_inspect.currentframe().f_back.f_code.co_name}:{_inspect.currentframe().f_back.f_lineno} {why}"] += 1
    return None


SOURCE = "program_solver (engineering defaults, unverified)"
GRID = 0.125

# engineering defaults (unverified) ------------------------------------------------------------
CAR_BAY_W = 9.5           # one car bay width incl. door swing
BIKE_BAY_W = 3.0          # one motorbike (2'-8" over the mirrors) standing beside the car
CAR_BAY_MIN_W = 8.5       # tight bay (car 6'-0" wide + 2'-6" to open a door)
PORCH_DEPTH = 18.0        # car length 15.5 + clearance
ROUND_STAIR_W = 8.5       # a curved stair with a 3'-6" walking width round an open centre
STAIR_W = 7.5             # dog-leg: two 3'-6" flights + gap
STAIR_L = 12.5
BED_MIN_W, BED_PREF_W, BED_MAX_W = 10.5, 13.0, 17.0
BATH_MIN_W, BATH_PREF_W, BATH_MAX_W = 5.0, 5.5, 7.0
DRESS_MIN_W = 4.0
SVC_MIN_W, SVC_PREF_W = 8.0, 9.0
HUB_MIN_W = 11.0
NARROW_HUB_W = 9.5         # a 17 ft wide house: stair 7.5 ft + a 9.5 ft lounge (above the 8 ft minimum room width, R0074)
ENOUGH_VALID = 8          # stop searching once this many valid layouts are found (speed; ranking keeps the best)
SOLVE_BUDGET_S = 60.0     # time one design search may take before it settles for what it has
# layouts checked at the same time in worker processes (0 or 1 = one by one, as before)
SOLVER_WORKERS = int(_os.environ.get("ARCHAI_SOLVER_WORKERS", str(min(4, max(0, (_os.cpu_count() or 1) // 2 - 1)))) or 0)
ALT_BUDGET_S = 20.0       # time allowed for designing the alternatives of a brief that cannot be built
GARDEN_WAY_W = 3.75       # open strip to the rear lawn beside the back bedrooms (engineering default, unverified)
LOBBY_D = 5.0             # bedroom lobby between the rear suites (engineering default, unverified)
ENGINE_MAX_STOREYS = 3    # the band solver designs ground + up to two upper storeys (and the roof)
HUB_MAX_W = 24.0          # = structural_gate MAX_BEAM_SPAN_HARD_LIMIT (engineering default, unverified)
KITCHEN_MIN_SQFT = 50.0   # LDA Clause 5.2.2(a)(ii), p.34 (rule R0076, verified_quote) - the engine re-checks it
DRAWING_MIN_W, DRAWING_PREF_W, DRAWING_MAX_W = 11.0, 14.0, 18.0   # max = structural_gate slab limit (short side)
DOOR_OVERLAP = 3.25       # shared wall needed for a door (2'-8" + returns)
BALCONY_D = 4.5
MID_WELL_L = 6.0          # bath and air-well strip behind that bedroom when the house stands between party walls
MID_SUITE_W = 10.5        # single-storey bedroom column in place of the stair
SUITE_MIN_W = 12.0        # narrowest bedroom suite module (bath behind the bedroom)


PORCH_MAX_W = 24.0      # plan engine ROOM_ROLE_LIMITS: car porch width (wider is left to a side lawn)


def _r(v: float) -> float:
    return round(round(v / GRID) * GRID, 3)


# =============================================================================================
# 1. PROGRAMME
# =============================================================================================
@dataclass
class Programme:
    storeys: int
    beds_per_level: Dict[int, int]
    beds_total: int
    beds_pinned: bool
    cars: int
    drawing: bool
    powder: bool
    dirty_kitchen: bool
    dining: bool
    servant: bool
    servant_bath: bool
    study: bool
    laundry: bool
    prayer: bool
    gym: bool
    store: bool
    guest: bool
    notes: List[str] = field(default_factory=list)
    storeys_stated: bool = True
    stair_from_porch: bool = False      # "outside staircase from the porch": the upper floors get their own entrance
    upper_kitchen: bool = False         # "first floor as a separate portion ... its own kitchen"
    gf_extras: Tuple[str, ...] = ()     # extra rooms the brief names in its ground-floor section ("prayer", "study")
    servant_gf_rear: bool = False       # "servant room ... at the back of the ground floor"
    round_stair: bool = False
    bikes: int = 0                      # motorbikes: a slim bay beside the car, or a small porch of their own
    luxury: Tuple[str, ...] = ()        # media room / games room / library / steam room asked without a basement

    def __post_init__(self):
        # a programme read back from JSON has text floor keys ("0"): the solver looks floors up by number
        self.beds_per_level = {int(k): int(v) for k, v in (self.beds_per_level or {}).items()}

    def checklist(self) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        for lvl, n in sorted(self.beds_per_level.items()):
            if n and self.beds_pinned:
                items.append({"item": f"{n} bedroom(s) on {_level_name(lvl)}", "key": "bed_level", "level": lvl, "count": n})
        items.append({"item": f"{self.beds_total} bedrooms in total", "key": "beds", "count": self.beds_total})
        items.append({"item": f"{self.beds_total} attached bathrooms", "key": "attached_baths", "count": self.beds_total})
        if self.cars:
            items.append({"item": f"car porch for {self.cars} car(s)", "key": "cars", "count": self.cars})
        if self.bikes:
            items.append({"item": f"parking for {self.bikes} motorbike(s)", "key": "bikes", "count": self.bikes})
        for flag, key, label in ((self.drawing, "drawing", "drawing room"), (True, "lounge", "family lounge"),
                                 (True, "kitchen", "kitchen"), (self.dirty_kitchen, "dirty_kitchen", "dirty / mess kitchen"),
                                 (self.dining, "dining", "dining"), (self.powder, "powder", "powder room"),
                                 (self.servant, "servant", "servant quarter"),
                                 (self.servant and self.servant_bath, "servant_bath", "servant bath"),
                                 (self.study, "study", "study"), (self.laundry, "laundry", "laundry"),
                                 (self.prayer, "prayer", "prayer room"), (self.gym, "gym", "gym"),
                                 (self.store, "store", "store")):
            if flag:
                items.append({"item": label, "key": key})
        return items


from generation.stairs import wanted as _stair_wanted  # noqa: E402


def _level_name(lvl: int) -> str:
    return {0: "ground floor", 1: "first floor", 2: "second floor"}.get(lvl, f"floor {lvl}")


def _luxury_keys(brief: str) -> Tuple[str, ...]:
    """Luxury rooms that go into the house itself (with a basement they go to the basement instead)."""
    try:
        from generation import amenities as _am
        w = _am.wants(brief)
    except Exception:
        return ()
    if "basement" in w:
        return ()
    return tuple(k for k in ("cinema", "games", "library", "steam") if k in w)


def build_programme(brief: str, plot_w: float, plot_l: float, storeys: Optional[int] = None,
                    req: Optional[Dict[str, Any]] = None) -> Programme:
    req = req or parse_brief(brief, plot_w=plot_w, plot_l=plot_l, floors=storeys)
    try:
        from generation.brief_parser import read_site as _read_site
        site_st = _read_site(brief).get("storeys")
    except Exception:
        site_st = None
    stated = storeys or req.get("floors") or req.get("storeys") or site_st
    st = int(stated or 2)
    st = max(1, st)          # never capped silently: more than the rules / engine allow is refused with options
    low = (brief or "").lower()
    # "build only a 5 marla house" / "just a 1,200 sq ft house" limit the house SIZE, not the room list
    low_only = re.sub(r"\b(only|just)\s+(?:build\s+|make\s+|construct\s+)?(?:a|an)?\s*\d[\d,]*(?:\.\d+)?\s*"
                      r"(?:marla|kanal|sq\.?\s*f(?:ee)?t|sqft|square\s*f(?:ee|oo)t)", " ", low)
    # "only 1 bedroom, kitchen and living room": nothing the client did not name is added
    only = bool(re.search(r"\b(only|just)\b(?!\s*(the\s*)?(ground|first|single|one)\s*(floor|storey|story))", low_only)
                and not re.search(r"(ground|first)\s*floor\s*only", low_only)) or "nothing else" in low_only
    beds = int(req.get("bedrooms_stated") or req.get("bedrooms") or (2 if st == 1 else 3 if plot_w * plot_l < 1500 else 4))
    bpl_raw = req.get("beds_per_level") or {}
    bpl = {int(k): int(v) for k, v in bpl_raw.items() if str(k).lstrip("-").isdigit()}
    pinned = bool(bpl) and sum(bpl.values()) > 0
    extras = set(req.get("extra_rooms") or [])
    no_porch = bool(req.get("no_porch") or req.get("no_car_porch"))
    cars_raw = req.get("cars")
    cars = 0 if no_porch or (cars_raw == 0 and req.get("cars_stated")) else int(cars_raw or 1)
    if only and not re.search(r"\bcar|\bporch\b|garage|parking", low):
        cars = 0
    from generation.feasibility_engine import requested_bikes
    bikes = requested_bikes(brief)
    if bikes and not re.search(r"\bcars?\b|\bsuv\b|gaa?ri", low):
        cars = 0                      # a family with a motorbike only: a small bike porch, not a car porch
    return Programme(
        bikes=bikes,
        round_stair=_stair_wanted(brief) == "round",
        storeys=st,
        beds_per_level=bpl,
        beds_total=max(beds, sum(bpl.values()) if bpl else 0),
        beds_pinned=pinned,
        cars=cars,
        drawing=bool(req.get("drawing_room", True)) and (bool(req.get("drawing_stated")) or
                                                        ((plot_w * plot_l >= 2000 or (bikes and not cars and plot_w * plot_l >= 1000)) and not only)),
        powder=bool(req.get("powder_bath") or req.get("drawing_bath")),
        dirty_kitchen=bool(req.get("dirty_kitchen")),
        dining="dining" in extras,
        servant="servant" in extras,
        servant_bath=bool(req.get("servant_bath", True)) if "servant" in extras else False,
        study="study" in extras,
        laundry="laundry" in extras,
        prayer="prayer" in extras,
        gym="gym" in extras,
        store="store" in extras or "storage" in extras,
        guest="guest" in extras,
        storeys_stated=bool(stated),
        stair_from_porch=st >= 2 and req.get("stair_location") == "porch" and cars > 0,
        upper_kitchen=st >= 2 and _upper_kitchen_asked(brief, req),
        gf_extras=tuple(k for k in ("prayer", "study") if k in extras and _section_level(brief, k) == 0) if st >= 2 else (),
        luxury=_luxury_keys(brief),
        servant_gf_rear=st >= 2 and "servant" in extras and bool(re.search(
            r"servant[^.]{0,60}\b(back|rear|behind|peeche)\b[^.]{0,40}ground|servant[^.]{0,60}ground\s+floor[^.]{0,30}\b(back|rear)",
            (brief or "").lower()) or (
            re.search(r"servant[^.,;]{0,60}\b(at\s+(the\s+)?(back|rear)|in\s+the\s+(back|rear)|behind\s+the\s+(house|kitchen))\b",
                      (brief or "").lower())
            and not re.search(r"servant[^.,;]{0,60}\b(roof|top|upper|upstairs|first\s+floor|1st\s+floor|mumty)\b",
                              (brief or "").lower()))),
    )


def _section_level(brief: str, key: str) -> Optional[int]:
    """The floor whose section ("Ground floor: ...") names this room, or None."""
    pat = {"prayer": r"\bprayer|namaz", "study": r"\bstudy\b"}.get(key, re.escape(key))
    t = (brief or "").lower()
    try:
        from generation.brief_parser import _SECTION_HEAD, _LEVEL_WORD
    except Exception:
        return None
    heads = list(_SECTION_HEAD.finditer(t))
    for i, h in enumerate(heads):
        body = t[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(t)]
        if re.search(pat, body):
            return _LEVEL_WORD.get(h.group(1))
    return None


def _upper_kitchen_asked(brief: str, req: Dict[str, Any]) -> bool:
    """A kitchen named in an upper-floor section, or a separate portion that has 'its own kitchen'."""
    t = (brief or "").lower()
    try:
        from generation.brief_parser import _SECTION_HEAD, _LEVEL_WORD
        heads = list(_SECTION_HEAD.finditer(t))
        for i, h in enumerate(heads):
            if _LEVEL_WORD.get(h.group(1), 0) >= 1:
                body = t[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(t)]
                if re.search(r"\bkitchen", body):
                    return True
    except Exception:
        pass
    return bool(req.get("separate_portion")) and bool(re.search(r"(own|separate|second|2nd)\s+(small\s+)?kitchen", t))


# =============================================================================================
# 2. SITE GEOMETRY
# =============================================================================================
@dataclass
class Site:
    plot_w: float
    plot_l: float
    front_sb: float
    rear_sb: float
    side_sb: float
    passages: List[Tuple[float, float]]
    x0: float
    x1: float
    y0: float
    y_end_max: float
    coverage_pct: float
    max_storeys: Optional[int]
    authority: str
    ctx: Any
    custom: bool = False
    plan: Optional[Dict[str, Any]] = None
    questions: Optional[List[Dict[str, Any]]] = None
    bylaw: Optional[Dict[str, Any]] = None
    lawn_strips: Optional[List[Tuple[float, float]]] = None   # side lawns left beside a house narrower than the plot

    @property
    def build_w(self) -> float:
        return self.x1 - self.x0


NO_RULE_BACK_STRIP_FT = 5.0      # engineering default, unverified: the usual minimum width of an open well


def make_site(plot_w, plot_l, authority, brief, storeys, passage_side="right",
              site_req: Optional[Dict[str, Any]] = None) -> Site:
    ctx = get_bylaw_context(brief, plot_w, plot_l, storeys, authority=authority)
    f_sb = float(ctx.front_setback_ft or 0.0)
    r_sb = float(ctx.rear_setback_ft or 0.0)
    s_sb = float(ctx.side_setback_ft or 0.0)
    rules = getattr(ctx, "rules", {}) or {}
    rs = rules.get("side_setback_ft")
    cond = str(getattr(rs, "condition", "") or getattr(rs, "condition_text", "") or "").lower()
    one = is_one_side_condition(cond)
    if (rs is None or not cond) and (getattr(ctx, "sides_from_rows", False)
                                     or int(getattr(ctx, "side_count", 0) or 0) == 1):
        # society table rows (needs check): 5 + 5 ft = both sides; 0 + 4 ft = one side (the corner-plot rule:
        # one open strip, along the link road)
        one = int(getattr(ctx, "side_count", 0) or 0) == 1
    passages: List[Tuple[float, float]] = []
    x0, x1 = 0.0, plot_w
    if s_sb > 0.1:
        if one:
            if passage_side == "right":
                passages = [(plot_w - s_sb, plot_w)]
                x1 = plot_w - s_sb
            else:
                passages = [(0.0, s_sb)]
                x0 = s_sb
        else:
            passages = [(0.0, s_sb), (plot_w - s_sb, plot_w)]
            x0, x1 = s_sb, plot_w - s_sb
    cov = float(getattr(ctx, "max_ground_coverage_pct", 70.0) or 70.0)
    auth_name = str(getattr(ctx, "authority", authority))
    if auth_name in ("PDA", "QDA", "SBCA") and getattr(ctx, "max_far", None):
        # the floor area ratio can be tighter than the coverage: no floor is larger than the ground floor
        cov = min(cov, 100.0 * float(ctx.max_far) / max(1, int(storeys or 1)))
    bylaw = {"front": f_sb, "rear": r_sb, "side": s_sb, "one_side": one, "authority": auth_name}
    ctx_notes: List[str] = []
    pctx = (site_req or {}).get("plot_context") or {}
    if pctx.get("corner") or ((pctx.get("shape") or {}).get("polygon")):
        # corner plot / triangle / tapered plot: the house goes in a rectangle inside the plot, handed to the
        # site planner as the client's own setbacks (all later checks then apply unchanged)
        from generation.plot_context import site_setbacks
        patch_ = site_setbacks(pctx, plot_w, plot_l, bylaw, asked=(site_req or {}).get("setbacks"))
        ctx_notes = patch_["notes"]
        if patch_["setbacks"]:
            site_req = dict(site_req or {})
            sbs = dict(site_req.get("setbacks") or {})
            for k_, v_ in patch_["setbacks"].items():
                sbs[k_] = max(float(sbs.get(k_) or 0.0), float(v_))
            site_req["setbacks"] = sbs
    if is_custom(site_req):
        # the client's own site instructions (setbacks >= bylaw, house size, position, lawns)
        plan = plan_site(site_req, plot_w, plot_l, bylaw)
        if plan.get("ok"):
            plan["notes"] = list(plan.get("notes") or []) + ctx_notes
        if not plan["ok"]:
            return Site(plot_w, plot_l, f_sb, r_sb, s_sb, passages, _r(x0), _r(x1), _r(f_sb), _r(plot_l - r_sb),
                        cov, getattr(ctx, "max_storeys", None), auth_name, ctx, questions=plan["questions"], bylaw=bylaw)
        return Site(plot_w, plot_l, plan["front_sb"], plan["rear_sb"], s_sb, list(plan["passages"]),
                    _r(plan["x0"]), _r(plan["x1"]), _r(plan["y0"]), _r(plan["y1"]), cov,
                    getattr(ctx, "max_storeys", None), auth_name, ctx, custom=True, plan=plan, bylaw=bylaw)
    # where the rules ask for no open space at the back (small plots in Quetta and Peshawar), a strip is still kept so
    # the back rooms get light and air: windows cannot open on the neighbour's wall
    back = r_sb if r_sb > 0.1 else NO_RULE_BACK_STRIP_FT
    return Site(plot_w, plot_l, f_sb, r_sb, s_sb, passages, _r(x0), _r(x1), _r(f_sb), _r(plot_l - back),
                cov, getattr(ctx, "max_storeys", None), auth_name, ctx, bylaw=bylaw)


WIDE_HOUSE_W = (52.0, 46.0)   # widest house the band layout plans well; a wider plot keeps a side lawn


def _narrow_site(site: Site, max_w: Optional[float], side: str = "left") -> Site:
    """A plot wider than one lounge hub can serve: the house is planned max_w wide and the rest of the
    buildable width becomes a side lawn (how large Pakistani plots are usually built)."""
    if not max_w or site.custom or site.build_w <= max_w + 0.01:
        return site
    import dataclasses as _dc
    extra = _r(site.build_w - max_w)
    if side == "left":
        strip = (site.x0, _r(site.x0 + extra))
        return _dc.replace(site, x0=_r(site.x0 + extra), passages=list(site.passages) + [strip],
                           lawn_strips=list(site.lawn_strips or []) + [strip])
    strip = (_r(site.x1 - extra), site.x1)
    return _dc.replace(site, x1=_r(site.x1 - extra), passages=list(site.passages) + [strip],
                       lawn_strips=list(site.lawn_strips or []) + [strip])


# =============================================================================================
# 3. WIDTH ALLOCATION
# =============================================================================================
def allocate(units: List[Tuple[float, float, float, float]], total: float) -> Optional[List[float]]:
    """units: (min, pref, max, weight). Returns widths summing exactly to total, or None."""
    mins = [u[0] for u in units]
    if sum(mins) > total + 1e-6:
        return None
    w = list(mins)
    extra = total - sum(w)
    # raise to preferred
    need = [max(0.0, u[1] - u[0]) for u in units]
    if sum(need) > 0:
        k = min(1.0, extra / sum(need))
        for i in range(len(w)):
            w[i] += need[i] * k
        extra = total - sum(w)
    # distribute the rest by weight, respecting max
    for _ in range(6):
        if extra <= 1e-6:
            break
        room = [(i, units[i][2] - w[i]) for i in range(len(w)) if units[i][2] - w[i] > 1e-6 and units[i][3] > 0]
        if not room:
            break
        tw = sum(units[i][3] for i, _ in room)
        give = extra
        for i, cap in room:
            add = min(cap, give * units[i][3] / tw)
            w[i] += add
            extra -= add
    if extra > 1e-3:
        return None
    out = [_r(v) for v in w]
    out[-1] = _r(total - sum(out[:-1]))
    if any(v < u[0] - 0.3 for v, u in zip(out, units)):
        return None
    return out


# =============================================================================================
# 4. FLOOR BUILDER
# =============================================================================================
class FloorBuilder:
    def __init__(self, level: int, prefix: str):
        self.level = level
        self.p = prefix
        self.rooms: List[Dict[str, Any]] = []
        self.n = 0
        self.last_slots: List[Dict[str, Any]] = []

    def add(self, name, typ, x, y, w, l, door_from=None, **extra) -> Dict[str, Any]:
        self.n += 1
        rid = f"{self.p}_{name.lower().replace(' ', '_').replace('/', '_')}"
        base, k = rid, 2
        while any(r["id"] == rid for r in self.rooms):
            rid = f"{base}_{k}"
            k += 1
        r = {"id": rid, "name": name, "type": typ, "x_ft": _r(x), "y_ft": _r(y), "w_ft": _r(w), "l_ft": _r(l),
             "level": self.level}
        if door_from:
            r["door_from"] = door_from
        r.update(extra)
        self.rooms.append(r)
        return r


def _overlap(a0, a1, b0, b1) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


@dataclass
class Variant:
    mirror: bool            # False: service column left, stair right
    porch_left: bool
    svc_stack: str          # "K", "K_DK", "K_OTS", "K_OTS_DK"
    suite_types: Tuple[str, ...]
    front_upper: str        # "rooms" or "terrace"
    stair_rear: str         # "store" | "ots" | "none"
    band_bias: int          # 0 default, 1 deeper rear, 2 deeper front
    porch_ov: float = 3.25  # shared wall porch-lounge (8.5 leaves room for a lounge window beside the door)
    garden_way: bool = False  # an open strip beside the back bedrooms leads from the house to the rear lawn (no side passage)
    concept: str = "classic"  # classic | front_court | rear_court | twin_court (see CONCEPTS)

    def key(self) -> str:
        return (f"m{int(self.mirror)}p{int(self.porch_left)}{self.svc_stack}{''.join(self.suite_types)}"
                f"{self.front_upper[0]}{self.stair_rear[0]}{self.band_bias}o{self.porch_ov}{'g' if self.garden_way else ''}"
                + ("" if self.concept == "classic" else f"c{self.concept}"))


# ---- layout concepts: different house shapes ---------------------------------------------------------------
CONCEPTS = {
    "classic": "Classic band plan (porch and drawing room at the front, lounge in the middle, bedrooms at the back)",
    "front_court": "L-shaped house around a front courtyard garden (the upper floors stay open above it)",
    "rear_court": "Rear courtyard plan: the back bedrooms wrap a private courtyard for light and air",
    "wing": "Private bedroom wing along a gallery, living rooms open to the back garden",
    "twin_court": "Courtyard house: a front courtyard garden and a private rear courtyard",
}
# the bedroom wing needs a corridor, so it is not offered on its own: only when the client asks for it, or when no plan
# round the lounge fits
CONCEPT_ROTATION = ("classic", "front_court", "rear_court", "twin_court")


def concept_from_brief(brief: str) -> Optional[str]:
    t = (brief or "").lower()
    if re.search(r"\b(?:two|twin|double)\s+courtyards?|courtyard\s+house|haveli", t):
        return "twin_court"
    if re.search(r"\bl[\s\-]?shaped?\s+(?:house|plan|layout|design|home)|front\s+courtyard|courtyard\s+(?:in|at)\s+(?:the\s+)?front", t):
        return "front_court"
    if re.search(r"\bu[\s\-]?shaped?\s+(?:house|plan|layout|design|home)|(?:rear|back|central|inner|internal)\s+courtyard|courtyard\s+(?:in|at)\s+(?:the\s+)?(?:back|rear|middle|centre|center)|\bcourtyard\b", t):
        return "rear_court"
    if re.search(r"\b(?:bed\s?room|private|sleeping)\s+wing\b|\bcorridor\s+plan\b|bed\s?rooms?\s+(?:along|in|on)\s+(?:a|one|the)\s+(?:corridor|side|row|line)", t):
        return "wing"
    return None


def _concept_order_for_brief(brief: str, site_req: Optional[Dict[str, Any]] = None) -> Tuple[str, ...]:
    """Concept ranking rule:
    1. Explicit courtyard / L-shape / U-shape requests put that courtyard concept first, followed by other courtyards then classic.
    2. North-facing plots and corner plots (link road on left/right) rank front_court (L-shape daylight & corner openness)
       ahead of rear_court and twin_court when rotating variants, while keeping classic as variant 0 unless courtyard is requested.
    3. Default rotation: ('classic', 'front_court', 'rear_court', 'twin_court').
    """
    explicit = concept_from_brief(brief)
    t = (brief or "").lower()
    is_north = bool(re.search(r"\bnorth[\s\-]?facing\b|\bfacing\s+north\b", t))
    is_corner = bool(
        (isinstance(site_req, dict) and site_req.get("corner"))
        or re.search(r"\bcorner\s+plot\b|[,;.]\s*corner\s*(?:$|[,;.])|\blink\s+road\b|\bdual\s+road\b", t)
    )
    if explicit == "twin_court":
        return ("twin_court", "front_court", "rear_court", "classic")
    if explicit == "front_court":
        return ("front_court", "rear_court", "twin_court", "classic")
    if explicit == "rear_court":
        return ("rear_court", "front_court", "twin_court", "classic")
    if is_north or is_corner:
        return ("classic", "front_court", "rear_court", "twin_court")
    return CONCEPT_ROTATION


def _has_corridor(lay: Dict[str, Any], any_floor: bool = False) -> bool:
    if str(lay.get("typology_id") or "").startswith("wing/"):
        return False            # there the gallery is the plan, not a fallback
    for fl in lay.get("floors") or []:
        if int(fl.get("level", 0)) != 0 and not (any_floor and 0 < int(fl.get("level", 0)) < int(lay.get("storeys") or 1)):
            continue
        for r in fl.get("rooms") or []:
            if r.get("category") == "corridor" or str(r.get("name", "")).upper() == "CORRIDOR":
                return True
    return False


def _court_w(build_w: float) -> float:
    """Width of a courtyard garden in a band: 9 ft (10'-6" on houses 40 ft wide or more)."""
    return 9.0 if build_w < 40.0 else 10.5


@dataclass
class Bands:
    yF: float
    dF: float
    yM: float
    dM: float
    yR: float
    dR: float
    yE: float


def _narrow_plot(site: Site, prog: Programme) -> bool:
    """True when kitchen column + lounge + stair cannot stand side by side (build_variant's narrow mode)."""
    W = site.build_w
    return prog.storeys >= 2 and not prog.servant_gf_rear and W - STAIR_W - 6.5 < HUB_MIN_W - 0.5 \
        and W - STAIR_W >= NARROW_HUB_W


def plan_bands(site: Site, prog: Programme, bias: int) -> Optional[Bands]:
    """Front / middle / rear band depths.  Preferred sizes shrink towards their minimums on shallow
    plots (5-7 Marla) and grow towards comfortable maxima on deep plots (the rest is rear lawn)."""
    avail = site.y_end_max - site.y0
    pref = [PORCH_DEPTH if prog.cars else 15.5, 15.5, 15.0]      # 15.5: a front bedroom with its bath behind it
    # no car: a 10 ft front band (verandah / rooms); no car and no drawing room: only an open entrance verandah
    # stands in front of the lounge (3-4 marla plots), so 6 ft is enough
    mins = [14.5 if prog.cars or (avail >= 35.0 and (prog.bikes or (prog.storeys >= 2 and site.build_w < 31.0))) else (10.0 if prog.drawing else 6.0), 10.0, 10.5]
    if not prog.cars and not prog.drawing and avail < sum(mins) - 0.01:
        # very small plots (3-4 marla, ~24 ft buildable depth): a 4 ft entrance verandah under the slab and a
        # tighter lounge / rear band, as these houses are actually built; bedrooms mostly go upstairs
        mins = [4.0, 9.5, 10.0]
    if _narrow_plot(site, prog):
        if not prog.cars and not prog.drawing and avail < 11.0 + 9.5 + 10.0 - 0.01:
            # 3 marla (20 x 34, ~24 ft buildable depth): a 6 ft front band for the kitchen (9 ft wide = 54 sq ft,
            # above the 50 sq ft minimum) with the entrance verandah beside it, lounge + 9 ft stair, then one
            # bedroom band at the back; the other bedrooms go upstairs
            mins = [6.0, 9.0, 9.0]
        else:
            # the kitchen sits in the front band (and a bedroom above it): it needs a room's depth
            mins[0] = max(mins[0], 11.0)
    if bias == 2 and prog.storeys >= 2 and not prog.cars and not prog.drawing and 27.0 <= avail < 33.0:
        # a shallow house whose front band carries a bedroom upstairs: it needs a room's depth, so the bands share
        dF_ = _r(min(11.0, avail - 18.5))
        yM_, yR_ = _r(site.y0 + dF_), _r(site.y0 + dF_ + 9.5)
        return Bands(site.y0, dF_, yM_, 9.5, yR_, _r(avail - dF_ - 9.5), _r(site.y0 + avail))
    if avail < sum(mins) - 0.01:
        return None
    d = list(pref)
    # shrink order: middle to 12.5, front to min, rear to min, middle to min
    for idx, floor_v in ((1, 12.5), (0, mins[0]), (2, mins[2]), (1, mins[1])):
        over = sum(d) - avail
        if over <= 0:
            break
        d[idx] = max(floor_v, d[idx] - over)
    if sum(d) > avail + 0.01:
        return None
    dF, dM, dR = d
    dR = avail - dF - dM
    cap = {0: (20.0, 17.0, 17.0), 1: (19.0, 16.5, 19.0), 2: (22.0, 16.5, 16.0)}[bias]
    if dR > cap[2]:
        extra = dR - cap[2]
        add_f = min(extra, max(0.0, cap[0] - dF))
        dF += add_f
        extra -= add_f
        add_m = min(extra, max(0.0, cap[1] - dM))
        dM += add_m
        dR = cap[2]
    max_area = site.coverage_pct / 100.0 * site.plot_w * site.plot_l
    porch_a = ((prog.cars * CAR_BAY_MIN_W + 0.5) if prog.cars else 8.0) * dF   # open porch / verandah: not covered
    cov_rule = (getattr(site.ctx, "rules", {}) or {}).get("max_ground_coverage_pct")
    porch_counts = bool(prog.cars) and "including the car porch" in str(getattr(cov_rule, "condition", "") or "")
    if porch_counts:
        porch_a = 0.0       # DHA Peshawar counts the car porch

    def covered():
        return site.build_w * (dF + dM + dR) - porch_a
    while covered() > max_area + 1e-6 and dR > mins[2]:
        dR = max(mins[2], dR - 0.5)
    # small setbacks with a tight coverage or floor area limit (Peshawar): the deep front and middle bands give way too
    while covered() > max_area + 1e-6 and dM > max(12.5, mins[1]):
        dM = max(12.5, mins[1], dM - 0.5)
    while covered() > max_area + 1e-6 and dF > max(mins[0], 14.5):
        dF = max(mins[0], 14.5, dF - 0.5)
        porch_a = 0.0 if porch_counts else ((prog.cars * CAR_BAY_MIN_W + 0.5) if prog.cars else 8.0) * dF
    while covered() > max_area + 1e-6 and dM > mins[1]:       # Karachi's 125 sq yd plot: 70% coverage
        dM = max(mins[1], dM - 0.5)
    if covered() > max_area + 1e-6:
        return None
    dF, dM, dR = _r(dF), _r(dM), _r(dR)
    yF = site.y0
    yM = _r(yF + dF)
    yR = _r(yM + dM)
    yE = _r(yR + dR)
    return Bands(yF, dF, yM, dM, yR, dR, yE)


# ---- band fillers ------------------------------------------------------------------------------
def _suite(fb: FloorBuilder, x, y, w, d, hub_edge_y, stype, bed_name, bath_name, hub_id, bed_type="bedroom",
           with_dressing=True) -> Tuple[Dict, Dict]:
    """A bedroom with its attached bath.  stype: 'L'/'R' bath column on the left/right side of the bedroom,
    'B' bath + dressing on the far side from the hub."""
    far_y_is_high = hub_edge_y <= y + 1e-6          # hub along the low-y edge -> far side is high y
    if stype in ("L", "R"):
        bw = min(BATH_MAX_W, max(BATH_MIN_W, _r(w * 0.36)))
        bed_w = _r(w - bw)
        bx = x if stype == "L" else _r(x + bed_w)
        bedx = _r(x + bw) if stype == "L" else x
        bed = fb.add(bed_name, bed_type, bedx, y, bed_w, d, door_from=hub_id)
        if with_dressing and d >= 12.0:
            bath_l = _r(min(8.5, max(6.5, d * 0.5)))
            dress_l = _r(d - bath_l)
            if far_y_is_high:
                dy, by = y, _r(y + dress_l)
            else:
                by, dy = y, _r(y + bath_l)
            fb.add("DRESSING", "dressing", bx, dy, bw, dress_l, door_from=bed["id"])
            bath = fb.add(bath_name, "bath", bx, by, bw, bath_l, door_from=bed["id"])
        else:
            bath = fb.add(bath_name, "bath", bx, y, bw, d, door_from=bed["id"])
        return bed, bath
    # 'B': service strip at the far side
    sd = _r(min(6.5, max(5.5, d * 0.36)))
    bed_d = _r(d - sd)
    if far_y_is_high:
        bed_y, sy = y, _r(y + bed_d)
    else:
        sy, bed_y = y, _r(y + sd)
    bed = fb.add(bed_name, bed_type, x, bed_y, w, bed_d, door_from=hub_id)
    bath_w = min(BATH_MAX_W, max(BATH_MIN_W, _r(w * 0.5)))
    if with_dressing and w - bath_w >= DRESS_MIN_W:
        bath = fb.add(bath_name, "bath", x, sy, bath_w, sd, door_from=bed["id"])
        fb.add("DRESSING", "dressing", _r(x + bath_w), sy, _r(w - bath_w), sd, door_from=bed["id"])
    else:
        bath = fb.add(bath_name, "bath", x, sy, w, sd, door_from=bed["id"])
    return bed, bath


def _bed_span(u, x, w, suite_types):
    if u["kind"] != "suite":
        return x, x + w
    st = suite_types[min(u["i"], len(suite_types) - 1)]
    bw = min(BATH_MAX_W, max(BATH_MIN_W, _r(w * 0.36)))
    if st == "L":
        return x + bw, x + w
    if st == "R":
        return x, x + w - bw
    return x, x + w


def _nudge_for_access(units, specs, widths, x0, hx0, hx1, suite_types) -> Optional[List[float]]:
    """Moves the walls between band units so every unit that opens onto the hub shares at least
    DOOR_OVERLAP ft of wall with it.  Width is taken from neighbours that have slack above their minimum."""
    w = list(widths)
    needs = [u["kind"] == "suite" or u.get("touch_hub") or
             (u["kind"] == "room" and u.get("needs_door", True) and u.get("door_from") is None) for u in units]
    for _ in range(12):
        xs = [x0]
        for v in w:
            xs.append(xs[-1] + v)
        bad = None
        for i, u in enumerate(units):
            if not needs[i]:
                continue
            a, b = _bed_span(u, xs[i], w[i], suite_types)
            if _overlap(a, b, hx0, hx1) < u.get("min_overlap", DOOR_OVERLAP) - 1e-6:
                bad = i
                break
        if bad is None:
            return [_r(v) for v in w]
        a, b = _bed_span(units[bad], xs[bad], w[bad], suite_types)
        short = units[bad].get("min_overlap", DOOR_OVERLAP) - _overlap(a, b, hx0, hx1) + 0.25
        # the hub lies to the left of this unit -> grow it leftwards (take from the left neighbour), else rightwards
        if b <= hx0 + DOOR_OVERLAP:
            nb = bad + 1
        else:
            nb = bad - 1
        if nb < 0 or nb >= len(w):
            return _fail()
        slack = w[nb] - specs[nb][0]
        if slack < short - 1e-6:
            # take what the neighbour can give, then the next one along
            nb2 = nb + (1 if nb > bad else -1)
            slack2 = (w[nb2] - specs[nb2][0]) if 0 <= nb2 < len(w) else 0.0
            if slack + slack2 < short - 1e-6:
                return _fail()
            take2 = short - slack
            w[nb2] -= take2
            w[nb] = w[nb] - slack + take2
            w[bad] += short
            continue
        w[nb] -= short
        w[bad] += short
        if w[bad] > specs[bad][2] + 0.01:
            return _fail()
    return _fail()


def _fill_band_suites(fb: FloorBuilder, site: Site, y, d, hub_edge_y, hub_x0, hub_x1, hub_id,
                      units: List[Dict[str, Any]], suite_types: Tuple[str, ...], counters: Dict[str, int],
                      filler: str) -> bool:
    """units: list of {'kind': 'suite'|'room', ...}. Fills the band from x0 to x1 in the given order.
    Returns False if the arrangement cannot work (width or hub access)."""
    W = site.build_w
    specs = []
    for u in units:
        if u["kind"] == "suite":
            mn = BED_MIN_W + (BATH_MIN_W if suite_types[min(u["i"], len(suite_types) - 1)] in "LR" else 0.0)
            if suite_types[min(u["i"], len(suite_types) - 1)] == "B":
                if d - min(6.5, max(5.5, d * 0.36)) < 9.5:
                    return bool(_fail("B suite too shallow"))
                mn = max(mn, BATH_MIN_W + DRESS_MIN_W, BED_MIN_W)
            specs.append((mn, mn + 3.0, 19.5, 1.0))
        elif u["kind"] == "filler":
            specs.append((u.get("min", 0.0), u.get("min", 0.0), 200.0, 0.001))
        else:
            specs.append((u["min"], u.get("pref", u["min"]), u.get("max", u["min"] + 6), u.get("weight", 0.5)))
    if not units:
        fb.add(filler, "terrace" if fb.level > 0 else "lawn", site.x0, y, W, d,
               door_from=hub_id if fb.level > 0 else None)
        return True
    for i, u in enumerate(units):
        if u["kind"] == "suite" and suite_types[min(u["i"], len(suite_types) - 1)] == "B":
            nb_filler = (i > 0 and units[i - 1]["kind"] == "filler") or (i < len(units) - 1 and units[i + 1]["kind"] == "filler")
            left_edge = all(units[j]["kind"] == "filler" for j in range(0, i))
            right_edge = all(units[j]["kind"] == "filler" for j in range(i + 1, len(units)))
            lit = nb_filler or (left_edge and any(abs(b - site.x0) < 0.05 for a, b in site.passages)) or \
                (right_edge and any(abs(a - site.x1) < 0.05 for a, b in site.passages))
            if not lit:
                return bool(_fail("B suite without side light"))
    widths = allocate(specs, W)
    if widths is None:
        return bool(_fail())
    widths = _nudge_for_access(units, specs, widths, site.x0, hub_x0, hub_x1, suite_types)
    if widths is None:
        return bool(_fail())
    # a filler narrower than 3 ft is given to the rooms beside it instead of becoming a sliver - but never
    # past a room's own maximum (a drawing room wider than the slab span is not valid); what nobody can take
    # stays a narrow lawn / planting strip
    units = list(units)
    widths = list(widths)
    specs = list(specs)
    for i in range(len(units) - 1, -1, -1):
        if units[i]["kind"] == "filler" and widths[i] < 3.0:
            left_over = widths[i]
            order = sorted((j for j in range(len(units)) if j != i and units[j]["kind"] != "filler"),
                           key=lambda j: abs(j - i))
            for j in order:
                room = specs[j][2] - widths[j]
                if room <= 1e-6:
                    continue
                take = min(room, left_over)
                widths[j] = _r(widths[j] + take)
                left_over = _r(left_over - take)
                if left_over <= 1e-6:
                    break
            if left_over <= 1e-6:
                del units[i]
                del widths[i]
                del specs[i]
            else:
                widths[i] = left_over
    if abs(sum(widths) - W) > 0.05:          # rounding: the last unit closes the band exactly
        widths[-1] = _r(widths[-1] + (W - sum(widths)))
    x = site.x0
    fb.last_slots = []
    for u, w in zip(units, widths):
        fb.last_slots.append({"kind": u["kind"], "x": x, "w": w,
                              "st": suite_types[min(u.get("i", 0), len(suite_types) - 1)] if u["kind"] == "suite" else None})
        if u["kind"] == "filler":
            if fb.level > 0 and w < 3.0 and _overlap(x, x + w, hub_x0, hub_x1) < DOOR_OVERLAP:
                # a sliver nobody can reach (or use) above a built room: left open (roof below), not a terrace
                fb.add("OPEN", "open", x, y, w, d)
                x = _r(x + w)
                continue
            fb.add(u.get("name", filler), u.get("type", "lawn" if fb.level == 0 else "terrace"), x, y, w, d,
                   door_from=hub_id if fb.level > 0 and _overlap(x, x + w, hub_x0, hub_x1) >= DOOR_OVERLAP else None)
            x = _r(x + w)
            continue
        if u["kind"] == "suite":
            st = suite_types[min(u["i"], len(suite_types) - 1)]
            bed_x0, bed_x1 = x, x + w
            if st == "L":
                bed_x0 = x + min(BATH_MAX_W, max(BATH_MIN_W, _r(w * 0.36)))
            elif st == "R":
                bed_x1 = x + w - min(BATH_MAX_W, max(BATH_MIN_W, _r(w * 0.36)))
            if _overlap(bed_x0, bed_x1, hub_x0, hub_x1) < DOOR_OVERLAP:
                return bool(_fail())
            counters["bed"] += 1
            counters["bath"] += 1
            bname = u.get("name") or f"BEDROOM {counters['bed']}"
            _suite(fb, x, y, w, d, hub_edge_y, st, bname, u.get("bath_name") or f"BATH {counters['bath']}", hub_id,
                   bed_type=u.get("type", "bedroom"))
        else:
            door = u.get("door_from", hub_id)
            if door == hub_id and _overlap(x, x + w, hub_x0, hub_x1) < DOOR_OVERLAP and u.get("needs_door", True):
                return bool(_fail())
            fb.add(u["name"], u["type"], x, y, w, d, door_from=door if u.get("needs_door", True) else None)
        x = _r(x + w)
    return True


def _lobby_rear(fb: FloorBuilder, site: Site, bands: Bands, slots: int, need: int, hub_x: float, hub_x1: float, hub_id: str,
                counters: Dict[str, int], built_below: bool = False) -> bool:
    """Rear suites that cannot all open off the lounge: one at each end of the house and a short bedroom lobby between
    them, entered from the lounge. A third suite stands behind the lobby; with two, a court does. No corridor runs across
    the house. The same frame is used upstairs, where a suite that is not needed stays open."""
    W, d = site.build_w, bands.dR
    if slots not in (2, 3) or d < LOBBY_D + 10.5 - 1e-6:
        return bool(_fail("rear band: no lobby variant"))
    side = _r(min(19.5, max(15.0, (W - 14.5) / 2.0 if slots == 3 else (W - 10.0) / 2.0)))
    mid = _r(W - 2 * side)
    if mid < (14.5 if slots == 3 else 8.0) or mid > (19.5 if slots == 3 else 24.0):
        return bool(_fail("rear band: lobby width"))
    xa, xb = _r(site.x0 + side), _r(site.x0 + side + mid)
    if _overlap(xa, xb, hub_x, hub_x1) < DOOR_OVERLAP:
        return bool(_fail("rear band: the lobby does not reach the lounge"))
    up = fb.level > 0
    lob = fb.add("REAR LOBBY", "lobby", xa, bands.yR, mid, LOBBY_D, door_from=hub_id)
    cells = [("L", site.x0, bands.yR, side, d), ("R", xb, bands.yR, side, d)]      # beds beside the lobby, baths on the outer walls
    ymid, dmid = _r(bands.yR + LOBBY_D), _r(d - LOBBY_D)
    if slots == 3:
        cells.append(("R" if hub_x + hub_x1 < 2 * site.x0 + W else "L", xa, ymid, mid, dmid))
    for i, (st, x, y, w, dd) in enumerate(cells):
        if i < need:
            counters["bed"] += 1
            counters["bath"] += 1
            _suite(fb, x, y, w, dd, bands.yR if i < 2 else ymid, st, f"BEDROOM {counters['bed']}", f"BATH {counters['bath']}", lob["id"])
        else:
            fb.add("REAR TERRACE" if built_below else "OPEN", "terrace" if built_below else "open", x, y, w, dd,
                   door_from=lob["id"] if built_below else None)
    if slots == 2:
        fb.add("OPEN" if up else "REAR COURT", "open" if up else "lawn", xa, ymid, mid, dmid)
    fb.last_slots = [{"kind": "lobby", "x": site.x0, "w": W, "st": None, "slots": slots}]
    return True


# =============================================================================================
# 5. PER-LEVEL PROGRAMME DISTRIBUTION
# =============================================================================================
def distribute(prog: Programme, site: Site, bands: Optional[Bands] = None) -> Tuple[Dict[int, Dict[str, Any]], List[str]]:
    """Decides what goes on each level.  Returns ({level: spec}, problems)."""
    problems: List[str] = []
    W = site.build_w
    shallow = bands is not None and bands.dR - 5.5 < 9.5          # bath cannot sit behind the bedroom
    if shallow:
        rear_cap = max(1, int((W + 0.01) // (BED_MIN_W + BATH_MIN_W)))
    else:
        # one side-bath suite plus compact suites that can still reach the central lounge
        rear_cap = max(1, 1 + int(max(0.0, W - (BED_MIN_W + BATH_MIN_W) + 0.01) // (SUITE_MIN_W if prog.storeys == 1 else 12.5)))
    rear_cap = min(rear_cap, 3)
    # same rule as the rear band: one side-bath suite plus compact suites (two front bedrooms over the porch and
    # drawing room on a 29-30 ft wide 10 Marla first floor, the usual Pakistani plan)
    upper_front_cap = 0 if W < BED_MIN_W + BATH_MIN_W - 0.01 else \
        1 + int(max(0.0, W - (BED_MIN_W + BATH_MIN_W) + 0.01) // 12.5)
    upper_front_cap = min(upper_front_cap, 2)
    gf_front_free = W - (prog.cars * CAR_BAY_MIN_W + 0.5 if prog.cars else 0.0) - (DRAWING_MIN_W if prog.drawing else 0.0)
    gf_front_cap = max(0, int((gf_front_free + 0.01) // SUITE_MIN_W))

    levels = list(range(prog.storeys))
    spec = {lv: {"beds": 0, "svc": [], "front_rooms": [], "rear_rooms": []} for lv in levels}
    if prog.beds_pinned:
        for lv, n in prog.beds_per_level.items():
            if lv in spec:
                spec[lv]["beds"] = n
            else:
                problems.append(f"{n} bedroom(s) requested on {_level_name(lv)} but the design has {prog.storeys} storey(s)")
        rest = prog.beds_total - sum(spec[lv]["beds"] for lv in levels)
    else:
        rest = prog.beds_total
    # capacity per level
    # a middle-band suite takes the stair column's place; it needs a side passage for its window (open air)
    # (between party walls: a band deep enough for the bedroom, its bath and an air-well behind it)
    mid_cap = 1 if (prog.storeys == 1 and W >= SVC_MIN_W + HUB_MIN_W + MID_SUITE_W - 0.01
                    and (site.passages or (bands is not None and bands.dM >= 9.5 + MID_WELL_L))) else 0

    def cap(lv):
        if lv == 0:
            return rear_cap + gf_front_cap + mid_cap
        return min(rear_cap, max(spec[0]["beds"], 1) if prog.beds_pinned or spec[0]["beds"] else rear_cap) + upper_front_cap
    order = [0] + levels[1:] if prog.storeys == 1 else levels[1:] + [0]
    if not prog.beds_pinned:
        # family default: ground floor holds up to 2 (or 1 on narrow plots) bedrooms when there are upper floors
        if prog.storeys == 1:
            spec[0]["beds"] = rest
            rest = 0
        else:
            # the larger share goes upstairs (5 bedrooms on 2 storeys = 2 down + 3 up): the first floor is then
            # used instead of a big empty terrace, and the ground floor needs no corridor behind the lounge
            gf = min(rest, rear_cap, max(1, rest // prog.storeys), cap(0))
            spec[0]["beds"] = gf
            rest -= gf
            ups_l = levels[1:]
            i = 0
            guard = 0
            while rest > 0 and guard < 50:
                lv = ups_l[i % len(ups_l)]
                if spec[lv]["beds"] < cap(lv):
                    spec[lv]["beds"] += 1
                    rest -= 1
                i += 1
                guard += 1
            if rest > 0:
                n = min(rest, cap(0) - spec[0]["beds"])
                spec[0]["beds"] += n
                rest -= n
    else:
        for lv in order:
            if rest <= 0:
                break
            n = min(rest, cap(lv) - spec[lv]["beds"])
            if n > 0:
                spec[lv]["beds"] += n
                rest -= n
    for lv in levels:
        if spec[lv]["beds"] > cap(lv):
            problems.append(f"{_level_name(lv)} holds at most {cap(lv)} bedroom suite(s) on a {W:.0f} ft wide buildable "
                            f"width; {spec[lv]['beds']} requested")
    if rest > 0:
        problems.append(f"{rest} bedroom(s) do not fit on {prog.storeys} storey(s)")

    # service cells: ground floor kitchen stack; upper floors get study / laundry / powder etc.
    upper_svc: List[Tuple[str, str]] = []
    if prog.upper_kitchen and prog.storeys >= 2:
        # the separate upper portion's kitchen sits in the service column right above the ground-floor kitchen
        # (one plumbing stack); it is the first upper service room, so it lands on the first floor
        upper_svc.append(("KITCHEN", "kitchen"))
    gf_svc_extra: List[Tuple[str, str]] = []
    if prog.study:
        (gf_svc_extra if "study" in prog.gf_extras else upper_svc).append(("STUDY", "study"))
    if prog.prayer:
        (gf_svc_extra if "prayer" in prog.gf_extras else upper_svc).append(("PRAYER ROOM", "room"))
    if prog.gym:
        upper_svc.append(("GYM", "room"))
    roof = prog.storeys >= 2
    roof_rooms: List[Tuple[str, str]] = []
    gf_extra_front: List[Tuple[str, str]] = []
    if prog.servant and prog.servant_gf_rear:
        pass                                   # built in the ground-floor rear band (build_variant)
    elif prog.servant:
        if roof:
            roof_rooms.append(("SERVANT QUARTER", "servant_quarter"))
            if prog.servant_bath:
                roof_rooms.append(("SERVANT BATH", "bath"))
        else:
            gf_extra_front.append(("SERVANT QUARTER", "servant_quarter"))
    if prog.laundry:
        if roof:
            roof_rooms.append(("LAUNDRY", "room"))   # washing area on the roof beside the mumty (common practice)
        else:
            upper_svc.append(("LAUNDRY", "room"))
    _lux_names = {"cinema": ("MEDIA ROOM", "lounge"), "games": ("GAMES ROOM", "room"), "library": ("LIBRARY", "study"),
                  "steam": ("STEAM ROOM", "room")}
    for _k in getattr(prog, "luxury", ()) or ():
        (roof_rooms if roof else gf_extra_front).append(_lux_names[_k])
    if roof and len(upper_svc) > max(1, prog.storeys - 1) and ("PRAYER ROOM", "room") in upper_svc:
        upper_svc.remove(("PRAYER ROOM", "room"))     # upper floors full: the prayer room goes to the roof
        roof_rooms.append(("PRAYER ROOM", "room"))
    if prog.storeys == 1:
        # single storey: study / prayer / laundry go to the ground floor front band
        gf_extra_front.extend(upper_svc)
        upper_svc = []
    spec_meta = {"upper_svc": upper_svc, "roof_rooms": roof_rooms, "gf_extra_front": gf_extra_front,
                 "gf_svc_extra": gf_svc_extra,
                 "rear_cap": rear_cap, "upper_front_cap": upper_front_cap, "gf_front_cap": gf_front_cap,
                 "mid_cap": mid_cap}
    for lv in levels:
        spec[lv]["meta"] = spec_meta
    return spec, problems


# =============================================================================================
# 6. BUILD ONE VARIANT
# =============================================================================================
def _upper_lounge_asked(brief: str, lv: int) -> bool:
    """'First floor: 2 bedrooms ... and a small lounge': the client asked for a lounge on this level."""
    try:
        from generation.brief_parser import _SECTION_HEAD, _LEVEL_WORD
    except Exception:
        return False
    t = (brief or "").lower()
    heads = list(_SECTION_HEAD.finditer(t))
    for i, h in enumerate(heads):
        if _LEVEL_WORD.get(h.group(1)) == lv:
            body = t[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(t)]
            if re.search(r"\b(lounge|sitting|family\s+room|living)\b", body):
                return True
    return bool(re.search(r"\b(lounge|sitting)\s+(on|at)\s+(the\s+)?(first|upper|1st)\s+floor", t)) and lv == 1


def build_variant(prog: Programme, site: Site, bands: Bands, spec: Dict[int, Dict[str, Any]], v: Variant,
                  brief: str, lounge_dining: bool = False) -> Optional[Dict[str, Any]]:
    W = site.build_w
    meta = spec[0]["meta"]
    svc_w = (SVC_PREF_W + 1.0 if W >= 33 else SVC_PREF_W) if W >= 28 else SVC_MIN_W
    has_stair = prog.storeys >= 2
    mid_beds = 0
    if not has_stair:
        rear_n = min(spec[0]["beds"], meta["rear_cap"])
        mid_beds = min(meta.get("mid_cap", 0), spec[0]["beds"] - rear_n)
    stair_w = (ROUND_STAIR_W if prog.round_stair else STAIR_W) if has_stair else ((MID_SUITE_W if W < 46.0 else 13.0) if mid_beds else 0.0)
    if not has_stair and mid_beds:
        svc_w = SVC_MIN_W
    hub_w = _r(W - svc_w - stair_w)
    if hub_w > HUB_MAX_W:
        # a wide house: the lounge stays within the beam limit, the kitchen column takes the rest
        svc_w = _r(svc_w + (hub_w - HUB_MAX_W))
        hub_w = _r(W - svc_w - stair_w)
    narrow = False
    if hub_w < HUB_MIN_W:
        svc_w = max(6.5, _r(W - stair_w - HUB_MIN_W))
        hub_w = _r(W - svc_w - stair_w)
        if hub_w < HUB_MIN_W - 0.5:
            if has_stair and not prog.servant_gf_rear and W - stair_w >= NARROW_HUB_W:
                # narrow plot (4-5 marla, ~22 ft built width): kitchen column + lounge + stair do not fit side by
                # side, so the kitchen moves to the front band (street window) and the middle band is lounge + stair
                narrow = True
                svc_w = 0.0
                hub_w = _r(W - stair_w)
            else:
                return _fail()
    if not v.mirror:
        svc_x, hub_x, st_x = site.x0, _r(site.x0 + svc_w), _r(site.x0 + svc_w + hub_w)
    else:
        st_x, hub_x, svc_x = site.x0, _r(site.x0 + stair_w), _r(site.x0 + stair_w + hub_w)
    hub_x1 = _r(hub_x + hub_w)
    stair_l = min(STAIR_L, bands.dM) if has_stair else 0.0
    rear_cell_l = _r(bands.dM - stair_l) if has_stair else 0.0
    if has_stair and rear_cell_l < 4.0:
        stair_l = bands.dM
        rear_cell_l = 0.0

    # service stack lengths are shared by every level (OTS shafts stay in place)
    def _segments(with_powder: bool):
        stack = v.svc_stack.split("_")
        fr = {"K": 0.58, "DK": 0.42, "OTS": 0.32} if "OTS" not in v.svc_stack else {"K": 0.46, "DK": 0.27, "OTS": 0.27}
        if with_powder:
            # a servant block at the back opens from the kitchen: the guest powder room moves to the front end of the
            # column (nearer the drawing room) and the kitchen to the back, next to the servant block
            stack = (["PW"] + stack) if prog.servant_gf_rear else (stack + ["PW"])
            fr["PW"] = 0.30
        if "OTS" in stack and bands.dM < 14.0:
            # shallow middle band: the air-well keeps 4'-3" and the rooms share the rest
            others = [x for x in stack if x != "OTS"]
            ots_l = 4.0 if bands.dM < 11.0 else 4.25
            rest_l = bands.dM - ots_l
            fr = {x: (fr[x] / sum(fr[o] for o in others)) * rest_l / bands.dM for x in others}
            fr["OTS"] = ots_l / bands.dM
        # the powder bath is a small room: a fixed length, not a share of the band (on a shallow 5 marla middle
        # band a share leaves it, or the kitchen, under the minimum)
        if "PW" in stack:
            pw_fixed = 5.0 if bands.dM >= 16.0 else (4.5 if bands.dM >= 12.0 else 4.0)
            pw_fixed = max(4.0, min(pw_fixed, _r(39.5 / max(svc_w, 1.0) - 0.0625)))   # powder room <= 40 sq ft
            others = [x for x in stack if x != "PW"]
            fixed_o = fr.get("OTS", 0.0) * bands.dM if "OTS" in others and bands.dM < 14.0 else 0.0
            flex = [x for x in others if not (x == "OTS" and fixed_o)]
            tot_o = sum(fr[x] for x in flex)
            rest_d = bands.dM - pw_fixed - fixed_o
            fr = dict({x: fr[x] / tot_o * rest_d / bands.dM for x in flex}, PW=pw_fixed / bands.dM,
                      **({"OTS": fixed_o / bands.dM} if fixed_o else {}))
        tot = sum(fr[x] for x in stack)
        out = []
        y = bands.yM
        acc = 0.0
        for i, sv in enumerate(stack):
            if i == len(stack) - 1:
                l = _r(bands.yM + bands.dM - y)
            else:
                acc += fr[sv] / tot * bands.dM
                l = _r(bands.yM + acc - y)
            out.append((sv, y, l))
            y = _r(y + l)
        return stack, out

    stack, seg = _segments(bool(prog.powder))
    # a kitchen below the statutory minimum (LDA Clause 5.2.2(a)(ii), rule R0076: 50 sq ft) is not offered: on a
    # narrow plot the powder bath then goes to the front band, beside the drawing room it serves
    powder_front = False
    k_len = next((l for sv, _, l in seg if sv == "K"), 0.0)
    if prog.powder and (svc_w * k_len < KITCHEN_MIN_SQFT - 1e-6 or k_len < 8.0 or any(l < 4.0 for _, _, l in seg)):
        stack, seg = _segments(False)
        powder_front = True
    if narrow:
        seg = []
        powder_front = bool(prog.powder)
    if any(l < 4.0 for _, _, l in seg):
        return _fail()

    floors = []
    counters = {"bed": 0, "bath": 0}
    upper_built: Dict[str, bool] = {}
    gf_rear_slots: List[Dict[str, Any]] = []
    rear_built_below = True
    front_built_below = True
    for lv in range(prog.storeys):
        p = {0: "gf", 1: "ff", 2: "sf"}[lv]
        fb = FloorBuilder(lv, p)
        _outdoor_frame(fb, site, bands, lv)
        if lv == 0:
            # dining that does not fit in the front band beside the porch and the drawing room becomes a
            # lounge-cum-dining (common Pakistani practice) instead of failing the brief
            front_need = ((prog.cars * CAR_BAY_MIN_W + 0.5) if prog.cars else 8.0) + \
                (DRAWING_MIN_W if prog.drawing else 0.0) + 10.0 + (4.0 if prog.powder else 0.0) + \
                9.5 * len(meta.get("gf_extra_front") or []) + (8.5 if narrow else 0.0) + \
                (_court_w(W) if v.concept in ("front_court", "twin_court") else 0.0)
            dining_in_lounge = bool(prog.dining) and (lounge_dining or front_need > W + 1e-6)
            hub = fb.add("TV LOUNGE / DINING" if dining_in_lounge else "TV LOUNGE", "lounge", hub_x, bands.yM,
                         hub_w, bands.dM)
        else:
            big = hub_w * bands.dM >= 140 or (hub_w * bands.dM >= 80 and _upper_lounge_asked(brief, lv))
            if narrow and not _upper_lounge_asked(brief, lv):
                # narrow plot: bedrooms front and back, party walls at the sides - no window for a lounge here
                big = False
            hub = fb.add("UPPER LOUNGE" if big else "LOBBY", "lounge" if big else "lobby", hub_x, bands.yM, hub_w, bands.dM)
        hub_id = hub["id"]
        # middle bedroom column (single storey, no stair): bedroom at the front, its bath behind
        if mid_beds:
            counters["bed"] += 1
            counters["bath"] += 1
            well = not site.passages
            bath_l = MID_WELL_L if well else 6.0
            if well and bands.dM - bath_l < 9.0:
                return _fail("middle bedroom: no room for its air-well")
            bed = fb.add(f"BEDROOM {counters['bed']}", "bedroom", st_x, bands.yM, stair_w, _r(bands.dM - bath_l),
                         door_from=hub_id)
            bath_y, bath_w = _r(bands.yM + bands.dM - bath_l), 6.25 if well else stair_w
            outer = st_x if st_x < site.x0 + W / 2 else _r(st_x + stair_w - bath_w)
            fb.add(f"BATH {counters['bath']}", "bath", outer, bath_y, bath_w, bath_l, door_from=bed["id"])
            if well:
                fb.add("OTS", "ots", _r(st_x + bath_w) if outer == st_x else st_x, bath_y, _r(stair_w - bath_w), bath_l)
        # stair column
        if has_stair:
            if lv == 0:
                fb.add("STAIRWELL", "stair", st_x, bands.yM, stair_w, stair_l, door_from=hub_id)
            else:
                fb.add("STAIRWELL", "stair", st_x, bands.yM, stair_w, stair_l, door_from=hub_id)
            if rear_cell_l > 0:
                if v.stair_rear == "ots":
                    fb.add("OTS", "ots", st_x, _r(bands.yM + stair_l), stair_w, rear_cell_l)
                else:
                    fb.add("STORE", "store", st_x, _r(bands.yM + stair_l), stair_w, rear_cell_l, door_from=hub_id)
        # service column
        ups = list(spec[lv].get("svc_rooms", []))
        gf_pending = list(meta.get("gf_svc_extra") or []) if lv == 0 else []
        for s, y0, l in seg:
            if s == "OTS":
                if gf_pending and l >= 5.5:
                    # a ground-floor room the brief asks for (prayer room / study) takes the air-well slot; it keeps
                    # the side passage wall for its window
                    nm, tp = gf_pending.pop(0)
                    fb.add(nm, tp, svc_x, y0, svc_w, l, door_from=hub_id)
                    continue
                fb.add("OTS", "ots", svc_x, y0, svc_w, l)
                continue
            if lv == 0:
                nm, tp = {"K": ("KITCHEN", "kitchen"), "DK": ("DIRTY KITCHEN", "dirty_kitchen"),
                          "PW": ("POWDER ROOM", "powder")}[s]
                door = hub_id
                if s == "DK" and any(r["name"] == "KITCHEN" for r in fb.rooms):
                    k = next(r for r in fb.rooms if r["name"] == "KITCHEN")
                    if abs(k["y_ft"] + k["l_ft"] - y0) < 0.02:
                        door = k["id"]
                if s == "K" and gf_pending and l >= 17.0 and svc_w * (l - 6.5) >= 70.0:
                    # a long kitchen gives up its far end to the requested ground-floor room
                    extra_l = 6.5
                    fb.add(nm, tp, svc_x, y0, svc_w, _r(l - extra_l), door_from=door)
                    xn, xt = gf_pending.pop(0)
                    fb.add(xn, xt, svc_x, _r(y0 + l - extra_l), svc_w, extra_l, door_from=hub_id)
                    continue
                if s == "DK" and l > 0 and svc_w / l > 2.4 and svc_w - max(8.0, l * 1.6) >= 4.0:
                    # a wide, shallow slot (1 Kanal: 18'-6" x 7'): the dirty kitchen keeps a usable shape on the outer
                    # wall (window) and the rest of the strip becomes a pantry it opens into
                    dk_w = _r(min(max(8.0, l * 1.6), svc_w - 4.0))
                    outer_left = abs(svc_x - site.x0) < 0.01
                    dk_x = svc_x if outer_left else _r(svc_x + svc_w - dk_w)
                    pa_x = _r(svc_x + dk_w) if outer_left else svc_x
                    dk = fb.add(nm, tp, dk_x, y0, dk_w, l, door_from=door)
                    fb.add("PANTRY", "store", pa_x, y0, _r(svc_w - dk_w), l, door_from=dk["id"])
                    continue
                fb.add(nm, tp, svc_x, y0, svc_w, l, door_from=door)
            elif ups:
                nm, tp = ups.pop(0)
                # the upper portion's own kitchen is a second kitchen, not the house's main kitchen
                fb.add(nm, tp, svc_x, y0, svc_w, l, door_from=hub_id,
                       **({"role": "kitchenette", "portion_kitchen": True} if tp == "kitchen" else {}))
            else:
                prev = fb.rooms[-1] if fb.rooms else None
                if prev and prev["name"] == "TERRACE" and abs(prev["x_ft"] - svc_x) < 0.01 and \
                        abs(prev["y_ft"] + prev["l_ft"] - y0) < 0.02:
                    prev["l_ft"] = _r(prev["l_ft"] + l)
                elif lv >= 2 and any(r["type"] == "terrace" and abs(r["x_ft"] - svc_x) < 0.01 and r["y_ft"] <= y0 + 0.01 < r["y_ft"] + r["l_ft"]
                                     for r in floors[-1]["rooms"]):
                    fb.add("OPEN", "open", svc_x, y0, svc_w, l)
                else:
                    fb.add("TERRACE", "terrace", svc_x, y0, svc_w, l, door_from=hub_id)
        left_extras = ups

        # front band
        if lv == 0:
            units: List[Dict[str, Any]] = []
            porch_name = "CAR PORCH" if prog.cars else "BIKE PORCH" if prog.bikes else "VERANDAH"
            bike_w = BIKE_BAY_W * prog.bikes
            porch_id = f"{p}_{porch_name.lower().replace(' ', '_')}"
            if prog.cars:
                pw = prog.cars * CAR_BAY_W + 0.5 + bike_w
                # a short porch: the car stands beside the entrance door, not in front of it, so it needs the width
                beside = 11.0 if prog.cars == 1 and not has_stair and bands.dF < 16.5 and W >= 24.5 else 0.0
                pw = max(pw, beside)
                units.append({"kind": "room", "name": "CAR PORCH", "type": "car_porch",
                              "min": max(beside, prog.cars * CAR_BAY_MIN_W + 0.5 + (0.0 if bands.dF >= 23.0 else min(bike_w, BIKE_BAY_W))), "pref": pw,
                              "max": min(pw + 8.0, max(440.0, 220.0 * prog.cars) / bands.dF,
                                         max(PORCH_MAX_W, 12.0 * prog.cars)), "weight": 0.2,
                              "needs_door": False})
            else:
                # no car: an open entrance verandah in front of the lounge carries the main door (and its light)
                # (with motorbikes it is a bike porch: narrower than a car's, room to walk past the bikes)
                units.append({"kind": "room", "name": porch_name, "type": "porch",
                              "min": max(6.0 if narrow else 8.0, bike_w + 3.5 if prog.bikes else 0.0),
                              "pref": max(8.0 if narrow else 10.0, bike_w + 4.0 if prog.bikes else 0.0),
                              "max": min(18.5 if (narrow or prog.bikes or (W < 31.0 and not prog.drawing)) else 14.0,
                                         # a shallow verandah is kept short (plan engine: at most 2.5 to 1)
                                         max(8.0, 2.45 * bands.dF) if not has_stair and not prog.bikes else 99.0),
                              "weight": 0.2, "needs_door": False})
            if narrow:
                units.append({"kind": "room", "name": "KITCHEN", "type": "kitchen", "min": 8.0, "pref": 9.5,
                              "max": 12.0, "weight": 0.5})
            if prog.drawing:
                units.append({"kind": "room", "name": "DRAWING ROOM", "type": "drawing",
                              "min": DRAWING_MIN_W if W >= 28 else 9.0,
                              "pref": DRAWING_PREF_W, "max": DRAWING_MAX_W, "weight": 1.0,
                              "door_from": porch_id})
            if powder_front:
                units.append({"kind": "room", "name": "POWDER ROOM", "type": "powder", "min": 4.0, "pref": 4.5,
                              "max": 5.5, "weight": 0.0,
                              # no drawing room: the guest / driver washroom opens from the car porch (verandah)
                              "door_from": f"{p}_drawing_room" if prog.drawing else porch_id})
            for nm, tp in meta["gf_extra_front"]:
                units.append({"kind": "room", "name": nm, "type": tp, "min": 9.5, "pref": 10.5, "max": 11.5,
                              "weight": 0.2, "door_from": porch_id})
                if nm == "SERVANT QUARTER" and prog.servant_bath:
                    units.append({"kind": "room", "name": "SERVANT BATH", "type": "bath", "min": 5.0, "pref": 5.0,
                                  "max": 6.0, "weight": 0.0, "door_from": f"{p}_servant_quarter"})
            if prog.dining and not dining_in_lounge:
                units.append({"kind": "room", "name": "DINING", "type": "dining", "min": 10.0, "pref": 11.0,
                              "max": 14.0, "weight": 0.6})
            n_front = spec[0]["beds"] - min(spec[0]["beds"], meta["rear_cap"]) - mid_beds
            for i in range(n_front):
                units.append({"kind": "suite", "i": 0})
            for u in units:
                if u.get("name") == porch_name:
                    u["touch_hub"] = True
                    # the porch is often the lounge's only daylight: room for the entrance door and a window
                    u["min_overlap"] = DOOR_OVERLAP
            units.append({"kind": "filler", "name": "SIDE LAWN", "type": "lawn",
                          **({"min": _court_w(W)} if v.concept in ("front_court", "twin_court") else {})})
            porch_u = [u for u in units if u.get("name") == porch_name]
            rest_u = [u for u in units if u.get("name") != porch_name and u["kind"] != "filler"]
            fill_u = [u for u in units if u["kind"] == "filler"]
            orders = []
            for perm in itertools.permutations(range(len(rest_u))):
                seq = [rest_u[i] for i in perm]
                orders.append((porch_u + seq + fill_u) if v.porch_left else (fill_u + seq + porch_u))
                orders.append((porch_u + seq + fill_u) if not v.porch_left else (fill_u + seq + porch_u))
                if len(orders) >= 12:
                    break
            if porch_u:
                for k in range(0, len(rest_u) + 1):
                    orders.append(rest_u[:k] + porch_u + rest_u[k:] + fill_u)
                    orders.append(fill_u + rest_u[:k] + porch_u + rest_u[k:])
            ok = False
            st_opts = [("L",), ("R",), ("B",)] if any(u["kind"] == "suite" for u in units) else [("B",)]
            for mo, order, st_f in itertools.product((v.porch_ov,), orders, st_opts):
                for u in order:
                    if u.get("name") == porch_name:
                        u["min_overlap"] = mo
                snap = copy.deepcopy(fb.rooms)
                snapc = dict(counters)
                if _fill_band_suites(fb, site, bands.yF, bands.dF, bands.yM, hub_x, hub_x1, hub_id, order,
                                     st_f, counters, "FRONT LAWN"):
                    # the drawing room must touch the porch it opens onto
                    pr = next((r for r in fb.rooms if r["name"] == porch_name), None)
                    dr = next((r for r in fb.rooms if r["name"] == "DRAWING ROOM"), None)
                    # ...and a front powder room must touch the room its door opens from (else unreachable)
                    pw = next((r for r in fb.rooms if r["name"] == "POWDER ROOM"), None)
                    pw_host = next((r for r in fb.rooms if pw is not None and r["id"] == pw.get("door_from")), None)
                    def _side_by_side(a, c):
                        return abs(a["x_ft"] - (c["x_ft"] + c["w_ft"])) < 0.02 or abs(c["x_ft"] - (a["x_ft"] + a["w_ft"])) < 0.02
                    pw_ok = pw is None or pw_host is None or _side_by_side(pw, pw_host)
                    # every other front room that opens from the porch (servant quarter, study, prayer room ...)
                    # must touch it; one that does not may open from the lounge behind it instead
                    if pw_ok and pr is not None:
                        for fr_ in [r for r in fb.rooms if r.get("door_from") == pr["id"] and r is not pr
                                    and r["name"] not in ("DRAWING ROOM", "POWDER ROOM")
                                    and abs(r["y_ft"] - bands.yF) < 0.05]:
                            if _side_by_side(fr_, pr):
                                continue
                            if fr_["type"] in ("study", "room") and \
                                    _overlap(fr_["x_ft"], fr_["x_ft"] + fr_["w_ft"], hub_x, hub_x1) >= DOOR_OVERLAP:
                                fr_["door_from"] = hub_id
                            else:
                                pw_ok = False
                                break
                    if pw_ok and (not pr or not dr or abs(dr["x_ft"] - (pr["x_ft"] + pr["w_ft"])) < 0.02 or
                                  abs(pr["x_ft"] - (dr["x_ft"] + dr["w_ft"])) < 0.02 or
                                  _overlap(dr["x_ft"], dr["x_ft"] + dr["w_ft"], hub_x, hub_x1) >= DOOR_OVERLAP):
                        ok = True
                        break
                fb.rooms = snap
                counters.clear()
                counters.update(snapc)
            if not ok and prog.dining and not dining_in_lounge:
                # the widths add up but the rooms do not line up: the lounge is also the dining space
                return build_variant(prog, site, bands, spec, v, brief, lounge_dining=True)
            if not ok:
                return _fail("front band")
            hub = next(r for r in fb.rooms if r["id"] == hub_id)   # failed tries restored copies: use the live lounge
            if True:
                pr = next(r for r in fb.rooms if r["name"] == porch_name)
                if prog.cars:
                    pr["cars"] = prog.cars
                elif prog.bikes:
                    pr["cars"] = 0
                if prog.bikes:
                    pr["bikes"] = prog.bikes
                _add_driveway(fb, pr, bool(prog.cars))
                if _overlap(pr["x_ft"], pr["x_ft"] + pr["w_ft"], hub_x, hub_x1) < DOOR_OVERLAP:
                    return _fail()
                hub["door_from"] = pr["id"]
                # drawing room must touch the porch it opens onto
                dr = next((r for r in fb.rooms if r["name"] == "DRAWING ROOM"), None)
                if dr and abs(dr["x_ft"] - (pr["x_ft"] + pr["w_ft"])) > 0.02 and abs(pr["x_ft"] - (dr["x_ft"] + dr["w_ft"])) > 0.02:
                    dr["door_from"] = hub_id
                    if _overlap(dr["x_ft"], dr["x_ft"] + dr["w_ft"], hub_x, hub_x1) < DOOR_OVERLAP:
                        return _fail()
            else:
                hub["door_from"] = f"{p}_front_lawn"
            # a front-band powder room is a strip as deep as the band: the street end (window on the front
            # setback) is the powder room, the rest a store opening from the lounge
            pwr = next((r for r in fb.rooms if r["name"] == "POWDER ROOM" and abs(r["y_ft"] - bands.yF) < 0.02), None)
            if pwr is not None and pwr["l_ft"] > 8.0:
                pw_l = 6.0
                store_l = _r(pwr["l_ft"] - pw_l)
                pwr["l_ft"] = pw_l
                sx0, sx1 = pwr["x_ft"], pwr["x_ft"] + pwr["w_ft"]
                behind = [r for r in fb.rooms if abs(r["y_ft"] - bands.yM) < 0.02 and
                          _overlap(sx0, sx1, r["x_ft"], r["x_ft"] + r["w_ft"]) >= 3.0 and
                          str(r.get("type")) in ("lounge", "kitchen")]
                behind.sort(key=lambda r: 0 if r["id"] == hub_id else 1)
                fb.add("STORE", "store", pwr["x_ft"], _r(pwr["y_ft"] + pw_l), pwr["w_ft"], store_l,
                       door_from=behind[0]["id"] if behind else pwr["door_from"])
            if prog.stair_from_porch:
                # the upper portion's own entrance: the stair opens from the car porch, not from the family lounge
                stw = next((r for r in fb.rooms if r["type"] == "stair"), None)
                pr_ = next((r for r in fb.rooms if r["name"] == porch_name), None)
                if not stw or not pr_ or abs(pr_["y_ft"] + pr_["l_ft"] - stw["y_ft"]) > 0.05 or \
                        _overlap(pr_["x_ft"], pr_["x_ft"] + pr_["w_ft"], stw["x_ft"], stw["x_ft"] + stw["w_ft"]) < DOOR_OVERLAP:
                    return _fail("stair not reachable from the porch")
                stw["door_from"] = pr_["id"]
                stw["name"] = "STAIRWELL (SEPARATE ACCESS)"     # not "PORCH": names decide room roles
                stw["role"] = "staircase"
            upper_built["front"] = True
        else:
            fbeds = spec[lv].get("front_beds", 0)
            extra_units = [{"kind": "room", "name": nm, "type": tp, "min": 9.5, "pref": 10.5, "max": 13.0,
                            "weight": 0.3} for nm, tp in left_extras]
            if fbeds > 0 or extra_units:
                # a front balcony only where the room behind it keeps a bedroom's depth (narrow 4 marla bands)
                bal = BALCONY_D if bands.dF - BALCONY_D >= 9.5 else 0.0
                if bal:
                    fb.add("BALCONY", "balcony", site.x0, bands.yF, W, bal)
                units = [{"kind": "suite", "i": i} for i in range(fbeds)] + extra_units
                if not fbeds:
                    units.append({"kind": "room", "name": "FRONT TERRACE", "type": "terrace", "min": 3.0, "pref": 3.0,
                                  "max": 60.0, "weight": 1.0})
                else:
                    units.append({"kind": "filler", "name": "FRONT TERRACE" if front_built_below else "OPEN",
                                  "type": "terrace" if front_built_below else "open"})
                # upper rooms only over built ground: a side lawn beside the porch stays open above
                import dataclasses as _dc
                fsite = site
                gf_rooms = floors[0]["rooms"] if floors else []
                for lawn in [r for r in gf_rooms if r.get("type") == "lawn" and r.get("name") == "SIDE LAWN"
                             and abs(r["y_ft"] - bands.yF) < 0.05 and r["w_ft"] > 0.5]:
                    lx0, lx1 = lawn["x_ft"], lawn["x_ft"] + lawn["w_ft"]
                    if abs(lx1 - fsite.x1) < 0.05:
                        fsite = _dc.replace(fsite, x1=_r(lx0))
                    elif abs(lx0 - fsite.x0) < 0.05:
                        fsite = _dc.replace(fsite, x0=_r(lx1))
                    else:
                        continue
                    fb.add("OPEN", "open", lx0, _r(bands.yF + bal), lawn["w_ft"], _r(bands.dF - bal))
                if bal and (fsite.x0 != site.x0 or fsite.x1 != site.x1):
                    for r_b in fb.rooms:
                        if r_b["name"] == "BALCONY" and abs(r_b["y_ft"] - bands.yF) < 0.05:
                            r_b["x_ft"], r_b["w_ft"] = fsite.x0, _r(fsite.x1 - fsite.x0)
                        elif r_b["name"] == "OPEN" and abs(r_b["y_ft"] - (bands.yF + bal)) < 0.05 and \
                                (r_b["x_ft"] >= fsite.x1 - 0.05 or r_b["x_ft"] + r_b["w_ft"] <= fsite.x0 + 0.05):
                            r_b["y_ft"], r_b["l_ft"] = bands.yF, bands.dF
                ok = False
                for combo in (("R", "L"), ("L", "R"), ("L", "L"), ("R", "R"), ("R", "B"), ("B", "L"), ("B", "B")):
                    snap = copy.deepcopy(fb.rooms)
                    snapc = dict(counters)
                    if _fill_band_suites(fb, fsite, _r(bands.yF + bal), _r(bands.dF - bal), bands.yM,
                                         hub_x, hub_x1, hub_id, units, combo, counters, "FRONT TERRACE"):
                        ok = True
                        break
                    fb.rooms = snap
                    counters.clear()
                    counters.update(snapc)
                if not ok:
                    return _fail()
                bed0 = next((r for r in fb.rooms if r["type"] in ("bedroom", "study", "room", "terrace")
                             and bands.yF + 0.1 < r["y_ft"] < bands.yM and r["name"] != "BALCONY"), None)
                bal_r = next((r for r in fb.rooms if r["name"] == "BALCONY"), None)
                if bed0 is not None and bed0["type"] != "terrace" and bal_r is not None:
                    bal_r["door_from"] = bed0["id"]
                upper_built[f"front{lv}"] = True
            else:
                if front_built_below and floors:
                    # a terrace only over rooms that are really built below (the band may be partly open there);
                    # a run of built space the lounge can reach is a terrace, the rest is open
                    below = [r for r in floors[-1]["rooms"] if bands.yF - 0.01 <= r["y_ft"] < bands.yM - 0.01
                             and r["type"] not in ("terrace", "open", "balcony", "lawn", "ots", "side_passage")]
                    ivs = sorted((r["x_ft"], r["x_ft"] + r["w_ft"]) for r in below)
                    runs: List[List[float]] = []
                    for a, b in ivs:
                        if runs and a <= runs[-1][1] + 0.05:
                            runs[-1][1] = max(runs[-1][1], b)
                        else:
                            runs.append([a, b])
                    x = site.x0
                    for a, b in runs + [[site.x0 + W, site.x0 + W]]:
                        a, b = max(a, site.x0), min(b, site.x0 + W)
                        if a > x + 0.05:
                            fb.add("OPEN", "open", x, bands.yF, _r(a - x), bands.dF)
                        if b > a + 0.05:
                            reach = _overlap(a, b, hub_x, hub_x1) >= DOOR_OVERLAP
                            fb.add("FRONT TERRACE" if reach else "OPEN", "terrace" if reach else "open", a, bands.yF,
                                   _r(b - a), bands.dF, door_from=hub_id if reach else None)
                        x = max(x, b)
                elif front_built_below:
                    fb.add("FRONT TERRACE", "terrace", site.x0, bands.yF, W, bands.dF, door_from=hub_id)
                else:
                    fb.add("OPEN", "open", site.x0, bands.yF, W, bands.dF)
                upper_built[f"front{lv}"] = False
            front_built_below = bool(upper_built.get(f"front{lv}"))
        # rear band
        n_rear = min(spec[lv]["beds"], meta["rear_cap"]) if lv == 0 else spec[lv].get("rear_beds", 0)
        if lv > 0 and gf_rear_slots and gf_rear_slots[0]["kind"] == "lobby":
            if n_rear > gf_rear_slots[0]["slots"]:
                return _fail("upper rear has more bedrooms than ground-floor slots")
            if n_rear == 0:
                fb.add("REAR TERRACE" if rear_built_below else "OPEN", "terrace" if rear_built_below else "open", site.x0, bands.yR,
                       W, bands.dR, door_from=hub_id if rear_built_below else None)
            elif not _lobby_rear(fb, site, bands, gf_rear_slots[0]["slots"], n_rear, hub_x, hub_x1, hub_id, counters, rear_built_below):
                return _fail("upper bedroom lobby")
            rear_built_below = n_rear > 0
            upper_built[f"rear{lv}"] = n_rear > 0
        elif lv > 0 and gf_rear_slots:
            need = n_rear
            for sl in gf_rear_slots:
                if sl["kind"] == "suite" and need > 0:
                    counters["bed"] += 1
                    counters["bath"] += 1
                    _suite(fb, sl["x"], bands.yR, sl["w"], bands.dR, bands.yM, sl["st"], f"BEDROOM {counters['bed']}",
                           f"BATH {counters['bath']}", hub_id)
                    need -= 1
                elif sl["kind"] == "suite" and rear_built_below:
                    door = hub_id if _overlap(sl["x"], sl["x"] + sl["w"], hub_x, hub_x1) >= DOOR_OVERLAP else None
                    fb.add("REAR TERRACE" if door else "OPEN", "terrace" if door else "open", sl["x"], bands.yR,
                           sl["w"], bands.dR, door_from=door)
                else:
                    fb.add("OPEN", "open", sl["x"], bands.yR, sl["w"], bands.dR)
            if need > 0:
                return _fail("upper rear has more bedrooms than ground-floor slots")
            rear_built_below = n_rear > 0
            upper_built[f"rear{lv}"] = n_rear > 0
        elif n_rear > 0:
            units = [{"kind": "suite", "i": i} for i in range(n_rear)]
            units.append({"kind": "filler", "name": "REAR COURT" if lv == 0 else "OPEN",
                          "type": "lawn" if lv == 0 else "open",
                          **({"min": _court_w(W)} if lv == 0 and v.concept in ("rear_court", "twin_court") else {})})
            if v.garden_way and lv == 0:
                # the strip lies behind the kitchen column: kitchen (or its air-well) -> strip -> rear lawn
                units[-1].update(min=GARDEN_WAY_W, name="REAR PASSAGE", type="side_passage")
                units = units if v.mirror else units[-1:] + units[:-1]
            elif v.porch_left:
                units = units[-1:] + units[:-1]
            snap_r, snapc_r = copy.deepcopy(fb.rooms), dict(counters)
            if not _fill_band_suites(fb, site, bands.yR, bands.dR, bands.yM, hub_x, hub_x1, hub_id, units,
                                     v.suite_types, counters, "REAR LAWN"):
                # the suites cannot all open off the lounge: a short bedroom lobby between them serves them
                fb.rooms = snap_r
                counters.clear()
                counters.update(snapc_r)
                hub = next(r for r in fb.rooms if r["id"] == hub_id)      # the restored copy is the live lounge
                if lv != 0 or not _lobby_rear(fb, site, bands, n_rear, n_rear, hub_x, hub_x1, hub_id, counters):
                    return _fail("rear band: no lobby variant")
            upper_built[f"rear{lv}"] = True
            if lv == 0:
                gf_rear_slots = list(fb.last_slots)
                rear_built_below = True
                if prog.servant and prog.servant_gf_rear:
                    court = next((r for r in fb.rooms if r["name"] == "REAR COURT" and r["w_ft"] >= 8.0
                                  and r["l_ft"] >= 14.0), None)
                    if court is None:
                        return _fail("no rear court for the servant block")
                    cx0, cx1 = court["x_ft"], court["x_ft"] + court["w_ft"]
                    above = [r for r in fb.rooms if abs(r["y_ft"] + r["l_ft"] - court["y_ft"]) < 0.05 and
                             _overlap(cx0, cx1, r["x_ft"], r["x_ft"] + r["w_ft"]) >= DOOR_OVERLAP and
                             r["type"] in ("kitchen", "lounge", "lobby", "corridor", "store")]
                    above.sort(key=lambda r: {"kitchen": 0, "corridor": 1, "lobby": 2, "lounge": 3}.get(r["type"], 4))
                    if not above:
                        return _fail("servant block has no door")
                    # top row: a small service corridor off the kitchen (a bedroom or bath may not open into a
                    # kitchen) on the inner side and the servant bath (<= 35 sq ft, <= 6 ft wide, vent on the side
                    # setback) on the outer side; the quarter below takes the full width
                    cw, cl = court["w_ft"], court["l_ft"]
                    xa, ya = court["x_ft"], court["y_ft"]
                    row_l = 6.0                     # bath ~5.5 x 6 ft (33 sq ft): shower, WC and basin clear of the door
                    out_right = abs(xa + cw - site.x1) < abs(xa - site.x0)
                    cor_w = 4.0                     # a door to the kitchen needs >= 3.25 ft of shared wall
                    cor_x = xa if out_right else _r(xa + cw - cor_w)          # inner side
                    k_above = above[0]
                    if _overlap(cor_x, cor_x + cor_w, k_above["x_ft"], k_above["x_ft"] + k_above["w_ft"]) < DOOR_OVERLAP:
                        return _fail("servant corridor not under the kitchen")
                    q_l = _r(cl - row_l)
                    if cw * q_l < 70.0 or q_l < 8.0:
                        return _fail("servant block too small")
                    fb.rooms.remove(court)
                    psg = fb.add("SERVICE CORRIDOR", "corridor", cor_x, ya, cor_w, row_l, door_from=k_above["id"])
                    sq = fb.add("SERVANT QUARTER", "servant_quarter", xa, _r(ya + row_l), cw, q_l, door_from=psg["id"])
                    rest_w = _r(cw - cor_w)
                    rest_x = _r(xa + cor_w) if out_right else xa
                    if prog.servant_bath and rest_w >= 3.5:
                        bath_w = min(6.0, rest_w)
                        bx = _r(rest_x + rest_w - bath_w) if out_right else rest_x
                        fb.add("SERVANT BATH", "bath", bx, ya, bath_w, row_l, door_from=sq["id"])
                        if rest_w - bath_w > 0.01:
                            ox = rest_x if out_right else _r(rest_x + bath_w)
                            fb.add("OPEN", "open", ox, ya, _r(rest_w - bath_w), row_l)
                    elif rest_w > 0.01:
                        fb.add("OPEN", "open", rest_x, ya, rest_w, row_l)
        else:
            if lv == 0:
                return _fail()
            fb.add("REAR TERRACE", "terrace", site.x0, bands.yR, W, bands.dR, door_from=hub_id)
            upper_built[f"rear{lv}"] = False
        if lv > 0 and not any(r.get("door_from") == hub_id and r["type"] in ("terrace", "balcony", "open")
                              for r in fb.rooms):
            # nothing opens onto the upper lounge from outside: it opens from the stair landing instead
            stw = next(r for r in fb.rooms if r["type"] == "stair")
            stw.pop("door_from", None)
            hub["door_from"] = stw["id"]
        floors.append({"level": lv, "label": ["GROUND FLOOR", "FIRST FLOOR", "SECOND FLOOR"][lv], "rooms": fb.rooms})

    if prog.storeys >= 2:
        roof = _build_roof(prog, site, bands, floors[-1], meta, (st_x, stair_w, stair_l), (hub_x, hub_x1), v)
        if roof is None:
            return _fail()
        floors.append(roof)
    return {"floors": floors, "hub_x": (hub_x, hub_x1), "stair": (st_x, bands.yM, stair_w, stair_l) if has_stair else None}


def _add_driveway(fb: FloorBuilder, porch: Dict[str, Any], cars: bool) -> None:
    """Paved driveway from the gate to the car porch (full porch width), or a 4 ft paved path from the gate to
    the entrance verandah; the front lawn keeps the rest of the front strip."""
    lawn = next((r for r in fb.rooms if r["name"] == "FRONT LAWN" and r["y_ft"] < 0.05), None)
    if lawn is None or lawn["l_ft"] < 0.5:
        return
    if cars:
        dx0, dx1 = porch["x_ft"], porch["x_ft"] + porch["w_ft"]
        name = "DRIVEWAY"
    else:
        mid = porch["x_ft"] + porch["w_ft"] / 2.0
        dx0, dx1 = _r(mid - 2.0), _r(mid + 2.0)
        name = "FRONT PATH"
    lx0, lx1 = lawn["x_ft"], lawn["x_ft"] + lawn["w_ft"]
    dx0, dx1 = max(lx0, dx0), min(lx1, dx1)
    if dx1 - dx0 < 3.0:
        return
    fb.rooms.remove(lawn)
    if dx0 - lx0 > 0.25:
        fb.add("FRONT LAWN", "lawn", lx0, 0.0, _r(dx0 - lx0), lawn["l_ft"])
    fb.add(name, "driveway", dx0, 0.0, _r(dx1 - dx0), lawn["l_ft"], gate=True)
    if lx1 - dx1 > 0.25:
        fb.add("FRONT LAWN", "lawn", dx1, 0.0, _r(lx1 - dx1), lawn["l_ft"])


def _split_kitchen(floors: List[Dict[str, Any]], hub_types=("lounge", "lobby")) -> Optional[List[Dict[str, Any]]]:
    """A kitchen that fills a wide service column (19 ft and more) becomes a kitchen on the outer wall with a dining space between
    it and the lounge. None when there is nothing to split."""
    out = copy.deepcopy(floors)
    rooms = out[0]["rooms"]
    kit = next((r for r in rooms if r.get("name") == "KITCHEN" and r.get("type") == "kitchen"), None)
    if kit is None or kit["w_ft"] < 19.0 or kit["l_ft"] < 9.0 or any(r.get("door_from") == kit["id"] for r in rooms):
        return None
    hub = next((r for r in rooms if r["id"] == kit.get("door_from") and r.get("type") in hub_types), None)
    if hub is None:
        return None
    x0, w = kit["x_ft"], kit["w_ft"]
    kw = _r(min(12.0, w - 9.0))
    hub_right = hub["x_ft"] >= x0 + w - 0.05
    if not hub_right and hub["x_ft"] + hub["w_ft"] > x0 + 0.05:
        return None
    named = any(r.get("type") == "dining" or "DINING" in str(r.get("name", "")) for r in rooms)
    din = dict(kit, id=kit["id"].replace("kitchen", "breakfast" if named else "dining"), name="BREAKFAST ROOM" if named else "DINING", type="dining",
               x_ft=_r(x0 + kw) if hub_right else x0, w_ft=_r(w - kw))
    kit.update(x_ft=x0 if hub_right else _r(x0 + w - kw), w_ft=kw, door_from=din["id"])
    rooms.insert(rooms.index(kit), din)
    return out


def _outdoor_frame(fb: FloorBuilder, site: Site, bands: Bands, lv: int) -> None:
    fb.add("FRONT LAWN" if lv == 0 else "OPEN", "lawn" if lv == 0 else "open", 0.0, 0.0, site.plot_w, bands.yF)
    lawns = site.lawn_strips or []
    for a, b in site.passages:
        if (a, b) in lawns:
            fb.add("SIDE LAWN" if lv == 0 else "OPEN", "lawn" if lv == 0 else "open", a, bands.yF, b - a,
                   _r(bands.yE - bands.yF))
            continue
        if b - a >= 9.0:                   # wide enough to be a garden, not a passage
            fb.add("SIDE LAWN" if lv == 0 else "OPEN", "lawn" if lv == 0 else "open", a, bands.yF, b - a, _r(bands.yE - bands.yF))
            continue
        fb.add("SIDE PASSAGE", "side_passage", a, bands.yF, b - a, _r(bands.yE - bands.yF))
    fb.add("REAR LAWN" if lv == 0 else "OPEN", "lawn" if lv == 0 else "open", 0.0, bands.yE, site.plot_w,
           round(site.plot_l - bands.yE, 2))


_ROOF_SRC: List[Dict[str, Any]] = []


def _merge_pieces(rooms: List[Dict[str, Any]], names=("ROOF TERRACE", "OPEN")) -> List[Dict[str, Any]]:
    """Joins neighbouring pieces of the same kind that share a whole edge into one rectangle."""
    refs = {r.get("door_from") for r in rooms}
    changed = True
    while changed:
        changed = False
        for a in rooms:
            if a["name"] not in names:
                continue
            for b in rooms:
                if b is a or b["name"] != a["name"] or b["type"] != a["type"]:
                    continue
                same_row = abs(a["y_ft"] - b["y_ft"]) < 0.02 and abs(a["l_ft"] - b["l_ft"]) < 0.02
                same_col = abs(a["x_ft"] - b["x_ft"]) < 0.02 and abs(a["w_ft"] - b["w_ft"]) < 0.02
                if same_row and abs(a["x_ft"] + a["w_ft"] - b["x_ft"]) < 0.02:
                    keep, drop = (b, a) if (b["id"] in refs and a["id"] not in refs) else (a, b)
                    if drop["id"] in refs:
                        continue
                    keep["x_ft"], keep["w_ft"] = a["x_ft"], _r(a["w_ft"] + b["w_ft"])
                elif same_col and abs(a["y_ft"] + a["l_ft"] - b["y_ft"]) < 0.02:
                    keep, drop = (b, a) if (b["id"] in refs and a["id"] not in refs) else (a, b)
                    if drop["id"] in refs:
                        continue
                    keep["y_ft"], keep["l_ft"] = a["y_ft"], _r(a["l_ft"] + b["l_ft"])
                else:
                    continue
                rooms.remove(drop)
                changed = True
                break
            if changed:
                break
    return rooms


def _roof_strip(fb, built, x, y, w, l):
    """Covers the rectangle with roof pieces that follow the rooms below: roof terrace over enclosed rooms,
    open air over terraces / balconies / courts."""
    _roof_fill(fb, x, y, w, l, _ROOF_SRC)


def _roof_fill(fb, x, y, w, l, below):
    x1, y1 = x + w, y + l
    for r in below:
        ax0, ay0 = max(x, r["x_ft"]), max(y, r["y_ft"])
        ax1, ay1 = min(x1, r["x_ft"] + r["w_ft"]), min(y1, r["y_ft"] + r["l_ft"])
        if ax1 - ax0 < 0.05 or ay1 - ay0 < 0.05:
            continue
        if r["type"] == "ots":
            fb.add("OTS", "ots", ax0, ay0, ax1 - ax0, ay1 - ay0)
        elif r["type"] in ("terrace", "balcony", "open", "lawn"):
            fb.add("OPEN", "open", ax0, ay0, ax1 - ax0, ay1 - ay0)
        else:
            fb.add("ROOF TERRACE", "terrace", ax0, ay0, ax1 - ax0, ay1 - ay0)


def _build_roof(prog, site, bands, top, meta, stair, hub_x, v) -> Optional[Dict[str, Any]]:
    lv = prog.storeys
    fb = FloorBuilder(lv, "rf")
    _outdoor_frame(fb, site, bands, lv)
    st_x, stair_w, stair_l = stair
    hx0, hx1 = hub_x
    rooms_below = [r for r in top["rooms"] if r["type"] not in ("lawn", "open", "side_passage")]
    frame = [r for r in top["rooms"] if r["type"] in ("open",) and site.x0 - 0.01 <= r["x_ft"] and
             r["x_ft"] + r["w_ft"] <= site.x1 + 0.01 and bands.yF - 0.01 <= r["y_ft"] < bands.yE - 0.01]
    _ROOF_SRC[:] = rooms_below + frame
    terrace = fb.add("ROOF TERRACE", "terrace", hx0, bands.yM, _r(hx1 - hx0), bands.dM)
    tid = terrace["id"]
    # everything in the middle band except the hub: mumty, OTS stays open, the rest is terrace
    for r in _ROOF_SRC:
        if not (bands.yM - 0.01 <= r["y_ft"] < bands.yR - 0.01):
            continue
        if r["id"].endswith("upper_lounge") or r["id"].endswith("lobby") or r["type"] in ("lounge", "lobby"):
            continue
        if r["type"] == "stair":
            fb.add("STAIR MUMTY", "mumty", r["x_ft"], r["y_ft"], r["w_ft"], r["l_ft"], door_from=tid)
        elif r["type"] == "ots":
            fb.add("OTS", "ots", r["x_ft"], r["y_ft"], r["w_ft"], r["l_ft"])
        elif r["type"] in ("terrace", "open", "balcony", "lawn"):
            fb.add("OPEN", "open", r["x_ft"], r["y_ft"], r["w_ft"], r["l_ft"])
        else:
            fb.add("ROOF TERRACE", "terrace", r["x_ft"], r["y_ft"], r["w_ft"], r["l_ft"])
    # front band follows the rooms below
    _roof_fill(fb, site.x0, bands.yF, site.build_w, bands.dF, _ROOF_SRC)
    rear_built = any(r["type"] == "bedroom" and r["y_ft"] >= bands.yR - 0.01 for r in rooms_below)
    roof_rooms = meta["roof_rooms"]
    if not roof_rooms:
        _roof_fill(fb, site.x0, bands.yR, site.build_w, bands.dR, _ROOF_SRC)
        return {"level": lv, "label": "ROOF", "rooms": _merge_pieces(fb.rooms)}
    if not rear_built:
        return _fail()
    # servant block in the rear band, starting under the hub so its door opens onto the roof terrace
    widths = []
    for nm, tp in roof_rooms:
        if tp == "servant_quarter":
            widths.append((nm, tp, 10.5, min(bands.dR, 11.5)))
        elif nm == "SERVANT BATH":
            widths.append((nm, tp, 6.0, 5.75))
        elif nm in ("MEDIA ROOM", "GAMES ROOM"):
            widths.append((nm, tp, 11.0 if nm == "MEDIA ROOM" else 10.0, min(bands.dR, 12.0)))
        elif nm == "LIBRARY":
            widths.append((nm, tp, 9.0, min(bands.dR, 10.0)))
        else:
            widths.append((nm, tp, 8.0, min(bands.dR, 8.5)))   # laundry / prayer room: room for its fittings
    block_w = sum(w for _, _, w, _ in widths)
    if block_w > site.build_w:
        return _fail()
    from shapely.geometry import box as _bx
    from shapely.ops import unary_union as _uu
    built = _uu([_bx(r["x_ft"], r["y_ft"], r["x_ft"] + r["w_ft"], r["y_ft"] + r["l_ft"]) for r in rooms_below
                 if r["type"] not in ("terrace", "open", "balcony", "ots", "lawn") and r["y_ft"] >= bands.yR - 0.01])
    deep = max(l for _, _, _, l in widths)
    cands = []
    x = site.x0
    while x + block_w <= site.x1 + 1e-6:
        cands.append(_r(x))
        x += 0.5
    cands.append(_r(site.x1 - block_w))
    cands.sort(key=lambda c: abs(c - (hx0 if not v.mirror else hx1 - block_w)))
    bx0 = None
    for c in cands:
        if _overlap(c, c + widths[0][2], hx0, hx1) < DOOR_OVERLAP:
            continue
        if _bx(c, bands.yR, c + block_w, bands.yR + deep).difference(built).area < 0.5:
            bx0 = c
            break
    if bx0 is None:
        return _fail("roof servant block not over built rooms")
    if bx0 > site.x0 + 0.01:
        _roof_strip(fb, built, site.x0, bands.yR, _r(bx0 - site.x0), bands.dR)
    x = bx0
    for nm, tp, w, l in widths:
        door = tid
        if nm == "SERVANT BATH":
            door = "rf_servant_quarter"
        fb.add(nm, tp, x, bands.yR, w, l, door_from=door)
        if l < bands.dR - 0.01:
            _roof_strip(fb, built, x, _r(bands.yR + l), w, _r(bands.dR - l))
        x = _r(x + w)
    if x < site.x1 - 0.01:
        _roof_strip(fb, built, x, bands.yR, _r(site.x1 - x), bands.dR)
    return {"level": lv, "label": "ROOF", "rooms": _merge_pieces(fb.rooms)}


# =============================================================================================
# 7. REQUIREMENT CHECK (wired into validation)
# =============================================================================================
def requirement_issues(layout: Dict[str, Any], prog: Programme) -> List[Dict[str, Any]]:
    out = []
    floors = [f for f in layout.get("floors", [])]

    def rooms_named(*keys, cat=None, lvl=None):
        res = []
        for f in floors:
            if lvl is not None and f.get("level") != lvl:
                continue
            for r in f.get("rooms", []):
                nm = str(r.get("name", "")).upper()
                if cat and r.get("category") != cat:
                    continue
                if not keys or any(k in nm for k in keys):
                    res.append(r)
        return res

    def is_family_bed(r):
        nm = str(r.get("name", "")).upper()
        return r.get("category") == "bedroom" and "SERVANT" not in nm

    def unmet(msg, lvl=None):
        out.append({"code": "REQUIREMENT_UNMET", "level": "error", "floor": lvl, "room": None, "message": msg})

    beds = [r for f in floors for r in f.get("rooms", []) if is_family_bed(r)]
    if len(beds) < prog.beds_total:
        unmet(f"{prog.beds_total} bedrooms requested, {len(beds)} designed")
    if prog.beds_pinned:
        for lvl, n in prog.beds_per_level.items():
            have = sum(1 for f in floors if f.get("level") == lvl for r in f.get("rooms", []) if is_family_bed(r))
            if have < n:
                unmet(f"{n} bedroom(s) requested on {_level_name(lvl)}, {have} designed", lvl)
    # each family bedroom has its own bath (attached)
    for f in floors:
        doors = f.get("doors") or []
        by_id = {r["id"]: r for r in f.get("rooms", [])}
        for b in [r for r in f.get("rooms", []) if is_family_bed(r)]:
            linked = set()
            for d in doors:
                ids = {d.get("room_id"), d.get("from_id")}
                if b["id"] in ids:
                    linked |= ids
            # bath directly or via the dressing
            ok = any(by_id.get(i, {}).get("category") == "bath" for i in linked)
            if not ok:
                for i in list(linked):
                    if by_id.get(i, {}).get("category") == "dressing":
                        for d in doors:
                            ids = {d.get("room_id"), d.get("from_id")}
                            if i in ids and any(by_id.get(j, {}).get("category") == "bath" for j in ids):
                                ok = True
            if not ok:
                unmet(f"{b['name']} on {_level_name(f.get('level', 0))} has no attached bath", f.get("level"))
    if prog.cars:
        porches = [r for r in rooms_named(cat="porch")]
        cars_drawn = sum(1 for f in floors for it in (f.get("furniture") or []) if "car" in str(it.get("type", "")).lower())
        def _cap(p):
            w_, l_ = float(p["w_ft"]), float(p["l_ft"])
            across = int((w_ - 0.5 + 0.01) // CAR_BAY_MIN_W) if l_ >= 13.0 else 0     # side by side
            along = int((l_ - 0.5 + 0.01) // CAR_BAY_MIN_W) if w_ >= 13.0 else 0      # parked sideways
            return max(across, along)
        cap = max([_cap(p) for p in porches] or [0])
        if not porches:
            unmet("car porch requested, none designed", 0)
        elif cap < prog.cars:
            unmet(f"car porch for {prog.cars} car(s) requested, the porch holds {cap}", 0)
        elif cars_drawn < prog.cars:
            out.append({"code": "CARS_NOT_DRAWN", "level": "warning", "floor": 0, "room": None,
                        "message": f"{prog.cars} car(s) requested, {cars_drawn} drawn in the porch"})
    checks = [
        (prog.drawing, ("DRAWING",), "drawing room"),
        (True, ("LOUNGE", "LIVING"), "family lounge"),
        (True, ("KITCHEN",), "kitchen"),
        (prog.dirty_kitchen, ("DIRTY", "MESS"), "dirty / mess kitchen"),
        (prog.dining, ("DINING",), "dining"),
        (prog.powder, ("POWDER",), "powder room"),
        (prog.servant, ("SERVANT QUARTER", "SERVANT ROOM"), "servant quarter"),
        (prog.servant and prog.servant_bath, ("SERVANT BATH",), "servant bath"),
        (prog.study, ("STUDY",), "study"),
        (prog.laundry, ("LAUNDRY",), "laundry"),
        (prog.prayer, ("PRAYER",), "prayer room"),
        (prog.gym, ("GYM",), "gym"),
        (prog.store, ("STORE",), "store"),
    ]
    for flag, keys, label in checks:
        if flag and not rooms_named(*keys):
            unmet(f"{label} requested, none designed")
    if prog.dirty_kitchen:
        for r in rooms_named("DIRTY", "MESS"):
            if r.get("category") in ("outdoor", "ots", "porch"):
                unmet("dirty kitchen must be an enclosed room")
    return out


def requirement_report(layout: Dict[str, Any], prog: Programme) -> List[Dict[str, Any]]:
    rows = []
    for it in prog.checklist():
        key = it["key"]
        found = []
        for f in layout.get("floors", []):
            for r in f.get("rooms", []):
                nm = str(r.get("name", "")).upper()
                cat = r.get("category")
                hit = {
                    "beds": cat == "bedroom" and "SERVANT" not in nm,
                    "bed_level": cat == "bedroom" and "SERVANT" not in nm and f.get("level") == it.get("level"),
                    "attached_baths": cat == "bath" and "SERVANT" not in nm and "POWDER" not in nm,
                    "cars": cat == "porch", "bikes": cat == "porch",
                    "drawing": "DRAWING" in nm, "lounge": "LOUNGE" in nm, "kitchen": "KITCHEN" in nm and "DIRTY" not in nm,
                    "dirty_kitchen": "DIRTY" in nm, "dining": "DINING" in nm, "powder": "POWDER" in nm,
                    "servant": "SERVANT QUARTER" in nm, "servant_bath": "SERVANT BATH" in nm, "study": "STUDY" in nm,
                    "laundry": "LAUNDRY" in nm, "prayer": "PRAYER" in nm, "gym": "GYM" in nm, "store": "STORE" in nm,
                }.get(key, False)
                if hit:
                    found.append(f"{r['name']} ({f.get('label', _level_name(f.get('level', 0)))})")
        need = it.get("count", 1)
        placed = len(found)
        if key == "bikes":
            placed = sum(1 for f in layout.get("floors", []) for x in (f.get("furniture") or []) if x.get("type") == "motorbike")
        if key == "cars":
            cars = sum(1 for f in layout.get("floors", []) for x in (f.get("furniture") or []) if "car" in str(x.get("type", "")).lower())
            placed = cars
        rows.append({"asked": it["item"], "placed": placed, "need": need, "met": placed >= need, "where": found[:6]})
    return rows


_PLACED_WORDS = [   # word in the brief's floor section -> room-name test, label
    (r"\bprayer|namaz|\bmasjid\b", lambda n: "PRAYER" in n, "prayer room"),
    (r"\bkitchen", lambda n: "KITCHEN" in n and "DIRTY" not in n, "kitchen"),
    (r"\bdining", lambda n: "DINING" in n, "dining"),
    (r"\bdrawing|baithak", lambda n: "DRAWING" in n, "drawing room"),
    (r"\blounge|\bsitting\b|family room", lambda n: "LOUNGE" in n, "lounge"),
    (r"\bstudy|\boffice room", lambda n: "STUDY" in n, "study"),
    (r"\bservant", lambda n: "SERVANT" in n, "servant room"),
    (r"\blaundry", lambda n: "LAUNDRY" in n, "laundry"),
    (r"\bbalcon", lambda n: "BALCONY" in n, "balcony"),
    (r"\bgym\b", lambda n: "GYM" in n, "gym"),
]
_OUTSIDE_STAIR = re.compile(r"(outside|external|outdoor|separate)\s+(stair|staircase)|stair\w*\s+(from|in|at)\s+(the\s+)?"
                            r"(porch|outside|lawn|street|drive)")


def placement_report(layout: Dict[str, Any], brief: str) -> List[Dict[str, Any]]:
    """Rooms the brief names inside a floor section ("Ground floor: ... prayer room") must be on that floor, and a
    requested outside / separate staircase must exist - otherwise the report says 'not met' instead of hiding it."""
    try:
        from generation.brief_parser import _SECTION_HEAD, _LEVEL_WORD
    except Exception:
        return []
    t = (brief or "").lower()
    rows: List[Dict[str, Any]] = []
    by_level = {int(f.get("level", i)): [str(r.get("name", "")).upper() for r in f.get("rooms", [])]
                for i, f in enumerate(layout.get("floors", []))}
    heads = list(_SECTION_HEAD.finditer(t))
    for i, h in enumerate(heads):
        lv = _LEVEL_WORD.get(h.group(1))
        body = t[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(t)]
        body = re.split(r"\b(roof|rooftop|mumty)\b", body)[0]          # "Roof: ..." after the last floor section
        for pat, test, label in _PLACED_WORDS:
            m_w = re.search(pat, body)
            if not m_w:
                continue
            lv_w = lv
            # "...Servant room with bath at the back of the ground floor" inside the first-floor section: the
            # sentence names its own floor, and that floor counts
            sent = re.split(r"(?<=[.;\n])", body[:m_w.start()])[-1] + body[m_w.start():].split(".")[0]
            m_fl = re.search(r"\b(ground|first|1st|second|2nd)\s+(floor|storey|level)\b", sent)
            if m_fl and m_fl.start() > 0:
                lv_w = _LEVEL_WORD.get(m_fl.group(1), lv)
            if any(r["asked"] == f"{label} on {_level_name(lv_w)}" for r in rows):
                continue
            lv, lv_keep = lv_w, lv
            here = [n for n in by_level.get(lv, []) if test(n)]
            elsewhere = [f"{n} ({_level_name(l)})" for l, ns in by_level.items() if l != lv for n in ns if test(n)]
            rows.append({"asked": f"{label} on {_level_name(lv)}", "placed": len(here), "need": 1, "met": bool(here),
                         "where": [f"{n} ({_level_name(lv)})" for n in here][:3] or elsewhere[:3],
                         **({} if here else {"note": (f"placed on another floor: {', '.join(elsewhere[:2])}" if elsewhere
                                                      else "not placed")})})
            lv = lv_keep
    if _OUTSIDE_STAIR.search(t):
        ext = [n for ns in by_level.values() for n in ns
               if "STAIR" in n and any(w in n for w in ("EXTERNAL", "OUTSIDE", "OUTDOOR", "SEPARATE ACCESS"))]
        rows.append({"asked": "outside / separate staircase", "placed": len(ext), "need": 1, "met": bool(ext),
                     "where": ext[:2], **({} if ext else {"note": "the staircase is entered from inside the house"})})
    return rows


def _sized_room(layout: Dict[str, Any], rs: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The room a stated size refers to: by name keywords, a 'master bedroom' is the largest bedroom on the floor the
    brief names (ground floor if it says so)."""
    kws = [k.upper() for k in rs.get("keywords") or []]
    rooms = [(f.get("level", 0), r) for f in layout.get("floors", []) for r in f.get("rooms", [])]
    named = [r for _, r in rooms if any(k in str(r.get("name", "")).upper() for k in kws)]
    if named:
        return max(named, key=lambda r: r["w_ft"] * r["l_ft"])
    if "MASTER" in kws or "bedroom" in str(rs.get("label", "")).lower():
        q = str(rs.get("quote", "")).lower()
        lv = 0 if "ground" in q else (1 if "first" in q else None)
        beds = [r for l_, r in rooms if r.get("category", r.get("type")) == "bedroom" and "SERVANT" not in str(r["name"]).upper()
                and (lv is None or l_ == lv)]
        if beds:
            return max(beds, key=lambda r: r["w_ft"] * r["l_ft"])
    return None


def _size_penalty(layout: Dict[str, Any], sizes: List[Dict[str, Any]]) -> float:
    pen = 0.0
    for rs in sizes:
        r = _sized_room(layout, rs)
        if r is None:
            pen += 1.0
            continue
        want = sorted((float(rs["w_ft"]), float(rs["l_ft"])))
        got = sorted((float(r["w_ft"]), float(r["l_ft"])))
        pen += abs(got[0] - want[0]) / want[0] + abs(got[1] - want[1]) / want[1]
    return pen


def size_report(layout: Dict[str, Any], sizes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """'Master bedroom 14x16': met when the area is within 10 % and the shorter side within 1 ft."""
    rows = []
    for rs in sizes or []:
        if rs.get("every"):
            continue
        want = sorted((float(rs["w_ft"]), float(rs["l_ft"])))
        r = _sized_room(layout, rs)
        asked = f"{rs.get('label', 'Room')} {rs['w_ft']:g} x {rs['l_ft']:g} ft"
        if r is None:
            rows.append({"asked": asked, "placed": 0, "need": 1, "met": False, "where": [], "note": "room not found"})
            continue
        got = sorted((float(r["w_ft"]), float(r["l_ft"])))
        ok = got[0] * got[1] >= 0.9 * want[0] * want[1] and got[0] >= want[0] - 1.0
        rows.append({"asked": asked, "placed": 1, "need": 1, "met": bool(ok),
                     "where": [f"{r['name']} {got[0]:g} x {got[1]:g} ft"],
                     **({} if ok else {"note": f"designed {got[0]:g} x {got[1]:g} ft ({got[0]*got[1]:.0f} sq ft "
                                               f"for {want[0]*want[1]:.0f} asked)"})})
    return rows


# =============================================================================================
# 8. MAIN ENTRY
# =============================================================================================
def _variants(prog: Programme, site: Site, prefer: Optional[Dict[str, Any]] = None) -> List[Variant]:
    """Variants ordered from the most to the least likely to work: the service column (kitchens) goes
    against the side passage when there is one, so kitchens get daylight from it."""
    if prog.dirty_kitchen:
        svc_opts = ["K_DK", "K_OTS_DK"]
    else:
        svc_opts = ["K", "K_OTS"]

    def _st_key(t):
        nb = t.count("B")
        pair = sum(1 for i in range(len(t) - 1) if t[i] == "R" and t[i + 1] == "L")
        return (nb, -pair)
    suite_opts = sorted(itertools.product("LRB", repeat=3), key=_st_key)
    pass_right = any(abs(b - site.plot_w) < 0.05 for a, b in site.passages)
    pass_left = any(abs(a) < 0.05 for a, b in site.passages)
    mirrors = [True, False] if (pass_right and not pass_left) else [False, True]
    if not site.passages:
        svc_opts = [s for s in svc_opts if "OTS" in s] + [s for s in svc_opts if "OTS" not in s]
    # Variety first: every room arrangement (suite types, service stack, porch side, rear-stair use, porch
    # overlap) is tried in the preferred orientation before any mirror image of it, so the limited search
    # budget (max_evals) is spent on different designs, not on flips of the same one. Mirrors still follow.
    # (A porch-side swap is not a flip: it changes the room sizes, so it stays in the first tier.)
    tier_a, tier_b = [], []
    for st in suite_opts:
        for svc in svc_opts:
            for mi, mirror in enumerate(mirrors):
                for pi, porch_left in enumerate(((not mirror), mirror)):
                    for sr in ("ots", "store"):
                        for pov in ((8.5, 3.25) if not site.passages else (3.25, 8.5)):
                            v = Variant(mirror, porch_left, svc, st, "rooms", sr, 0, pov)
                            (tier_a if mi == 0 else tier_b).append(v)
    out = tier_a + tier_b
    if (prefer or {}).get("concept") in (None, "classic", "front_court") and \
            not site.passages and prog.storeys >= 2 and prog.beds_total >= 3 and not prog.servant_gf_rear and \
            site.build_w >= 2 * BED_MIN_W + BATH_MIN_W + GARDEN_WAY_W - 0.01:
        # party walls on both sides and bedrooms across the back: tried first with an open strip to the rear lawn
        out = [Variant(mirror, porch_left, svc, st, "rooms", "store", 0, pov, True)
               for svc in svc_opts for mirror in mirrors for porch_left in (not mirror, mirror)
               for st in ((("L", "B", "R"), ("R", "B", "L")) if mirror else (("B", "R", "L"), ("B", "L", "R"))) for pov in (8.5, 3.25)] + out
    _cc = (prefer or {}).get("concept")
    if _cc in CONCEPTS and _cc != "classic":
        for v in out:
            v.concept = _cc
    if prefer:
        # the layout plan (LLM or reference layouts) puts its choices first; every variant is still checked
        want_pl = {"left": True, "right": False}.get(str(prefer.get("porch_side", "")).lower())
        want_mi = {"left": True, "right": False}.get(str(prefer.get("stair_side", "")).lower())
        want_ots = prefer.get("airwell")

        def _pk(v):
            return ((want_pl is not None and v.porch_left != want_pl) +
                    (want_mi is not None and v.mirror != want_mi) +
                    (want_ots is not None and (("OTS" in v.svc_stack) != bool(want_ots))))
        out.sort(key=_pk)
    return out


def _upper_splits(spec: Dict[int, Dict[str, Any]], prog: Programme, site: Site) -> List[Dict[int, Dict[str, Any]]]:
    """Ways to split each upper floor's bedrooms between the rear and the front band.  Besides the rear-first
    split, one bedroom may go to the front over the drawing room / porch, with a balcony to the street
    (the usual Pakistani first-floor plan, and a lived-in street front instead of an empty terrace)."""
    out = [spec]
    if prog.storeys < 2:          # bedrooms pinned per floor still choose front or rear on that floor
        return out
    if int((site.build_w + 0.01) // (BED_MIN_W + BATH_MIN_W)) < 1:
        return out
    alt = copy.deepcopy(spec)
    changed = False
    for lv in range(1, prog.storeys):
        sp = alt.get(lv) or {}
        if sp.get("rear_beds", 0) >= 2 and sp.get("front_beds", 0) == 0:
            sp["rear_beds"] -= 1
            sp["front_beds"] = 1
            changed = True
    if changed:
        out.insert(0, alt)
    return out


def _street_front_bonus(layout: Dict[str, Any]) -> float:
    """+1 per upper floor whose street front has a bedroom (behind its balcony) rather than only a terrace."""
    bonus = 0.0
    for f in layout.get("floors", []):
        lv = int(f.get("level", 0))
        if lv < 1 or lv >= int(layout.get("storeys", 1)):
            continue
        enc = [r for r in f.get("rooms", []) if str(r.get("category")) not in ("outdoor", "ots", "porch", "pool")]
        if not enc:
            continue
        y_front = min(float(r["y_ft"]) for r in enc)
        if any(r.get("category") == "bedroom" and abs(float(r["y_ft"]) - y_front) < 0.1 for r in enc):
            bonus += 1.0
    return bonus


def _corner_bonus(layout: Dict[str, Any], site_req: Optional[Dict[str, Any]]) -> float:
    """Corner plot: +6 when a room (not the car porch) stands at the junction of the two roads, +0.5 for every living room or
    bedroom with a window on the link road. That is what makes it a corner house and not a row house with a road beside it."""
    ctx = (site_req or {}).get("plot_context") or {}
    side = ctx.get("corner_road")
    if not ctx.get("corner") or side not in ("left", "right"):
        return 0.0
    gf = next((f for f in layout.get("floors", []) if int(f.get("level", 0)) == 0), {"rooms": []})
    front = [r for r in gf["rooms"] if r.get("category") in ("drawing", "dining", "bedroom", "study", "lounge", "porch")]
    if not front:
        return 0.0
    y0 = min(float(r["y_ft"]) for r in front)
    row = [r for r in front if float(r["y_ft"]) - y0 < 0.6]
    at = min(row, key=lambda r: float(r["x_ft"])) if side == "left" else max(row, key=lambda r: float(r["x_ft"]) + float(r["w_ft"]))
    s = 6.0 if at.get("category") != "porch" else 0.0
    for f in layout.get("floors", []):
        by_id = {r["id"]: r for r in f.get("rooms", [])}
        lit = set()
        for w in f.get("windows") or []:
            r = by_id.get(w.get("room_id"))
            if r is None or w.get("orient") != "v" or r.get("category") not in ("drawing", "dining", "bedroom", "study", "lounge"):
                continue
            edge = float(r["x_ft"]) if side == "left" else float(r["x_ft"]) + float(r["w_ft"])
            if abs(float(w.get("coord", -99)) - edge) < 0.6:
                lit.add(r["id"])
        s += 0.5 * len(lit)
    return s


def _shut_decks(floor: Dict[str, Any]) -> int:
    """1 when the street-side balcony / terrace of this floor has no door from any room."""
    decks = [r for r in floor.get("rooms", []) if str(r.get("type")) in ("balcony", "terrace")]
    if not decks:
        return 0
    y0 = min(float(r["y_ft"]) for r in decks)
    # the balcony and every terrace that is open to it count as one deck
    group = [r for r in decks if float(r["y_ft"]) <= y0 + 6.0]
    ids = {r.get("id") for r in group}
    return 0 if any(d.get("room_id") in ids or d.get("from_id") in ids for d in floor.get("doors", [])) else 1


def _quality(layout: Dict[str, Any]) -> float:
    """Higher is better.  Penalises warnings, very narrow / elongated rooms and unplaced furniture."""
    v = layout.get("validation", {})
    s = -10.0 * len(v.get("errors", [])) - 0.4 * len(v.get("warnings", []))
    for f in layout.get("floors", []):
        for r in f.get("rooms", []):
            if r.get("category") in ("bedroom", "drawing", "lounge", "kitchen"):
                a, b = sorted((float(r["w_ft"]), float(r["l_ft"])))
                s -= max(0.0, b / max(a, 1.0) - 1.6) * 1.5
                if r.get("category") == "kitchen" and a * b > 240.0:
                    s -= (a * b - 240.0) * 0.01            # a kitchen the size of a hall is wasted floor
                if r.get("category") == "bedroom" and a < 11.0:
                    s -= (11.0 - a) * 0.8
    # corridors are area that is no room: a long passage costs (a 50 x 4 ft corridor = -2)
    for f in layout.get("floors", []):
        for r in f.get("rooms", []):
            if r.get("category") == "corridor" or str(r.get("name", "")).upper().endswith("CORRIDOR"):
                s -= 0.01 * float(r["w_ft"]) * float(r["l_ft"])
    s += _street_front_bonus(layout)
    from generation.garden_access import score as _garden
    s += _garden(layout)                                   # a way from inside the house to the rear lawn
    # a balcony or terrace on the street that nobody can walk out to, or a street front of bathrooms only
    for f in layout.get("floors", []):
        lv = int(f.get("level", 0))
        if 1 <= lv < int(layout.get("storeys", 1)):
            s -= 6.0 * _shut_decks(f)
    return round(s, 3)


def suggestions(prog: Programme, site: Site, problems: List[str]) -> List[str]:
    sug = []
    W = site.build_w
    rear_cap = min(3, max(1, int((W + 0.01) // SUITE_MIN_W)))
    up_cap = min(2, max(0, int((W + 0.01) // SUITE_MIN_W)))
    cap_total = rear_cap + (prog.storeys - 1) * (rear_cap + up_cap) if prog.storeys > 1 else rear_cap + max(0, int((W - (prog.cars * CAR_BAY_W if prog.cars else 0) - (DRAWING_MIN_W if prog.drawing else 0)) // SUITE_MIN_W))
    if prog.beds_total > cap_total:
        sug.append(f"Reduce to {cap_total} bedrooms on {prog.storeys} storey(s) (this plot fits about {cap_total} bedroom suites).")
        if prog.storeys < 3 and (site.max_storeys is None or prog.storeys < site.max_storeys):
            sug.append(f"Or build {prog.storeys + 1} storeys to keep {prog.beds_total} bedrooms.")
    if prog.beds_pinned:
        sug.append("Or let the system choose the bedroom distribution between floors (remove 'N on ground floor').")
    if prog.cars >= 2 and W < prog.cars * CAR_BAY_MIN_W + (DRAWING_MIN_W if prog.drawing else 0) + 0.5:
        sug.append(f"Reduce the porch to {max(1, int((W - (DRAWING_MIN_W if prog.drawing else 0)) // CAR_BAY_MIN_W))} car(s) - "
                   f"the {W:.0f} ft buildable width cannot hold {prog.cars} cars and a drawing room side by side.")
    if prog.storeys == 1 and prog.servant:
        sug.append("Place the servant quarter on the roof (needs a 2-storey design) or drop it.")
    if site.max_storeys and prog.storeys > site.max_storeys:
        sug.append(f"{site.authority} rule data allows at most {site.max_storeys} storeys on this plot; "
                   f"design {site.max_storeys} storeys instead.")
    if not sug:
        sug.append("Use a larger plot or reduce the number of rooms.")
    return sug


def _set_size_defaults(build_w: float) -> None:
    """Narrow plots (5-7 Marla) use the statutory-safe 9 ft bedroom width; wider plots 10'-6\"."""
    global BED_MIN_W
    BED_MIN_W = 9.0 if build_w < 28.0 else 10.5


_POOL = None
_POOL_LOCK = _threading.Lock()


def _check_job(raw: Dict[str, Any], job: Tuple[Any, ...]) -> Dict[str, Any]:
    """analyse_layout + _merge_requirements for one layout, in a worker process or here.
    Neither step keeps state between calls; BED_MIN_W is passed in because a worker has its own copy."""
    global BED_MIN_W
    al_kw, prog, site, site_req, BED_MIN_W = job
    lay = analyse_layout(raw, **al_kw)
    _merge_requirements(lay, prog, site, site_req)
    return lay


def _solver_pool():
    global _POOL
    if SOLVER_WORKERS <= 1:
        return None
    with _POOL_LOCK:
        if _POOL is None:
            try:
                import concurrent.futures as _cf
                import multiprocessing as _mp
                _POOL = _cf.ProcessPoolExecutor(max_workers=SOLVER_WORKERS, mp_context=_mp.get_context("spawn"))
            except Exception as e:  # no worker processes on this host: check layouts one by one
                print(f"[program_solver] worker pool unavailable, checking layouts one by one: {e}")
                return None
        return _POOL


def _checked_in_order(items, job: Tuple[Any, ...]):
    """Yields the items in input order; each ("raw", key, sig, raw) item comes back with raw replaced by its
    checked layout. Up to SOLVER_WORKERS layouts are checked ahead in worker processes, but a caller that
    stops part-way sees exactly what the one-by-one loop saw."""
    global _POOL
    pool = _solver_pool()
    queue: _collections.deque = _collections.deque()
    it = iter(items)
    try:
        while True:
            while pool is not None and sum(1 for q in queue if q[0] == "raw") < SOLVER_WORKERS:
                nxt = next(it, None)
                if nxt is None:
                    break
                fut = None
                if nxt[0] == "raw":
                    try:
                        fut = pool.submit(_check_job, nxt[3], job)
                    except Exception:  # pool shut down or broken: carry on one by one
                        pool = None
                queue.append((nxt, fut))
            if not queue:
                nxt = next(it, None)
                if nxt is None:
                    return
                queue.append((nxt, None))
            item, fut = queue.popleft()
            if item[0] != "raw":
                yield item
                continue
            lay = None
            if fut is not None:
                try:
                    lay = fut.result()
                except Exception as e:
                    # checked again here: a real error in the checks is raised exactly as before,
                    # a pool or pickling failure costs only time
                    from concurrent.futures.process import BrokenProcessPool
                    if isinstance(e, BrokenProcessPool):
                        with _POOL_LOCK:
                            _POOL = None
                        pool = None
            if lay is None:
                lay = _check_job(item[3], job)
            yield (item[0], item[1], item[2], lay)
    finally:
        for _item, fut in queue:  # the caller stopped: layouts checked ahead are not used
            if fut is not None:
                fut.cancel()


def _room_set_key(lay: Dict[str, Any]) -> tuple:
    """What a client would call 'the same design': the same rooms at the same sizes on the same floors,
    wherever they sit. Mirror images and porch-side swaps share this key."""
    out = []
    for f in lay.get("floors", []):
        for rm in f.get("rooms", []):
            w = float(rm.get("w_ft") or rm.get("width_ft") or 0)
            l = float(rm.get("l_ft") or rm.get("length_ft") or 0)
            a, b = sorted((round(w * 2) / 2, round(l * 2) / 2))
            out.append((f.get("level"), str(rm.get("name", "")), a, b))
    return tuple(sorted(out, key=str))


def _diverse_order(best: List[tuple]) -> List[tuple]:
    """Orders the valid layouts so that 'new variation' gives a different room arrangement each time:
    best first, then the best layout of every room set not shown yet, and only then the mirror images /
    flips of sets already shown (quality order is kept inside each group)."""
    seen, first, rest = set(), [], []
    for t in best:
        k = _room_set_key(t[2])
        (rest if k in seen else first).append(t)
        seen.add(k)
    return first + rest


# The same question is asked twice within a minute (the interview tries the plan, then the client approves it): the
# answer is kept for a short while. Only plain requests are kept, never the engine's own trials.
_KEPT: Dict[str, Tuple[float, bytes]] = {}
_KEEP_S, _KEEP_N = 900.0, 16


def solve(brief: str, plot_w: float, plot_l: float, storeys: Optional[int] = None, authority: str = "LDA",
          **kw) -> Dict[str, Any]:
    """_solve_kept, with a plain sentence for every wish of the brief that was read but not followed."""
    res = _solve_kept(brief, plot_w, plot_l, storeys, authority, **kw)
    if res.get("success"):
        from generation.brief_sense import notes as _not_followed
        said = list(res.get("assumptions") or [])
        new = [n for n in _not_followed(brief) if n not in said]
        if new:
            res["assumptions"] = new + said
    return res


def _solve_kept(brief: str, plot_w: float, plot_l: float, storeys: Optional[int] = None, authority: str = "LDA",
                **kw) -> Dict[str, Any]:
    """Designs the brief on the plot: see _solve for the arguments."""
    import json as _json
    import pickle as _pickle
    plain = all(k in ("variant_index", "style", "req", "verify_options", "explore_alternatives") or not v for k, v in kw.items())
    if not plain:
        return _solve(brief, plot_w, plot_l, storeys, authority, **kw)
    req = kw.get("req")
    if isinstance(req, dict):
        # a reading that only repeats what the brief says (the website sends it back after JSON) is no new request
        said = _json.loads(_json.dumps(parse_brief(brief, plot_w=plot_w, plot_l=plot_l), default=str))
        if _json.loads(_json.dumps({k: v for k, v in req.items() if k != "read_by"}, default=str)) == {k: v for k, v in said.items() if k != "read_by"}:
            req = None
    try:
        key = _json.dumps([brief, float(plot_w), float(plot_l), storeys, str(authority), kw.get("variant_index") or 0, kw.get("style"), req],
                          sort_keys=True, default=str)
    except (TypeError, ValueError):
        return _solve(brief, plot_w, plot_l, storeys, authority, **kw)
    now, hit = _time.monotonic(), _KEPT.get(key)
    if hit and now - hit[0] < _KEEP_S:
        return _pickle.loads(hit[1])
    res = _solve(brief, plot_w, plot_l, storeys, authority, **kw)
    if res.get("success"):
        try:
            _KEPT[key] = (now, _pickle.dumps(res))
        except Exception:
            return res
        for old in sorted(_KEPT, key=lambda k: _KEPT[k][0])[:-_KEEP_N]:
            _KEPT.pop(old, None)
    return res


def _solve(brief: str, plot_w: float, plot_l: float, storeys: Optional[int] = None, authority: str = "LDA",
          variant_index: int = 0, style: str = "modern", req: Optional[Dict[str, Any]] = None,
          max_evals: int = 60, exclude_signatures: Optional[List[str]] = None,
          prog_override: Optional[Programme] = None, explore_alternatives: bool = True,
          site_req: Optional[Dict[str, Any]] = None, verify_options: bool = True,
          accept=None, prefer: Optional[Dict[str, Any]] = None,
          max_build_w: Optional[float] = None, budget_s: Optional[float] = None,
          _relax_amenities=False, keep_pool: bool = False, _relaxed: bool = False) -> Dict[str, Any]:
    """keep_pool: also return the other valid layouts that were checked, finished the same way, under "_pool".
    accept: optional predicate on a checked layout; only valid layouts it accepts are returned
    (used by the layout editor: 'redesign so that bedroom 1 is at least 180 sq ft')."""
    _concept = (prefer or {}).get("concept") or concept_from_brief(brief)
    _rot = _concept_order_for_brief(brief, site_req)
    if not (prefer or {}).get("concept") and (_concept or variant_index > 0):
        # a named concept ("L-shaped house", "courtyard house"), or a new variation: the next house shape, so
        # variation 1, 2, 3 rotate through _rot, falling back to classic if a courtyard does not fit
        if _concept:
            _want, _sub = _concept, variant_index
        else:
            _want = _rot[variant_index % len(_rot)]
            _sub = variant_index // len(_rot)
            if _want == "wing":
                _sub += 1                      # variation 0 may already be the best plan with a bedroom wing
        _sp = _structural_prefer_for_variant(variant_index, prefer)
        _r_c = solve(brief, plot_w, plot_l, storeys, authority, variant_index=_sub, style=style, req=req,
                     max_evals=max_evals, exclude_signatures=exclude_signatures, prog_override=prog_override,
                     explore_alternatives=explore_alternatives if _want == "classic" else False,
                     site_req=site_req, verify_options=verify_options, accept=accept,
                     prefer=dict(_sp, concept=_want), max_build_w=max_build_w, budget_s=budget_s,
                     _relax_amenities=_relax_amenities, keep_pool=keep_pool, _relaxed=_relaxed)
        if _r_c.get("success") and not _concept and _want != "classic":
            # on a small plot a courtyard shape can end in the very plan variation 0 showed: take the next one instead
            _r_0 = solve(brief, plot_w, plot_l, storeys, authority, variant_index=0, style=style, req=req)
            if (_r_0.get("variant") or {}).get("signature") == (_r_c.get("variant") or {}).get("signature"):
                _r_c, _sub = {}, variant_index
        if _r_c.get("success") or _want == "classic":
            return _r_c
        # this plot cannot take that shape: the next classic arrangement instead (still a different design)
        r_cl = solve(brief, plot_w, plot_l, storeys, authority, variant_index=_sub, style=style, req=req,
                     max_evals=max_evals, exclude_signatures=exclude_signatures, prog_override=prog_override,
                     explore_alternatives=explore_alternatives, site_req=site_req, verify_options=verify_options,
                     accept=accept, prefer=dict(_sp, concept="classic"), max_build_w=max_build_w,
                     budget_s=budget_s, _relax_amenities=_relax_amenities, keep_pool=keep_pool, _relaxed=_relaxed)
        if r_cl.get("success"):
            _got = str((r_cl.get("concept") or {}).get("id") or "classic")
            _nm = {"wing": "bedroom-wing plan", "front_court": "house around a front courtyard", "rear_court": "rear courtyard plan",
                   "twin_court": "courtyard house"}
            _msg = f"A {_nm.get(_want, _want)} does not fit this plot, so the {_nm.get(_got, 'classic band plan')} was designed."
            if _msg not in r_cl.setdefault("assumptions", []):
                r_cl["assumptions"].append(_msg)
        return r_cl
    if (abs(plot_w * 8 - round(plot_w * 8)) > 1e-6 or abs(plot_l * 8 - round(plot_l * 8)) > 1e-6):
        from generation.plot_context import parse_plot_context as _ppc
        if ((_ppc(brief, plot_w, plot_l).get("shape")) or {}).get("polygon"):
            # the rectangle around a shaped plot, on the planner's 1/8 ft step; the real outline stays as given
            plot_w, plot_l = math.ceil(plot_w * 8 - 1e-6) / 8, math.ceil(plot_l * 8 - 1e-6) / 8
    prog = prog_override or build_programme(brief, plot_w, plot_l, storeys, req=req)
    from generation import amenities as _amen
    _amen_on = _amen.needed(brief)
    _amen_notes: List[str] = []
    best: List[Tuple[float, str, Dict[str, Any]]] = []
    failures: List[Dict[str, Any]] = []
    all_problems: List[str] = []
    if (prog_override is None and storeys is None and not prog.storeys_stated and prog.storeys >= 2
            and prog.beds_total <= 2 and not prog.beds_pinned):
        # storeys not stated and a small programme: one storey if everything fits on it, otherwise two
        import dataclasses
        p1 = dataclasses.replace(prog, storeys=1, storeys_stated=True)
        r1 = solve(brief, plot_w, plot_l, 1, authority, variant_index=variant_index, style=style, req=req, prefer=prefer,
                   max_evals=max_evals, exclude_signatures=exclude_signatures, prog_override=p1,
                   explore_alternatives=False, site_req=site_req, verify_options=verify_options, accept=accept)
        if r1.get("success"):
            r1.setdefault("assumptions", []).append(
                "The brief does not say how many storeys; everything fits on one floor, so a single storey was designed.")
            return r1
    if site_req is None:
        site_req = parse_site_constraints(brief, plot_w, plot_l)
    site0 = make_site(plot_w, plot_l, authority, brief, prog.storeys, site_req=site_req)
    site0 = _narrow_site(site0, max_build_w, "left")
    if plot_w < 14.0 or plot_l < 24.0 or (plot_w * plot_l) < 400.0:
        reason = (
            f"Plot {plot_w:g}' x {plot_l:g}' ({(plot_w * plot_l) / _MARLA:.2f} marla / {plot_w * plot_l:.0f} sq ft) "
            f"is too small for a habitable house layout (minimum ~18' wide and ~30' deep, ~2.5 marla)."
        )
        res = _no_design(prog, site0, [reason], brief)
        res["suggestions"] = [
            "Use at least an 18' x 35' (3 Marla) plot or 20' x 35' standard plot for a compact 2-storey house.",
        ]
        return res
    if site0.questions:
        return _needs_choice(prog, site0, site_req, brief, plot_w, plot_l, storeys, authority, style, req, verify_options)
    if prog.storeys > min(int(site0.max_storeys or ENGINE_MAX_STOREYS), ENGINE_MAX_STOREYS):
        why = (f"{prog.storeys} storeys requested; {site0.authority} rule data allows at most {site0.max_storeys} "
               f"storeys on this plot") if site0.max_storeys and prog.storeys > int(site0.max_storeys) else \
              (f"{prog.storeys} storeys requested; this design engine designs houses of up to {ENGINE_MAX_STOREYS} storeys")
        res = _no_design(prog, site0, [why], brief)
        if explore_alternatives:
            alts = _feasible_alternatives(brief, plot_w, plot_l, authority, prog, style, site_req)
            res["feasible_alternatives"] = alts
            if alts:
                res["suggestions"] = [a["change"] for a in alts] + res["suggestions"]
        return res
    _set_size_defaults(site0.build_w)
    evals = 0
    _t0 = _time.monotonic()

    def _stop() -> bool:
        # enough layouts checked, or the time budget is spent (a real user is waiting): at least max_evals
        # layouts are always checked before giving up without a valid one
        spent = _time.monotonic() - _t0
        # enough distinct valid layouts already found to choose from (and for the next few variations)
        enough = len(best) >= max(ENOUGH_VALID, variant_index + 4) and evals >= max_evals // 3
        return enough or (evals >= max_evals and bool(best)) or evals >= 4 * max_evals or \
            (spent > (budget_s or SOLVE_BUDGET_S) and (bool(best) or evals >= (max_evals if budget_s is None else max_evals // 4)
                                                                  or (budget_s is not None and spent > 1.5 * budget_s)))
    passage_sides = ["right", "left"] if (len(site0.passages) == 1 and not site0.custom) else ["right"]
    if len(passage_sides) == 2 and str((prefer or {}).get("passage_side", "")).lower() == "left":
        passage_sides = ["left", "right"]
    for side in passage_sides:
        if max_build_w is None and not site0.custom and site0.build_w > 66.0:
            break                          # wider than any house the bands can fill: planned at the widths below
        site = site0 if side == "right" else _narrow_site(
            make_site(plot_w, plot_l, authority, brief, prog.storeys, passage_side=side, site_req=site_req),
            max_build_w, "left")
        bands0 = plan_bands(site, prog, 0)
        if bands0 is None:
            all_problems.append("the buildable depth is too shallow for a " + ("car porch + " if prog.cars else
                                "front verandah + ") + "lounge + bedroom band")
            continue
        spec, problems = distribute(prog, site, bands0)
        if problems:
            all_problems.extend(problems)
            continue
        if (prefer or {}).get("concept") in ("rear_court", "twin_court") and prog.storeys >= 2 and \
                not prog.beds_pinned and spec[0]["beds"] >= 2 and site.build_w < 2 * (BED_MIN_W + BATH_MIN_W) + 9.0:
            # a rear courtyard on a narrow house: one ground-floor bedroom moves upstairs to make room for it
            spec[0]["beds"] -= 1
            _up = min(range(1, prog.storeys), key=lambda lv_: spec[lv_]["beds"])
            spec[_up]["beds"] += 1
        # split each upper level's bedrooms between rear and front bands; spread upper service rooms
        meta = spec[0]["meta"]
        ups = list(meta["upper_svc"])
        for lv in range(1, prog.storeys):
            n = spec[lv]["beds"]
            spec[lv]["rear_beds"] = min(n, min(max(spec[0]["beds"], 0), meta["rear_cap"]))
            spec[lv]["front_beds"] = n - spec[lv]["rear_beds"]
            spec[lv]["svc_rooms"] = []
        for i, item in enumerate(ups):
            lv = 1 + (i % max(1, prog.storeys - 1)) if prog.storeys > 1 else 0
            if lv in spec:
                spec[lv].setdefault("svc_rooms", []).append(item)
        seen_sig = set(exclude_signatures or [])

        def _candidates(spec=spec, site=site, side=side, seen_sig=seen_sig):
            # a house with a private bedroom wing along a gallery (generation.wing_planner). The gallery is a corridor, so
            # this plan is made only when the client asks for it or when no plan round the lounge works (see _steps below).
            _asked = (prefer or {}).get("concept")
            if _asked in ("wing", "any") or (not _asked and concept_from_brief(brief) == "wing"):
                from generation import wing_planner as _wing
                for mir, k_ in _wing.variants(prog, site):
                    built = _wing.build(prog, site, spec, mir, k_)
                    if built is None:
                        continue
                    if _amen_on:
                        _keep, _n = _amen.apply_raw(built["floors"], brief, relax=_relax_amenities)
                        if not _keep:
                            continue
                    _amen.default_doors(built["floors"], brief)
                    sig = _signature(built)
                    if sig in seen_sig:
                        continue
                    seen_sig.add(sig)
                    yield ("raw", f"wing{k_}{int(mir)}", sig, {
                        "project_title": f"{plot_w:g}' x {plot_l:g}' - {prog.storeys}-storey house",
                        "plot_width_ft": plot_w, "plot_length_ft": plot_l, "storeys": prog.storeys,
                        "front_setback_ft": site.front_sb, "rear_setback_ft": site.rear_sb,
                        "side_setback_ft": 0.0 if site.custom else site.side_sb, "authority": authority, "style": style,
                        "brief": brief, "design_rationale": brief, "typology_id": f"wing/{k_}{int(mir)}/{side}",
                        "floors": built["floors"], "source": SOURCE})
            if _asked == "wing":
                return
            # the same layouts in the same order as the old nested loops; nothing is checked here
            for spec in _upper_splits(spec, prog, site):
                _pref_bias = (prefer or {}).get("band_bias")
                _biases = (_pref_bias,) + tuple(b for b in (0, 1, 2) if b != _pref_bias) if _pref_bias in (0, 1, 2) else (0, 1, 2)
                for bias in _biases:
                    bands = plan_bands(site, prog, bias)
                    if bands is None:
                        yield ("problem", "the buildable depth is too shallow for porch + lounge + bedrooms", None, None)
                        continue
                    for v in _variants(prog, site, prefer):
                        v.band_bias = bias
                        built = build_variant(prog, site, bands, spec, v, brief)
                        if built is None:
                            continue
                        if _amen_on:
                            # lift / pool / paved setback / drawing-lounge door (generation.amenities)
                            _keep, _n = _amen.apply_raw(built["floors"], brief, relax=_relax_amenities)
                            if not _keep:
                                continue
                            for _x in _n:
                                if _x not in _amen_notes:
                                    _amen_notes.append(_x)
                        _amen.default_doors(built["floors"], brief)   # drawing room -> lounge door (default)
                        sig = _signature(built)
                        if sig in seen_sig:
                            continue
                        seen_sig.add(sig)
                        raw = {
                            "project_title": f"{plot_w:g}' x {plot_l:g}' - {prog.storeys}-storey house",
                            "plot_width_ft": plot_w, "plot_length_ft": plot_l, "storeys": prog.storeys,
                            "front_setback_ft": site.front_sb, "rear_setback_ft": site.rear_sb,
                            "side_setback_ft": 0.0 if site.custom else site.side_sb,
                            "authority": authority, "style": style, "brief": brief,
                            "design_rationale": brief,
                            "typology_id": f"band_solver/{v.key()}/{side}",
                            "floors": built["floors"], "source": SOURCE,
                        }
                        _sk = _split_kitchen(built["floors"])
                        if _sk is not None:
                            yield ("raw", v.key() + "k", sig + "|k", dict(raw, floors=_sk))
                        yield ("raw", v.key(), sig, raw)
                    yield ("check", None, None, None)  # the old loops also asked _stop() here
                yield ("check", None, None, None)

        n_baths = prog.beds_total + (1 if prog.powder else 0) + (1 if prog.servant and prog.servant_bath else 0)
        # custom site: the side strips are the client's (checked >= bylaw in site_planner and
        # re-measured in _site_issues), so the engine must not re-fit them to the bylaw width
        al_kw = dict(plot_w=plot_w, plot_l=plot_l, front_sb=site.front_sb, rear_sb=site.rear_sb,
                     side_sb=0.0 if site.custom else site.side_sb, bedrooms=prog.beds_total,
                     bathrooms=n_baths, bylaw_context=site.ctx)
        checked = _checked_in_order(_candidates(), (al_kw, prog, site, site_req, BED_MIN_W))
        try:
            for kind, vkey, sig, lay in checked:
                if kind == "problem":
                    all_problems.append(vkey)
                    continue
                if kind == "check":
                    if _stop():
                        break
                    continue
                evals += 1
                q = _quality(lay) + _corner_bonus(lay, site_req)
                if lay["validation"]["status"] == "PASS":
                    best.append((q, sig, lay))
                else:
                    failures.append({"q": q, "errors": lay["validation"]["errors"][:6], "key": vkey, "layout": lay})
                if _stop():
                    break
        finally:
            checked.close()
        if len(best) > variant_index + 2 and evals >= max_evals // 2:
            break
    if not best and max_build_w is None and not site0.custom and site0.build_w > WIDE_HOUSE_W[0] + 0.01:
        # a wide plot: the rooms cannot all open off one lounge across the full width; plan a narrower
        # house and keep a side lawn
        _wide = ((58.0,) if prog.beds_total >= 5 else ()) + WIDE_HOUSE_W      # three suites in a row and a lobby
        for k, mw in enumerate(_wide):
            if site0.build_w <= mw + 0.01:
                continue
            last = k == len(_wide) - 1
            r_w = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req,
                        max_evals=max_evals if last else max(12, max_evals // 2),
                        exclude_signatures=exclude_signatures, prog_override=prog_override,
                        explore_alternatives=False, site_req=site_req, verify_options=verify_options, accept=accept,
                        prefer=prefer, max_build_w=mw, budget_s=SOLVE_BUDGET_S / (3 if last else 6), _relaxed=True)
            if r_w.get("success"):
                r_w.setdefault("assumptions", []).append(
                    f"The plot is {site0.build_w:g} ft wide inside the setbacks; the house is planned {mw:g} ft wide "
                    f"so every room opens off the lounge, and the rest is a side lawn.")
                return r_w
    if not best and site0.custom and max_build_w is None and site_req and not site_req.get("_house_w") and prefer != {"_w": 1}:
        # a house smaller than its plot can be planned in more than one width (narrow and deep, or wide and shallow)
        _tgt = float((site0.plan or {}).get("target_footprint") or 0.0)
        _ws: List[Tuple[float, Dict[str, Any]]] = []
        _env = float(plot_w) - float((site0.plan or {}).get("left_sb") or 0) - float((site0.plan or {}).get("right_sb") or 0)
        if _tgt:
            _ws = [(w_, {}) for w_ in (site0.build_w + 4.0, site0.build_w + 8.0, site0.build_w - 4.0, site0.build_w + 12.0)
                   if 24.0 <= w_ <= _env + 0.01 and _tgt / w_ <= 56.0]
            _ws += [(site0.build_w, {"_fp_share": 0.6}), (min(_env, site0.build_w + 6.0), {"_fp_share": 0.6})]
        elif site0.build_w > WIDE_HOUSE_W[0] + 0.01:
            _ws = [(w_, {}) for w_ in WIDE_HOUSE_W]
        for w_, more_ in _ws:
            r_hw = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req,
                         max_evals=max(12, max_evals // 2), exclude_signatures=exclude_signatures, prog_override=prog_override,
                         explore_alternatives=False, site_req=dict(site_req, _house_w=w_, **more_), verify_options=False, accept=accept,
                         prefer=prefer, budget_s=min(budget_s or 8.0, 8.0), _relax_amenities=_relax_amenities, keep_pool=keep_pool,
                         _relaxed=True)
            if r_hw.get("success"):
                _m = (r_hw.get("site_plan") or {}).get("measured") or {}
                if _tgt and more_:
                    r_hw.setdefault("assumptions", []).append(
                        f"The rooms you asked for fill about {_m.get('house_w', 0) * _m.get('house_d', 0):,.0f} sq ft of ground floor, less than the "
                        f"{_tgt:,.0f} sq ft you allowed for the house; the rest stays garden. Ask for more rooms to use it.")
                elif not _tgt:
                    r_hw.setdefault("assumptions", []).append(
                        f"The plot is {_env:g} ft wide inside your setbacks; the house is planned {w_:g} ft wide so every room opens off "
                        f"the lounge, and the rest is a side lawn.")
                return r_hw
    if not best and prog.servant_gf_rear:
        import dataclasses as _dcs_sv
        r_sv = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req,
                     max_evals=max_evals, exclude_signatures=exclude_signatures,
                     prog_override=_dcs_sv.replace(prog, servant_gf_rear=False), explore_alternatives=explore_alternatives,
                     site_req=site_req, verify_options=verify_options, accept=accept, prefer=prefer)
        if r_sv.get("success"):
            r_sv.setdefault("assumptions", []).append(
                "The servant room did not fit at the back of the ground floor, so it is on the roof.")
        return r_sv
    if not best and prog.stair_from_porch:
        # no layout lets the stair open from the porch: design it with the stair inside and say so
        import dataclasses as _dcs_sp
        r_in = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req,
                     max_evals=max_evals, exclude_signatures=exclude_signatures,
                     prog_override=_dcs_sp.replace(prog, stair_from_porch=False), explore_alternatives=explore_alternatives,
                     site_req=site_req, verify_options=verify_options, accept=accept, prefer=prefer)
        if r_in.get("success"):
            r_in.setdefault("assumptions", []).append(
                "The stair could not open straight from the car porch on this plot, so it is entered from the lounge.")
        return r_in
    if not best and _amen_on and not _relax_amenities and _amen.strict_items(brief):
        # drop one asked item at a time (lift, then the drawing-lounge door), then both
        _items = _amen.strict_items(brief)
        _tries = [[x] for x in _items] + ([_items] if len(_items) > 1 else [])
        for _rx in _tries:
            r_ra = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req,
                         max_evals=max_evals, exclude_signatures=exclude_signatures, prog_override=prog_override,
                         explore_alternatives=False, site_req=site_req, verify_options=verify_options,
                         accept=accept, prefer=prefer, max_build_w=max_build_w, budget_s=budget_s,
                         _relax_amenities=set(_rx))
            if r_ra.get("success"):
                r_ra.setdefault("assumptions", []).append(_amen.relax_note(brief, _rx))
                return r_ra
    _engine_prog = prog_override is None or bool(getattr(prog_override, "from_intent", False))
    if not best and prog.powder and not prog.drawing and _engine_prog:
        # no drawing room: the guest powder room did not fit at the front - put it under the stair instead
        import dataclasses as _dcs_pw
        r_pw = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req,
                     max_evals=max_evals, exclude_signatures=exclude_signatures,
                     prog_override=_dcs_pw.replace(prog, powder=False), explore_alternatives=explore_alternatives,
                     site_req=site_req, verify_options=verify_options, accept=accept, prefer=prefer)
        if r_pw.get("success"):
            has_pw = any("POWDER" in str(x.get("name", "")).upper() for x in r_pw["floors"][0].get("rooms", []))
            r_pw.setdefault("assumptions", []).append(
                "The guest powder room is under the stair (without a drawing room there is no space for it at the "
                "front)." if has_pw else "The guest powder room did not fit on this plot; use the ground-floor "
                                         "bathroom for guests.")
            return r_pw
    if not best and prog.drawing and _engine_prog and not _relaxed and not re.search(
            r"drawing|majlis|guest|baithak|formal|mehman", (brief or "").lower()):
        # the drawing room was only a default as well: the rooms the client named come first
        import dataclasses as _dcs_nd
        _p_nd = _dcs_nd.replace(prog, drawing=False)
        setattr(_p_nd, "from_intent", True)
        r_nd = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req,
                     max_evals=max_evals, exclude_signatures=exclude_signatures,
                     prog_override=_p_nd, explore_alternatives=False,
                     site_req=site_req, verify_options=verify_options, accept=accept, prefer=prefer)
        if r_nd.get("success"):
            r_nd.setdefault("assumptions", []).append(
                "Your brief does not ask for a drawing room and one does not fit beside the rooms you named, so guests use the lounge.")
            return r_nd
    if not best and prog.cars and _engine_prog and not re.search(
            r"\bcars?\b|porch|garage|carport|parking|gaa?ri|vehicle", (brief or "").lower()):
        # the car porch was only a default (the brief does not ask for one) and it does not fit: design without it
        import dataclasses as _dcs_nc
        r_nc = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req,
                     max_evals=max_evals, exclude_signatures=exclude_signatures,
                     prog_override=_dcs_nc.replace(prog, cars=0), explore_alternatives=explore_alternatives,
                     site_req=site_req, verify_options=verify_options, accept=accept, prefer=prefer)
        if r_nc.get("success"):
            r_nc.setdefault("assumptions", []).append(
                "Your brief does not ask for a car porch and one does not fit on this plot, so the house has an "
                "entrance verandah instead.")
            return r_nc
    if not best and not _relaxed and (prefer or {}).get("concept") in (None, "classic") and concept_from_brief(brief) != "wing":
        # small wishes give way before a room does: each is dropped only when the house does not work with it, and the
        # client is told. Rooms, storeys, bedrooms and cars are never dropped here: those are the client's to decide.
        import dataclasses as _dcs_rx
        _px, _said_x = prog, []
        _steps: List[Tuple[Dict[str, Any], str]] = []
        _steps.append(({}, ""))                              # the bedroom-wing plan with everything asked for
        if prog.bikes:
            _steps.append(({"bikes": 0}, "There is no room for a separate motorbike bay" + (" beside the car" + ("s" if prog.cars > 1 else "") if prog.cars else "")
                           + (", so the bikes stand on the driveway inside the gate." if site0.front_sb >= 7 else ".")))
        if prog.cars > 2 and site0.front_sb >= 18.0 and site0.build_w >= 40.0:
            _steps.append(({"cars": 2}, "The porch roof covers 2 cars; a porch for more would take the whole front of the house, so the other cars stand on "
                                        f"the driveway in the {site0.front_sb:g} ft open space in front."))
        if prog.round_stair:
            _steps.append(({"round_stair": False}, "A round stair needs a wider room than this plan leaves, so the stair has straight flights."))
        if prog.dirty_kitchen:
            _steps.append(({"dirty_kitchen": False}, "A second (dirty) kitchen did not fit beside the main kitchen, so there is one closed kitchen."))
        for _chg, _why in _steps:
            _px = _dcs_rx.replace(_px, **_chg)
            if _why:
                _said_x.append(_why)
            r_rx = solve(brief, plot_w, plot_l, storeys, authority, variant_index=variant_index, style=style, req=req, max_evals=max_evals,
                         exclude_signatures=exclude_signatures, prog_override=_px, explore_alternatives=False, site_req=site_req,
                         verify_options=False, accept=accept, prefer=dict(prefer or {}, concept="any" if _chg else "wing"),
                         max_build_w=max_build_w, budget_s=min(budget_s or 5.0, 5.0), _relax_amenities=_relax_amenities, keep_pool=keep_pool, _relaxed=True)
            if r_rx.get("success"):
                r_rx["assumptions"] = list(r_rx.get("assumptions") or []) + _said_x
                for _w in _said_x:
                    r_rx.setdefault("requirements_report", []).append({
                        "asked": "motorbike bay" if "motorbike" in _w else "covered parking for every car" if "driveway in the" in _w else "round stair" if "round stair" in _w else "dirty kitchen",
                        "placed": 0, "met": False, "status": "NOT_DESIGNED", "where": [], "note": _w})
                return r_rx
        prog = _px                                           # what is offered below starts from the simpler wishes
    if not best and not all_problems and not failures:
        all_problems.append(f"no arrangement of the requested rooms fits the {site0.build_w:g} ft wide buildable "
                            f"area of this plot")
    if not best:
        if explore_alternatives:
            alts = _feasible_alternatives(brief, plot_w, plot_l, authority, prog, style, site_req)
        else:
            alts = []
        if all_problems and not failures:
            res = _no_design(prog, site0, sorted(set(all_problems)), brief)
            res["feasible_alternatives"] = alts
            if alts:
                res["suggestions"] = [a["change"] for a in alts] + res["suggestions"]
            return res
        failures.sort(key=lambda f: -f["q"])
        top = failures[0] if failures else None
        res = _no_design(prog, site0, sorted(set(all_problems)) or
                         [e["message"] for e in (top["errors"] if top else [])], brief)
        res["feasible_alternatives"] = alts
        if alts:
            res["suggestions"] = [a["change"] for a in alts] + [x for x in res["suggestions"] if "larger plot" not in x]
        if top:
            res["closest_layout"] = top["layout"]
        res["evaluated_variants"] = evals
        return res
    _has_struct_pref = bool(prefer and any(k in prefer for k in ("stair_side", "porch_side", "airwell")))
    best.sort(key=lambda t: (_prefer_mismatch(t[2], prefer), -t[0]) if _has_struct_pref else (-t[0],))
    _sizes = ((req or {}).get("room_sizes") if isinstance(req, dict) else None) or \
        parse_brief(brief, plot_w=plot_w, plot_l=plot_l).get("room_sizes") or []
    if _sizes:
        # room sizes the client wrote ("master bedroom 14x16"): among the valid layouts, the closest ones first
        best.sort(key=lambda t: (_prefer_mismatch(t[2], prefer) if _has_struct_pref else 0, round(_size_penalty(t[2], _sizes), 2), -t[0]))
    if accept is not None:
        best = [t for t in best if accept(t[2])]
        if not best:
            res = _no_design(prog, site0, ["none of the valid layouts meets the requested change"], brief)
            res["evaluated_variants"] = evals
            return res
    non_corridor = [t for t in best if not _has_corridor(t[2], True)] or [t for t in best if not _has_corridor(t[2])]
    corridor_fallback = False
    if non_corridor:
        best = non_corridor
    else:
        corridor_fallback = True
    # what a good house here always has, whenever some valid plan has it: a room at the road junction of a corner plot, and a
    # way to the rear lawn that crosses no bedroom. The other plans are not offered as variations either.
    from generation.garden_access import score as _garden
    best = [t for t in best if _corner_bonus(t[2], site_req) >= 6.0] or best
    best = [t for t in best if _garden(t[2]) > 0.0] or best
    best = _diverse_order(best)
    idx = variant_index % len(best)
    sigs = [b[1] for b in best]

    def _finish(idx, q, sig, lay):
        lay["corridor_fallback"] = corridor_fallback
        lay["variant_index"] = variant_index
        if corridor_fallback:
            lay.setdefault("assumptions", []).append(
                "A rear corridor layout was used because it is the only valid arrangement for this brief."
            )
        lay["program"] = prog.__dict__
        lay["requirements_report"] = requirement_report(lay, prog) + _site_report(lay, site0, site_req) + \
            _not_designed_report(brief, req) + placement_report(lay, brief) + size_report(lay, _sizes)
        _cid = (prefer or {}).get("concept") if (prefer or {}).get("concept") in CONCEPTS else "classic"
        if str(lay.get("typology_id") or "").startswith("wing/"):
            _cid = "wing"
        lay["concept"] = {"id": _cid, "label": CONCEPTS[_cid]}
        if _cid != "classic":
            for f_ in lay.get("floors", []):
                for r_ in f_.get("rooms", []):
                    if int(f_.get("level", 0)) == 0 and r_.get("name") == "SIDE LAWN" and _cid in ("front_court", "twin_court"):
                        r_["name"] = "COURTYARD LAWN"
                    elif int(f_.get("level", 0)) == 0 and r_.get("name") == "REAR COURT" and _cid in ("rear_court", "twin_court"):
                        r_["name"] = "REAR COURTYARD LAWN"
            lay.setdefault("assumptions", []).append(
                "A corridor to the bedrooms was used because no plan round the lounge fits these rooms on this plot."
                if _cid == "wing" and concept_from_brief(brief) != "wing" else f"Layout concept: {CONCEPTS[_cid]}.")
        if _amen_notes:
            lay.setdefault("assumptions", []).extend(n for n in _amen_notes if n not in lay.get("assumptions", []))
        if "basement" in _amen.wants(brief):
            _bn = _amen.add_basement(lay, brief)
            if _bn:
                lay.setdefault("assumptions", []).append(_bn)
        lay["requirements_report"] = _amen.report(lay, brief, lay["requirements_report"])
        lay["site_constraints"] = site_req
        lay["site_plan"] = {"custom": site0.custom, "notes": (site0.plan or {}).get("notes", []),
                            "measured": measure_site(lay), "bylaw": site0.bylaw}
        _cm = re.search(r"\b([4-9]|four|five|six)\s*(?:-\s*)?(?:cars?|gaa?ri\w*)\b", (brief or "").lower())
        if _cm and prog.cars:
            _ct = f"You asked for {_cm.group(1)} cars: the porch covers {prog.cars}, the others stand on the driveway in front."
            if _ct not in lay.get("assumptions", []):
                lay.setdefault("assumptions", []).append(_ct)
        for _ca in (getattr(site0.ctx, "assumptions", None) or []):
            if _ca and _ca not in lay.get("assumptions", []):
                lay.setdefault("assumptions", []).append(_ca)
        try:
            from generation.rules_applied import report as _rules_report
            lay["rules_applied"] = _rules_report(lay)
        except Exception as e_ra:
            print(f"[solver] rules report skipped: {e_ra}")
        _pc = (site_req or {}).get("plot_context") or {}
        if _pc:
            lay["site_context"] = {k_: _pc.get(k_) for k_ in ("facing", "compass", "north_angle_deg", "corner",
                                                             "corner_road", "roads", "shape", "assumptions")}
            if _pc.get("assumptions"):
                lay.setdefault("assumptions", []).extend(_pc["assumptions"])
        if (site_req or {}).get("not_understood"):
            lay["clarifications"] = [f"I could not read this site instruction: \"{x}\". Could you say it like "
                                     f"'front setback 15 ft' or 'front lawn 2 marla'?" for x in site_req["not_understood"]]
        lay["variant"] = {"index": idx, "of": len(best), "signature": sig, "quality": q, "evaluated": evals,
                          "all_signatures": sigs}
        lay["success"] = True
        try:
            from generation.garden_access import apply as _garden_door
            lay = _garden_door(lay)
        except Exception as e_ga:
            print(f"[solver] garden door skipped: {e_ga}")
        return lay

    out = _finish(idx, *best[idx])
    if keep_pool:
        shown, pool_ = {_room_set_key(out): 1}, []
        for i_, t in enumerate(best):       # every room set, and one mirrored / rearranged version of each
            k_ = _room_set_key(t[2])
            if i_ == idx or shown.get(k_, 0) >= 2 or len(pool_) >= 14:
                continue
            shown[k_] = shown.get(k_, 0) + 1
            pool_.append((t[0], _finish(i_, *t)))
        out["_pool"] = pool_
    return out


# spaces a client may ask for that this solver does not place yet: reported as "not designed", never hidden
_NOT_PLACED = [
    ("swimming pool", r"\b(swimming )?pool\b|plunge|jacuzzi"),
    ("home theatre / cinema room", r"theat(re|er)|cinema|media room"),
    ("basement", r"basement|tah ?khana"),
    ("lift / elevator", r"\blift\b(?! space not)|elevator"),
    ("fountain / water feature", r"fountain|water feature"),
    ("shops / commercial space", r"\bshops?\b|commercial"),
    ("office building / offices", r"office\s+building|\b\d+\s+offices\b|\boffices\b(?!\s+room)"),
]


def _not_designed_report(brief: str, req: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    t = (brief or "").lower()
    out = []
    for label, pat in _NOT_PLACED:
        if re.search(pat, t) and not re.search(r"(no|without|not needed|nahi)[^.,;]{0,20}(" + pat + ")", t):
            out.append({"asked": label, "placed": 0, "met": False, "status": "NOT_DESIGNED",
                        "where": [], "note": f"{label} is in your brief but this design engine does not place it yet - "
                                             f"it is not in this design"})
    return out


EXTRA_NAMES = {"study": "study", "gym": "gym", "prayer": "prayer room", "laundry": "laundry", "powder": "guest powder room", "servant": "servant quarter"}


def _auth_label(code: Any) -> str:
    from generation.rules_applied import authority_name
    return authority_name(code) or str(code)


def _feasible_alternatives(brief, plot_w, plot_l, authority, prog: Programme, style,
                           site_req: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Tries the smallest changes to the brief and returns the ones that produce a valid design."""
    import dataclasses
    cands = []
    site = make_site(plot_w, plot_l, authority, brief, prog.storeys, site_req=site_req)
    # the client's own site instructions are the first thing to relax (keeps every room they asked for)
    if is_custom(site_req):
        if site_req.get("placement"):
            cands.append(("Place the house against one side of the plot instead of the centre", prog,
                          merge_constraints(site_req, {"placement": None})))
        if site_req.get("setbacks"):
            cands.append((f"Use the {_auth_label(site.authority)} minimum setbacks instead of your larger ones", prog,
                          dict(merge_constraints(site_req, {}), setbacks={})))
        if site_req.get("footprint_sqft"):
            cands.append(("Let the house use the whole buildable area instead of a fixed size", prog,
                          merge_constraints(site_req, {"footprint_sqft": None})))
    max_st = min(int(site.max_storeys) if site.max_storeys else ENGINE_MAX_STOREYS, ENGINE_MAX_STOREYS)
    if prog.storeys < min(3, max_st):
        p2 = dataclasses.replace(prog, storeys=prog.storeys + 1, beds_pinned=False, beds_per_level={})
        cands.append((f"Build {prog.storeys + 1} storeys instead of {prog.storeys}" + (f" (keeps all {prog.beds_total} bedrooms)" if prog.beds_total > 1 else ""), p2, site_req))
    if prog.storeys > max_st:
        p2 = dataclasses.replace(prog, storeys=max_st, beds_pinned=False, beds_per_level={})
        cands.append((f"Design {max_st} storeys ({_auth_label(site.authority)} limit)", p2, site_req))
    if prog.beds_pinned:
        cands.append(("Let the system distribute the bedrooms between floors",
                      dataclasses.replace(prog, beds_pinned=False, beds_per_level={}), site_req))
    if prog.cars >= 2:
        try:                                 # the number the client wrote, not the three that go under one porch
            wanted = max(prog.cars, int(parse_brief(brief, plot_w=plot_w, plot_l=plot_l).get("cars_asked") or 0))
        except (TypeError, ValueError):
            wanted = prog.cars
        cands.append((f"Car porch for {prog.cars - 1} car(s) instead of {wanted}", dataclasses.replace(prog, cars=prog.cars - 1), site_req))
    if prog.beds_total > 1:
        cands.append((f"{prog.beds_total - 1} bedroom{'s' if prog.beds_total > 2 else ''} instead of {prog.beds_total}",
                      dataclasses.replace(prog, beds_total=prog.beds_total - 1, beds_pinned=False, beds_per_level={}), site_req))
    if prog.powder:
        cands.insert(0, ("No separate guest powder room (guests use the ground-floor bathroom) - keeps every other room",
                         dataclasses.replace(prog, powder=False), site_req))
    if prog.drawing:
        cands.append(("Drop the separate drawing room (use the lounge for guests)", dataclasses.replace(prog, drawing=False), site_req))
    if prog.cars == 1:
        cands.append(("No car porch (car parks in the front setback)", dataclasses.replace(prog, cars=0), site_req))
    # optional extra rooms are cheaper to give up than a bedroom or a storey the client asked for
    for flag, label in (("study", "study"), ("gym", "gym"), ("prayer", "prayer room"), ("laundry", "laundry")):
        if getattr(prog, flag, False):
            cands.insert(1 if prog.powder else 0,
                         (f"No separate {label} - keeps every bedroom and the storeys you asked for",
                          dataclasses.replace(prog, **{flag: False}), site_req))
    if prog.servant and prog.storeys == 1:
        # one storey has no roof level to put it on
        p_ns = dataclasses.replace(prog, servant=False, servant_bath=False)
        cands.insert(0, ("No servant quarter (there is no upper roof level to place it on)", p_ns, site_req))
        minor = {f: False for f in ("study", "prayer", "laundry", "gym") if getattr(prog, f, False)}
        if minor:
            cands.insert(1, ("No servant quarter, and no separate " + " or ".join("prayer room" if f == "prayer" else f for f in minor),
                             dataclasses.replace(p_ns, **minor), site_req))
        if prog.beds_total > 2:
            cands.insert(2 if minor else 1, (f"{prog.beds_total - 1} bedrooms and no servant quarter", dataclasses.replace(
                p_ns, beds_total=prog.beds_total - 1, beds_pinned=False, beds_per_level={}, **minor), site_req))
    extras_on = [f for f in ("study", "gym", "prayer", "laundry") if getattr(prog, f, False)]
    if prog.beds_total > 1 and extras_on:
        names = {"study": "study", "gym": "gym", "prayer": "prayer room", "laundry": "laundry"}
        cands.append((f"{prog.beds_total - 1} bedrooms and no separate " + " / ".join(names[f] for f in extras_on),
                      dataclasses.replace(prog, beds_total=prog.beds_total - 1, beds_pinned=False, beds_per_level={},
                                          **{f: False for f in extras_on}), site_req))
    if prog.drawing and _narrow_plot(site, prog):
        # narrow plot: porch + drawing room + kitchen cannot share the front, so one change alone rarely works
        if prog.storeys < min(3, max_st):
            cands.append((f"No separate drawing room and {prog.storeys + 1} storeys (keeps all {prog.beds_total} "
                          f"bedrooms)", dataclasses.replace(prog, drawing=False, storeys=prog.storeys + 1,
                                                            beds_pinned=False, beds_per_level={}), site_req))
        if prog.beds_total > 1:
            cands.append((f"No separate drawing room and {prog.beds_total - 1} bedrooms",
                          dataclasses.replace(prog, drawing=False, beds_total=prog.beds_total - 1, beds_pinned=False,
                                              beds_per_level={}), site_req))
    if prog.cars and plan_bands(site, prog, 0) is None:
        # a shallow plot (3 marla): the car porch itself does not fit; offer the compact plan these houses are
        # built with (entrance verandah, kitchen at the front) first
        p_nc = dataclasses.replace(prog, cars=0, drawing=False) if prog.drawing else dataclasses.replace(prog, cars=0)
        cands.insert(0, ("No car porch" + (" and no separate drawing room" if prog.drawing else "")
                         + (f" (keeps all {prog.beds_total} bedrooms)" if prog.beds_total > 1 else ""), p_nc, site_req))
        if prog.storeys < min(3, max_st):
            cands.insert(1, ("No car porch" + (", no separate drawing room" if prog.drawing else "") + f" and {prog.storeys + 1} storeys"
                             + (f" (keeps all {prog.beds_total} bedrooms)" if prog.beds_total > 1 else ""), dataclasses.replace(p_nc, storeys=prog.storeys + 1, beds_pinned=False, beds_per_level={}), site_req))
        if prog.beds_total > (1 if prog.storeys == 1 else 2):
            cands.insert(1, ("No car porch" + (", no separate drawing room" if prog.drawing else "")
                             + f" and {prog.beds_total - 1} bedroom{'s' if prog.beds_total > 2 else ''}",
                             dataclasses.replace(p_nc, beds_total=prog.beds_total - 1, beds_pinned=False,
                                                 beds_per_level={}), site_req))
    if prog.storeys_stated:
        # the client said how many storeys: changing that is offered last, not first
        more = [c for c in cands if c[0].startswith("Build ")]
        cands = [c for c in cands if not c[0].startswith("Build ")] + more
    out = []
    t_end = _time.monotonic() + ALT_BUDGET_S          # an impossible brief is answered quickly, not after minutes
    seen_p, uniq = [], []
    for c in cands:                                   # two names for one and the same change are one option
        if (c[1], c[2]) not in seen_p:
            seen_p.append((c[1], c[2]))
            uniq.append(c)
    cands = uniq
    for i_c, (change, p2, sreq) in enumerate(cands):
        # the first two options are always checked, even when the server is busy with other designs
        if _time.monotonic() > t_end and (i_c >= 2 or out):
            break
        try:
            # one valid layout proves the option: a small search is enough
            r = solve(brief, plot_w, plot_l, p2.storeys, authority, style=style, max_evals=12, prog_override=p2, prefer={"concept": "any"},
                      explore_alternatives=False, site_req=sreq, verify_options=False, budget_s=8.0, _relaxed=True)
        except Exception:
            continue
        if r.get("success"):
            m = (r.get("site_plan") or {}).get("measured") or {}
            out.append({"change": change, "storeys": p2.storeys, "bedrooms": p2.beds_total, "cars": p2.cars,
                        "drawing_room": p2.drawing, "preview_signature": r["variant"]["signature"][:40],
                        "program": dict(p2.__dict__),
                        "checked": (f"checked: designs a valid house, {m.get('house_w', 0):g} x {m.get('house_d', 0):g} ft"
                                    if m else "checked: designs a valid house"),
                        "site_constraints": sreq if sreq is not site_req else None})
        if len(out) >= 3:
            break
    # no single change is enough: fewer cars first, then the storey or the bedrooms with it
    if not out and prog.cars and _time.monotonic() < t_end + 20.0:
        lean = {f: False for f in ("study", "gym", "prayer", "laundry", "powder", "servant", "servant_bath") if getattr(prog, f, False)}
        rooms_off = ", without " + ", ".join(EXTRA_NAMES[f] for f in lean if f in EXTRA_NAMES) if any(f in EXTRA_NAMES for f in lean) else ""
        for d_storeys, beds, cars, draw in ((1, prog.beds_total, 1, prog.drawing), (0, max(1, prog.beds_total - 1), 1, False),
                                            (1, prog.beds_total, 0, False), (0, min(prog.beds_total, prog.storeys + 1), 0, False),
                                            (0, min(prog.beds_total, prog.storeys), 0, False), (0, 1, 0, False)):
            st = prog.storeys + d_storeys
            if st > min(3, max_st) or _time.monotonic() > t_end + 20.0 or len(out) >= 2:
                continue
            p2 = dataclasses.replace(prog, storeys=st, beds_total=beds, beds_pinned=False, beds_per_level={}, cars=cars, drawing=draw, **lean)
            if any(o["program"] == dict(p2.__dict__) for o in out):
                continue
            try:
                r = solve(brief, plot_w, plot_l, st, authority, style=style, max_evals=12, prog_override=p2, prefer={"concept": "any"},
                          explore_alternatives=False, site_req=site_req, verify_options=False, budget_s=8.0, _relaxed=True)
            except Exception:
                continue
            if r.get("success"):
                m = (r.get("site_plan") or {}).get("measured") or {}
                change = (f"{st} storey{'s' if st > 1 else ''}, {beds} bedroom{'s' if beds > 1 else ''}, "
                          + ("a porch for 1 car" if cars else "no car porch")
                          + (" and no separate drawing room" if prog.drawing and not draw else "") + rooms_off)
                out.append({"change": change, "storeys": st, "bedrooms": beds, "cars": cars, "drawing_room": draw,
                            "preview_signature": r["variant"]["signature"][:40], "program": dict(p2.__dict__),
                            "checked": f"checked: designs a valid house, {m.get('house_w', 0):g} x {m.get('house_d', 0):g} ft"
                            if m else "checked: designs a valid house", "site_constraints": None})
    # nothing near it works: the most bedrooms this plot really fits at the storeys its rules allow
    if not out and prog.beds_total > 1 and _time.monotonic() < t_end + 30.0:
        st_best = max_st if prog.storeys > max_st else prog.storeys
        lo, hi, best = 1, prog.beds_total - 1, None
        while lo <= hi and _time.monotonic() < t_end + 30.0:
            mid = (lo + hi) // 2
            p2 = dataclasses.replace(prog, storeys=st_best, beds_total=mid, beds_pinned=False, beds_per_level={})
            try:
                r = solve(brief, plot_w, plot_l, st_best, authority, style=style, max_evals=25, prog_override=p2, prefer={"concept": "any"},
                          explore_alternatives=False, site_req=site_req, verify_options=False, budget_s=8.0, _relaxed=True)
            except Exception:
                r = {}
            if r.get("success"):
                best, lo = (mid, p2, r), mid + 1
            else:
                hi = mid - 1
        if best:
            k, p2, r = best
            m = (r.get("site_plan") or {}).get("measured") or {}
            out.append({"change": f"{k} bedroom{'s' if k > 1 else ''} on {st_best} storey{'s' if st_best > 1 else ''} - the most this plot fits under the "
                                  f"{_auth_label(site.authority)} rules (you asked for {prog.beds_total} on {prog.storeys})",
                        "storeys": st_best, "bedrooms": k, "cars": p2.cars, "drawing_room": p2.drawing,
                        "preview_signature": r["variant"]["signature"][:40], "program": dict(p2.__dict__),
                        "checked": f"checked: designs a valid house, {m.get('house_w', 0):g} x {m.get('house_d', 0):g} ft"
                        if m else "checked: designs a valid house", "site_constraints": None})
    return out


def _signature(built: Dict[str, Any]) -> str:
    parts = []
    for f in built["floors"]:
        for r in sorted(f["rooms"], key=lambda r: (r["y_ft"], r["x_ft"])):
            if r["type"] in ("lawn", "open", "side_passage"):
                continue
            parts.append(f"{f['level']}{r['name'][:3]}{int(r['x_ft'])}{int(r['y_ft'])}{int(r['w_ft'])}{int(r['l_ft'])}")
    return "|".join(parts)


def _span_issues(lay: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Same slab-span limit as generation.structural_gate (checked later in the pipeline): a room whose shorter
    side exceeds it needs a beam the plan does not show, so such a variant is not offered."""
    try:
        from generation.structural_gate import MAX_SLAB_SPAN_HARD_LIMIT as lim
        from generation.structural_gate import MAX_BEAM_SPAN_HARD_LIMIT as beam_lim
    except Exception:
        lim, beam_lim = 18.0, 24.0
    out = []
    for f in lay.get("floors", []):
        for r in f.get("rooms", []):
            cat = str(r.get("category", "")).lower()
            if cat in ("outdoor", "ots", "porch", "pool") or "PASSAGE" in str(r.get("name", "")).upper():
                continue
            short = min(float(r["w_ft"]), float(r["l_ft"]))
            if short > lim + 1e-6:
                out.append({"code": "SLAB_SPAN_EXCEEDED", "level": "error", "floor": f.get("level"), "room": r.get("id"),
                            "message": f"{r.get('name')} clear span {short:.1f} ft exceeds the {lim:g} ft slab limit"})
            # the same beam limit the structural gate applies later: such a variant is never offered
            long_ = max(float(r["w_ft"]), float(r["l_ft"]))
            if long_ > beam_lim + 1e-6 and short > 6.0:        # same rule as the structural gate
                out.append({"code": "BEAM_SPAN_EXCEEDED", "level": "error", "floor": f.get("level"), "room": r.get("id"),
                            "message": f"{r.get('name')} beam span {long_:.1f} ft exceeds the {beam_lim:g} ft beam limit"})
    return out


def _site_issues(lay: Dict[str, Any], site: Optional[Site], site_req: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Measured from the built ground floor: bylaw minimum setbacks always; the client's own setbacks and
    house size when they gave them."""
    out: List[Dict[str, Any]] = []
    if site is None or not site.bylaw:
        return out
    m = measure_site(lay)
    if not m:
        return out
    b = site.bylaw

    def bad(msg):
        out.append({"code": "REQUIREMENT_UNMET", "level": "error", "floor": 0, "room": None, "message": msg})
    if site.custom:
        if m["front"] + 0.3 < b["front"]:
            bad(f"front setback {m['front']:g} ft is below the bylaw minimum {b['front']:g} ft")
        if m["rear"] + 0.3 < b["rear"]:
            bad(f"rear setback {m['rear']:g} ft is below the bylaw minimum {b['rear']:g} ft")
        if b["side"] > 0.1:
            ok = (max(m["left"], m["right"]) if b["one_side"] else min(m["left"], m["right"])) + 0.3 >= b["side"]
            if not ok:
                bad(f"side setbacks {m['left']:g}/{m['right']:g} ft are below the bylaw minimum {b['side']:g} ft")
    sb = (site_req or {}).get("setbacks") or {}
    for k in ("front", "rear", "left", "right"):
        if k in sb and m[k] + 0.3 < float(sb[k]):
            bad(f"{k} setback asked {float(sb[k]):g} ft, designed {m[k]:g} ft")
    fp = (site_req or {}).get("footprint_sqft")
    if fp and site.plan and site.plan.get("target_footprint"):
        fp = min(float(fp), float(site.plan["target_footprint"])) * float((site_req or {}).get("_fp_share") or 1.0)
    # the size of a house is its outline: porch, light wells and small courts inside it belong to it
    if fp and max(m["footprint_sqft"], m["house_w"] * m["house_d"]) < fp * 0.85:
        bad(f"house size asked {fp:,.0f} sq ft, designed {m['house_w'] * m['house_d']:,.0f} sq ft")
    if (site_req or {}).get("placement") == "centre" and abs(m["left"] - m["right"]) > 1.0:
        bad(f"house asked in the centre of the plot, designed {m['left']:g} ft / {m['right']:g} ft from the sides")
    fl = (site_req or {}).get("front_lawn_ft")
    if fl and m["front"] + 0.3 < float(fl):
        bad(f"front lawn asked {float(fl):g} ft deep, designed {m['front']:g} ft")
    return out


def _site_report(lay: Dict[str, Any], site: Optional[Site], site_req: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if site is None or not site.bylaw:
        return rows
    m = measure_site(lay)
    if not m:
        return rows
    b = site.bylaw
    sb = (site_req or {}).get("setbacks") or {}
    for k, bmin in (("front", b["front"]), ("rear", b["rear"])):
        need = max(float(sb.get(k, 0.0)), bmin)
        src = f"you asked {float(sb[k]):g} ft, bylaw minimum {bmin:g} ft" if k in sb else f"bylaw minimum {bmin:g} ft"
        rows.append({"asked": f"{k.title()} setback ({src})", "placed": m[k], "need": need, "met": m[k] + 0.3 >= need,
                     "where": [f"{m[k]:g} ft from the {k} boundary"]})
    if "left" in sb or "right" in sb or site.custom:
        need_l, need_r = float(sb.get("left", 0.0)), float(sb.get("right", 0.0))
        okb = (max(m["left"], m["right"]) if b["one_side"] else min(m["left"], m["right"])) + 0.3 >= b["side"]
        rows.append({"asked": f"Side setbacks (asked {need_l:g}/{need_r:g} ft, bylaw minimum {b['side']:g} ft"
                              f"{' one side' if b['one_side'] else ''})",
                     "placed": f"{m['left']:g}/{m['right']:g}", "need": f"{need_l:g}/{need_r:g}",
                     "met": okb and m["left"] + 0.3 >= need_l and m["right"] + 0.3 >= need_r,
                     "where": [f"left {m['left']:g} ft, right {m['right']:g} ft"]})
    fp = (site_req or {}).get("footprint_sqft")
    if fp:
        tgt = float((site.plan or {}).get("target_footprint") or fp)
        capped = tgt < float(fp) * 0.98                 # his setbacks leave less than the size he named
        goal = min(float(fp), tgt) * float((site_req or {}).get("_fp_share") or 1.0)
        rows.append({"asked": f"House size {fp:,.0f} sq ft ({fp / _MARLA:.1f} marla) on the ground floor",
                     "placed": round(max(m["footprint_sqft"], m["house_w"] * m["house_d"]), 1), "need": fp,
                     "met": max(m["footprint_sqft"], m["house_w"] * m["house_d"]) >= goal * 0.85,
                     "where": [f"{m['house_w']:g} x {m['house_d']:g} ft, {m['footprint_sqft']:,.0f} sq ft incl. porch"
                               + (" - as large as your own setbacks allow" if capped else "")]})
    if (site_req or {}).get("placement") == "centre":
        off = abs(m["left"] - m["right"])
        rows.append({"asked": "House in the centre of the plot", "placed": f"{m['left']:g} / {m['right']:g} ft",
                     "need": "equal sides", "met": off <= 1.0, "where": [f"left {m['left']:g} ft, right {m['right']:g} ft"]})
    if (site_req or {}).get("front_lawn_ft"):
        need = float(site_req["front_lawn_ft"])
        rows.append({"asked": f"Front lawn {need:g} ft deep", "placed": m["front"], "need": need,
                     "met": m["front"] + 0.3 >= need, "where": [f"{m['front']:g} ft x {lay['plot_width_ft']:g} ft"]})
    for side in (site_req or {}).get("lawn_wish") or []:
        g0 = next((f for f in lay.get("floors", []) if int(f.get("level", 0)) == 0), {"rooms": []})
        lawns = [r for r in g0.get("rooms", []) if side.upper() in str(r.get("name", "")).upper()
                 and any(k in str(r.get("name", "")).upper() for k in ("LAWN", "GARDEN"))]
        area = sum(float(r.get("w_ft", 0)) * float(r.get("l_ft", 0)) for r in lawns)
        rows.append({"asked": f"A {side} lawn", "placed": round(area), "need": "any", "met": bool(lawns),
                     "where": [f"{r['name']} {float(r['w_ft']):g} x {float(r['l_ft']):g} ft" for r in lawns]
                     or [f"no {side} lawn fits: the {side} open space is used by the setback / porch"]})
    for x in (site_req or {}).get("not_understood") or []:
        rows.append({"asked": f"\"{x}\"", "placed": "-", "need": "-", "met": False,
                     "where": ["not understood - please rephrase"]})
    return rows


def _needs_choice(prog, site, site_req, brief, plot_w, plot_l, storeys, authority, style, req, verify) -> Dict[str, Any]:
    """The client's site instructions conflict with each other or with the bylaws: ask, with options that
    have been designed (verify=True) so every option offered is known to work."""
    qs = copy.deepcopy(site.questions or [])

    def _apply(c, patch):
        patch = dict(patch or {})
        reset = patch.pop("_reset_setbacks", False)
        c2 = merge_constraints(c, patch)
        if reset:
            c2["setbacks"] = {}
        return c2
    for q in qs:
        kept = []
        for o in q["options"]:
            patch = dict(o.get("patch") or {})
            reset = patch.pop("_reset_setbacks", False)
            # checked together with the first option of every other question, so the result is a whole house
            c2 = site_req
            for q2 in qs:
                if q2 is not q and q2["options"]:
                    c2 = _apply(c2, q2["options"][0].get("patch"))
            c2 = _apply(c2, o.get("patch"))
            o["patch"] = patch if not reset else dict(patch, setbacks={}, _reset_setbacks=True)
            if not verify:
                kept.append(o)
                continue
            r = solve(brief, plot_w, plot_l, storeys, authority, style=style, req=req, max_evals=20,
                      explore_alternatives=False, site_req=c2, verify_options=False)
            if r.get("success"):
                m = (r.get("site_plan") or {}).get("measured") or {}
                o["verified"] = True
                o["result"] = (f"checked: designs a valid house, {m.get('house_w', 0):g} x {m.get('house_d', 0):g} ft, "
                               f"{m.get('footprint_sqft', 0):,.0f} sq ft ground floor") if m else "checked: valid design"
                kept.append(o)
            elif r.get("status") == "NEEDS_USER_CHOICE" and q["id"] not in [x["id"] for x in r.get("questions", [])]:
                o["verified"] = False
                o["result"] = "resolves this point; another decision is still needed"
                kept.append(o)
            if len(qs) > 1 and o in kept and o.get("verified"):
                others = [q2["options"][0]["label"] for q2 in qs if q2 is not q and q2["options"]]
                o["result"] += " (together with: " + "; ".join(others) + ")"
        if verify and not kept and q["options"]:
            # no option works as it stands (e.g. even the bylaw minimum setbacks leave too small a house for this
            # brief): never leave the client at a dead end - offer the first option together with each checked
            # change to the brief (fewer rooms / another storey), the same alternatives a brief that does not fit gets
            o0 = q["options"][0]
            c2 = site_req
            for q2 in qs:
                if q2["options"]:
                    c2 = _apply(c2, q2["options"][0].get("patch"))
            try:
                r = solve(brief, plot_w, plot_l, storeys, authority, style=style, req=req, max_evals=20,
                          explore_alternatives=True, site_req=c2, verify_options=False)
            except Exception:
                r = {}
            for i_a, a in enumerate((r.get("feasible_alternatives") or [])[:3]):
                kept.append({"id": f"alt_{i_a + 1}", "label": f"{o0['label']}, and {a['change'][:1].lower()}{a['change'][1:]}",
                             "verified": True, "result": a.get("checked") or "checked: valid design",
                             "patch": {"_program": a.get("program"), "_site": a.get("site_constraints") or c2}})
        q["options"] = kept
    asked = [q for q in qs if q["options"]] or qs
    msg = " ".join(q["question"] for q in asked)
    return {
        "success": False,
        "status": "NEEDS_USER_CHOICE",
        "questions": asked,
        "problems": [q["question"] for q in asked],
        "suggestions": [o["label"] for q in asked for o in q["options"]],
        "program": prog.__dict__,
        "checklist": prog.checklist(),
        "site_constraints": site_req,
        "message": "Your site instructions need one decision before I design: " + msg,
    }


def _merge_requirements(lay: Dict[str, Any], prog: Programme, site: Optional[Site] = None,
                        site_req: Optional[Dict[str, Any]] = None) -> None:
    v = lay["validation"]
    # drop the engine's text-matched programme checks; the parsed programme is the source of truth
    v["errors"] = [e for e in v["errors"] if e.get("code") not in ("REQUIREMENT_UNMET", "CAR_PORCH_TOO_SMALL")
                   or e.get("floor") not in (None, 0) and e.get("code") != "REQUIREMENT_UNMET"]
    v["warnings"] = [w for w in v["warnings"] if w.get("code") not in ("PROGRAM_BEDROOMS", "PROGRAM_BATHS")]
    # furniture: the rule-based furnisher is the single source of truth (validated = drawn = 3D)
    from generation.room_furnisher import furnish_layout
    furn_codes = ("FURNITURE_IN_SWING", "FURNITURE_OUTSIDE_ROOM", "FURNITURE_CROSSES_WALL", "KEY_FURNITURE_MISSING",
                  "BED_SYMBOL_INVALID")
    v["errors"] = [e for e in v["errors"] if e.get("code") not in furn_codes]
    v["warnings"] = [w for w in v["warnings"] if w.get("code") not in furn_codes + ("FURNITURE_UNPLACED",)]
    if not v["errors"]:
        v["errors"].extend(furnish_layout(lay, cars=prog.cars))
    else:
        v["errors"].append({"code": "NOT_FURNISHED", "level": "error", "floor": None, "room": None,
                            "message": "furniture not placed because the layout already has errors"})
    extra = requirement_issues(lay, prog) + _site_issues(lay, site, site_req) + _span_issues(lay)
    v["errors"].extend([e for e in extra if e["level"] == "error"])
    v["warnings"].extend([e for e in extra if e["level"] == "warning"])
    v["status"] = "PASS" if not v["errors"] else "FAIL"
    v["score"] = max(0.0, round(1.0 - 0.12 * len(v["errors"]) - 0.015 * len(v["warnings"]), 3))


def _no_design(prog: Programme, site: Site, problems: List[str], brief: str) -> Dict[str, Any]:
    return {
        "success": False,
        "status": "NO_VALID_DESIGN",
        "problems": problems,
        "suggestions": suggestions(prog, site, problems),
        "program": prog.__dict__,
        "checklist": prog.checklist(),
        "message": "This brief cannot be built as a valid design on this plot. " + "; ".join(problems[:4]),
    }


_STRUCTURAL_VARIANT_PROFILES: Tuple[Dict[str, Any], ...] = (
    {},
    {"stair_side": "right", "porch_side": "left", "airwell": True, "band_bias": 1, "passage_side": "left"},
    {"stair_side": "left", "porch_side": "left", "airwell": False, "band_bias": 2, "passage_side": "right"},
    {"stair_side": "right", "porch_side": "right", "airwell": False, "band_bias": 1, "passage_side": "left"},
    {"stair_side": "left", "porch_side": "right", "airwell": True, "band_bias": 2, "passage_side": "left"},
    {"stair_side": "right", "porch_side": "left", "airwell": False, "band_bias": 0, "passage_side": "right"},
)


def _structural_prefer_for_variant(variant_index: int, base_prefer: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Return structural overrides for variant_index so options differ in stair, kitchen, porch, and band depth."""
    prof = dict(_STRUCTURAL_VARIANT_PROFILES[variant_index % len(_STRUCTURAL_VARIANT_PROFILES)])
    if base_prefer:
        prof.update(base_prefer)
    return prof


def _prefer_mismatch(lay: Dict[str, Any], prefer: Optional[Dict[str, Any]]) -> int:
    """Count how many structural prefer constraints (stair_side, porch_side, airwell) a solved layout misses."""
    if not prefer:
        return 0
    gf = next((fl for fl in lay.get("floors") or [] if int(fl.get("level", 0)) == 0), {})
    rooms = gf.get("rooms") or []
    pw = float(lay.get("plot_width_ft") or 35.0)
    mid_x = pw / 2.0
    miss = 0
    want_stair = str(prefer.get("stair_side", "")).lower()
    if want_stair in ("left", "right"):
        st = next((r for r in rooms if "STAIR" in str(r.get("name", "")).upper()), None)
        if st is not None:
            cx = float(st.get("x_ft", 0.0)) + float(st.get("w_ft", 0.0)) / 2.0
            actual = "left" if cx < mid_x else "right"
            if actual != want_stair:
                miss += 1
    want_porch = str(prefer.get("porch_side", "")).lower()
    if want_porch in ("left", "right"):
        pr = next((r for r in rooms if "PORCH" in str(r.get("name", "")).upper()), None)
        if pr is not None:
            cx = float(pr.get("x_ft", 0.0)) + float(pr.get("w_ft", 0.0)) / 2.0
            actual = "left" if cx < mid_x else "right"
            if actual != want_porch:
                miss += 1
    if "airwell" in prefer and prefer.get("airwell") is not None:
        has_ots = any(
            r.get("category") == "ots" or "OTS" in str(r.get("name", "")).upper()
            for r in rooms
        )
        if has_ots != bool(prefer.get("airwell")):
            miss += 1
    return miss


def _gf_room_adjacencies(lay: Dict[str, Any]) -> Dict[str, set]:
    """Compute ground-floor room-name adjacency sets from bounding-box edge contact."""
    gf = next((fl for fl in lay.get("floors") or [] if int(fl.get("level", 0)) == 0), {})
    rooms = gf.get("rooms") or []
    boxes = []
    for r in rooms:
        name = str(r.get("name", "")).strip().upper()
        if not name:
            continue
        x0 = float(r.get("x_ft", r.get("x", 0.0)))
        y0 = float(r.get("y_ft", r.get("y", 0.0)))
        w = float(r.get("w_ft", r.get("w", 0.0)))
        l = float(r.get("l_ft", r.get("l", 0.0)))
        boxes.append((name, x0, y0, x0 + w, y0 + l))
    adj: Dict[str, set] = {}
    for name, *_ in boxes:
        adj.setdefault(name, set())
    for i in range(len(boxes)):
        n1, x1a, y1a, x1b, y1b = boxes[i]
        for j in range(i + 1, len(boxes)):
            n2, x2a, y2a, x2b, y2b = boxes[j]
            if n1 == n2:
                continue
            x_ov = min(x1b, x2b) - max(x1a, x2a)
            y_ov = min(y1b, y2b) - max(y1a, y2a)
            x_gap = max(0.0, max(x1a, x2a) - min(x1b, x2b))
            y_gap = max(0.0, max(y1a, y2a) - min(y1b, y2b))
            if (x_ov > 0.5 and y_gap <= 0.6) or (y_ov > 0.5 and x_gap <= 0.6):
                adj[n1].add(n2)
                adj[n2].add(n1)
    return adj


def _gf_adjacency_similarity(lay_a: Dict[str, Any], lay_b: Dict[str, Any]) -> float:
    """Fraction of ground-floor rooms whose adjacent-room set is identical between two layouts (0.0..1.0)."""
    adj_a = _gf_room_adjacencies(lay_a)
    adj_b = _gf_room_adjacencies(lay_b)
    all_rooms = set(adj_a) | set(adj_b)
    if not all_rooms:
        return 0.0
    matches = sum(1 for rn in all_rooms if rn in adj_a and rn in adj_b and adj_a[rn] == adj_b[rn])
    return matches / len(all_rooms)


def _layout_fingerprint(lay: Dict[str, Any]) -> Dict[str, Any]:
    gf = next((fl for fl in lay.get("floors") or [] if int(fl.get("level", 0)) == 0), {})
    rooms = gf.get("rooms") or []
    names = [str(r.get("name", "")) for r in rooms]
    stair = next((str(r.get("name", "")) for r in rooms if "STAIR" in str(r.get("name", "")).upper()), None)
    porch = next((str(r.get("name", "")) for r in rooms if "PORCH" in str(r.get("name", "")).upper()), None)
    return {
        "rooms_fingerprint": " -> ".join(names),
        "stair": stair,
        "porch": porch,
        "room_count": len(names),
    }


def layout_options(
    brief: str,
    plot_w: float,
    plot_l: float,
    storeys: Optional[int] = None,
    authority: str = "LDA",
    style: str = "modern",
    req: Optional[Dict[str, Any]] = None,
    max_variants: int = 3,
    max_similarity: float = 0.70,
) -> Dict[str, Any]:
    """Return up to 3 structurally distinct valid layout options (Layout A / B / C) offline.

    Rejects any candidate whose ground-floor room adjacency matches an already-accepted option
    in more than 70% of rooms; returns fewer than 3 rather than padding with near-duplicates.
    """
    target_n = max(1, min(int(max_variants), 3))
    options: List[Dict[str, Any]] = []
    accepted_layouts: List[Dict[str, Any]] = []
    seen_fps: set[str] = set()
    labels = ("Layout A", "Layout B", "Layout C")
    for idx in range(target_n):
        if len(options) >= target_n:
            break
        res = solve(
            brief,
            plot_w,
            plot_l,
            storeys=storeys,
            authority=authority,
            variant_index=idx,
            style=style,
            req=req,
            explore_alternatives=False,
        )
        if not res.get("success"):
            if idx == 0:
                return {
                    "success": False,
                    "status": res.get("status", "NO_VALID_DESIGN"),
                    "message": res.get("message", "No valid layout fits this brief."),
                    "questions": res.get("questions"),
                    "options": [],
                }
            continue
        fp = _layout_fingerprint(res)
        fp_key = fp["rooms_fingerprint"]
        if fp_key in seen_fps:
            continue
        if any(_gf_adjacency_similarity(res, prev) > max_similarity for prev in accepted_layouts):
            continue
        seen_fps.add(fp_key)
        accepted_layouts.append(res)
        concept = res.get("concept") or {"id": "classic", "label": CONCEPTS["classic"]}
        options.append({
            "label": labels[len(options)] if len(options) < len(labels) else f"Option {len(options) + 1}",
            "variant_index": idx,
            "concept": concept,
            "corridor_fallback": bool(res.get("corridor_fallback")),
            **fp,
        })
    out: Dict[str, Any] = {"success": bool(options), "options": options}
    if 0 < len(options) < target_n:
        out["note"] = (
            f"Only {len(options)} structurally distinct valid layout(s) exist for this plot "
            f"(other candidates exceeded the {int(max_similarity * 100)}% room-adjacency similarity limit)."
        )
    return out
