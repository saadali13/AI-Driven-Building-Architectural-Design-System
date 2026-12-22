"""Verification, marketplace, messaging + moderation, complaints and notices (store/community.py).
Full journeys: user action -> admin review -> what the user sees. Instance db in tmp_path only."""
import base64
import json

import pytest

R = {"reason": "testing community features"}
PDF = base64.b64encode(b"%PDF-1.4\n% test registration certificate\n").decode()
PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 20).decode()


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import os
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, admin_api, community, settings
    settings.invalidate()
    community._RATE.clear()
    accounts.create_admin("boss@example.com", "verylongpassword1")
    def login(email, pw):
        return accounts.user_for_token(accounts.login(email, pw)["token"])
    accounts.register("arch@example.com", "longpassword", "Ayesha Architect", "architect")
    accounts.register("home@example.com", "longpassword", "Hamid Homeowner", "homeowner")
    accounts.register("other@example.com", "longpassword", "Other Person", "homeowner")
    boss = login("boss@example.com", "verylongpassword1")
    admin_api.handle("POST", "/api/admin/settings", {}, dict(R, changes={"feature_verification": True,
                     "feature_marketplace": True, "feature_messaging": True}), boss)
    yield {"A": admin_api, "C": community, "boss": boss, "arch": login("arch@example.com", "longpassword"),
           "home": login("home@example.com", "longpassword"), "other": login("other@example.com", "longpassword"),
           "accounts": accounts, "settings": settings}
    settings.invalidate()


def U(e, user, method, path, payload=None, **q):
    return e["C"].handle_user(method, path, {k: str(v) for k, v in q.items()}, payload or {}, e[user] if user else None)


def AD(e, method, sub, payload=None, **q):
    return e["A"].handle(method, "/api/admin/" + sub, {k: str(v) for k, v in q.items()}, payload or {}, e["boss"], "10.1.1.1")


FIELDS = {"pcatp_number": "PCATP/A/12345", "name_on_certificate": "Ayesha Architect", "registration_valid_until": "2028-06-30",
          "firm_name": "AA Studio", "firm_address": "F-7 Islamabad"}


def verify_architect(e):
    st, app, _ = U(e, "arch", "POST", "/api/verification/apply", {"fields": FIELDS})
    U(e, "arch", "POST", "/api/verification/document", {"verification_id": app["id"], "name": "pcatp.pdf",
                                                        "mime": "application/pdf", "data_base64": PDF})
    U(e, "arch", "POST", "/api/verification/submit", {"verification_id": app["id"]})
    checks = {k: {"ok": True, "note": "checked"} for k in e["C"].CHECKLIST["architect"]}
    AD(e, "POST", "verification/checklist", {"id": app["id"], "items": checks})
    st, body, _ = AD(e, "POST", "verification/decide", {"id": app["id"], "decision": "approve", "valid_until": "2028-06-30",
                                                        "message": "Welcome"})
    assert st == 200, body
    return app["id"]




