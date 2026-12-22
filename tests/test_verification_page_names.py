"""The verification page's endpoint names (save, document/delete, submit with id) work end to end."""
import base64

import pytest

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
FIELDS = {"pcatp_number": "A-04892", "name_on_certificate": "Ali Zafar", "registration_valid_until": "2027-12-31",
          "firm_name": "Qureshi & Associates", "firm_address": "Aga Khan Road, Islamabad"}


@pytest.fixture()
def H(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, community
    u = accounts.register("arch@example.pk", "Passw0rd!long", "Ali Zafar", "architect")
    return lambda m, path, p=None: community.handle_user(m, path, {}, p or {}, u)[:2]


def test_page_flow(H):
    st, app = H("POST", "/api/verification/save", {"fields": FIELDS})
    assert st == 200 and app["status"] == "draft"
    doc = {"verification_id": app["id"], "name": "pcatp.pdf", "mime": "application/pdf",
           "data_base64": base64.b64encode(PDF).decode()}
    st, d = H("POST", "/api/verification/document", doc)
    assert st == 200
    st, d2 = H("POST", "/api/verification/document", dict(doc, mime="", name="licence.PDF"))   # browser sent no type
    assert st == 200
    assert H("POST", "/api/verification/document/delete", {"id": d2["id"]})[0] == 200
    st, s = H("POST", "/api/verification/submit", {"id": app["id"]})
    assert st == 200
    st, mine = H("GET", "/api/verification/mine")
    assert mine["applications"][0]["status"] == "submitted" and len(mine["applications"][0]["documents"]) == 1


def test_type_from_name_still_checks_content(H):
    st, app = H("POST", "/api/verification/save", {"fields": FIELDS})
    st, body = H("POST", "/api/verification/document", {"verification_id": app["id"], "name": "fake.pdf", "mime": "",
                                                        "data_base64": base64.b64encode(b"MZ not a pdf").decode()})
    assert st == 422
    st, body = H("POST", "/api/verification/document", {"verification_id": app["id"], "name": "virus.exe", "mime": "",
                                                        "data_base64": base64.b64encode(PDF).decode()})
    assert st == 422


def test_complaints_page_names(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, community
    u = accounts.register("home@example.pk", "Passw0rd!long", "Hamid", "homeowner")
    C = lambda m, path, p=None, **q: community.handle_user(m, path, q, p or {}, u)[:2]
    st, c = C("POST", "/api/complaints/create", {"subject": "Cost looks wrong", "category": "design_or_estimate",
                                                 "description": "The cost for my 10 marla seems too low."})
    assert st == 200
    st, d = C("GET", "/api/complaints/detail", id=c["id"])
    assert st == 200 and d["complaint"]["subject"] == "Cost looks wrong" and isinstance(d["timeline"], list)
    st, r = C("POST", "/api/complaints/reply", {"id": c["id"], "text": "Any update?"})
    assert st == 200 and len(r["timeline"]) == 2
    assert C("POST", "/api/complaints/rate", {"id": c["id"], "rating": 4})[0] == 409        # only after it is resolved


def test_listing_page_sends_category(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, community
    u = accounts.register("con@example.pk", "Passw0rd!long", "Saboor Qureshi", "contractor")
    L = lambda m, path, p=None: community.handle_user(m, path, {}, p or {}, u)[:2]
    body = {"title": "Turnkey residential construction", "city": "Lahore", "category": "contractors",
            "description": "Grey structure and finishing for 5 Marla to 1 Kanal houses in Lahore."}
    st, r = L("POST", "/api/marketplace/listing/save", body)
    assert st == 200 and r["category"] == "contractors" and r["category_id"] == "contractors"
    assert L("POST", "/api/marketplace/listing/save", dict(body, category="architects"))[1]["category"] == "architects"
    assert L("POST", "/api/marketplace/listing/save", dict(body, category="engineers"))[0] == 422
    assert L("POST", "/api/marketplace/listing/save", dict(body, category="nonsense"))[0] == 422
