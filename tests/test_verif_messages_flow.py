"""Admin verification approve + cross-role messaging (unread, notices, privacy)."""
import os, time, tempfile
import pytest


@pytest.fixture()
def env(monkeypatch):
    d = tempfile.mkdtemp()
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1"); monkeypatch.setenv("ARCHAI_INSTANCE_DIR", d)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, community as C
    from store.db import connect
    accounts.create_admin("root@x.pk", "LongAdminPass1!")
    adm = accounts.user_for_token(accounts.login("root@x.pk", "LongAdminPass1!")["token"])
    home = accounts.register("home@x.pk", "Passw0rd!long", "Home Owner", "homeowner")
    arch = accounts.register("arch@x.pk", "Passw0rd!long", "Arch Itect", "architect")
    con_ = accounts.register("con@x.pk", "Passw0rd!long", "Con Tractor", "contractor")
    H = lambda u, m, p, b=None, **q: C.handle_user(m, p, q, b or {}, u)[:2]
    return C, connect, adm, home, arch, con_, H


def _live_listing(C, connect, adm, arch, H):
    with connect() as c:
        c.execute("INSERT INTO verifications (id,user_id,kind,status,fields,timeline,checklist,created_at,updated_at,valid_until) "
                  "VALUES ('vfx',?,'architect','approved','{}','[]','{}',0,0,?)", (arch["id"], 4102444800))
    st, l = H(arch, "POST", "/api/marketplace/listing/save", {"title": "Residential design", "category": "architects",
              "city": "Lahore", "description": "Architect for 5 Marla to 1 Kanal homes."})
    C.ad_listing_decide(adm, {}, {"id": l["id"], "decision": "approve", "reason": "verified owner"}, "127.0.0.1")
    return l["id"]


def test_message_flow_unread_and_notices(env):
    C, connect, adm, home, arch, con_, H = env
    lid = _live_listing(C, connect, adm, arch, H)
    cid = H(home, "POST", "/api/messages/send", {"listing_id": lid, "text": "Salam, 10 marla design?"})[1]["conversation_id"]
    H(home, "POST", "/api/messages/send", {"conversation_id": cid, "text": "Plot 35x65."})
    inbox = H(arch, "GET", "/api/messages/conversations")[1]
    assert inbox["unread_total"] == 2 and inbox["items"][0]["with"]["role"] == "homeowner"
    notes = [n for n in H(arch, "GET", "/api/me/notices")[1]["items"] if n["kind"] == "message"]
    assert len(notes) == 1                                   # one notice per unread burst, not per message
    time.sleep(0.01)
    th = H(arch, "GET", "/api/messages/thread", conversation_id=cid)[1]
    assert len(th["messages"]) == 2 and th["with"]["name"] == "Home Owner"
    assert H(arch, "GET", "/api/messages/conversations")[1]["unread_total"] == 0
    time.sleep(0.01)
    H(arch, "POST", "/api/messages/send", {"conversation_id": cid, "text": "Happy to help."})
    ih = H(home, "GET", "/api/messages/conversations")[1]
    assert ih["unread_total"] == 1 and ih["items"][0]["with"]["verified"]
    assert H(con_, "GET", "/api/messages/thread", conversation_id=cid)[0] == 404   # third party can't read


def test_review_needs_reply_then_counts(env):
    C, connect, adm, home, arch, con_, H = env
    lid = _live_listing(C, connect, adm, arch, H)
    cid = H(home, "POST", "/api/messages/send", {"listing_id": lid, "text": "Hello"})[1]["conversation_id"]
    assert H(home, "POST", "/api/marketplace/review", {"listing_id": lid, "rating": 5, "text": "Great"})[0] == 403
    H(arch, "POST", "/api/messages/send", {"conversation_id": cid, "text": "Hi"})
    assert H(home, "POST", "/api/marketplace/review", {"listing_id": lid, "rating": 4, "text": "Good"})[0] == 200
    one = C.handle_user("GET", "/api/marketplace/listing", {"id": lid}, {}, None)[1]
    assert one["rating"] == 4.0 and one["reviews"] == 1 and len(one["review_items"]) == 1


@pytest.mark.parametrize("role", ["architect", "contractor"])
def test_admin_can_approve_each_role(env, role):
    C, connect, adm, home, arch, con_, H = env
    u = {"architect": arch, "contractor": con_}[role]
    fields = {k: ("2030-01-01" if k == "registration_valid_until" else "x-" + k) for k in C.FIELDS[role]["required"]}
    vid = H(u, "POST", "/api/verification/save", {"fields": fields})[1]["id"]
    st, _ = H(u, "POST", "/api/verification/document",
              {"verification_id": vid, "name": "cert.pdf", "data_base64": "JVBERi0xLjQK"})
    assert st == 200
    assert H(u, "POST", "/api/verification/submit", {"id": vid})[0] == 200
    st, d, _ = C.ad_verification(adm, {"id": vid}, {}, "127.0.0.1")
    assert d["application"]["id"] == vid and len(d["checklist"]["items"]) == 4
    with pytest.raises(Exception) as e:                       # untouched checklist -> clear 409, not silence
        C.ad_verification_decide(adm, {}, {"id": vid, "decision": "approve", "valid_until": "2030-01-01"}, "127.0.0.1")
    assert getattr(e.value, "status", 409) == 409
    ticks = {k: {"ok": True} for k in d["checklist"]["items"]}
    st, r, _ = C.ad_verification_decide(adm, {}, {"id": vid, "decision": "approve", "valid_until": "2030-01-01",
                                                  "checklist": ticks}, "127.0.0.1")
    assert r["status"] == "approved"
    assert H(u, "GET", "/api/verification/mine")[1]["badge"]
