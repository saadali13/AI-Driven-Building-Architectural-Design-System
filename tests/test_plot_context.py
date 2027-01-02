"""Facing, corner plots and shaped plots: read from the brief, turned into plan sides and a buildable rectangle."""
from generation.plot_context import parse_plot_context, site_setbacks, plan_axes, north_angle_deg

LDA = {"front": 10.0, "rear": 7.0, "side": 5.0, "one_side": True}


def test_facing_maps_plan_sides_to_compass():
    c = parse_plot_context("10 marla 35x65 north facing house", 35, 65)
    assert c["facing"] == "north"
    assert plan_axes("north") == {"front": "north", "rear": "south", "right": "west", "left": "east"}
    assert north_angle_deg("north") == 180.0 and north_angle_deg("south") == 0.0
    assert parse_plot_context("house facing east, 5 marla", 25, 45)["facing"] == "east"
    assert parse_plot_context("main road on the west side", 25, 45)["facing"] == "west"


def test_corner_plot_two_roads_and_open_side():
    c = parse_plot_context("corner plot 40x80, roads on north and east, north facing", 40, 80)
    assert c["corner"] and c["corner_road"] == "left"          # east is on the left seen from a north road
    assert [r["kind"] for r in c["roads"]] == ["main", "link"]
    s = site_setbacks(c, 40, 80, LDA)
    assert s["setbacks"]["left"] >= 5.0
    unnamed = parse_plot_context("1 kanal corner house 50x90", 50, 90)
    assert unnamed["corner_road"] == "right" and unnamed["assumptions"]


def test_shaped_plots_get_a_rectangle_inside():
    from shapely.geometry import Polygon, box
    for brief, w, l in (("triangular plot 70x90 facing south", 70, 90),
                        ("trapezoid plot 40x70, front 40 ft and back 30 ft", 40, 70),
                        ("plot corners (0,0) (40,0) (46,70) (0,70)", 46, 70)):
        c = parse_plot_context(brief, w, l)
        poly = Polygon(c["shape"]["polygon"])
        s = site_setbacks(c, w, l, LDA)
        r = s["rect"]
        assert r and r["x1"] - r["x0"] >= 22 and r["y0"] >= 10
        assert poly.contains(box(r["x0"], r["y0"], r["x1"], r["y1"]))
    assert parse_plot_context("L-shaped plot 50x80", 50, 80)["assumptions"]


def test_the_single_word_corner_at_the_end_of_a_brief_means_a_corner_plot():
    """The brief of 2 January 2027 ended with ", corner" and the house was drawn with one road."""
    for brief in ("2 kanal house 75x120, laundry, guest toilet, corner", "10 marla house, corner, 4 bedrooms", "corner. 5 marla"):
        assert parse_plot_context(brief, 75, 120)["corner"], brief
    for brief in ("bedroom in the corner of the house", "a corner window in the lounge", "store in one corner"):
        assert not parse_plot_context(brief, 75, 120)["corner"], brief


def test_four_sides_after_the_word_plot_are_read():
    from generation.plot_context import four_sides
    assert four_sides("house on a plot with front 35 back 42 left 65 right 68, LDA Lahore") == {"front": 35.0, "rear": 42.0, "left": 65.0, "right": 68.0}
    assert four_sides("35x65 plot, leave front 15 back 12 left 12 right 12") is None
    assert four_sides("plot 35x65, setbacks front 15 back 12 left 12 right 12") is None
