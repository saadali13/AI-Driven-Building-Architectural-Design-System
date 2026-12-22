"""A contractor's submitted verification reaches the admin's Contractor Verification list."""
from tests.test_community import env, U, AD, PDF  # noqa: F401


def test_contractor_application_reaches_admin_list(env):
    e = env
    acc = e["accounts"]
    acc.register("builder@example.com", "longpassword", "Bilal Builder", "contractor")
    e["builder"] = acc.user_for_token(acc.login("builder@example.com", "longpassword")["token"])
    f = {"pec_licence_number": "C-5/1234", "pec_category": "C-5", "company_name": "BB", "ntn": "1234567-8",
         "office_address": "G-9", "phone": "03001234567"}
    st, app, _ = U(e, "builder", "POST", "/api/verification/apply", {"fields": f})
    assert st == 200 and app["status"] == "draft"
    assert AD(e, "GET", "verifications", kind="contractor")[1]["total"] == 0           # drafts are not shown
    assert U(e, "builder", "POST", "/api/verification/document", {"verification_id": app["id"], "name": "pec.pdf",
                                                                  "mime": "application/pdf", "data_base64": PDF})[0] == 200
    st, sub, _ = U(e, "builder", "POST", "/api/verification/submit", {"verification_id": app["id"]})
    assert st == 200 and sub["status"] == "submitted"
    for kw in ({"kind": "contractor"}, {"kind": "contractor", "status": "submitted"}):
        st, lst, _ = AD(e, "GET", "verifications", **kw)
        assert st == 200 and [i["status"] for i in lst["items"]] == ["submitted"]
