"""Templates are finished designs: the card shows the built drawings, and "Use this design" copies it into the
user's projects (no AI call, nothing under output/ is deleted)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from store import accounts, projects, template_designs as TD

DID = "archi_25x45_modern_con_abc123"


def _fake_design(out: Path) -> dict:
    d = out / DID
    d.mkdir(parents=True)
    (d / "layout_geometry.json").write_text(json.dumps({"project_id": DID, "storeys": 2, "floors": [
        {"rooms": [{"name": "BED 1", "category": "bedroom"}, {"name": "BED 2", "category": "bedroom"},
                   {"name": "SERVANT", "category": "bedroom"}]}]}), encoding="utf-8")
    for name in ("front_elevation_2d.png", "3d_view_front_right.png", "ground_floor_plan_2d.png"):
        (d / f"{DID}_{name}").write_bytes(b"\x89PNG\r\n")
    url = f"/output/web_generated/{DID}/{DID}_"
    return {"success": True, "status": "PASS", "project_id": DID, "style": "Modern Contemporary",
            "images": {"elevation": url + "front_elevation_2d.png", "view3d_front_right": url + "3d_view_front_right.png",
                       "ground": url + "ground_floor_plan_2d.png"},
            "design_cost": {"summary": {"grand_total_pkr": 9000000, "covered_sqft": 1800}},
            "template_note": "Built as: 3 bedrooms instead of 4"}


@pytest.fixture()
def env(monkeypatch):
    inst = tempfile.mkdtemp(prefix="test_tpl_inst_")
    out = Path(tempfile.mkdtemp(prefix="test_tpl_out_"))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", inst)
    monkeypatch.setenv("ARCHAI_OUTPUT_DIR", str(out))
    TD._PUBLIC["at"] = 0.0
    design = _fake_design(out)
    yield out, design


def test_not_built_template_has_no_card_data(env):
    assert TD.built_info("tpl_none") is None


def test_built_info_reads_the_design(env):
    out, design = env
    TD.save_design("tpl_a", design)
    info = TD.built_info("tpl_a")
    assert info["design_id"] == DID and info["status"] == "PASS"
    assert [p["key"] for p in info["previews"]][:2] == ["elevation", "view3d_front_right"]
    assert info["total_cost_pkr"] == 9000000 and info["covered_sqft"] == 1800
    assert info["storeys"] == 2 and info["bedrooms"] == 2          # the servant room is not a bedroom
    assert info["style"] == "Modern Contemporary" and "3 bedrooms" in info["note"]


def test_built_template_drawings_are_public(env):
    out, design = env
    assert DID not in TD.public_design_ids()
    TD.save_design("tpl_a", design)                 # saving clears the 30 s cache
    assert DID in TD.public_design_ids()


def test_use_template_needs_login(env):
    out, design = env
    TD.save_design("tpl_a", design)
    with pytest.raises(TD.TemplateError) as e:
        TD.use_template("tpl_a", None)
    assert e.value.status == 401


def test_use_template_not_built(env):
    u = accounts.register("tpl0@home.pk", "DemoPass123!", name="Tpl User", role="homeowner")
    with pytest.raises(TD.TemplateError) as e:
        TD.use_template("tpl_missing", u)
    assert e.value.status == 409


def test_use_template_copies_design_into_user_projects(env):
    out, design = env
    TD.save_design("tpl_a", design)
    u = accounts.register("tpl1@home.pk", "DemoPass123!", name="Tpl User", role="homeowner")
    r = TD.use_template("tpl_a", u, title="5 Marla Modern")
    new = r["project_id"]
    assert r["success"] and new != DID and r["version"] == 1
    # the template's own folder is untouched and the copy has renamed files
    assert (out / DID / f"{DID}_front_elevation_2d.png").exists()
    assert (out / new / f"{new}_front_elevation_2d.png").exists()
    assert json.loads((out / new / "layout_geometry.json").read_text(encoding="utf-8"))["project_id"] == new
    mine = [p for p in projects.list_projects(owner_id=int(u["id"]))]
    assert any(new in json.dumps(p, default=str) for p in mine)
    # a second use makes a second, separate project
    r2 = TD.use_template("tpl_a", u)
    assert r2["project_id"] != new
