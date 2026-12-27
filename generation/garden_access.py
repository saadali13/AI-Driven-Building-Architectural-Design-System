"""
generation/garden_access.py - a door from inside the house to the rear lawn.

The family should reach the garden behind the house without going out of the front gate. The plan already has the open
strips for it (rear lawn, rear court, side passage, open-to-sky duct), so no corridor is built: this module finds the best
room that touches one of them and gives it a door. Order: a lobby or the lounge at the garden, the kitchen, then the same
rooms through the side passage, and last a ground-floor bedroom (small plots, where bedrooms fill the whole back).

The door is tried with the whole engine (doors, windows, furniture, access, light); a door that breaks anything is not
kept. Nothing here changes a wall or a room.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Set, Tuple

_WALL_FT = 3.6                       # shared wall a door leaf with its frame needs
_FIRST = {"circulation": 0, "lounge": 0, "dining": 1, "kitchen": 2, "laundry": 3, "room": 4, "study": 5}
_NICE = {"circulation": "lobby", "lounge": "TV lounge", "dining": "dining room", "kitchen": "kitchen", "bedroom": "bedroom"}


def _ground(layout: Dict[str, Any]) -> List[Dict[str, Any]]:
    f = next((f for f in layout.get("floors") or [] if int(f.get("level", 0)) == 0), None)
    return list((f or {}).get("rooms") or [])


def _open_back(rooms: List[Dict[str, Any]]) -> Tuple[Set[str], Set[str]]:
    """(open spaces at the rear lawn itself, all open spaces from which one can walk to it without passing the front)."""
    from generation.plan_geometry_engine import is_enclosed, shared_edge
    front = ("FRONT", "DRIVE", "PORCH", "VERANDAH")
    space = [r for r in rooms if not is_enclosed(r.get("category")) and r.get("category") != "porch"
             and not any(w in str(r.get("name", "")).upper() for w in front)]
    lawns = [r for r in space if str(r.get("name", "")).upper().startswith("REAR LAWN") or "GARDEN" in str(r.get("name", "")).upper()]
    if not lawns:
        lawns = [r for r in space if "REAR" in str(r.get("name", "")).upper()]
    reach, todo = {r["id"] for r in lawns}, list(lawns)
    while todo:
        a = todo.pop()
        for b in space:
            if b["id"] in reach:
                continue
            e = shared_edge(a, b)
            if e and e[3] - e[2] >= 2.5:
                reach.add(b["id"])
                todo.append(b)
    near = {r["id"] for r in space if r["id"] in reach and "REAR" in str(r.get("name", "")).upper()}
    return near | {r["id"] for r in lawns}, reach


def ways(layout: Dict[str, Any]) -> List[Tuple[Tuple[int, int, float], str, str]]:
    """Every room that can have the garden door, best first: (rank, room id, open space id)."""
    from generation.plan_geometry_engine import is_enclosed, shared_edge
    rooms = _ground(layout)
    near, reach = _open_back(rooms)
    by_id = {r["id"]: r for r in rooms}
    out = []
    for r in rooms:
        c = r.get("category")
        if not is_enclosed(c) or (c not in _FIRST and c != "bedroom") or "SERVANT" in str(r.get("name", "")).upper():
            continue
        for sid in reach:
            s = by_id[sid]
            if min(float(s["w_ft"]), float(s["l_ft"])) < 2.4:
                continue
            e = shared_edge(r, s)
            if e and e[3] - e[2] >= _WALL_FT:
                step = 0 if sid in near else 1
                rank = 20 + step if c == "bedroom" else _FIRST[c] + 3 * step
                out.append(((rank, step, -(e[3] - e[2])), r["id"], sid))
    return sorted(out)


def present(layout: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """The garden door the plan has, if any."""
    from generation.plan_geometry_engine import is_enclosed
    rooms = _ground(layout)
    _near, reach = _open_back(rooms)
    by_id = {r["id"]: r for r in rooms}
    f = next((f for f in layout.get("floors") or [] if int(f.get("level", 0)) == 0), {})
    hits = []
    for d in f.get("doors") or []:
        a, b = by_id.get(d.get("room_id")), by_id.get(d.get("from_id"))
        if a and b and (b["id"] in reach) != (a["id"] in reach):
            room, sp = (a, b) if b["id"] in reach else (b, a)
            if is_enclosed(room.get("category")) and room.get("category") in set(_FIRST) | {"bedroom"}:
                hits.append((20 if room["category"] == "bedroom" else _FIRST[room["category"]], room["id"], sp["id"]))
    return min(hits)[1:] if hits else None


def score(layout: Dict[str, Any]) -> float:
    """For ranking plans: how well the house can reach its rear lawn (0 = only through a bedroom, or not at all)."""
    w = ways(layout)
    return 0.0 if not w or w[0][0][0] >= 20 else 4.0 if w[0][0][0] <= 2 else 3.0


def _pieces(layout: Dict[str, Any]) -> int:
    return sum(len(r.get("furniture_layout") or []) for r in _ground(layout))


def _text(layout: Dict[str, Any], room: str, space: str) -> str:
    by_id = {r["id"]: r for r in _ground(layout)}
    r, s = by_id[room], str(by_id[space].get("name", "")).upper()
    nm = str(r["name"]).title().replace("Tv ", "TV ") if r["category"] == "bedroom" else _NICE.get(r["category"], str(r["name"]).lower())
    via = "" if "REAR" in s or "GARDEN" in s else " through the open duct and side passage" if "OTS" in s else " through the side passage"
    return f"Rear lawn: reached from inside the house by a door in the {nm}{via}."


def apply(layout: Dict[str, Any], most: int = 4) -> Dict[str, Any]:
    """The same plan with a garden door, or the plan itself when it has one or none can be placed."""
    if not layout.get("success", True) or str(layout.get("building_use") or "") in ("commercial", "plaza", "school", "restaurant"):
        return layout
    have = present(layout)
    if have is None:
        from generation.layout_editor import _reanalyse
        base = _reanalyse(layout) if ways(layout) else {}
        if not base.get("success"):
            return layout                                # no way, or a plan judged by other rules here: leave it alone
        warn = len(base["validation"]["warnings"]) + 1
        unmet = sum(1 for q in base["requirements_report"] if q.get("met") is False)
        full, kept = _pieces(base), None
        for (rank, _step, _len), rid, sid in ways(layout)[:most]:
            if kept is not None and rank >= 20:
                break                                    # never a bedroom when another room can have the door
            for end in (None, "e", "s", "oe", "os"):
                new = dict(layout, floors=[dict(f, rooms=copy.deepcopy(f["rooms"])) for f in layout["floors"]])
                for r in _ground(new):
                    if r["id"] == rid:
                        r["extra_doors_from"] = list(r.get("extra_doors_from") or []) + [sid]
                        if end:
                            r["door_end"] = dict(r.get("door_end") or {}, **{sid: end[-1]})
                            if end[0] == "o":            # a tight room: the leaf opens out into the garden
                                r["door_out"] = list(r.get("door_out") or []) + [sid]
                lay = _reanalyse(new)
                if lay.get("success") and len(lay["validation"]["warnings"]) <= warn and present(lay) \
                        and sum(1 for q in lay["requirements_report"] if q.get("met") is False) <= unmet:
                    lost = full - _pieces(lay)
                    if kept is None or lost < kept[0]:
                        kept = (lost, lay)
                    if lost <= 0:
                        break
            if kept is not None and kept[0] <= 0:
                break
        if kept is not None:
            layout = dict(layout, floors=kept[1]["floors"], validation=kept[1]["validation"])
            have = present(layout)
    if have is None:
        return layout
    out = dict(layout)
    said = _text(out, *have)
    out["garden_access"] = {"room": have[0], "space": have[1], "text": said}
    out["assumptions"] = [a for a in out.get("assumptions") or [] if not str(a).startswith("Rear lawn:")] + [said]
    return out
