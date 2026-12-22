"""Profile / password (store) and the guided-form room check + quick cost calculator (generation/quick_tools.py)."""
import sys
import types

import pytest


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import os
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, community, settings
    settings.invalidate()
    accounts.register("p@example.com", "longpassword", "Pervez", "homeowner")
    sess = accounts.login("p@example.com", "longpassword")
    yield accounts, community, accounts.user_for_token(sess["token"]), sess["token"]


def test_profile_and_password(env):
    accounts, C, user, tok = env
    st, prof, _ = C.handle_user("GET", "/api/me/profile", {}, {}, user)
    assert st == 200 and prof["name"] == "Pervez" and "pw_hash" not in prof and prof["verified"] is None
    assert C.handle_user("POST", "/api/me/profile", {}, {"name": "x"}, user)[0] == 422
    st, prof, _ = C.handle_user("POST", "/api/me/profile", {}, {"name": "Pervez Akhtar"}, user)
    assert st == 200 and prof["name"] == "Pervez Akhtar"
    st, body, _ = C.handle_user("POST", "/api/me/password", {}, {"current_password": "wrong", "new_password": "newlongpassword"}, user)
    assert st == 422 and "current_password" in body["field_errors"]
    st, body, _ = C.handle_user("POST", "/api/me/password", {}, {"current_password": "longpassword", "new_password": "short"}, user)
    assert st == 422
    st, body, _ = C.handle_user("POST", "/api/me/password", {}, {"current_password": "longpassword",
                                                                 "new_password": "newlongpassword"}, user)
    assert st == 200 and body["token"] and accounts.user_for_token(tok) is None          # old session ended
    assert accounts.user_for_token(body["token"])["email"] == "p@example.com"
    with pytest.raises(accounts.AuthError):
        accounts.login("p@example.com", "longpassword")
    assert C.handle_user("GET", "/api/me/profile", {}, {}, None)[0] == 401


def _stub_engines(monkeypatch, conflicts, extra=None):
    hr = types.ModuleType("generation.rag.hybrid_rag")
    hr.get_bylaw_context = lambda *a, **k: types.SimpleNamespace(authority="CDA")
    fe = types.ModuleType("generation.feasibility_engine")

    class FE:
        @staticmethod
        def evaluate(**k):
            return dict({"is_feasible": not conflicts, "conflicts": conflicts, "options": [],
                         "max_ground_coverage_sqft": 840.0, "plot_area_sqft": 1125.0}, **(extra or {}))
    fe.FeasibilityEngine = FE
    monkeypatch.setitem(sys.modules, "generation.rag.hybrid_rag", hr)
    monkeypatch.setitem(sys.modules, "generation.feasibility_engine", fe)


def test_room_check_blocks_only_bedroom_density(monkeypatch):
    from generation import quick_tools as Q
    _stub_engines(monkeypatch, ["Bedroom Count Impossible: Brief requests 6 bedrooms which exceeds maximum density (5 bedrooms)",
                                "Front buildable width (7.0 ft after 18.0 ft car porch) cannot accommodate Entry Lobby"])
    r = Q.brief_check({"plot_width_ft": 25, "plot_length_ft": 45, "storeys": 2, "bedrooms": 6, "cars": 1,
                       "rooms": ["drawing_room", "kitchen"]})
    assert r["feasible"] is False and r["limits"] == {"max_bedrooms": 5}
    assert len(r["blocking"]) == 1 and r["blocking"][0]["topic"] == "bedrooms"
    assert len(r["warnings"]) == 1 and r["warning_note"]
    assert "6 bedrooms" in r["brief_used"] and "drawing room" in r["brief_used"]
    _stub_engines(monkeypatch, ["Ground Floor Coverage Deficit: requires 1008 sq ft"])
    r = Q.brief_check({"plot_width_ft": 25, "plot_length_ft": 45, "storeys": 2, "bedrooms": 3})
    assert r["feasible"] is True and r["warnings"]                      # warning only, never a block
    with pytest.raises(Q.FormError) as e:
        Q.brief_check({"plot_width_ft": 5, "rooms": ["helipad"]})
    assert {"plot_width_ft", "plot_length_ft", "rooms"} <= set(e.value.field_errors)


def test_quick_cost_labels_estimate_and_factors(monkeypatch):
    from generation import quick_tools as Q
    _stub_engines(monkeypatch, [])
    cde = types.ModuleType("generation.cost_data_engine")

    class Eng:
        def estimate_cost(self, area, fl, b, ba, city, tier):
            return {"totals": {"grand_total_pkr": int(area * 7000), "cost_per_sqft_pkr": 7000},
                    "line_items": [{"name": "Bricks", "source_factor_id": "qf_010", "source_cost_id": "cost_041"}],
                    "parameters": {"city": city}, "benchmarks": {}}
    cde.CostDataEngine = types.SimpleNamespace(get_instance=lambda: Eng())
    monkeypatch.setitem(sys.modules, "generation.cost_data_engine", cde)
    monkeypatch.setattr(Q, "_factor_status", lambda: {"qf_010": "needs_engineer_review"})
    r = Q.quick_cost({"plot_width_ft": 25, "plot_length_ft": 45, "storeys": 2, "city": "Islamabad"})
    assert r["covered_area_sqft"] == 1680 and r["covered_area_source"].startswith("estimated")
    assert r["line_items"][0]["factor_label"] == "engineering factor, needs review" and r["method"] == "area_based_estimate"
    r = Q.quick_cost({"covered_area_sqft": 2000, "storeys": 2, "tier": "premium"})
    assert r["covered_area_source"] == "you entered it" and r["totals"]["grand_total_pkr"] == 14_000_000
    with pytest.raises(Q.FormError):
        Q.quick_cost({"storeys": 2, "tier": "gold"})
