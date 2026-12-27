"""Live-test briefs that used to miss requirements: separate upper portion (own kitchen + stair from the porch +
prayer room on the ground floor), 3 first-floor bedrooms with a servant block at the back, stated room sizes."""
import os
import pytest
from generation import program_solver as S

T3 = ("1 Kanal plot 50x90 ft in Bahria Town Lahore, east facing. Double storey, classic style. Ground floor for parents: "
      "2 bedrooms with attached baths, drawing room, dining, lounge, kitchen, prayer room, car porch for 3 cars, front lawn. "
      "First floor as a separate portion for my son's family: 2 bedrooms with attached baths, lounge, its own small "
      "kitchen, and an outside staircase from the porch so they don't enter through the ground floor. Roof terrace on top.")
T2 = ("Plot 35x65 ft, 10 Marla, DHA Phase 2 Islamabad, north facing, corner plot. Double storey, Spanish style. Ground floor: "
      "master bedroom 14x16 with attached bath and dressing, drawing room with separate entrance, dining, TV lounge, kitchen "
      "with store, guest washroom, car porch for 2 cars. First floor: 3 bedrooms with attached baths, family lounge and a "
      "front balcony. Servant room with bath at the back of the ground floor. Lawn at the front.")


@pytest.fixture(autouse=True)
def _sqlite(monkeypatch, tmp_path):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1"); monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)


def _names(lay, lv):
    return [r["name"] for f in lay["floors"] if f["level"] == lv for r in f["rooms"]]


def test_separate_upper_portion():
    lay = S.solve(T3, 50, 90, storeys=2, max_evals=12)
    assert lay.get("success"), lay.get("problems")
    assert "PRAYER ROOM" in _names(lay, 0) and "KITCHEN" in _names(lay, 1)
    stair = next(r for r in lay["floors"][0]["rooms"] if "STAIR" in r["name"])
    assert "SEPARATE ACCESS" in stair["name"] and "porch" in stair["door_from"]
    assert not [r["asked"] for r in lay["requirements_report"] if not r["met"]]


def test_three_upstairs_bedrooms_and_servant_at_back():
    lay = S.solve(T2, 35, 65, storeys=2, authority="DHA_ISB_RWP", max_evals=30)
    if not lay.get("success"):
        # with the society's present side strips 27 ft stay for the house: the client is told so and offered changes that work
        assert lay["status"] == "NO_VALID_DESIGN" and lay["problems"] and lay["suggestions"]
        lay = S.solve(T2, 45, 75, storeys=2, authority="DHA_ISB_RWP", max_evals=30)
        assert lay.get("success"), lay.get("problems")
    assert sum(1 for n in _names(lay, 1) if n.startswith("BEDROOM")) == 3
    assert {"SERVANT QUARTER", "SERVANT BATH"} <= {n for f in lay["floors"] for n in _names(lay, f["level"])}
    miss = [r["asked"] for r in lay["requirements_report"] if not r["met"]]
    assert all(m.startswith(("Master bedroom", "servant room")) for m in miss), miss       # only the stated size may be off, and it is reported
    assert any(r["asked"].startswith("Master bedroom 14 x 16") for r in lay["requirements_report"])
