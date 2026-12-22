"""Website 1, Phase 3: parametrized 403 test per row of the Phase 3 access table,
plus positive hire/close edit-rights and full CSP checks.
"""
from __future__ import annotations

import time
import pytest

from store import accounts, admin_api, community, db, projects, settings, websec
from store.access import AccessError, require


def _iso(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings.invalidate()


def _mk_user(email: str, role: str, scopes=()):
    u = accounts.register(email, "Passw0rd!Strong1", email.split("@")[0], "homeowner" if role == "admin" else role)
    if role == "admin":
        with db.connect() as con:
            con.execute("UPDATE users SET role='admin' WHERE id=?", (u["id"],))
        u["role"] = "admin"
        u["scopes"] = list(scopes)
    return u


def _approve_pro(user_id: int, kind: str):
    now = time.time()
    with db.connect() as con:
        con.execute(
            "INSERT INTO verifications (id, user_id, kind, status, fields, submitted_at, decided_at, created_at, updated_at) "
            "VALUES (?, ?, ?, 'approved', '{}', ?, ?, ?, ?)",
            (f"ver_{user_id}", user_id, kind, now, now, now, now),
        )


def _mk_project(owner_id: int, root_id: str = "proj_p3_1"):
    with db.connect() as con:
        con.execute(
            "INSERT INTO projects (root_id, owner_id, title, brief, latest_version, created_at, updated_at, deleted) "
            "VALUES (?, ?, 'Test Villa', '10 marla lahore', 1, ?, ?, 0)",
            (root_id, owner_id, time.time(), time.time()),
        )
        con.execute(
            "INSERT OR IGNORE INTO design_ids (design_id, root_id) VALUES (?, ?)",
            (root_id, root_id),
        )
    return root_id


# --------------------------------------------------------------------------- 1. Central require() helper
def test_require_helper_401_and_403_cases(tmp_path, monkeypatch):
    _iso(tmp_path, monkeypatch)
    with pytest.raises(AccessError) as e401:
        require(None, roles="homeowner")
    assert e401.value.status == 401

    assert require(None, roles="homeowner", allow_guest=True) == "guest"

    arch = _mk_user("arch_req@example.pk", "architect")
    with pytest.raises(AccessError) as e_role:
        require(arch, roles="homeowner")
    assert e_role.value.status == 403

    with pytest.raises(AccessError) as e_ver:
        require(arch, roles="architect", verified=True)
    assert e_ver.value.status == 403 and e_ver.value.extra.get("verification_required") is True

    _approve_pro(arch["id"], "architect")
    assert require(arch, roles="architect", verified=True) == "ok"

    sup = _mk_user("adm_sup@example.pk", "admin", scopes=["support"])
    with pytest.raises(AccessError) as e_adm:
        require(sup, admin_scope="finance")
    assert e_adm.value.status == 403

    sup_adm = _mk_user("adm_super@example.pk", "admin", scopes=["super_admin"])
    assert require(sup_adm, admin_scope="super") == "super_admin"
    assert require(sup_adm, admin_scope="finance") == "super_admin"


# --------------------------------------------------------------------------- 2. Parametrized 403 test: one case per row
ACCESS_TABLE_403_CASES = [
    ("row01_verification_apply_homeowner", "community", "POST", "/api/verification/apply", {}, {"kind": "architect"}, "ho"),
    ("row02_marketplace_listing_save_homeowner", "community", "POST", "/api/marketplace/listing/save", {}, {"title": "T"}, "ho"),
    ("row03_marketplace_review_pro", "community", "POST", "/api/marketplace/review", {}, {"listing_id": "ls_p3_live", "rating": 5, "text": "good"}, "arch_ver"),
    ("row04_contractor_prices_get_homeowner", "community", "GET", "/api/contractor/prices", {}, {}, "ho"),
    ("row05_contractor_prices_save_unverified", "community", "POST", "/api/contractor/prices/save", {}, {}, "con_unv"),
    ("row06_messages_send_unverified_pro", "community", "POST", "/api/messages/send", {}, {"listing_id": "ls_p3_live", "text": "Hello client"}, "arch_unv"),
    ("row07a_shares_create_pro", "community", "POST", "/api/shares/create", {}, {"project_id": "proj_p3_row", "email": "a@b.c"}, "arch_ver"),
    ("row07b_shares_project_pro", "community", "GET", "/api/shares/project", {"project_id": "proj_p3_row"}, {}, "arch_ver"),
    ("row08_shares_with_me_unverified_pro", "community", "GET", "/api/shares/with-me", {}, {}, "arch_unv"),
    ("row09_reviews_comments_unverified_pro", "community", "GET", "/api/reviews/comments", {"project_id": "proj_p3_row"}, {}, "arch_unv"),
    ("row10_project_open_unverified_pro", "unverified_project_open", "GET", "/api/project", {"project_id": "proj_p3_row"}, {}, "arch_unv"),
    ("row11_shares_hire_pro", "community", "POST", "/api/shares/hire", {}, {"project_id": "proj_p3_row", "email": "arch_v@example.pk"}, "arch_ver"),
    ("row12_design_write_not_hired", "design_write", "POST", "/api/refine", {}, {"project_id": "proj_p3_row"}, "arch_ver"),
    ("row13_config_api_key_non_super", "require_super", "POST", "/api/config/api-key", {}, {}, "adm_support"),
    ("row14_admin_overview_non_admin", "admin", "GET", "/api/admin/overview", {}, {}, "ho"),
    ("row15_admin_complaints_non_support", "admin", "GET", "/api/admin/complaints", {}, {}, "adm_verifier"),
    ("row16_admin_verifications_non_verifier", "admin", "GET", "/api/admin/verifications", {}, {}, "adm_support"),
    ("row17_admin_settings_non_super", "admin", "POST", "/api/admin/settings", {}, {"section": "limits", "changes": {}, "reason": "test reason"}, "adm_support"),
    ("row18a_admin_rebuild_non_steward", "admin", "POST", "/api/admin/datasets/index/rebuild", {}, {"reason": "Rebuild index now"}, "adm_support"),
    ("row18b_admin_listing_decide_non_mod", "admin", "POST", "/api/admin/marketplace/listing/decide", {}, {"id": "l1", "decision": "approve", "reason": "test reason"}, "adm_finance"),
    ("row18c_admin_analytics_non_analyst", "admin", "GET", "/api/admin/analytics/overview", {}, {}, "adm_support"),
    ("row18d_admin_user_suspend_non_um", "admin", "POST", "/api/admin/user/suspend", {}, {"duration": "24h", "reason": "test reason"}, "adm_verifier"),
]


@pytest.mark.parametrize(
    "case_id,handler,method,path,query,payload,actor_key",
    ACCESS_TABLE_403_CASES,
    ids=[c[0] for c in ACCESS_TABLE_403_CASES],
)
def test_phase3_route_access_403_per_row(tmp_path, monkeypatch, case_id, handler, method, path, query, payload, actor_key):
    _iso(tmp_path, monkeypatch)
    ho = _mk_user("ho@example.pk", "homeowner")
    arch_unv = _mk_user("arch_u@example.pk", "architect")
    con_unv = _mk_user("con_u@example.pk", "contractor")
    arch_ver = _mk_user("arch_v@example.pk", "architect")
    _approve_pro(arch_ver["id"], "architect")
    adm_support = _mk_user("sup@example.pk", "admin", scopes=["support"])
    adm_verifier = _mk_user("ver@example.pk", "admin", scopes=["verifier"])
    adm_finance = _mk_user("fin@example.pk", "admin", scopes=["finance"])

    root_id = _mk_project(ho["id"], "proj_p3_row")
    now = time.time()
    with db.connect() as con:
        con.execute(
            "INSERT INTO mk_listings (id, owner_id, category_id, title, description, city, status, created_at, updated_at) "
            "VALUES ('ls_p3_live', ?, 'contractors', 'Live Contractor', 'Verified contractor services', 'Lahore', 'live', ?, ?)",
            (con_unv["id"], now, now),
        )
        con.execute(
            "INSERT INTO project_shares (id, root_id, owner_id, user_id, message, created_at, access_role) "
            "VALUES ('sh_unv', ?, ?, ?, '', ?, 'viewer')",
            (root_id, ho["id"], arch_unv["id"], now),
        )
        con.execute(
            "INSERT INTO project_shares (id, root_id, owner_id, user_id, message, created_at, access_role) "
            "VALUES ('sh_ver', ?, ?, ?, '', ?, 'viewer')",
            (root_id, ho["id"], arch_ver["id"], now),
        )

    actors = {
        "ho": ho,
        "arch_unv": arch_unv,
        "con_unv": con_unv,
        "arch_ver": arch_ver,
        "adm_support": adm_support,
        "adm_verifier": adm_verifier,
        "adm_finance": adm_finance,
    }
    actor = actors[actor_key]

    if handler == "community":
        status, _, _ = community.handle_user(method, path, query, payload, actor)
        assert status == 403, f"{case_id}: expected 403, got {status}"
    elif handler == "admin":
        p = dict(payload)
        if path == "/api/admin/user/suspend":
            p["user_id"] = ho["id"]
        status, _, _ = admin_api.handle(method, path, query, p, actor, "127.0.0.1")
        assert status == 403, f"{case_id}: expected 403, got {status}"
    elif handler == "unverified_project_open":
        assert projects.can_access(actor, root_id, require_auth=True) is False
        assert projects.is_unverified_share(actor, root_id) is True
    elif handler == "design_write":
        assert projects.can_access(actor, root_id, require_auth=True, write=False) is True
        assert projects.can_access(actor, root_id, require_auth=True, write=True) is False
    elif handler == "require_super":
        with pytest.raises(AccessError) as exc:
            require(actor, roles="admin", admin_scope="super_admin")
        assert exc.value.status == 403


# --------------------------------------------------------------------------- 3. Hire unlocks architect edit rights
def test_hire_unlocks_architect_edit_rights_and_close_revokes(tmp_path, monkeypatch):
    _iso(tmp_path, monkeypatch)
    ho = _mk_user("ho_hire@example.pk", "homeowner")
    arch_unv = _mk_user("arch_unv_h@example.pk", "architect")
    arch_ver = _mk_user("arch_ver_h@example.pk", "architect")
    con_ver = _mk_user("con_ver_h@example.pk", "contractor")
    _approve_pro(arch_ver["id"], "architect")
    _approve_pro(con_ver["id"], "contractor")

    root_id = _mk_project(ho["id"], "proj_p3_hire")

    # Cannot hire an unverified architect or a contractor (403)
    assert community.handle_user("POST", "/api/shares/hire", {}, {"project_id": root_id, "email": arch_unv["email"]}, ho)[0] == 403
    assert community.handle_user("POST", "/api/shares/hire", {}, {"project_id": root_id, "email": con_ver["email"]}, ho)[0] == 403

    # Regular share -> verified architect can read, CANNOT write
    assert community.handle_user("POST", "/api/shares/create", {}, {"project_id": root_id, "email": arch_ver["email"]}, ho)[0] == 200
    assert projects.can_access(arch_ver, root_id, require_auth=True, write=False) is True
    assert projects.can_access(arch_ver, root_id, require_auth=True, write=True) is False

    # Hire verified architect -> unlocks write=True
    st_h, body_h, _ = community.handle_user(
        "POST", "/api/shares/hire", {}, {"project_id": root_id, "email": arch_ver["email"], "message": "Please revise"}, ho
    )
    assert st_h == 200 and body_h["access_role"] == "hired_architect" and body_h["read_only"] is False
    assert projects.can_access(arch_ver, root_id, require_auth=True, write=True) is True

    # Close hire -> edit rights revoked (write=False)
    st_c, _, _ = community.handle_user(
        "POST", "/api/shares/close", {}, {"project_id": root_id, "user_id": arch_ver["id"]}, ho
    )
    assert st_c == 200
    assert projects.can_access(arch_ver, root_id, require_auth=True, write=True) is False


# --------------------------------------------------------------------------- 4. Full CSP policy
def test_full_csp_policy(monkeypatch):
    monkeypatch.delenv("ARCHAI_CSP_EXTRA", raising=False)
    csp = websec.content_security_policy()
    for directive in (
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "font-src 'self'",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "object-src 'none'",
        "base-uri 'self'",
    ):
        assert directive in csp
    assert "lh3.googleusercontent.com" not in csp

    monkeypatch.setenv("ARCHAI_CSP_EXTRA", "https://sandbox.getsafepay.com")
    csp2 = websec.content_security_policy()
    assert "connect-src 'self' https://sandbox.getsafepay.com" in csp2
