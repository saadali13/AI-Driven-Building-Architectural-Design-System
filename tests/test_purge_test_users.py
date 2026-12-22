import tempfile
import pytest


def test_purge_keeps_real_and_admin_and_cascades(monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1"); monkeypatch.setenv("ARCHAI_INSTANCE_DIR", tempfile.mkdtemp())
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, purge, community as C
    from store.db import connect
    accounts.create_admin("admin@example.com", "LongAdminPass1!")
    real = accounts.register("saad.real@gmail.com", "Passw0rd!long", "Saad", "homeowner")
    arch = accounts.register("ali.arch@gmail.com", "Passw0rd!long", "Ali", "architect")
    t1 = accounts.register("e2e_home_1732950000123@example.pk", "Passw0rd!long", "Test", "homeowner")
    t2 = accounts.register("qa.contractor@test.pk", "Passw0rd!long", "QA", "contractor")
    with connect() as c:
        c.execute("INSERT INTO verifications (id,user_id,kind,status,fields,timeline,checklist,created_at,updated_at,valid_until) "
                  "VALUES ('v1',?,'architect','approved','{}','[]','{}',0,0,4102444800)", (arch["id"],))
    st, l = C.handle_user("POST", "/api/marketplace/listing/save", {}, {"title": "Design", "category": "architects",
                          "city": "Lahore", "description": "Homes 5 Marla to 1 Kanal."}, arch)[:2]
    with connect() as c:
        c.execute("UPDATE mk_listings SET status='live' WHERE id=?", (l["id"],))
    C.handle_user("POST", "/api/messages/send", {}, {"listing_id": l["id"], "text": "hi"}, t1)
    C.handle_user("POST", "/api/messages/send", {}, {"listing_id": l["id"], "text": "hi"}, real)
    p = purge.plan()
    assert {u["email"] for u in p["remove"]} == {t1["email"], t2["email"]}
    assert "admin@example.com" in {u["email"] for u in p["stay"]}          # admins never removed
    assert purge.plan(keep=("qa.contractor@test.pk",))["remove"].__len__() == 1
    counts = purge.apply([u["id"] for u in p["remove"]])
    assert counts["users"] == 2 and counts["conversations"] == 1
    with connect() as c:
        assert c.execute("SELECT COUNT(*) AS n FROM conversations").fetchone()["n"] == 1   # real user's chat kept
        assert c.execute("SELECT COUNT(*) AS n FROM mk_listings").fetchone()["n"] == 1
