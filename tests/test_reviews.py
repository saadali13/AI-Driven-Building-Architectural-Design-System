"""Design review comments: only the owner and people the project is shared with; pins, threads, resolve, notices."""
import time

import pytest


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, community
    from store.db import connect
    home = accounts.register("home@example.pk", "Passw0rd!long", "Hamid Homeowner", "homeowner")
    arch = accounts.register("arch@example.pk", "Passw0rd!long", "Ayesha Architect", "architect")
    other = accounts.register("other@example.pk", "Passw0rd!long", "Other Person", "homeowner")
    now = time.time()
    with connect() as con:
        con.execute("INSERT INTO projects (root_id, owner_id, title, brief, latest_version, deleted, created_at, updated_at) "
                    "VALUES (?,?,?,?,?,?,?,?)", ("proj_r1", home["id"], "10 Marla house", "", 1, 0, now, now))
        # shared designs open only for verified professionals (store.projects.can_access): verify the architect
        con.execute("INSERT INTO verifications(id, user_id, kind, status, submitted_at, decided_at, created_at, "
                    "updated_at) VALUES(?,?,?,?,?,?,?,?)", ("v-arch-r", arch["id"], "architect", "approved",
                                                           now, now, now, now))
    monkeypatch.setattr("store.projects.root_for", lambda pid: "proj_r1" if pid == "proj_r1" else None)

    def U(user, method, path, payload=None, **q):
        return community.handle_user(method, path, q, payload or {}, user)
    return {"U": U, "home": home, "arch": arch, "other": other}


def share(e):
    st, body, _ = e["U"](e["home"], "POST", "/api/shares/create", {"project_id": "proj_r1", "email": "arch@example.pk"})
    assert st == 200


def test_only_owner_and_shared_people(env):
    e = env
    U = e["U"]
    assert U(e["arch"], "GET", "/api/reviews/comments", project_id="proj_r1")[0] == 404       # not shared yet
    share(e)
    st, body, _ = U(e["arch"], "GET", "/api/reviews/comments", project_id="proj_r1")
    assert st == 200 and body["my_role"] == "reviewer" and body["items"] == []
    assert U(e["other"], "POST", "/api/reviews/comments/add", {"project_id": "proj_r1", "text": "hi"})[0] == 404
    assert U(e["home"], "GET", "/api/reviews/comments", project_id="proj_r1")[1]["my_role"] == "owner"


def test_pin_thread_resolve_and_notices(env):
    e = env
    U = e["U"]
    share(e)
    st, c, _ = U(e["arch"], "POST", "/api/reviews/comments/add",
                 {"project_id": "proj_r1", "text": "Kitchen needs a window on the side passage.", "floor": 0,
                  "x_ft": 25.5, "y_ft": 32.0, "room_id": "gf_kitchen"})
    assert st == 200 and c["pin"] == {"x_ft": 25.5, "y_ft": 32.0} and c["status"] == "open" and c["version"] == 1
    st, notes, _ = U(e["home"], "GET", "/api/me/notices")
    assert any(n["kind"] == "review" for n in notes["items"])
    st, r, _ = U(e["home"], "POST", "/api/reviews/comments/add", {"project_id": "proj_r1", "text": "Agreed", "parent_id": c["id"]})
    assert st == 200 and r["parent_id"] == c["id"] and r["floor"] == 0
    assert U(e["home"], "POST", "/api/reviews/comments/add",
             {"project_id": "proj_r1", "text": "x", "parent_id": r["id"]})[0] == 404             # one level only
    st, res, _ = U(e["home"], "POST", "/api/reviews/comments/resolve", {"comment_id": c["id"]})
    assert st == 200 and res["status"] == "resolved"
    st, body, _ = U(e["arch"], "GET", "/api/reviews/comments", project_id="proj_r1", status="open")
    assert body["items"] == [] and body["open"] == 0
    U(e["arch"], "POST", "/api/reviews/comments/add", {"project_id": "proj_r1", "text": "Still missing", "parent_id": c["id"]})
    st, body, _ = U(e["arch"], "GET", "/api/reviews/comments", project_id="proj_r1", status="open")
    assert body["open"] == 1                                                                   # a reply reopens


def test_validation_and_permissions(env):
    e = env
    U = e["U"]
    share(e)
    assert U(e["arch"], "POST", "/api/reviews/comments/add", {"project_id": "proj_r1", "text": "  "})[0] == 422
    assert U(e["arch"], "POST", "/api/reviews/comments/add", {"project_id": "proj_r1", "text": "a", "x_ft": 3})[0] == 422
    assert U(e["arch"], "POST", "/api/reviews/comments/add", {"project_id": "proj_r1", "text": "a", "x_ft": "abc", "y_ft": 1})[0] == 422
    st, c, _ = U(e["home"], "POST", "/api/reviews/comments/add", {"project_id": "proj_r1", "text": "Owner note"})
    assert U(e["arch"], "POST", "/api/reviews/comments/resolve", {"comment_id": c["id"]})[0] == 403  # not owner/author
    assert U(e["arch"], "POST", "/api/reviews/comments/delete", {"comment_id": c["id"]})[0] == 404   # not author
    assert U(e["home"], "POST", "/api/reviews/comments/delete", {"comment_id": c["id"]})[0] == 200


def test_revoked_share_loses_access_and_summary(env):
    e = env
    U = e["U"]
    share(e)
    U(e["arch"], "POST", "/api/reviews/comments/add", {"project_id": "proj_r1", "text": "Check stair width"})
    st, s, _ = U(e["arch"], "GET", "/api/reviews/summary")
    assert st == 200 and s["totals"]["reviewing"] == 1 and s["reviewing"][0]["open"] == 1
    st, s2, _ = U(e["home"], "GET", "/api/reviews/summary")
    assert s2["totals"]["open_on_mine"] == 1
    sid = U(e["home"], "GET", "/api/shares/project", project_id="proj_r1")[1]["items"][0]["id"]
    U(e["home"], "POST", "/api/shares/revoke", {"share_id": sid})
    assert U(e["arch"], "GET", "/api/reviews/comments", project_id="proj_r1")[0] == 404
