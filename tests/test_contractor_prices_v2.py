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

    # Approving needs no second step: the price is in use at once, and the contractor is told
    st_dec, dec_body, _ = B2.costs_submission_decide(admin, {}, {"id": sid, "decision": "approve", "reason": "Verified dealer receipt"}, "127.0.0.1")
    assert st_dec == 200 and dec_body["status"] == "approved" and dec_body["in_use"] is True
    assert float(B2._match_cost_row(item_key, "Lahore")["rate_pkr"]) == new_rate
    chk = B2.contractor_check_for_city("Lahore")
    assert chk and chk["count"] == 1
    with connect() as con:
        assert con.execute("SELECT COUNT(*) AS n FROM notices WHERE user_id=?", (con_user["id"],)).fetchone()["n"] == 1
    # the same row cannot be decided twice
    with pytest.raises(A.ApiError):
        B2.costs_submission_decide(admin, {}, {"id": sid, "decision": "reject", "reason": "Changed my mind"}, "127.0.0.1")


def _people():
    con_user, admin = _make_user("c2@example.com", "Karachi Builders", "contractor"), _make_user("adm2@example.com", "Admin Two", "admin")
    with connect() as con:
        con.execute("INSERT INTO user_flags (user_id, scopes) VALUES (?,?)", (admin["id"], '["super_admin"]'))
    admin["scopes"] = ["super_admin"]
    _verify_contractor(con_user["id"])
    return con_user, admin


def _propose(con_user, key, rate, city, category="material"):
    st, body, _ = C.handle_user("POST", "/api/contractor/prices/save", {}, {"category": category, "item_key": key, "rate_pkr": rate,
                                "city": city, "effective_from": "2027-01-01", "notes": "Dealer bill"}, con_user)
    assert st == 200, body
    return body["item"]["id"]


def _sample():
    import json
    return json.load(open("data/costs/sample_quantities.json", encoding="utf-8"))["quantities"]


def test_an_approved_price_moves_only_its_own_city():
    """Before: approving a Karachi price rewrote the Lahore row, so Lahore lost its cement rate."""
    from generation.design_cost import estimate
    con_user, admin = _people()
    q = _sample()
    lahore, karachi = (estimate({}, city=c, quantities=q) for c in ("Lahore", "Karachi"))
    sid = _propose(con_user, "cost_063", 1600, "Karachi")          # cost_063 is the Lahore cement row
    assert estimate({}, city="Karachi", quantities=q)["summary"] == karachi["summary"]      # pending changes nothing
    B2.costs_submission_decide(admin, {}, {"id": sid, "decision": "approve", "reason": "Bill checked"}, "ip")
    k2, l2 = (estimate({}, city=c, quantities=q) for c in ("Karachi", "Lahore"))
    assert l2["summary"] == lahore["summary"]
    cement = next(b for b in k2["boq"] if "Cement" in b["item"])
    assert cement["rate_pkr"] == 1600 and cement["contractor"] == "Karachi Builders"
    assert k2["summary"]["grand_total_pkr"] != karachi["summary"]["grand_total_pkr"]
    assert k2["contractor_prices"] and not l2["contractor_prices"]
    # taken back: the sourced rate is used again
    B2.costs_submission_withdraw(admin, {}, {"id": sid, "reason": "Dealer corrected it"}, "ip")
    assert estimate({}, city="Karachi", quantities=q)["summary"] == karachi["summary"]


def test_a_saved_design_is_priced_again_after_an_approval():
    from generation.design_cost import estimate, reprice
    con_user, admin = _people()
    saved = {"project_id": "x", "design_cost": estimate({}, city="Lahore", quantities=_sample())}
    assert reprice(saved) is saved
    was = saved["design_cost"]["summary"]["grand_total_pkr"]
    sid = _propose(con_user, "cost_064", 400, "Lahore")            # steel per kg, was 305
    out = B2.costs_submission_decide(admin, {}, {"id": sid, "decision": "approve", "reason": "Mill quotation"}, "ip")[1]
    now = reprice(saved)
    steel = next(b for b in now["design_cost"]["boq"] if "Steel" in b["item"])
    assert steel["rate_pkr"] == 400
    assert now["total_cost_pkr"] == now["design_cost"]["summary"]["grand_total_pkr"] > was == now["design_cost"]["previous_total_pkr"]
    assert saved["design_cost"]["summary"]["grand_total_pkr"] == was       # the saved file keeps what it said
    assert out["sample_after_pkr"] > out["sample_before_pkr"]