def test_verification_journey(env):
    e = env
    e["settings"].update({"feature_verification": False}, None)
    assert U(e, "arch", "POST", "/api/verification/apply", {"fields": FIELDS})[0] == 403
    e["settings"].update({"feature_verification": True}, None)
    assert U(e, "home", "POST", "/api/verification/apply", {"fields": FIELDS})[0] == 403        # homeowners don't apply
    st, app, _ = U(e, "arch", "POST", "/api/verification/apply", {"fields": {"pcatp_number": "PCATP/A/12345"}})
    assert st == 200 and app["status"] == "draft"
    st, body, _ = U(e, "arch", "POST", "/api/verification/submit", {"verification_id": app["id"]})
    assert st == 422 and "documents" in body["field_errors"]
    assert U(e, "arch", "POST", "/api/verification/document", {"verification_id": app["id"], "name": "x.pdf",
                                                               "mime": "application/pdf", "data_base64": PNG})[0] == 422  # content mismatch
    assert U(e, "arch", "POST", "/api/verification/document", {"verification_id": app["id"], "name": "x.exe",
                                                               "mime": "application/x-msdownload", "data_base64": PDF})[0] == 422
    st, doc, _ = U(e, "arch", "POST", "/api/verification/document", {"verification_id": app["id"], "name": "pcatp.pdf",
                                                                     "mime": "application/pdf", "data_base64": PDF})
    assert st == 200
    U(e, "arch", "POST", "/api/verification/apply", {"fields": FIELDS})
    st, app, _ = U(e, "arch", "POST", "/api/verification/submit", {"verification_id": app["id"]})
    assert st == 200 and app["status"] == "submitted"
    assert U(e, "arch", "POST", "/api/verification/apply", {"fields": FIELDS})[0] == 409       # under review
    st, q, _ = AD(e, "GET", "verifications", kind="architect", status="new")
    assert q["total"] == 1 and q["items"][0]["fields"]["pcatp_number"] == "•••2345"          # masked in the queue
    st, det, _ = AD(e, "GET", "verification", id=app["id"])
    assert det["fields"]["pcatp_number"] == "PCATP/A/12345" and len(det["checklist"]["items"]) == 4
    st, link, _ = AD(e, "GET", "verification/document", id=doc["id"])
    qs = dict(x.split("=") for x in link["url"].split("?", 1)[1].split("&"))
    st, data, mime = e["A"].handle("GET", "/api/admin/verification/document/file", qs, {}, None)
    assert st == 200 and data.startswith(b"%PDF") and mime == "application/pdf"
    qs["sig"] = "f" * 32
    assert e["A"].handle("GET", "/api/admin/verification/document/file", qs, {}, None)[0] == 403
    st, body, _ = AD(e, "POST", "verification/decide", {"id": app["id"], "decision": "approve", "valid_until": "2028-06-30"})
    assert st == 409                                                                        # checklist not done
    st, body, _ = AD(e, "POST", "verification/decide", {"id": app["id"], "decision": "request_info",
                                                        "message": "Please upload the back side too."})
    assert st == 200
    st, mine, _ = U(e, "arch", "GET", "/api/verification/mine")
    assert mine["applications"][0]["status"] == "needs_info" and mine["badge"] is None
    assert all(not t.get("internal") for t in mine["applications"][0]["timeline"])
    st, notes, _ = U(e, "arch", "GET", "/api/me/notices")
    assert notes["unread"] == 1 and "More information" in notes["items"][0]["title"]
    U(e, "arch", "POST", "/api/verification/submit", {"verification_id": app["id"], "message": "Uploaded"})
    checks = {k: {"ok": True} for k in e["C"].CHECKLIST["architect"]}
    AD(e, "POST", "verification/checklist", {"id": app["id"], "items": checks})
    assert AD(e, "POST", "verification/decide", {"id": app["id"], "decision": "approve", "valid_until": "2020-01-01"})[0] == 422
    assert AD(e, "POST", "verification/decide", {"id": app["id"], "decision": "approve", "valid_until": "2028-06-30"})[0] == 200
    st, mine, _ = U(e, "arch", "GET", "/api/verification/mine")
    assert mine["badge"]["kind"] == "architect"
    st, audit, _ = AD(e, "GET", "audit", action="verification.document_open")
    assert audit["total"] == 1


