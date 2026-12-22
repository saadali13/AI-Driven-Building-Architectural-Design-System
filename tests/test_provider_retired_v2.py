import os
import time
import pytest

from store import accounts, community as C, settings
from store.db import connect


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    settings.invalidate()
    yield


def test_provider_role_retired_everywhere_but_existing_can_login():
    assert "provider" not in accounts.SELF_SERVICE_ROLES
    assert "provider" not in C.KINDS

    # Self-service signup refuses 'provider' (falls back or raises AuthError)
    with pytest.raises(accounts.AuthError):
        accounts.register("new_prov@example.com", "longpassword1", "New Prov", "provider")

    # Existing provider account can still log in without crashing
    reg = accounts.register("legacy_prov@example.com", "longpassword1", "Legacy Prov", "homeowner")
    with connect() as con:
        con.execute("UPDATE users SET role='provider' WHERE id=?", (reg["id"],))
        u = dict(con.execute("SELECT * FROM users WHERE id=?", (reg["id"],)).fetchone())
    res = accounts.login("legacy_prov@example.com", "longpassword1")
    assert res["token"] and res["user"]["role"] == "provider"

    # Provider cannot apply for verification
    st_v, _, _ = C.handle_user("POST", "/api/verification/apply", {}, {"fields": {}}, u)
    assert st_v == 403

    # Provider-only categories & listings are hidden from public marketplace
    st_cat, cat_body, _ = C.handle_user("GET", "/api/marketplace/categories", {}, {}, None)
    assert st_cat == 200
    cat_ids = {c["id"] for c in cat_body["items"]}
    assert cat_ids == {"architects", "contractors"}

    with connect() as con:
        con.execute(
            "INSERT INTO verifications (id, user_id, kind, status, fields, valid_until, decided_at, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (C._id("vr"), u["id"], "provider", "approved", "{}", time.time() + 86400, time.time(), time.time(), time.time()),
        )
        con.execute(
            "INSERT INTO mk_listings (id, owner_id, category_id, title, city, description, status, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,'live',?,?)",
            (C._id("ls"), u["id"], "materials", "Legacy Material Supply", "Lahore", "Bricks", time.time(), time.time()),
        )
    st_ls, ls_body, _ = C.handle_user("GET", "/api/marketplace/listings", {}, {}, None)
    assert st_ls == 200
    assert all(item["title"] != "Legacy Material Supply" for item in ls_body["items"])


def test_mk_listing_save_rejects_retired_categories():
    reg_arch = accounts.register("arch_cat@example.com", "longpassword1", "Verified Arch", "architect")
    arch = dict(reg_arch)
    with connect() as con:
        con.execute(
            "INSERT INTO verifications (id, user_id, kind, status, fields, valid_until, decided_at, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (C._id("vr"), arch["id"], "architect", "approved", "{}", time.time() + 86400, time.time(), time.time(), time.time()),
        )

    st_bad, body_bad, _ = C.handle_user(
        "POST",
        "/api/marketplace/listing/save",
        {},
        {
            "category_id": "interior_designers",
            "title": "Modern Interiors Studio",
            "description": "Full interior design services for 10 marla homes in Lahore.",
            "city": "Lahore",
        },
        arch,
    )
    assert st_bad == 422
    assert "no longer offered" in body_bad["error"].lower()
    assert body_bad["field_errors"].get("category_id")

    st_alias, _, _ = C.handle_user(
        "POST",
        "/api/marketplace/listing/save",
        {},
        {
            "category_id": "suppliers",
            "title": "Brick Suppliers",
            "description": "Quality bricks and cement for residential construction.",
            "city": "Lahore",
        },
        arch,
    )
    assert st_alias == 422

    st_ok, body_ok, _ = C.handle_user(
        "POST",
        "/api/marketplace/listing/save",
        {},
        {
            "category_id": "architects",
            "title": "Residential Architecture Studio",
            "description": "Complete residential architecture, bylaws and 3D visualisation.",
            "city": "Lahore",
        },
        arch,
    )
    assert st_ok == 200
    assert body_ok["id"]
