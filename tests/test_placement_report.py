"""Rooms named in a floor section must be on that floor; a requested outside stair must exist - else 'not met'."""
from generation.program_solver import placement_report, _upper_lounge_asked


def _lay(gf, ff):
    return {"floors": [{"level": 0, "rooms": [{"name": n} for n in gf]}, {"level": 1, "rooms": [{"name": n} for n in ff]}]}


def test_wrong_floor_and_missing_items_are_flagged():
    brief = ("Ground floor for parents: 2 bedrooms, drawing room, kitchen, prayer room. First floor as a separate portion: "
             "2 bedrooms, lounge, its own small kitchen, and an outside staircase from the porch. Roof terrace on top.")
    rows = {r["asked"]: r for r in placement_report(_lay(["DRAWING ROOM", "KITCHEN", "BEDROOM 1"],
                                                          ["UPPER LOUNGE", "PRAYER ROOM", "BEDROOM 3"]), brief)}
    assert rows["prayer room on ground floor"]["met"] is False and "first floor" in rows["prayer room on ground floor"]["note"]
    assert rows["kitchen on first floor"]["met"] is False
    assert rows["outside / separate staircase"]["met"] is False
    assert rows["drawing room on ground floor"]["met"] and rows["lounge on first floor"]["met"]


def test_correct_design_has_no_misses_and_roof_words_ignored():
    brief = "Ground floor: drawing room, TV lounge, kitchen. First floor: 2 bedrooms and a small lounge. Roof: terrace with a lounge."
    rows = placement_report(_lay(["DRAWING ROOM", "TV LOUNGE", "KITCHEN"], ["UPPER LOUNGE", "BEDROOM 2"]), brief)
    assert rows and all(r["met"] for r in rows)


def test_upper_lounge_request_detected():
    assert _upper_lounge_asked("Ground floor: kitchen. First floor: 2 bedrooms and a small lounge.", 1)
    assert not _upper_lounge_asked("Ground floor: TV lounge. First floor: 2 bedrooms.", 1)
