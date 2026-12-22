"""Dashboards and the marketplace count real users only: test / demo / QA accounts are hidden."""
import pytest


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("ARCHAI_HIDE_TEST_ACCOUNTS", "1")
    from store import accounts, admin_api
    boss = accounts.create_admin("owner@archicraft.pk", "verylongpassword1")
    accounts.register("saad.qureshi@gmail.com", "longpassword", "Saad", "homeowner")
    accounts.register("qa.homeowner@archicraft.test", "longpassword", "QA", "homeowner")
    accounts.register("demo1@archicraft.pk", "longpassword", "Demo", "architect")
    me = accounts.user_for_token(accounts.login("owner@archicraft.pk", "verylongpassword1")["token"])
    return accounts, admin_api, me


def test_is_test_email():
    from store.purge import is_test_email
    assert is_test_email("qa.homeowner@archicraft.test")
    assert is_test_email("demo1@archicraft.pk")
    assert is_test_email("someone@example.com")
    assert not is_test_email("saad.qureshi@gmail.com")
    assert not is_test_email("ayesha.architect@archicraft.pk")


def test_overview_and_user_list_show_real_users_only(env):
    accounts, admin_api, me = env
    st, body, _ = admin_api.overview(me, {}, {}, "127.0.0.1")
    assert st == 200
    assert body["users"]["total"] == 2                     # the admin + Saad
    assert body["users"]["test_accounts_hidden"] == 2
    st, lst, _ = admin_api.users_list(me, {}, {}, "127.0.0.1")
    emails = {u["email"] for u in lst["items"]}
    assert "saad.qureshi@gmail.com" in emails and "qa.homeowner@archicraft.test" not in emails
    st, lst, _ = admin_api.users_list(me, {"include_test": "1"}, {}, "127.0.0.1")
    assert any(u["is_test"] for u in lst["items"])
