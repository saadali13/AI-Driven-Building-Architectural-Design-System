"""Administrator API (store/admin_api.py): scopes, guards, two-person rule, audit log, settings enforcement.
Instance db in tmp_path; nothing under output/ or data/."""
import json

import pytest


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, admin_api, settings
    settings.invalidate()
    a1 = accounts.create_admin("boss@example.com", "verylongpassword1")
    a2 = accounts.create_admin("second@example.com", "verylongpassword2")
    u = accounts.register("user@example.com", "longpassword", "User")
    yield accounts, admin_api, settings, a1, a2, u
    settings.invalidate()


def call(api, user, method, sub, payload=None, **query):
    from store import accounts
    fresh = accounts.user_for_token(accounts.login(user["_email"], user["_pw"])["token"]) if "_pw" in user else user
    return api.handle(method, "/api/admin/" + sub, {k: str(v) for k, v in query.items()}, payload or {}, fresh, "1.2.3.4")


def as_user(accounts, email, pw):
    s = accounts.login(email, pw)
    return accounts.user_for_token(s["token"])


R = {"reason": "testing the admin api"}


def test_cli_admin_is_super_admin_and_me_has_scopes(env):
    accounts, api, *_ = env
    me = as_user(accounts, "boss@example.com", "verylongpassword1")
    assert me["role"] == "admin" and me["scopes"] == ["super_admin"]
    plain = as_user(accounts, "user@example.com", "longpassword")
    assert "scopes" not in plain


def test_non_admin_and_anonymous_are_refused(env):
    accounts, api, *_ = env
    plain = as_user(accounts, "user@example.com", "longpassword")
    assert api.handle("GET", "/api/admin/overview", {}, {}, plain)[0] == 403
    assert api.handle("GET", "/api/admin/overview", {}, {}, None)[0] == 401
    assert api.handle("GET", "/api/admin/not-built-yet", {}, {}, plain)[0] == 501


def test_overview_and_users(env):
    accounts, api, settings, a1, a2, u = env
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    st, body, _ = api.handle("GET", "/api/admin/overview", {}, {}, boss)
    assert st == 200 and body["users"]["total"] == 3 and body["users"]["by_role"]["admin"] == 2
    assert len(body["series_30d"]) == 30 and body["system"]["database"] in ("sqlite", "postgres")
    st, body, _ = api.handle("GET", "/api/admin/users", {"q": "user@"}, {}, boss)
    assert st == 200 and body["total"] == 1 and body["items"][0]["email_masked"] == "u***@example.com"
    accounts.login("user@example.com", "longpassword")
    st, body, _ = api.handle("GET", "/api/admin/user", {"id": str(u["id"])}, {}, boss)
    assert st == 200 and body["sessions_active"] == 1 and len(body["usage_30d"]) == 30
    assert all("hash" not in k for k in json.dumps(body).split('"'))


def test_reason_required_and_audited(env):
    accounts, api, settings, a1, a2, u = env
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    st, body, _ = api.handle("POST", "/api/admin/user/reset-quota", {}, {"user_id": u["id"]}, boss)
    assert st == 422 and "reason" in body["field_errors"]
    st, _b, _ = api.handle("POST", "/api/admin/user/reset-quota", {}, dict(R, user_id=u["id"]), boss, "1.2.3.4")
    assert st == 200
    st, body, _ = api.handle("GET", "/api/admin/audit", {"action": "user.reset_quota"}, {}, boss)
    assert body["total"] == 1 and body["items"][0]["ip"] == "1.2.3.x"


def test_suspend_blocks_login_and_existing_sessions(env):
    accounts, api, settings, a1, a2, u = env
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    tok = accounts.login("user@example.com", "longpassword")["token"]
    st, _b, _ = api.handle("POST", "/api/admin/user/suspend", {}, dict(R, user_id=u["id"], duration="7d"), boss)
    assert st == 200
    assert accounts.user_for_token(tok) is None
    with pytest.raises(accounts.AuthError) as e:
        accounts.login("user@example.com", "longpassword")
    assert e.value.status == 403
    api.handle("POST", "/api/admin/user/suspend", {}, dict(R, user_id=u["id"], suspended=False), boss)
    assert accounts.login("user@example.com", "longpassword")["token"]


def test_guards_self_and_last_super_admin(env):
    accounts, api, settings, a1, a2, u = env
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    st, body, _ = api.handle("POST", "/api/admin/user/suspend", {}, dict(R, user_id=boss["id"]), boss)
    assert st == 409
    # second admin drops to analyst -> boss is the last super admin; demoting boss by the analyst is refused (scope)
    second = as_user(accounts, "second@example.com", "verylongpassword2")
    st, _b, _ = api.handle("POST", "/api/admin/admin/scopes", {}, dict(R, user_id=a2["id"], scopes=["analyst"]), boss)
    assert st == 200
    second = as_user(accounts, "second@example.com", "verylongpassword2")
    assert second["scopes"] == ["analyst"]
    st, body, _ = api.handle("POST", "/api/admin/user/suspend", {}, dict(R, user_id=u["id"]), second)
    assert st == 403 and body["required_scope"] == "user_manager"
    st, _b, _ = api.handle("GET", "/api/admin/users", {}, {}, second)
    assert st == 200                                   # analyst can read users


