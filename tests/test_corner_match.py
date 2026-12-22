"""The front elevation, the side elevation of a corner plot and the 3D views must show the same house:
roof blocks, water tank, railings, tiled eaves, porch columns and the link road (no AI calls)."""
from generation import plan_elevation as PE
from generation.massing_render import build_massing


def _layout(corner=False, style="spanish_revival_villa"):
    lay = {
        "plot_width_ft": 40.0, "plot_length_ft": 60.0, "storeys": 2, "style": style, "authority": "LDA",
        "floors": [
            {"level": 0, "label": "GROUND FLOOR", "rooms": [
                {"id": "p", "name": "CAR PORCH", "category": "porch", "x_ft": 0, "y_ft": 10, "w_ft": 15, "l_ft": 18},
                {"id": "d", "name": "DRAWING ROOM", "category": "drawing", "x_ft": 15, "y_ft": 10, "w_ft": 20, "l_ft": 18},
                {"id": "l", "name": "LOUNGE", "category": "lounge", "x_ft": 0, "y_ft": 28, "w_ft": 27, "l_ft": 16},
                {"id": "s0", "name": "STAIRWELL", "category": "stair", "x_ft": 27, "y_ft": 28, "w_ft": 8, "l_ft": 16}],
             "windows": [{"id": "W0", "room_id": "d", "orient": "h", "coord": 10, "s": 20, "e": 25, "into": 1},
                         {"id": "W0s", "room_id": "d", "orient": "v", "coord": 35, "s": 15, "e": 19, "into": -1}],
             "doors": []},
            {"level": 1, "label": "FIRST FLOOR", "rooms": [
                {"id": "b", "name": "BALCONY", "category": "outdoor", "x_ft": 0, "y_ft": 10, "w_ft": 35, "l_ft": 4.5},
                {"id": "bd", "name": "BEDROOM 3", "category": "bedroom", "x_ft": 0, "y_ft": 14.5, "w_ft": 27, "l_ft": 29.5},
                {"id": "s1", "name": "STAIRWELL", "category": "stair", "x_ft": 27, "y_ft": 14.5, "w_ft": 8, "l_ft": 29.5}],
             "windows": [{"id": "W1", "room_id": "bd", "orient": "h", "coord": 14.5, "s": 6, "e": 11, "into": 1}],
             "doors": []},
            {"level": 2, "label": "ROOF", "roof": True, "rooms": [
                {"id": "m", "name": "STAIR MUMTY", "category": "stair", "x_ft": 27, "y_ft": 28, "w_ft": 8, "l_ft": 16},
                {"id": "sq", "name": "SERVANT QUARTER", "category": "bedroom", "x_ft": 8, "y_ft": 30, "w_ft": 10, "l_ft": 11},
                {"id": "rt", "name": "ROOF TERRACE", "category": "outdoor", "x_ft": 0, "y_ft": 14.5, "w_ft": 27, "l_ft": 15}],
             "windows": [{"id": "W2", "room_id": "sq", "orient": "h", "coord": 30, "s": 11, "e": 15, "into": 1}],
             "doors": []},
        ],
    }
    if corner:
        lay["site_context"] = {"corner": True, "corner_road": "right",
                               "roads": [{"side": "front", "kind": "main", "width_ft": 40.0},
                                         {"side": "right", "kind": "link", "width_ft": 30.0}]}
    return lay


def test_roof_blocks_of_the_elevation_are_in_the_3d():
    m = build_massing(_layout())
    blocks = [s for s in m["solids"] if s["role"] == "mumty"]
    assert any(s.get("roof_block") and s["x0"] == 8 and s["x1"] == 18 for s in blocks)   # servant quarter
    assert any(not s.get("roof_block") and s["x0"] == 27 for s in blocks)               # stair mumty
    sq = next(s for s in blocks if s.get("roof_block"))
    assert any(o["kind"] == "window" and o["face"] == "front" for o in sq["open"])        # its plan window
    fv = PE.build_front_view(_layout())
    roof_faces = [f for f in fv["faces"] if f["roof_block"]]
    assert {round(f["x0"]) for f in roof_faces} >= {8, 27}


def test_one_tank_position_for_elevation_and_3d():
    lay = _layout()
    m = build_massing(lay)
    tk = next(s for s in m["solids"] if s["role"] == "tank")
    assert tk["stand"] is True                       # tiled (hip) mumty: tank on a stand beside it
    assert tk["x1"] <= 27 or tk["x0"] >= 35          # not on the tiled roof
    e = PE._tank_from_massing(lay, None)
    assert (e["x0"], e["x1"], e["stand"]) == (tk["x0"], tk["x1"], True)
    assert abs(e["dz0"] - (tk["z0"] - m["top"])) < 1e-6


def test_railing_tiles_and_columns_follow_the_recipe():
    sp = build_massing(_layout())                    # Spanish revival: iron railing, tiled roof, round columns
    roles = {s["role"] for s in sp["solids"]}
    assert "bar_rail" in roles and "tile_eave" in roles and sp["tiled_roof"] and sp["arched"]
    assert all(s.get("round") for s in sp["solids"] if s["role"] == "column")
    md = build_massing(_layout(style="modern_box_frame"))   # modern: glass railing, flat roof, tank on the mumty
    roles = {s["role"] for s in md["solids"]}
    assert "rail" in roles and "tile_eave" not in roles and not md["tiled_roof"]
    assert next(s for s in md["solids"] if s["role"] == "tank")["stand"] is False


def test_side_elevation_only_for_a_corner_plot(tmp_path):
    lay = _layout()
    assert PE.render_side_elevation(lay, str(tmp_path / "s.png"), "spanish_revival_villa", _spec()) is None
    lay = _layout(corner=True)
    out = PE.render_side_elevation(lay, str(tmp_path / "s.png"), "spanish_revival_villa", _spec(), dpi=40)
    assert out is not None and (tmp_path / "s.png").exists()
    assert out["plot_width"] == 60.0                 # seen along the plot length
    # the drawing room's window on the right wall is now a street-facing opening of the side view
    assert any(o["id"] == "W0s" for o in out["openings"])


def test_rotation_keeps_rooms_inside_the_plot():
    for side in ("left", "right"):
        rot = PE.rotate_layout_to_side(_layout(corner=True), side)
        for fl in rot["floors"]:
            for r in fl["rooms"]:
                assert -1e-6 <= r["x_ft"] and r["x_ft"] + r["w_ft"] <= 60.0 + 1e-6
                assert -1e-6 <= r["y_ft"] and r["y_ft"] + r["l_ft"] <= 40.0 + 1e-6


def test_link_road_side():
    from generation.render3d import _link_side
    assert _link_side(_layout()) is None
    assert _link_side(_layout(corner=True)) == "right"


def _spec():
    from generation.front_compose import compose
    return compose(_layout(), "spanish_revival_villa", None, None)
