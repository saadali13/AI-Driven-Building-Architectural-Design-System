"""Round-2 live-test findings: attached baths across floor sections, and 'first floor as a separate portion' of a
double-storey house is NOT an upper-portion-only design."""
from generation.brief_parser import parse_brief

T1 = ("Ground floor: 1 bedroom with attached bath, drawing room, TV lounge. "
      "First floor: 2 bedrooms with attached baths and a small lounge.")
T3 = ("1 Kanal plot 50x90 ft. Double storey, classic style. Ground floor for parents: 2 bedrooms with attached baths, "
      "drawing room, kitchen, prayer room. First floor as a separate portion for my son's family: 2 bedrooms with "
      "attached baths, lounge, its own small kitchen.")


def test_attached_baths_summed_across_sections():
    assert parse_brief(T1)["attached_baths"] == 3
    assert parse_brief("Ground floor: master bedroom 14x16 with attached bath. First floor: 3 bedrooms with attached baths.")["attached_baths"] == 4
    assert not parse_brief("3 bedrooms, 2 bathrooms, kitchen").get("attached_baths")


def test_separate_portion_keeps_whole_house():
    r = parse_brief(T3)
    assert r.get("portion") is None and r.get("separate_portion") == {"level": 1}
    assert r["beds_per_level"] == {"0": 2, "1": 2}


def test_upper_portion_only_still_detected():
    assert parse_brief("Design only the first floor portion: 3 bedrooms, lounge, kitchen. Plot 35x65.")["portion"]["kind"] == "upper"