def test_marketplace_journey(env):
    e = env
    st, cats, _ = U(e, None, "GET", "/api/marketplace/categories")
    assert st == 200 and len(cats["items"]) == 2
    assert U(e, "home", "POST", "/api/marketplace/listing/save", {"category_id": "architects", "title": "x"})[0] == 403
    st, l, _ = U(e, "arch", "POST", "/api/marketplace/listing/save", {"category_id": "architects", "title": "Residential design",
                                                                      "description": "Pakistani homes 5 marla to 1 kanal, CDA approvals.",
                                                                      "city": "Islamabad", "price_text": "From PKR 150 per sq ft"})
    assert st == 200 and l["status"] == "pending"
    st, body, _ = AD(e, "POST", "marketplace/listing/decide", dict(R, id=l["id"], decision="approve"))
    assert st == 409                                                                        # owner not verified
    verify_architect(e)
    assert AD(e, "POST", "marketplace/listing/decide", dict(R, id=l["id"], decision="approve"))[0] == 200
    st, pub, _ = U(e, None, "GET", "/api/marketplace/listings", city="islamabad")
    assert pub["total"] == 1 and pub["items"][0]["verified"] and "admin_message" not in pub["items"][0]
    assert U(e, "arch", "POST", "/api/marketplace/review", {"listing_id": l["id"], "rating": 5})[0] == 409
    assert U(e, "home", "POST", "/api/marketplace/review", {"listing_id": l["id"], "rating": 5})[0] == 403  # never talked
    st, m1, _ = U(e, "home", "POST", "/api/messages/send", {"listing_id": l["id"], "text": "Can you design my 10 marla?"})
    assert U(e, "home", "POST", "/api/marketplace/review", {"listing_id": l["id"], "rating": 5})[0] == 403  # no reply yet
    U(e, "arch", "POST", "/api/messages/send", {"conversation_id": m1["conversation_id"], "text": "Yes, happy to help."})
    st, rv, _ = U(e, "home", "POST", "/api/marketplace/review", {"listing_id": l["id"], "rating": 4, "text": "Good"})
    assert st == 200
    st, one, _ = U(e, None, "GET", "/api/marketplace/listing", id=l["id"])
    assert one["rating"] == 4.0 and one["review_items"][0]["author"] == "Hamid Homeowner"
    U(e, "arch", "POST", "/api/report", {"kind": "review", "target_id": rv["id"], "reason": "spam"})
    st, rep, _ = AD(e, "GET", "marketplace/reviews", reported=1)
    assert rep["total"] == 1
    assert AD(e, "POST", "marketplace/featured", dict(R, category="architects", listing_ids=[l["id"]]))[0] == 200
    assert AD(e, "POST", "marketplace/category/save", dict(R, name="Landscape designers"))[0] == 200


def test_messaging_and_moderation(env):
    e = env
    verify_architect(e)
    st, l, _ = U(e, "arch", "POST", "/api/marketplace/listing/save", {"category_id": "architects", "title": "Residential design",
                                                                      "description": "Pakistani homes 5 marla to 1 kanal, CDA approvals."})
    AD(e, "POST", "marketplace/listing/decide", dict(R, id=l["id"], decision="approve"))
    st, m1, _ = U(e, "home", "POST", "/api/messages/send", {"listing_id": l["id"], "text": "Hello, can you design my 10 marla?"})
    assert st == 200 and "warning" not in m1
    st, m2, _ = U(e, "arch", "POST", "/api/messages/send", {"conversation_id": m1["conversation_id"],
                                                            "text": "Sure. Send advance payment outside the app, call 0300 1234567"})
    assert st == 200 and "warning" in m2                                                   # auto-flagged
    assert U(e, "other", "GET", "/api/messages/thread", conversation_id=m1["conversation_id"])[0] == 404   # not a party
    assert U(e, "other", "POST", "/api/report", {"kind": "message", "target_id": m2["id"], "reason": "fraud"})[0] == 404
    assert U(e, "home", "POST", "/api/report", {"kind": "message", "target_id": m2["id"], "reason": "off_platform_payment"})[0] == 200
    st, cases, _ = AD(e, "GET", "moderation/cases")
    assert cases["total"] == 2 and any(c["auto"] for c in cases["items"])
    case = next(c for c in cases["items"] if not c["auto"])
    st, det, _ = AD(e, "GET", "moderation/case", id=case["id"])
    assert det["content"]["id"] == m2["id"] and len(det["context"]) == 2 and det["context"][1]["reported"]
    assert AD(e, "POST", "moderation/case/decide", dict(R, id=case["id"], decision="hide"))[0] == 200
    st, th, _ = U(e, "home", "GET", "/api/messages/thread", conversation_id=m1["conversation_id"])
    assert th["messages"][1]["text"] == "[removed by a moderator]"
    auto = next(c for c in cases["items"] if c["auto"])
    assert AD(e, "POST", "moderation/case/decide", dict(R, id=auto["id"], decision="warn", message="Keep payments on platform."))[0] == 200
    st, notes, _ = U(e, "arch", "GET", "/api/me/notices")
    assert any(n["kind"] == "warning" for n in notes["items"])
    assert AD(e, "POST", "moderation/case/decide", dict(R, id=auto["id"], decision="dismiss"))[0] == 409   # already decided
    st, rules, _ = AD(e, "GET", "moderation/rules", test="visit www.x.com")
    assert "link" in rules["test"]
    assert AD(e, "POST", "moderation/rules", dict(R, keywords=["bank transfer only"], link_rules={"block_links": False}))[0] == 200
    assert e["C"].scan("pay by bank transfer only") == ["keyword:bank transfer only"]


