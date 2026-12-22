"""The DXF export carries walls, doors, windows, stairs and furniture for every floor and opens cleanly."""
import json
import os
from collections import Counter

import pytest

ezdxf = pytest.importorskip("ezdxf")

from generation.dxf_export import export_layout_dxf

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "t1_layout_25x45.json")


def test_dxf_has_doors_windows_furniture_on_layers(tmp_path):
    with open(FIXTURE, encoding="utf-8") as f:
        layout = json.load(f)
    out = export_layout_dxf(layout, str(tmp_path / "plans.dxf"))
    doc = ezdxf.readfile(out)
    auditor = doc.audit()
    assert not auditor.errors
    layers = Counter(e.dxf.layer for e in doc.modelspace())
    for name in ("A-WALL", "A-DOOR", "A-GLAZ", "A-ANNO-TEXT"):
        assert layers[name] > 0, name
    assert layers["A-FURN"] + layers["A-FURN-CARS"] + layers["A-FURN-PLNT"] > 0
    assert any(b.name.startswith("FURN_") for b in doc.blocks)
    assert doc.header["$INSUNITS"] == 2
    titles = [e.dxf.text for e in doc.modelspace().query("TEXT[layer=='A-ANNO-TTLB']")]
    assert sum("PLAN" in t for t in titles) == len(layout.get("floors") or [])
    assert "FRONT ELEVATION" in titles and layers["A-ELEV-WALL"] > 0
