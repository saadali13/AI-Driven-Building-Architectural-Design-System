"""Front elevation DXF, plot sheets, real materials, and a 3D massing that builds nothing over the setbacks."""
import json
import os

import pytest

ezdxf = pytest.importorskip("ezdxf")

from generation.dxf_export import export_layout_dxf
from generation.massing_render import build_massing
from generation.material_colours import natural, natural_deep
from generation.style_recipes import STYLE_RECIPES

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "t1_layout_25x45.json")


@pytest.fixture(scope="module")
def layout():
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def doc(layout, tmp_path_factory):
    out = export_layout_dxf(layout, str(tmp_path_factory.mktemp("dxf") / "plans.dxf"))
    return ezdxf.readfile(out)


def test_elevation_is_a_drafted_drawing(doc):
    msp = doc.modelspace()
    assert not doc.audit().errors
    layers = {e.dxf.layer for e in msp}
    for name in ("A-ELEV-WALL", "A-ELEV-GLAZ", "A-ELEV-DOOR", "A-ELEV-RAIL", "A-ELEV-GRND", "A-ELEV-LEVL"):
        assert name in layers, name
    texts = " ".join(e.dxf.text for e in msp.query("TEXT"))
    for word in ("GROUND FLOOR FFL", "ROOF SLAB", "FINISHES AND KEYNOTES", "STREET ELEVATION WITH BOUNDARY WALL AND GATE",
                 "DOOR AND WINDOW SCHEDULE"):
        assert word in texts, word


def test_dimensions_are_real_and_read_in_feet_and_inches(doc, layout):
    dims = list(doc.modelspace().query("DIMENSION"))
    assert len(dims) > 20
    assert all("'" in d.dxf.text and '"' in d.dxf.text for d in dims)
    w = float(layout["plot_width_ft"])
    assert any(d.dxf.text.startswith(f"{int(w)}'-") for d in dims)


def test_one_plot_sheet_per_drawing(doc, layout):
    names = [n for n in doc.layout_names() if n != "Model"]
    assert len(names) == len(layout["floors"]) + 3          # floors, two elevations, schedule
    assert any("FRONT ELEVATION" in n for n in names)
    for n in names:
        lay = doc.layout(n)
        ports = [v for v in lay.query("VIEWPORT") if v.dxf.status > 1 or v.dxf.id > 1]
        assert ports, n
        assert lay.dxf.paper_width > 500                     # A2 landscape, millimetres


def test_hidden_lines_are_removed(layout):
    from generation.dxf_elevation import _collect
    items, _m, _spec, _rec = _collect(layout, street=False)
    drawn = ezdxf.new().modelspace()
    from generation.dxf_elevation import ELEV_LAYERS, draw_front_elevation
    d = drawn.doc
    for n, c, _lw, _lt in ELEV_LAYERS:
        d.layers.add(n, color=c)
    draw_front_elevation(d, drawn, layout, 0.0, False, {}, text=lambda *a: None, dim=lambda *a: None)
    from shapely.geometry import LineString, Point
    solids = [(i.y, i.opaque.buffer(-0.08)) for i in items if i.opaque is not None]
    walls = [e for e in drawn.query("LWPOLYLINE") if e.dxf.layer == "A-ELEV-WALL"]
    assert walls
    # a wall line may only run where nothing nearer covers it: test midpoints against every nearer solid
    for e in walls:
        pts = [(p[0], p[1]) for p in e.get_points()]
        for a, b in zip(pts, pts[1:]):
            mid = LineString([a, b]).interpolate(0.5, normalized=True)
            own = [y for y, g in solids if g.buffer(0.1).boundary.distance(mid) < 0.1]
            if not own:
                continue
            assert not any(y < min(own) - 0.2 and g.contains(Point(mid)) for y, g in solids)


def test_nothing_is_built_over_the_front_setback(layout):
    ground = next(f for f in layout["floors"] if int(f["level"]) == 0)
    built_y = min(float(r["y_ft"]) for r in ground["rooms"] if r["category"] not in ("outdoor", "ots", "lawn", "open"))
    m = build_massing(layout, style=layout.get("style"))
    over = [s for s in m["solids"] if s["role"] in ("slab", "terrace_floor", "rail", "bar_rail") and s["z0"] > 6.0
            and s["y1"] <= built_y - 4.1]
    assert not over, over[:2]


def test_material_colours():
    assert natural("#B45309") != "#B45309" and natural("#8C8273") == "#8C8273"
    assert natural("not a colour") == "not a colour"
    r, g, b = (int(natural("#FF00AA")[i:i + 2], 16) for i in (1, 3, 5))
    assert max(r, g, b) - min(r, g, b) <= 90
    rec = STYLE_RECIPES["spanish_revival_villa"]
    before = rec.parapet_roof.color
    assert natural_deep(rec).parapet_roof.color == natural(before) and rec.parapet_roof.color == before