def test_complaints_journey(env):
    e = env
    assert U(e, "home", "POST", "/api/complaints/create", {"subject": "x"})[0] == 422
    st, c, _ = U(e, "home", "POST", "/api/complaints/create", {"subject": "Contractor did not finish work",
                                                               "category": "payment",
                                                               "description": "Paid advance in October, work stopped.",
                                                               "against_user_id": e["arch"]["id"]})
    assert st == 200 and c["status"] == "new" and "guidance" in c and c["priority"] == "normal"
    st, q, _ = AD(e, "GET", "complaints")
    assert q["total"] == 1 and q["items"][0]["sla"]["resolution_breached"] is False
    AD(e, "POST", "complaint/assign", {"id": c["id"]})
    AD(e, "POST", "complaint/note", {"id": c["id"], "text": "Check the contractor's history."})
    assert AD(e, "POST", "complaint/reply", {"id": c["id"], "text": "Please send the receipt."})[0] == 200
    st, mine, _ = U(e, "home", "GET", "/api/complaint", id=c["id"])
    assert mine["status"] == "waiting_on_user"
    assert all(t["event"] != "internal_note" for t in mine["timeline"])                    # internal notes hidden
    U(e, "home", "POST", "/api/complaint/reply", {"id": c["id"], "text": "Receipt attached in email."})
    assert AD(e, "POST", "complaint/status", {"id": c["id"], "status": "resolved"})[0] == 422  # needs resolution text
    assert AD(e, "POST", "complaint/status", {"id": c["id"], "status": "resolved",
                                              "resolution": "Warned the contractor; listing hidden pending review."})[0] == 200
    assert U(e, "home", "POST", "/api/complaint/rate", {"id": c["id"], "rating": 4})[0] == 200
    assert U(e, "other", "GET", "/api/complaint", id=c["id"])[0] == 404                       # not theirs
    st, det, _ = AD(e, "GET", "complaint", id=c["id"])
    assert det["rating"] == 4 and any(t.get("internal") for t in det["timeline"])


def test_dashboard_queues_and_reports(env):
    e = env
    U(e, "home", "POST", "/api/complaints/create", {"subject": "Account problem here", "category": "account",
                                                    "description": "I cannot see my old project anywhere."})
    st, ov, _ = AD(e, "GET", "overview")
    assert ov["queues"]["open_complaints"] == 1 and any(a["kind"] == "open_complaints" for a in ov["needs_attention"])
    for t in ("verification", "complaints", "marketplace"):
        st, body, _ = AD(e, "POST", "reports/generate", {"type": t})
        assert st == 200, (t, body)


def test_scopes(env):
    e = env
    st, _b, _ = AD(e, "POST", "user/role", dict(R, user_id=e["other"]["id"], role="admin"))
    AD(e, "POST", "admin/scopes", dict(R, user_id=e["other"]["id"], scopes=["support"]))
    sup = e["accounts"].user_for_token(e["accounts"].login("other@example.com", "longpassword")["token"])
    assert e["A"].handle("GET", "/api/admin/complaints", {}, {}, sup)[0] == 200
    assert e["A"].handle("GET", "/api/admin/verifications", {}, {}, sup)[0] == 403
    assert e["A"].handle("GET", "/api/admin/moderation/cases", {}, {}, sup)[0] == 403


