"""Project sharing: owner shares a design; the other person can open it READ-ONLY; revoking ends access."""
import time

import pytest

from store.db import connect


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import os
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, community, projects, settings
    settings.invalidate()
    for e, n, r in (("own@x.pk", "Owner", "homeowner"), ("arch@x.pk", "Arch", "architect"), ("other@x.pk", "Other", "homeowner")):
        accounts.register(e, "longpassword", n, r)
    u = {e: accounts.user_for_token(accounts.login(e, "longpassword")["token"]) for e in ("own@x.pk", "arch@x.pk", "other@x.pk")}
    projects.record_design({"project_id": "archi_s_1", "status": "PASS", "success": True, "brief": "5 marla",
                            "project_title": "My house", "images": {"g": "x.png"}}, u["own@x.pk"]["id"], None, "generate", "")
    root = projects.root_for("archi_s_1")
    yield community, projects, u, root


def S(C, user, method, path, payload=None, **q):
    return C.handle_user(method, path, {k: str(v) for k, v in q.items()}, payload or {}, user)


def test_share_read_only_and_revoke(env):
    C, P, u, root = env
    own, arch, other = u["own@x.pk"], u["arch@x.pk"], u["other@x.pk"]
    assert not P.can_access(arch, root, True)
    assert S(C, other, "POST", "/api/shares/create", {"project_id": root, "email": "arch@x.pk"})[0] == 404   # not owner
    assert S(C, own, "POST", "/api/shares/create", {"project_id": root, "email": "nobody@x.pk"})[0] == 404
    assert S(C, own, "POST", "/api/shares/create", {"project_id": root, "email": "own@x.pk"})[0] == 409
    st, sh, _ = S(C, own, "POST", "/api/shares/create", {"project_id": root, "email": "ARCH@x.pk", "message": "Please review"})
    assert st == 200 and sh["with"]["name"] == "Arch"
    assert S(C, own, "POST", "/api/shares/create", {"project_id": root, "email": "arch@x.pk"})[1]["already_shared"]
    assert P.can_access(arch, root, True) is False                    # not before the professional is verified
    with connect() as con:       # professionals open shared designs only once they are verified
        con.execute("INSERT INTO verifications (id, user_id, kind, status, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                    ("ver_arch", arch["id"], "architect", "approved", time.time(), time.time()))
    assert P.can_access(arch, root, True) is True                     # can open it
    assert P.can_access(arch, root, True, write=True) is False        # but never change it
    assert P.can_access(own, root, True, write=True) is True
    assert P.can_access(other, root, True) is False
    st, mine, _ = S(C, arch, "GET", "/api/shares/with-me")
    assert st == 200 and mine["items"][0]["owner"]["name"] == "Owner" and mine["items"][0]["read_only"]
    st, notes, _ = S(C, arch, "GET", "/api/me/notices")
    assert "shared a design" in notes["items"][0]["title"]
    st, lst, _ = S(C, own, "GET", "/api/shares/project", project_id=root)
    assert len(lst["items"]) == 1
    assert S(C, other, "POST", "/api/shares/revoke", {"share_id": sh["id"]})[0] == 404           # only the owner
    assert S(C, own, "POST", "/api/shares/revoke", {"share_id": sh["id"]})[0] == 200
    assert P.can_access(arch, root, True) is False
    assert S(C, arch, "GET", "/api/shares/with-me")[1]["items"] == []


def test_share_from_listing_and_admin_blocked(env, monkeypatch):
    C, P, u, root = env
    from store import accounts
    from store.db import connect
    with connect() as con:
        con.execute("INSERT INTO mk_listings (id, owner_id, category_id, title, status, created_at, updated_at) "
                    "VALUES ('ls_1', ?, 'architects', 'Design', 'live', 1, 1)", (u["arch@x.pk"]["id"],))
    st, sh, _ = S(C, u["own@x.pk"], "POST", "/api/shares/create", {"project_id": root, "listing_id": "ls_1"})
    assert st == 200 and sh["with"]["id"] == u["arch@x.pk"]["id"]
    accounts.create_admin("adm@x.pk", "verylongpassword1")
    assert S(C, u["own@x.pk"], "POST", "/api/shares/create", {"project_id": root, "email": "adm@x.pk"})[0] == 409
    assert S(C, None, "GET", "/api/shares/with-me")[0] == 401
