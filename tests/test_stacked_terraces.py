"""Terrace support follows the load path: a terrace may stand on built space OR on a supported terrace below."""
from generation.plan_geometry_engine import validate_vertical


def room(rid, name, cat, x, y, w, l):
    return {"id": rid, "name": name, "category": cat, "x_ft": x, "y_ft": y, "w_ft": w, "l_ft": l}


def floors(ff_terrace_y, sf_terrace_y):
    gf = [room("gf_bed", "BEDROOM", "bedroom", 0, 20, 35, 25), room("gf_lawn", "REAR LAWN", "outdoor", 0, 45, 35, 15),
          room("gf_stair", "STAIR", "stair", 0, 0, 8, 12)]
    ff = [room("ff_bed", "BEDROOM", "bedroom", 0, 0, 35, 20), room("ff_terrace", "TERRACE", "outdoor", 0, ff_terrace_y, 35, 15),
          room("ff_stair", "STAIR", "stair", 0, 0, 8, 12)]
    sf = [room("sf_bed", "BEDROOM", "bedroom", 0, 0, 35, 20),
          room("sf_rear_terrace", "REAR TERRACE", "outdoor", 0, sf_terrace_y, 17.5, 15),
          room("sf_stair", "STAIR", "stair", 0, 0, 8, 12)]
    return [{"level": 0, "rooms": gf}, {"level": 1, "rooms": ff}, {"level": 2, "rooms": sf}]


def terrace_errors(fl):
    return [i for i in validate_vertical(fl) if i.get("code") in ("TERRACE_UNSUPPORTED", "UNSUPPORTED_TERRACE")]


def test_stacked_terrace_over_supported_terrace_is_fine():
    # first-floor terrace over ground-floor rooms (y 25..40), second-floor terrace right above it
    assert terrace_errors(floors(25, 25)) == []


def test_terrace_over_a_terrace_that_hangs_over_the_lawn_is_rejected():
    # first-floor terrace over the rear lawn (y 45..60) is itself unsupported, so the one above it is too
    errs = terrace_errors(floors(45, 45))
    ids = {(e.get("floor"), e.get("room")) for e in errs}
    assert any(r == "ff_terrace" for _, r in ids) and any(r == "sf_rear_terrace" for _, r in ids)


def test_terrace_over_open_air_is_still_rejected():
    assert any(e.get("room") == "sf_rear_terrace" for e in terrace_errors(floors(25, 45)))