def test_two_person_rule_for_super_admin_grant(env):
    accounts, api, settings, a1, a2, u = env
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    api.handle("POST", "/api/admin/user/role", {}, dict(R, user_id=u["id"], role="admin"), boss)
    newbie = as_user(accounts, "user@example.com", "longpassword")
    assert newbie["role"] == "admin" and newbie["scopes"] == []          # least privilege
    st, body, _ = api.handle("POST", "/api/admin/admin/scopes", {}, dict(R, user_id=u["id"], scopes=["super_admin"]), boss)
    assert st == 202 and body["status"] == "pending_approval"
    pc = body["pending_change_id"]
    st, body, _ = api.handle("POST", "/api/admin/pending-change/approve", {}, dict(R, id=pc), boss)
    assert st == 409                                    # cannot approve own change
    second = as_user(accounts, "second@example.com", "verylongpassword2")
    st, body, _ = api.handle("POST", "/api/admin/pending-change/approve", {}, dict(R, id=pc), second)
    assert st == 200
    assert as_user(accounts, "user@example.com", "longpassword")["scopes"] == ["super_admin"]
    st, body, _ = api.handle("POST", "/api/admin/pending-change/approve", {}, dict(R, id=pc), second)
    assert st == 404                                    # already decided


def test_anonymise_needs_second_admin(env):
    accounts, api, settings, a1, a2, u = env
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    st, body, _ = api.handle("POST", "/api/admin/user/anonymise", {}, dict(R, user_id=u["id"]), boss)
    assert st == 202
    second = as_user(accounts, "second@example.com", "verylongpassword2")
    st, _b, _ = api.handle("POST", "/api/admin/pending-change/approve", {}, dict(R, id=body["pending_change_id"]), second)
    assert st == 200
    with pytest.raises(accounts.AuthError):
        accounts.login("user@example.com", "longpassword")


def test_settings_validate_and_are_enforced(env):
    accounts, api, settings, a1, a2, u = env
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    st, body, _ = api.handle("POST", "/api/admin/settings", {}, dict(R, changes={"daily_design_limit": 0}), boss)
    assert st == 422 and "daily_design_limit" in body["field_errors"]
    st, body, _ = api.handle("POST", "/api/admin/settings", {}, dict(R, changes={"nope": 1}), boss)
    assert st == 422
    st, body, _ = api.handle("POST", "/api/admin/settings", {},
                             dict(R, changes={"daily_design_limit": 2, "signups_open": False,
                                              "maintenance_mode": True}), boss)
    assert st == 200 and set(body["applied"]) == {"daily_design_limit", "signups_open", "maintenance_mode"}
    assert accounts.daily_limit() == 2
    with pytest.raises(accounts.AuthError) as e:
        accounts.register("new@example.com", "longpassword")
    assert e.value.status == 403
    plain = {"id": u["id"], "role": "homeowner"}
    assert "paused" in accounts.take_design_quota(plain)          # maintenance blocks new designs
    assert accounts.take_design_quota(boss) is None               # admins are never limited
    st, body, _ = api.handle("GET", "/api/config/public", {}, {}, None)
    assert st == 200 and body["maintenance_mode"] is True and "session_days" not in body
    st, body, _ = api.handle("GET", "/api/admin/settings", {}, {}, boss)
    assert st == 200 and body["can_edit"] and "platform" in body and "server_info" in body


def test_projects_hide_restore_and_view_is_audited(env):
    accounts, api, settings, a1, a2, u = env
    from store import projects
    d = {"project_id": "archi_t_1", "status": "PASS", "success": True, "brief": "5 marla",
         "project_title": "Test house", "images": {"g": "x.png"}}
    projects.record_design(d, u["id"], None, "generate", "")
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    st, body, _ = api.handle("GET", "/api/admin/projects", {}, {}, boss)
    assert st == 200 and body["total"] == 1 and body["items"][0]["owner"]["email_masked"] == "u***@example.com"
    root = body["items"][0]["root_id"]
    assert api.handle("POST", "/api/admin/project/hide", {}, dict(R, root_id=root), boss)[0] == 200
    assert projects.list_projects(u["id"]) == []
    assert api.handle("POST", "/api/admin/project/restore", {}, dict(R, root_id=root), boss)[0] == 200
    assert len(projects.list_projects(u["id"])) == 1
    st, body, _ = api.handle("POST", "/api/admin/project/view", {}, dict(R, root_id=root), boss)
    assert st == 200 and root in body["design_url"]
    st, body, _ = api.handle("GET", "/api/admin/audit", {"target_type": "project"}, {}, boss)
    assert {i["action"] for i in body["items"]} == {"project.hide", "project.restore", "project.view"}
    st, csv_text, ctype = api.handle("GET", "/api/admin/audit/export", {}, {}, boss)
    assert st == 200 and ctype.startswith("text/csv") and "project.view" in csv_text


def test_roles_matrix(env):
    accounts, api, *_ = env
    boss = as_user(accounts, "boss@example.com", "verylongpassword1")
    st, body, _ = api.handle("GET", "/api/admin/roles", {}, {}, boss)
    assert st == 200 and len(body["scopes"]) == 8   # + finance (R6 payments)
    assert next(s for s in body["scopes"] if s["scope"] == "super_admin")["holders"] == 2
    assert "admin_console" in body["platform_matrix"]["roles"]["admin"]
