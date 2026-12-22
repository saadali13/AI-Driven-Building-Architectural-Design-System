"""'Double storey' must not be read as a double car porch (it blocked every 5 Marla double-storey brief)."""
import pytest
from generation.feasibility_engine import FeasibilityEngine, requested_cars
from generation.brief_parser import parse_brief

T1 = ("Plot 25x45 ft, 5 Marla, LDA Lahore, west facing. Double storey house, modern style. Ground floor: 1 bedroom with "
      "attached bath, drawing room, TV lounge, open kitchen, guest washroom and a car porch for 1 car. First floor: "
      "2 bedrooms with attached baths and a small lounge.")


@pytest.mark.parametrize("brief,cars", [
    ("Double storey house, car porch", 1), ("car porch for 1 car, double storey", 1), ("2 car porch", 2),
    ("porch for two cars", 2), ("double car porch", 2), ("double storey with double porch", 2),
    ("car porch for 3 cars", 3), ("no car porch, double storey", 0), ("double storey house", 0)])
def test_requested_cars(brief, cars):
    assert requested_cars(brief) == cars


def test_parser_reads_double_porch():
    assert parse_brief("double storey with double porch")["cars"] == 2


def test_5marla_double_storey_single_porch_is_feasible():
    r = FeasibilityEngine.evaluate(T1, plot_w=25.0, plot_l=45.0, authority="LDA", auto_adjust=False)
    assert r["feasible"] is True and not any("Front buildable width" in c for c in r["conflicts"])


def test_section_brief_counts_bedrooms_per_floor():
    r = parse_brief("Ground floor: master bedroom 14x16 with attached bath, drawing room. "
                    "First floor: 3 bedrooms with attached baths, family lounge.")
    assert r["beds_per_level"] == {"0": 1, "1": 3} and r["bedrooms_stated"] == 4


def test_5marla_with_stated_setbacks_is_not_too_small():
    from generation.site_planner import MIN_HOUSE_DEPTH
    assert 45 - 5 - 5 >= MIN_HOUSE_DEPTH


def test_no_lobby_reserved_unless_asked():
    b = ("Plot 35x65 ft. Double storey. Ground floor: drawing room, TV lounge, kitchen, car porch for 2 cars.")
    r = FeasibilityEngine.evaluate(b, plot_w=35.0, plot_l=65.0, authority="LDA", auto_adjust=False)
    assert not any("Front buildable width" in c for c in r["conflicts"])
