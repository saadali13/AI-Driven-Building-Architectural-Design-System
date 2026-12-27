import os
import time
import pytest

from store import admin_api as A, admin_api_b2 as B2, community as C, knowledge, projects as P, settings
from store.db import connect


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    settings.invalidate()
    knowledge.invalidate()
    yield
    knowledge.invalidate()


def _make_user(email: str, name: str, role: str) -> dict:
    with connect() as con:
        con.execute(
            "INSERT INTO users (email, name, role, pw_hash, created_at) VALUES (?,?,?,?,?)",
            (email, name, role, "hash", time.time()),
        )
        return dict(con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone())


def _verify_contractor(uid: int) -> None:
    with connect() as con:
        con.execute(
            "INSERT INTO verifications (id, user_id, kind, status, fields, valid_until, decided_at, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (C._id("vr"), uid, "contractor", "approved", "{}", time.time() + 86400 * 30, time.time(), time.time(), time.time()),
        )


def test_contractor_price_submission_and_admin_apply_flow():
    con_user = _make_user("c1@example.com", "Builder One", "contractor")
    admin = _make_user("adm@example.com", "Admin One", "admin")
    with connect() as con:
        con.execute("INSERT INTO user_flags (user_id, scopes) VALUES (?,?)", (admin["id"], '["super_admin"]'))
    admin["scopes"] = ["super_admin"]

    # Unverified contractor gets 403
    st0, _, _ = C.handle_user(
        "POST",
        "/api/contractor/prices/save",
        {},
        {"category": "material", "item_key": "COST_CEMENT_OPC", "rate_pkr": 1400, "city": "Lahore", "effective_from": "2026-12-01"},
        con_user,
    )
    assert st0 == 403

    _verify_contractor(con_user["id"])
    st_list, list_body, _ = C.handle_user("GET", "/api/contractor/prices", {}, {}, con_user)
    assert st_list == 200
    assert list_body["verified"] is True
    assert len(list_body["catalog"]) > 0
    sample = list_body["catalog"][0]
    item_key = sample["item_key"]
    cur_rate = float(sample["current_rate_pkr"] or 1000)

    # Invalid rate rejected
    st_bad, _, _ = C.handle_user(
        "POST",
        "/api/contractor/prices/save",
        {},
        {"category": sample["category"], "item_key": item_key, "rate_pkr": -50, "city": "Lahore", "effective_from": "2026-12-01"},
        con_user,
    )
    assert st_bad == 422

    # Valid rate > +25% triggers flagged=True in admin queue
    new_rate = round(cur_rate * 1.35, 2)
    st_ok, ok_body, _ = C.handle_user(
        "POST",
        "/api/contractor/prices/save",
        {},
        {
            "category": sample["category"],
            "item_key": item_key,
            "rate_pkr": new_rate,
            "city": "Lahore",
            "effective_from": "2026-12-01",
            "notes": "Dealer quote #42",
        },
        con_user,
    )
    assert st_ok == 200
    sid = ok_body["item"]["id"]

    # Duplicate pending row for same item + city blocked (409)
    st_dup, _, _ = C.handle_user(
        "POST",
        "/api/contractor/prices/save",
        {},
        {"category": sample["category"], "item_key": item_key, "rate_pkr": new_rate + 10, "city": "Lahore", "effective_from": "2026-12-01"},
        con_user,
    )
    assert st_dup == 409

    # Admin sees submission with diff_pct and flagged=True
    st_sub, sub_body, _ = B2.costs_submissions(admin, {}, {}, "127.0.0.1")
    assert st_sub == 200
    row = sub_body["items"][0]
    assert row["id"] == sid
    assert row["flagged"] is True
    assert row["diff_pct"] > 20.0

    # Admin approves submission -> does NOT silently change _costs() yet
    st_dec, dec_body, _ = B2.costs_submission_decide(admin, {}, {"id": sid, "decision": "approve", "reason": "Verified dealer receipt"}, "127.0.0.1")
    assert st_dec == 200 and dec_body["status"] == "approved"
    matched_before = B2._match_cost_row(item_key, "Lahore")
    assert float(matched_before["rate_pkr"]) == cur_rate

    # Preview diff & apply approved rates
    st_prev, prev_body, _ = B2.costs_apply_preview(admin, {}, {}, "127.0.0.1")
    assert st_prev == 200 and prev_body["total"] == 1
    st_app, app_body, _ = B2.costs_apply_approved(admin, {}, {"reason": "Apply verified Lahore rate"}, "127.0.0.1")
    assert st_app == 200 and app_body["applied"] == 1

    matched_after = B2._match_cost_row(item_key, "Lahore")
    assert float(matched_after["rate_pkr"]) == new_rate
    chk = B2.contractor_check_for_city("Lahore")
    assert chk and chk["count"] == 1


def test_reviewer_can_message_homeowner_from_shared_project():
    ho = _make_user("ho_sh@example.com", "Homeowner Share", "customer")
    con_user = _make_user("con_sh@example.com", "Contractor Share", "contractor")
    P.record_design(
        {"project_id": "archi_sh_msg_1", "status": "PASS", "success": True, "brief": "5 marla", "project_title": "5 Marla House", "images": {"g": "x.png"}},
        ho["id"],
        None,
        "generate",
        "",
    )
    pid = P.root_for("archi_sh_msg_1")
    with connect() as con:
        con.execute(
            "INSERT INTO project_shares (id, root_id, owner_id, user_id, message, created_at) VALUES (?,?,?,?,?,?)",
            (C._id("sh"), pid, ho["id"], con_user["id"], "Please check grey structure cost", time.time()),
        )

    with connect() as con:       # professionals open shared designs only once they are verified
        con.execute("INSERT INTO verifications (id, user_id, kind, status, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                    ("ver_con_sh", con_user["id"], "contractor", "approved", time.time(), time.time()))

    info = P.share_info(pid, con_user["id"])
    assert info and info["owner"]["name"] == "Homeowner Share"
    assert info["share_message"] == "Please check grey structure cost"

    st, body, _ = C.handle_user(
        "POST",
        "/api/messages/send",
        {},
        {"project_id": pid, "text": "Estimated grey structure is PKR 2,400/sq ft."},
        con_user,
    )
    assert st == 200
    assert body["conversation_id"]
