"""'Fix this error': checked in the plan, fixed in the plan, the elevation and 3D follow."""
import pytest

from generation.program_solver import solve
from generation import error_fixer as ef

DHA = ("10 Marla DHA house, 2 storey, 4 bedrooms with attached baths, drawing room, lounge, kitchen, "
       "dirty kitchen, car porch for 2 cars, servant quarter")


@pytest.fixture(scope="module")
def dha():
    r = solve(DHA, 35, 65, storeys=2, authority="DHA_LAHORE")
    assert r.get("success")
    return r


def test_wrong_claim_is_checked_not_applied(dha):
    r = ef.fix(dha, "the bath 1 opens into the kitchen")
    assert r["status"] == "INFO" and "does not open into the Kitchen" in r["message"]


def test_needed_window_is_kept(dha):
    r = ef.fix(dha, "remove the window in bedroom 1")
    assert r["status"] == "NEEDS_USER_CHOICE" and not r["questions"][0]["options"]


def test_door_clash_check(dha):
    r = ef.fix(dha, "the door hits the wardrobe in bedroom 2")
    assert r["status"] in ("APPLIED", "NEEDS_USER_CHOICE")
    lay = r.get("layout") or r["questions"][0]["options"][0]["layout"]
    assert lay["validation"]["status"] == "PASS"


def test_views_match_the_plan(dha):
    c = ef.consistency(dha)
    assert c["ok"]
    r = ef.fix(dha, "the front elevation does not match the plan")
    assert r["status"] == "INFO" and "the plan's own" in r["message"]


def test_room_with_a_door_is_not_changed_silently(dha):
    r = ef.fix(dha, "dirty kitchen has no door")
    assert r["status"] in ("INFO", "NEEDS_USER_CHOICE")
    assert "already has a door" in (r.get("message") or r["questions"][0]["question"])


def test_extra_window_when_a_wall_is_free():
    lay = solve("10 marla single storey, 3 bedrooms, drawing room, lounge, kitchen, car porch", 35, 65, authority="LDA")
    for f in lay["floors"]:
        for room in f["rooms"]:
            if room["category"] == "bedroom":
                r = ef.add_window(lay, f["level"], room)
                if r["status"] == "APPLIED":
                    n0 = sum(1 for w in f["windows"] if w["room_id"] == room["id"])
                    nf = next(x for x in r["layout"]["floors"] if x["level"] == f["level"])
                    assert sum(1 for w in nf["windows"] if w["room_id"] == room["id"]) == n0 + 1
                    assert r["layout"]["validation"]["status"] == "PASS"
                    return
    pytest.skip("no bedroom with a free open-air wall in this layout")


def test_not_an_error(dha):
    assert ef.fix(dha, "make the house blue")["status"] == "NOT_AN_ERROR"
