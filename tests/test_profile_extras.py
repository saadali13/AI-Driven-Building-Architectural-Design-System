"""Profile phone / city / bio: saved, validated, partial updates keep the rest; features on by default."""
import pytest


@pytest.fixture()
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, community
    user = accounts.register("pro@example.pk", "Passw0rd!long", "Ali Khan", "architect")
    return accounts, community, user


def test_save_and_read_extras(fresh):
    _, community, u = fresh
    st, body, _ = community.handle_user("POST", "/api/me/profile", {},
                                        {"name": "Ali Khan", "phone": "0300 1234567", "city": "Lahore",
                                         "bio": "Residential architect.\nLahore and Islamabad."}, u)
    assert st == 200 and body["phone"] == "0300 1234567" and body["city"] == "Lahore"
    st, body, _ = community.handle_user("GET", "/api/me/profile", {}, {}, u)
    assert body["bio"] == "Residential architect.\nLahore and Islamabad."


def test_partial_update_keeps_other_fields(fresh):
    _, community, u = fresh
    community.handle_user("POST", "/api/me/profile", {}, {"name": "Ali Khan", "city": "Karachi"}, u)
    st, body, _ = community.handle_user("POST", "/api/me/profile", {}, {"name": "Ali K."}, u)
    assert st == 200 and body["name"] == "Ali K." and body["city"] == "Karachi"


@pytest.mark.parametrize("field,value", [("phone", "call me<script>"), ("phone", "12"), ("city", "x" * 61),
                                         ("bio", "y" * 501), ("name", "A")])
def test_rejects_bad_values(fresh, field, value):
    _, community, u = fresh
    payload = {"name": "Ali Khan", field: value}
    st, body, _ = community.handle_user("POST", "/api/me/profile", {}, payload, u)
    assert st == 422 and field in body["field_errors"]


def test_control_characters_are_stripped(fresh):
    _, community, u = fresh
    st, body, _ = community.handle_user("POST", "/api/me/profile", {}, {"name": "Ali\x00 Khan", "city": "Lah\x07ore"}, u)
    assert st == 200 and body["name"] == "Ali Khan" and body["city"] == "Lahore"


def test_built_features_on_by_default(fresh):
    from store import settings
    assert settings.get("feature_marketplace") and settings.get("feature_messaging") and settings.get("feature_verification")
