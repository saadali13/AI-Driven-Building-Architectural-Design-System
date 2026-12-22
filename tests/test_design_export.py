"""Server-side exports of a saved design: vector plans (SVG) and the 3D model (OBJ + MTL)."""
import json
import os
import zipfile

from generation import design_export as dx
from generation.scene3d import build_scene

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "t1_layout_25x45.json")


def _layout():
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


def test_obj_has_walls_glass_and_slabs(tmp_path):
    lay = _layout()
    obj, mtl = dx.build_obj(build_scene(lay), "house")
    assert "mtllib house.mtl" in obj
    for mat in ("wall", "slab", "glass"):
        assert f"usemtl {mat}" in obj and f"newmtl {mat}" in mtl
    assert obj.count("\nv ") > 100
    z = dx.export_obj_zip(build_scene(lay), str(tmp_path / "m.zip"), "house", with_blender_script=True)
    names = zipfile.ZipFile(z).namelist()
    assert {"house.obj", "house.mtl", "make_blend.py"} <= set(names)


def test_svg_has_every_floor(tmp_path):
    lay = _layout()
    out = dx.export_svg(lay, str(tmp_path / "p.svg"))
    txt = open(out, encoding="utf-8").read()
    assert txt.startswith("<?xml") and "<svg" in txt
    assert os.path.getsize(out) > 20000
