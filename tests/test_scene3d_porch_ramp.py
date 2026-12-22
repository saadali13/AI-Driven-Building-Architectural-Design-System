"""3D: the car porch sits below the house floor and the driveway ramps up to it from the gate."""
import json, os
import pytest
from generation.scene3d import build_scene

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "t1_layout_25x45.json")


@pytest.mark.skipif(not os.path.exists(FIX), reason="layout fixture missing")
def test_porch_and_ramp_levels():
    sc = build_scene(json.load(open(FIX)))
    house_z = min(f["z"] for f in sc["floors"] if f["level"] == 0 and f["room"] != "CAR PORCH")
    porch_z = [f["z"] for f in sc["floors"] if f["room"] == "CAR PORCH"][0]
    assert 0 < porch_z < house_z <= porch_z + 0.5 + 1e-6
    ramp = [s for s in sc["site"] if s["kind"] == "ramp"]
    assert ramp and ramp[0]["z1"] == porch_z and ramp[0]["y0"] == 0.0        # starts at the gate line
    assert all(c["z0"] == porch_z for c in sc["columns"])
    assert sc["porch_base"] and sc["porch_base"][0]["h"] == porch_z
    assert all(f["z"] == porch_z for f in sc["furniture"] if "car" in str(f["type"]).lower())
