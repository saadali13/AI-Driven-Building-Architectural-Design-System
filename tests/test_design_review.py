"""Architect design review: the architect sets the price, the homeowner sends a design, the architect accepts,
exports and finishes the review. ArchiCraft takes no fee and prints no stamp."""
import tempfile
import time

import pytest

from store import accounts, community, db, design_review as dr


@pytest.fixture()
def env(monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", tempfile.mkdtemp(prefix="test_review_"))
    dr._READY.clear()
    yield


def _user(email, role="homeowner"):
    u = accounts.register(email, "Passw0rd!Strong1", email.split("@")[0], "homeowner" if role == "homeowner" else role)
    return u


def _verify(uid, kind="architect"):
    now = time.time()
    with db.connect() as con:
        con.execute("INSERT INTO verifications (id, user_id, kind, status, fields, submitted_at, decided_at, created_at, "
                    "updated_at) VALUES (?,?,?,?,?,?,?,?,?)", (f"v{uid}", uid, kind, "approved", "{}", now, now, now, now))


def _project(owner_id, root="archi_r_1"):
    now = time.time()
    with db.connect() as con:
        con.execute("INSERT INTO projects (root_id, owner_id, title, brief, latest_version, created_at, updated_at) "
                    "VALUES (?,?,?,?,?,?,?)", (root, owner_id, "10 Marla House", "", 1, now, now))
        con.execute("INSERT INTO versions (root_id, version, design_id, created_at, design_json) VALUES (?,?,?,?,?)",
                    (root, 1, f"{root}_v1", now, "{}"))
    return root


def test_architect_sets_price_homeowner_requests_architect_finishes(env):
    arch = _user("arch.one@mail.pk", "architect")
    _verify(arch["id"])
    offer = dr.save_offer(arch, 15000, 5, "Check against DHA bylaws, stamp and AutoCAD set")
    assert offer["price_pkr"] == 15000 and offer["active"]
    listed = dr.architects()
    assert listed and listed[0]["architect_id"] == arch["id"] and listed[0]["price_pkr"] == 15000

    owner = _user("owner.one@mail.pk")
    root = _project(owner["id"])
    rv = dr.request(owner, root, arch["id"], "Please check the setbacks")
    assert rv["status"] == "requested" and rv["price_pkr"] == 15000 and rv["architect_name"] == "arch.one"
    assert dr.request(owner, root, arch["id"])["id"] == rv["id"]            # no duplicates
    with db.connect() as con:                                              # the design is shared with the architect
        assert con.execute("SELECT 1 AS x FROM project_shares WHERE root_id=? AND user_id=?", (root, arch["id"])).fetchone()

    assert dr.can_export({"id": arch["id"], "role": "architect"}, root) is False     # not accepted yet
    assert [r["id"] for r in dr.inbox(arch)] == [rv["id"]]
    assert dr.respond(arch, rv["id"], "accept")["status"] == "accepted"
    assert dr.can_export({"id": arch["id"], "role": "architect"}, root) is True
    with pytest.raises(dr.ReviewError):
        dr.respond(arch, rv["id"], "changes", "short")
    done = dr.respond(arch, rv["id"], "approve", "Stamped set sent on WhatsApp")
    assert done["status"] == "approved"
    st = dr.status_for(owner, root)
    assert st["reviews"][0]["status"] == "approved" and st["reviews"][0]["notes"].startswith("Stamped")


def test_unverified_architect_cannot_offer_and_others_cannot_act(env):
    arch = _user("arch.two@mail.pk", "architect")
    with pytest.raises(dr.ReviewError) as e:
        dr.save_offer(arch, 5000)
    assert e.value.status == 403
    _verify(arch["id"])
    with pytest.raises(dr.ReviewError):
        dr.save_offer(arch, 0)
    dr.save_offer(arch, 5000)
    owner = _user("owner.two@mail.pk")
    other = _user("other.two@mail.pk")
    root = _project(owner["id"], "archi_r_2")
    with pytest.raises(dr.ReviewError):
        dr.request(other, root, arch["id"])                 # not the owner
    rv = dr.request(owner, root, arch["id"])
    with pytest.raises(dr.ReviewError):
        dr.respond(other, rv["id"], "accept")               # not the architect
    assert dr.cancel(owner, rv["id"])["status"] == "cancelled"


def test_inactive_offer_is_not_listed_and_marketplace_shows_price(env):
    arch = _user("arch.three@mail.pk", "architect")
    _verify(arch["id"])
    dr.save_offer(arch, 8000, active=False)
    assert dr.architects() == []
    dr.save_offer(arch, 8000, active=True)
    now = time.time()
    with db.connect() as con:
        con.execute("INSERT INTO mk_categories (id, name, ord) VALUES ('architects','Architects',1)")
        con.execute("INSERT INTO mk_listings (id, owner_id, category_id, title, status, created_at, updated_at) "
                    "VALUES ('l1', ?, 'architects', 'Studio A', 'live', ?, ?)", (arch["id"], now, now))
        item = community._listing_items(con, con.execute("SELECT * FROM mk_listings").fetchall())[0]
    assert item["review_offer"]["price_pkr"] == 8000
