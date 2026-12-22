"""Commercial buildings (generation/commercial.py): shops + offices plaza, school, restaurant."""
import pytest

from generation import commercial as cm


@pytest.mark.parametrize("brief,expected", [
    ("commercial plaza with shops and offices on 1 kanal", "plaza"),
    ("office building G+3 in Blue Area", "plaza"),
    ("school building on 2 kanal plot", "school"),
    ("montessori and primary school 1 kanal", "school"),
    ("restaurant on 10 marla commercial plot", "restaurant"),
    ("cafe with rooftop seating", "restaurant"),
    ("10 marla house 2 storey 4 bedrooms", None),
    ("house with a shop in front, 3 bedrooms", None),
    ("10 marla house near a school in DHA, 4 bedrooms", None),
])
def test_detect(brief, expected):
    assert cm.detect(brief) == expected


def test_storeys_from_brief():
    assert cm.storeys_from("plaza ground plus 3", "plaza") == 4
    assert cm.storeys_from("G+2 plaza", "plaza") == 3
    assert cm.storeys_from("double storey restaurant", "restaurant") == 2
    assert cm.storeys_from("school", "school") == 2


@pytest.mark.parametrize("brief,w,l", [
    ("commercial plaza with shops and offices on 1 kanal 50x90, ground plus 3, Lahore", 50, 90),
    ("school building on 2 kanal plot 90x100, 2 storey, Islamabad", 90, 100),
    ("restaurant on 10 marla commercial plot 35x65, 2 floors, DHA Lahore", 35, 65),
    ("plaza 5 marla 25x50 G+2", 25, 50),
])
def test_layouts_pass_every_check(brief, w, l):
    r = cm.solve(brief, w, l)
    assert r["success"], r.get("problems")
    assert r["validation"]["errors"] == []
    for f in r["floors"]:
        names = [x["name"] for x in f["rooms"] if x.get("category") not in ("outdoor", "ots")]
        dup = {n for n in names if names.count(n) > 1 and n not in ("ROOF TERRACE", "ROOFTOP DINING", "STORE")}
        assert not dup, f"repeated room names on {f.get('label')}: {dup}"
    # the stair is in the same place on every floor, with the mumty on the roof
    stairs = [(round(x["x_ft"], 1), round(x["y_ft"], 1)) for f in r["floors"] for x in f["rooms"]
              if x.get("type") in ("stair", "mumty")]
    assert len(set(stairs)) == 1 and len(stairs) == len(r["floors"])
    assert all(q["met"] for q in r["requirements_report"]), r["requirements_report"]


def test_each_typology_has_its_rooms():
    plaza = cm.solve("plaza G+2 on 1 kanal", 50, 90)
    gf = [x["type"] for x in plaza["floors"][0]["rooms"]]
    ff = [x["type"] for x in plaza["floors"][1]["rooms"]]
    assert gf.count("shop") >= 3 and "lobby" in gf and ff.count("office_space") >= 3
    assert "store" in gf and any(x["name"] == "LIFT" for x in plaza["floors"][0]["rooms"])     # G+2 gets a lift
    school = cm.solve("school 2 storey", 90, 100)
    t = [x["type"] for f in school["floors"] for x in f["rooms"]]
    assert t.count("classroom") >= 6 and "principal" in t and "library" in t and "playground" in t
    rest = cm.solve("restaurant 2 floors", 35, 65)
    t = [x["type"] for f in rest["floors"] for x in f["rooms"]]
    assert "dining_hall" in t and "commercial_kitchen" in t and "family_hall" in t
    assert any(x["name"] == "ROOFTOP DINING" for x in rest["floors"][-1]["rooms"])


def test_furniture_for_drawings():
    r = cm.solve("school 2 storey", 90, 100)
    types = [i["type"] for i in r["floors"][0]["furniture"]]
    assert types.count("study_desk") >= 20 and r["floors"][0]["furniture_source"] == "room_furnisher"


def test_too_small_plot_is_explained():
    r = cm.solve("plaza", 18, 30)
    assert not r["success"] and "buildable area" in r["problems"][0]


def test_engineering_defaults_are_marked():
    r = cm.solve("restaurant 2 floors", 35, 65)
    assert any("engineering defaults" in a for a in r["assumptions"])