def test_a_rejected_price_changes_nothing():
    con_user, admin = _people()
    sid = _propose(con_user, "cost_064", 900, "Lahore")
    B2.costs_submission_decide(admin, {}, {"id": sid, "decision": "reject", "reason": "Three times the market"}, "ip")
    assert float(B2._match_cost_row("cost_064", "Lahore")["rate_pkr"]) == 305


def test_an_approved_rate_per_sq_ft_is_shown_beside_the_builders():
    from generation import builder_quotes as bq
    con_user, admin = _people()
    key = next(c["item_key"] for c in C._price_catalog() if c["label"] == "Grey structure with material, standard finish")
    sid = _propose(con_user, key, 3150, "Quetta")
    B2.costs_submission_decide(admin, {}, {"id": sid, "decision": "approve", "reason": "Two signed BOQs"}, "ip")
    got = bq.approved("Quetta", 2000)
    assert [(g["builder"], g["scope"], g["low"], g["total_low"]) for g in got] == [("Karachi Builders", "grey", 3150, 6_300_000)]
    assert bq.approved("Lahore", 2000) == []


def test_price_list_has_one_line_per_item():
    cat = C._price_catalog()
    assert len({c["label"] + c["unit"] for c in cat}) == len(cat) and {c["kind"] for c in cat} == {"material", "labour", "rate"}


def test_builder_page_check_finds_a_changed_rate(tmp_path, monkeypatch):
    from generation import builder_quotes as bq
    monkeypatch.setenv("ARCHAI_OUTPUT_DIR", str(tmp_path))
    con_user, admin = _people()
    url = "https://acco.com.pk/grey-structure-construction-lahore/"

    def page(u):
        if u == url:
            return "<script>2800 3500</script><p>Grey structure rate: PKR 3,100 to 3,700 per sq ft</p>".encode()
        if "avenir" in u:
            raise TimeoutError
        return " ".join(f"{float(r['low_pkr_sqft']):,.0f} {float(r['high_pkr_sqft']):,.0f}" for r in bq.rows() if r["url"] == u).encode()
    bq.refresh(fetch=page)
    got = {i["id"]: i for i in bq.admin_list()["items"]}
    acco = next(i for i in got.values() if i["url"] == url)
    assert acco["state"] == "changed" and acco["found"] == [{"low": 3100.0, "high": 3700.0}]
    assert next(i for i in got.values() if "Avenir" in i["builder"])["state"] == "no_page"
    assert next(i for i in got.values() if "Naafay" in i["builder"])["state"] == "same"
    shown = next(i for i in bq.published("Lahore", 1000)["items"] if i["id"] == acco["id"])
    assert shown["changed"] and shown["low"] == 2800                      # never replaced by itself
    st, _, _ = B2.costs_market_save(admin, {}, {"id": acco["id"], "low": 3100, "high": 3700, "page_date": "2027-01-01", "reason": "Read on the page"}, "ip")
    shown = next(i for i in bq.published("Lahore", 1000)["items"] if i["id"] == acco["id"])
    assert st == 200 and shown["low"] == 3100 and not shown["changed"]


def test_builder_rate_needs_a_real_address():
    _, admin = _people()
    with pytest.raises(A.ApiError) as e:
        B2.costs_market_save(admin, {}, {"builder": "X", "city": "Quetta", "scope": "grey", "low": 3000, "high": 3000, "url": "http://x", "reason": "New builder"}, "ip")
    assert e.value.extra["field_errors"] == {"url": "https address of the page"}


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
