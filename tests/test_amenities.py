"""Basement, lift, swimming pool, no-lawn and the drawing-lounge door (generation.amenities, no AI)."""
from __future__ import annotations

from generation import amenities as am
from generation import program_solver as ps


def test_reading_the_brief():
    w = am.wants("1 kanal house with basement, home theatre, lift and a swimming pool, prayer room, gym")
    assert {"basement", "lift", "pool", "cinema", "gym"} <= w
    assert "pool" not in am.wants("5 marla house, no swimming pool")
    assert am.no_front_lawn("10 marla house, no front lawn, only setback")
    assert not am.no_front_lawn("10 marla house with a front lawn")
    assert am.wants_drawing_lounge_door("a door between the drawing room and the TV lounge")
    assert not am.wants_drawing_lounge_door("drawing room near the entrance, separate TV lounge")


def test_luxury_house_gets_basement_lift_and_pool():
    b = ("1 kanal house 50x90, 2 storey, 5 bedrooms, drawing room, lounge, kitchen, car porch for 2 cars, "
         "basement with home theatre, lift, swimming pool")
    r = ps.solve(b, 50, 90, None, "LDA", explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    names = {x["name"] for f in r["floors"] for x in f["rooms"]}
    assert "SWIMMING POOL" in names and "LIFT" in names
    lifts = [(x["x_ft"], x["y_ft"]) for f in r["floors"] for x in f["rooms"] if x["name"] == "LIFT"]
    assert len(set(lifts)) == 1                                   # one shaft, same place on every floor
    bf = r["basement_floor"]
    bnames = {x["name"] for x in bf["rooms"]}
    assert {"STAIRWELL", "LIFT", "HOME THEATRE", "BASEMENT LOBBY"} <= bnames
    assert not bf["windows"] and bf["doors"]
    rep = {x["asked"]: x["status"] for x in r["requirements_report"] if x.get("asked") in
           ("basement", "swimming pool", "lift / elevator")}
    assert set(rep.values()) == {"MET"}


def test_no_front_lawn_means_paved_setback_and_setbacks_kept():
    b = "10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, kitchen, car porch, front setback 10 ft, rear setback 8 ft, no front lawn"
    r = ps.solve(b, 35, 65, None, "LDA", explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    m = r["site_plan"]["measured"]
    assert m["front"] >= 10.0 - 1e-6 and m["rear"] >= 8.0 - 1e-6
    gf = r["floors"][0]["rooms"]
    assert not any(x["name"] == "FRONT LAWN" for x in gf)
    assert any(x["name"] == "FRONT SETBACK (PAVED)" for x in gf)
    assert not any(x.get("asked") == "A front lawn" for x in r["requirements_report"])


def test_drawing_room_gets_a_door_to_the_lounge_when_asked():
    b = "1 kanal house 50x90, 2 storey, 5 bedrooms, drawing room, kitchen, car porch, door between drawing room and tv lounge"
    r = ps.solve(b, 50, 90, None, "LDA", explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    doors = [(d["room_id"], d.get("from_id")) for d in r["floors"][0]["doors"]]
    dr = next(x["id"] for x in r["floors"][0]["rooms"] if x.get("type") == "drawing")
    lo = next(x["id"] for x in r["floors"][0]["rooms"] if x.get("type") == "lounge")
    assert (dr, lo) in doors or (lo, dr) in doors


def test_basement_with_bedrooms_has_suites():
    b = ("1 kanal house 50x90, 2 storey, 5 bedrooms, drawing room, lounge, kitchen, car porch for 2 cars, "
         "basement with 2 bedrooms and home theatre")
    r = ps.solve(b, 50, 90, None, "LDA", explore_alternatives=False)
    assert r.get("success"), r.get("problems")
    rooms = r["basement_floor"]["rooms"]
    beds = [x for x in rooms if x["type"] == "bedroom"]
    assert len(beds) == 2 and all(min(x["w_ft"], x["l_ft"]) >= 10.0 for x in beds)
    assert sum(1 for x in rooms if x["type"] == "bath") >= 2


def test_lift_on_a_10_marla_house():
    r = ps.solve("10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, kitchen, car porch, lift", 35, 65, None,
                 "LDA", explore_alternatives=False)
    assert r.get("success")
    lifts = {(x["x_ft"], x["y_ft"]) for f in r["floors"] for x in f["rooms"] if x["name"] == "LIFT"}
    assert len(lifts) == 1 and sum(1 for f in r["floors"] for x in f["rooms"] if x["name"] == "LIFT") >= 2


def test_powder_room_on_the_ground_floor_of_5_marla():
    r = ps.solve("5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, car porch, powder room", 25, 45, None, "LDA",
                 explore_alternatives=False)
    assert r.get("success")
    assert any("POWDER" in x["name"] for x in r["floors"][0]["rooms"])


def test_basement_is_in_the_total_cost_and_market_sources_are_named():
    from generation import design_cost as dc
    b = "1 kanal house 50x90, 2 storey, 5 bedrooms, drawing room, kitchen, car porch for 2 cars, basement"
    r = ps.solve(b, 50, 90, None, "LDA", explore_alternatives=False)
    assert r.get("success")
    e = dc.estimate(r)
    s = e["summary"]
    assert s["basement_sqft"] > 0 and s["basement_pkr"] > 0
    assert any(x["group"] == "Basement" and x["amount_pkr"] for x in e["boq"])
    no_bs = dict(r)
    no_bs.pop("basement_floor")
    assert s["grand_total_pkr"] > dc.estimate(no_bs)["summary"]["grand_total_pkr"]
    srcs = e["cross_check"]["sources"]
    assert len(srcs) >= 3 and all(x["source"] and x["total_pkr"] > 0 and "sq ft x PKR" in x["formula"] for x in srcs)