def _verify_pro(e, who, kind, fields):
    st, app, _ = U(e, who, "POST", "/api/verification/apply", {"fields": fields})
    U(e, who, "POST", "/api/verification/document", {"verification_id": app["id"], "name": "licence.pdf",
                                                     "mime": "application/pdf", "data_base64": PDF})
    U(e, who, "POST", "/api/verification/submit", {"verification_id": app["id"]})
    AD(e, "POST", "verification/checklist", {"id": app["id"], "items": {k: {"ok": True, "note": "checked"}
                                                                         for k in e["C"].CHECKLIST[kind]}})
    st, body, _ = AD(e, "POST", "verification/decide", {"id": app["id"], "decision": "approve", "valid_until": "2028-06-30"})
    assert st == 200, body


def test_design_review_request_and_rating_for_architect_and_contractor(env, tmp_path):
    """Homeowner asks a professional to review a design (share from the listing) -> the professional is notified
    with a link that opens -> comments on the plan -> the homeowner is notified -> the homeowner rates them.
    The same for an architect and a contractor."""
    e = env
    from store import projects
    acc = e["accounts"]
    acc.register("builder@example.com", "longpassword", "Bilal Builder", "contractor")
    e["builder"] = acc.user_for_token(acc.login("builder@example.com", "longpassword")["token"])
    verify_architect(e)
    _verify_pro(e, "builder", "contractor", {"pec_licence_number": "C-5/1234", "pec_category": "C-5", "company_name": "BB Builders",
                                             "ntn": "1234567-8", "office_address": "G-9 Islamabad", "phone": "03001234567"})
    design = {"project_id": "rvproj1", "status": "PASS", "success": True, "brief": "10 marla 2 storey",
              "project_title": "My house", "images": {"ground": "/output/rvproj1/g.png"}}
    projects.record_design(design, owner_id=e["home"]["id"])
    for pro, cat in (("arch", "architects"), ("builder", "contractors")):
        st, l, _ = U(e, pro, "POST", "/api/marketplace/listing/save", {"category_id": cat, "title": f"{pro} services",
                                                                       "description": "Residential work in Islamabad, 5 marla to 1 kanal."})
        assert AD(e, "POST", "marketplace/listing/decide", dict(R, id=l["id"], decision="approve"))[0] == 200
        # rating before any contact is refused
        assert U(e, "home", "POST", "/api/marketplace/review", {"listing_id": l["id"], "rating": 5})[0] == 403
        # the homeowner asks for a review by sharing the design from the listing
        st, sh, _ = U(e, "home", "POST", "/api/shares/create", {"project_id": "rvproj1", "listing_id": l["id"],
                                                                "message": "Please review my design"})
        assert st == 200
        st, nt, _ = U(e, pro, "GET", "/api/me/notices")
        share_notice = [n for n in nt["items"] if n["kind"] == "share"][0]
        assert share_notice["link"] == "/shared"                       # mapped to the role's shared-projects page
        st, mine, _ = U(e, pro, "GET", "/api/shares/with-me")
        assert any(i.get("project_id") == "rvproj1" or i.get("root_id") == "rvproj1" for i in mine["items"])
        # the professional reviews: a pinned comment on the plan
        st, cm, _ = U(e, pro, "POST", "/api/reviews/comments/add", {"project_id": "rvproj1", "text": "Move the stair to the side",
                                                                    "floor": 0, "x_ft": 10, "y_ft": 20})
        assert st == 200
        st, hn, _ = U(e, "home", "GET", "/api/me/notices")
        assert any(n["kind"] == "review" and "/workspace/rvproj1" in (n["link"] or "") for n in hn["items"])
        # the homeowner replies, then rates the professional (allowed: they reviewed the design)
        assert U(e, "home", "POST", "/api/reviews/comments/add", {"project_id": "rvproj1", "text": "Thanks, done",
                                                                  "parent_id": cm["id"]})[0] == 200
        st, rv, _ = U(e, "home", "POST", "/api/marketplace/review", {"listing_id": l["id"], "rating": 5, "text": "Helpful review"})
        assert st == 200, rv
        st, one, _ = U(e, None, "GET", "/api/marketplace/listing", id=l["id"])
        assert one["rating"] == 5.0
