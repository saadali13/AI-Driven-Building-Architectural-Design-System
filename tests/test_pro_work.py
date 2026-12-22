from __future__ import annotations

import os
import time
import pytest

from store import db, pro_work


@pytest.fixture()
def users(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    pro_work.init_pro_tables()
    now = time.time()
    with db.connect() as c:
        c.execute(
            "INSERT INTO users(id, email, name, role, pw_hash, created_at) VALUES(1, 'h1@test.pk', 'Homeowner One', 'homeowner', 'x', ?)",
            (now,),
        )
        c.execute(
            "INSERT INTO users(id, email, name, role, pw_hash, created_at) VALUES(2, 'h2@test.pk', 'Homeowner Two', 'homeowner', 'x', ?)",
            (now,),
        )
        c.execute(
            "INSERT INTO users(id, email, name, role, pw_hash, created_at) VALUES(3, 'a1@test.pk', 'Architect One', 'architect', 'x', ?)",
            (now,),
        )
        c.execute(
            "INSERT INTO users(id, email, name, role, pw_hash, created_at) VALUES(4, 'c1@test.pk', 'Contractor One', 'contractor', 'x', ?)",
            (now,),
        )
        c.execute(
            "INSERT INTO users(id, email, name, role, pw_hash, created_at) VALUES(5, 'a2@test.pk', 'Unverified Arch', 'architect', 'x', ?)",
            (now,),
        )
        c.execute(
            "INSERT INTO verifications(id, user_id, kind, status, submitted_at, decided_at, created_at, updated_at) VALUES('v-arch', 3, 'architect', 'approved', ?, ?, ?, ?)",
            (now, now, now, now),
        )
        c.execute(
            "INSERT INTO verifications(id, user_id, kind, status, submitted_at, decided_at, created_at, updated_at) VALUES('v-con', 4, 'contractor', 'approved', ?, ?, ?, ?)",
            (now, now, now, now),
        )
    return {
        "h1": {"id": 1, "email": "h1@test.pk", "name": "Homeowner One", "role": "homeowner"},
        "h2": {"id": 2, "email": "h2@test.pk", "name": "Homeowner Two", "role": "homeowner"},
        "arch": {"id": 3, "email": "a1@test.pk", "name": "Architect One", "role": "architect"},
        "con": {"id": 4, "email": "c1@test.pk", "name": "Contractor One", "role": "contractor"},
        "arch_unv": {"id": 5, "email": "a2@test.pk", "name": "Unverified Arch", "role": "architect"},
    }


def test_unauthenticated_returns_401(users):
    st, body, _ = pro_work.handle_pro("GET", "/api/pro/jobs", {}, {}, None)
    assert st == 401
    assert body["success"] is False


def test_wrong_role_returns_403(users):
    # Architect cannot post a homeowner job
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/jobs", {}, {"title": "10 Marla Design"}, users["arch"])
    assert st == 403

    # Homeowner cannot submit a pro bid
    st2, _, _ = pro_work.handle_pro("POST", "/api/pro/bids", {}, {"job_id": 1, "amount": 50000}, users["h1"])
    assert st2 == 403


def test_other_user_gets_404(users):
    st, res, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/jobs",
        {},
        {"title": "10 Marla CDA House", "city": "Islamabad", "plot_size": "10 Marla", "budget_min": 100000, "budget_max": 200000},
        users["h1"],
    )
    assert st == 201
    jid = res["job"]["id"]

    # Another homeowner trying to close h1's job gets 404
    st_close, _, _ = pro_work.handle_pro("POST", "/api/pro/jobs/close", {}, {"job_id": jid}, users["h2"])
    assert st_close == 404

    # Architect bids, then h2 tries to decide on h1's job -> 404
    st_bid, bid_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": jid, "amount": 150000, "days": 10, "message": "Ready"}, users["arch"]
    )
    assert st_bid == 201
    st_dec, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids/decide", {}, {"bid_id": bid_res["bid"]["id"], "decision": "accept"}, users["h2"]
    )
    assert st_dec == 404


def test_full_pro_work_happy_paths(users):
    # 1. Jobs: create, list, detail
    st, res, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/jobs",
        {},
        {"title": "10 Marla Full Design", "kind": "full_design", "city": "Islamabad", "plot_size": "10 Marla", "budget_min": 150000, "budget_max": 250000},
        users["h1"],
    )
    assert st == 201
    jid = res["job"]["id"]

    st, jobs_list, _ = pro_work.handle_pro("GET", "/api/pro/jobs", {"city": "islamabad"}, {}, users["arch"])
    assert st == 200 and len(jobs_list["items"]) == 1

    st, detail, _ = pro_work.handle_pro("GET", "/api/pro/jobs/detail", {"id": str(jid)}, {}, users["h1"])
    assert st == 200 and detail["job"]["id"] == jid

    # 2. Bids: create, mine, decide (accept -> creates contract)
    st, bid_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": jid, "amount": 180000, "days": 14, "message": "PCATP architect"}, users["arch"]
    )
    assert st == 201
    bid_id = bid_res["bid"]["id"]

    st, mine_bids, _ = pro_work.handle_pro("GET", "/api/pro/bids/mine", {}, {}, users["arch"])
    assert st == 200 and len(mine_bids["items"]) == 1

    st, dec_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids/decide", {}, {"bid_id": bid_id, "decision": "accept"}, users["h1"]
    )
    assert st == 200 and dec_res["contract"]["pro_id"] == users["arch"]["id"]
    cid = dec_res["contract"]["id"]

    # 3. Contracts & Milestones: create -> submit -> approve -> mark_paid
    st, contracts_res, _ = pro_work.handle_pro("GET", "/api/pro/contracts/mine", {}, {}, users["h1"])
    assert st == 200 and len(contracts_res["items"]) == 1

    st, m_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "create", "contract_id": cid, "title": "Concept Floor Plans", "amount": 90000}, users["h1"]
    )
    assert st == 201
    mid = m_res["milestone"]["id"]

    st, _ , _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "submit", "milestone_id": mid, "evidence": ["/output/plan_v1.pdf"]}, users["arch"]
    )
    assert st == 200

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "approve", "milestone_id": mid}, users["h1"]
    )
    assert st == 200

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "mark_paid", "milestone_id": mid}, users["h1"]
    )
    assert st == 200

    st, ms_list, _ = pro_work.handle_pro("GET", "/api/pro/milestones", {"contract_id": str(cid)}, {}, users["arch"])
    assert st == 200 and ms_list["items"][0]["status"] == "paid"

    # Non-participant h2 gets 404 on milestones
    st_404, _, _ = pro_work.handle_pro("GET", "/api/pro/milestones", {"contract_id": str(cid)}, {}, users["h2"])
    assert st_404 == 404

    # 4. Quotations & Contractor Site Logs (con first bids on an h1 job so h1 is con's client)
    st, cj_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/jobs", {}, {"title": "5 Marla Grey", "kind": "construction", "city": "Lahore"}, users["h1"]
    )
    assert st == 201
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": cj_res["job"]["id"], "amount": 320000, "days": 60}, users["con"]
    )
    assert st == 201

    st, q_res, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/quotations",
        {},
        {
            "client_id": users["h1"]["id"],
            "title": "5 Marla Grey Structure",
            "send": True,
            "items": [{"description": "Brick Masonry", "qty": 1000, "unit": "cu.ft", "rate": 320}],
        },
        users["con"],
    )
    assert st == 201 and q_res["quotation"]["total"] == 320000
    qid = q_res["quotation"]["id"]

    st, q_dec, _ = pro_work.handle_pro(
        "POST", "/api/pro/quotations/decide", {}, {"quotation_id": qid, "decision": "accept"}, users["h1"]
    )
    assert st == 200 and q_dec["contract"]["pro_id"] == users["con"]["id"]
    con_cid = q_dec["contract"]["id"]

    st, sl_res, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/site_logs",
        {},
        {"contract_id": con_cid, "stage": "foundation", "percent": 25, "note": "PCC poured", "photos": ["/output/demo.png"]},
        users["con"],
    )
    assert st == 201 and sl_res["site_log"]["percent"] == 25

    st, sl_list, _ = pro_work.handle_pro("GET", "/api/pro/site_logs", {"contract_id": str(con_cid)}, {}, users["h1"])
    assert st == 200 and len(sl_list["items"]) == 1

    # 5. Consultations, Portfolio, Availability, Stats
    st, c_res, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/consultations",
        {},
        {"action": "request", "pro_id": users["arch"]["id"], "start_at": "2026-12-10T11:00", "minutes": 45, "mode": "video"},
        users["h1"],
    )
    assert st == 201
    con_id = c_res["consultation"]["id"]
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "confirm", "consultation_id": con_id}, users["arch"])
    assert st == 200

    st, p_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/portfolio", {}, {"title": "F-11 Modern Villa", "city": "Islamabad", "year": "2025", "plot_size": "10 Marla"}, users["arch"]
    )
    assert st == 201
    st, av_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/availability", {}, {"slots": [{"weekday": 1, "start_hhmm": "10:00", "end_hhmm": "17:00"}]}, users["arch"]
    )
    assert st == 200 and len(av_res["items"]) == 1

    st, stats, _ = pro_work.handle_pro("GET", "/api/pro/stats", {}, {}, users["arch"])
    assert st == 200 and stats["earnings_paid_pkr"] == 90000
    assert stats["earnings_this_month_pkr"] == 90000
    assert stats["milestones_waiting"] == 0


def test_consultation_spoofing_rejected(users):
    # Homeowner cannot pass client_id (even own or another homeowner's) or both ids
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "pro_id": users["arch"]["id"], "client_id": users["h2"]["id"], "start_at": "2026-12-10T11:00"},
        users["h1"],
    )
    assert st == 403

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "client_id": users["h2"]["id"], "start_at": "2026-12-10T11:00"},
        users["h1"],
    )
    assert st == 403

    # Pro cannot pass pro_id
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "pro_id": users["con"]["id"], "client_id": users["h1"]["id"], "start_at": "2026-12-10T11:00"},
        users["arch"],
    )
    assert st == 403

    # Wrong target role -> 403 (homeowner targeting another homeowner; pro targeting another pro; missing user)
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "pro_id": users["h2"]["id"], "start_at": "2026-12-10T11:00"},
        users["h1"],
    )
    assert st == 403

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "client_id": users["con"]["id"], "start_at": "2026-12-10T11:00"},
        users["arch"],
    )
    assert st == 403

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "pro_id": 9999, "start_at": "2026-12-10T11:00"},
        users["h1"],
    )
    assert st == 403

    # Notes > 2000 chars -> 400
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "pro_id": users["arch"]["id"], "start_at": "2026-12-10T11:00", "notes": "x" * 2001},
        users["h1"],
    )
    assert st == 400


def test_milestone_state_machine(users):
    with db.connect() as c:
        now = time.time()
        cur = c.execute(
            "INSERT INTO pro_contracts(client_id, pro_id, title, total, status, created_at, updated_at) VALUES(?,?,?,?,'active',?,?)",
            (users["h1"]["id"], users["arch"]["id"], "SM Contract", 100000, now, now),
        )
        cid = cur.lastrowid

    st, m_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "create", "contract_id": cid, "title": "Phase 1", "amount": 50000}, users["h1"]
    )
    assert st == 201
    mid = m_res["milestone"]["id"]

    # Illegal moves from pending
    for bad in ("approve", "reject", "mark_paid"):
        st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": bad, "milestone_id": mid}, users["h1"])
        assert st == 409

    # pending -> submitted
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "submit", "milestone_id": mid}, users["arch"])
    assert st == 200

    # Illegal moves from submitted
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "submit", "milestone_id": mid}, users["arch"])
    assert st == 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "mark_paid", "milestone_id": mid}, users["h1"])
    assert st == 409

    # submitted -> rejected -> submitted
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "reject", "milestone_id": mid}, users["h1"])
    assert st == 200
    for bad in ("approve", "reject", "mark_paid"):
        st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": bad, "milestone_id": mid}, users["h1"])
        assert st == 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "submit", "milestone_id": mid}, users["arch"])
    assert st == 200

    # submitted -> approved (final for review; title/amount locked)
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "approve", "milestone_id": mid}, users["h1"])
    assert st == 200

    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "submit", "milestone_id": mid}, users["arch"])
    assert st == 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "reject", "milestone_id": mid}, users["h1"])
    assert st == 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "approve", "milestone_id": mid}, users["h1"])
    assert st == 409
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "update", "milestone_id": mid, "title": "Hacked", "amount": 999999}, users["h1"]
    )
    assert st == 409

    # approved -> paid
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "mark_paid", "milestone_id": mid}, users["h1"])
    assert st == 200
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "submit", "milestone_id": mid}, users["arch"])
    assert st == 409


def test_evidence_and_notes_validation(users):
    with db.connect() as c:
        now = time.time()
        cur = c.execute(
            "INSERT INTO pro_contracts(client_id, pro_id, title, total, status, created_at, updated_at) VALUES(?,?,?,?,'active',?,?)",
            (users["h1"]["id"], users["con"]["id"], "Site Contract", 100000, now, now),
        )
        cid = cur.lastrowid
        mcur = c.execute(
            "INSERT INTO pro_milestones(contract_id, title, amount, status, evidence_json, created_at, updated_at) VALUES(?,?,?,'pending','[]',?,?)",
            (cid, "Foundation", 50000, now, now),
        )
        mid = mcur.lastrowid

    # data: URI rejected on milestone and site log
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {},
        {"action": "submit", "milestone_id": mid, "evidence": ["data:image/png;base64,AAAA"]},
        users["con"],
    )
    assert st == 400

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/site_logs", {},
        {"contract_id": cid, "stage": "foundation", "percent": 10, "note": "ok", "photos": ["data:image/jpeg;base64,AAAA"]},
        users["con"],
    )
    assert st == 400

    # >10 items rejected, >500 chars item rejected, >2000 chars note rejected
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/site_logs", {},
        {"contract_id": cid, "stage": "foundation", "percent": 10, "note": "ok", "photos": [f"/output/{i}.png" for i in range(11)]},
        users["con"],
    )
    assert st == 400

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/site_logs", {},
        {"contract_id": cid, "stage": "foundation", "percent": 10, "note": "ok", "photos": ["https://example.com/" + "a" * 500]},
        users["con"],
    )
    assert st == 400

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/site_logs", {},
        {"contract_id": cid, "stage": "foundation", "percent": 10, "note": "n" * 2001, "photos": []},
        users["con"],
    )
    assert st == 400


def test_bid_rules_and_verification(users):
    # Unverified pro cannot bid or send quotation -> 403 "Get verified first"
    st, j_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/jobs", {}, {"title": "10 Marla Design", "city": "Lahore", "plot_size": "10 Marla"}, users["h1"]
    )
    assert st == 201
    jid = j_res["job"]["id"]

    st, b_err, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": jid, "amount": 120000, "days": 14}, users["arch_unv"]
    )
    assert st == 403 and b_err["error"] == "Get verified first"

    st, q_err, _ = pro_work.handle_pro(
        "POST", "/api/pro/quotations", {},
        {"client_id": users["h1"]["id"], "title": "Quote", "items": [{"description": "Design", "qty": 1, "unit": "job", "rate": 50000}]},
        users["arch_unv"],
    )
    assert st == 403 and q_err["error"] == "Get verified first"

    # Owner cannot bid on own job
    with db.connect() as c:
        now = time.time()
        own_job = c.execute(
            "INSERT INTO pro_jobs(owner_id, kind, title, status, created_at, updated_at) VALUES(?,?,?,?,?,?)",
            (users["arch"]["id"], "full_design", "Self Job", "open", now, now),
        ).lastrowid
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": own_job, "amount": 100000, "days": 7}, users["arch"]
    )
    assert st == 403

    # Verified pro bids twice on same job -> updates first bid
    st, b1, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": jid, "amount": 150000, "days": 14}, users["arch"]
    )
    assert st == 201
    st, b2, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": jid, "amount": 140000, "days": 12}, users["arch"]
    )
    assert st == 200 and b2["bid"]["id"] == b1["bid"]["id"] and b2["bid"]["amount"] == 140000

    # Second verified pro (contractor) also bids; accepting arch's bid closes job, rejects con's bid, and notifies con
    st, b_con, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": jid, "amount": 160000, "days": 15}, users["con"]
    )
    assert st == 201

    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids/decide", {}, {"bid_id": b1["bid"]["id"], "decision": "accept"}, users["h1"]
    )
    assert st == 200

    with db.connect() as c:
        job_row = c.execute("SELECT status FROM pro_jobs WHERE id=?", (jid,)).fetchone()
        con_bid_row = c.execute("SELECT status FROM pro_bids WHERE id=?", (b_con["bid"]["id"],)).fetchone()
        con_notices = c.execute("SELECT title, link FROM notices WHERE user_id=?", (users["con"]["id"],)).fetchall()
    assert job_row["status"] == "awarded"
    assert con_bid_row["status"] == "rejected"
    assert any("rejected" in n["title"].lower() and n["link"].startswith("/app/contractor/") for n in con_notices)

    # Bid on awarded/closed job rejected
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": jid, "amount": 110000, "days": 10}, users["con"]
    )
    assert st == 400


def test_milestone_update_and_consultation_state_machine(users):
    # Milestone update: allowed in pending & rejected (notifies other party), 409 in submitted/approved/paid
    with db.connect() as c:
        now = time.time()
        cid = c.execute(
            "INSERT INTO pro_contracts(client_id, pro_id, title, total, status, created_at, updated_at) VALUES(?,?,?,?,'active',?,?)",
            (users["h1"]["id"], users["arch"]["id"], "Update Contract", 100000, now, now),
        ).lastrowid
    st, m_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "create", "contract_id": cid, "title": "Draft", "amount": 40000}, users["h1"]
    )
    assert st == 201
    mid = m_res["milestone"]["id"]

    # Update in pending -> 200 and notifies arch
    st, u1, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "update", "milestone_id": mid, "title": "Draft v2", "amount": 45000}, users["h1"]
    )
    assert st == 200 and u1["milestone"]["amount"] == 45000
    with db.connect() as c:
        arch_notices = c.execute("SELECT title, link FROM notices WHERE user_id=?", (users["arch"]["id"],)).fetchall()
    assert any("updated" in n["title"].lower() and n["link"] == "/app/architect/clients" for n in arch_notices)

    # Submit -> update in submitted must return 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "submit", "milestone_id": mid}, users["arch"])
    assert st == 200
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "update", "milestone_id": mid, "amount": 90000}, users["h1"]
    )
    assert st == 409

    # Reject -> update in rejected allowed (200)
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/milestones", {}, {"action": "reject", "milestone_id": mid}, users["h1"])
    assert st == 200
    st, u2, _ = pro_work.handle_pro(
        "POST", "/api/pro/milestones", {}, {"action": "update", "milestone_id": mid, "amount": 42000}, users["h1"]
    )
    assert st == 200 and u2["milestone"]["amount"] == 42000

    # Consultation state machine: requested_by, confirm by OTHER side only, done by pro from confirmed, cancel from requested/confirmed
    st, c1, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "pro_id": users["arch"]["id"], "start_at": "2026-12-15T10:00"},
        users["h1"],
    )
    assert st == 201 and c1["consultation"]["requested_by"] == users["h1"]["id"]
    cid1 = c1["consultation"]["id"]

    # Requester cannot confirm own request -> 409; done from requested -> 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "confirm", "consultation_id": cid1}, users["h1"])
    assert st == 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "done", "consultation_id": cid1}, users["arch"])
    assert st == 409

    # Other party confirms -> 200; double confirm -> 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "confirm", "consultation_id": cid1}, users["arch"])
    assert st == 200
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "confirm", "consultation_id": cid1}, users["h1"])
    assert st == 409

    # Client cannot mark done -> 409; pro marks done -> 200; cancel from done -> 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "done", "consultation_id": cid1}, users["h1"])
    assert st == 409
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "done", "consultation_id": cid1}, users["arch"])
    assert st == 200
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "cancel", "consultation_id": cid1}, users["h1"])
    assert st == 409

    # Cancel from requested -> 200
    st, c2, _ = pro_work.handle_pro(
        "POST", "/api/pro/consultations", {},
        {"action": "request", "client_id": users["h1"]["id"], "start_at": "2026-12-16T10:00"},
        users["arch"],
    )
    assert st == 201 and c2["consultation"]["requested_by"] == users["arch"]["id"]
    st, _, _ = pro_work.handle_pro("POST", "/api/pro/consultations", {}, {"action": "cancel", "consultation_id": c2["consultation"]["id"]}, users["h1"])
    assert st == 200


def test_portfolio_edit_hide_and_clients_picker(users):
    # Add, update, toggle_hide on portfolio
    st, p_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/portfolio", {},
        {"title": "Bahria Town 10M", "city": "Lahore", "year": "2025", "plot_size": "10 Marla"},
        users["con"],
    )
    assert st == 201 and p_res["item"]["hidden"] is False
    pid = p_res["item"]["id"]

    st, u_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/portfolio", {},
        {"action": "update", "id": pid, "title": "Bahria Town 10M Updated", "city": "Islamabad"},
        users["con"],
    )
    assert st == 200 and u_res["item"]["title"] == "Bahria Town 10M Updated"

    st, h_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/portfolio", {}, {"action": "toggle_hide", "id": pid}, users["con"]
    )
    assert st == 200 and h_res["item"]["hidden"] is True

    # Owner sees hidden item; another user does not
    st, own_list, _ = pro_work.handle_pro("GET", "/api/pro/portfolio", {}, {}, users["con"])
    assert st == 200 and len(own_list["items"]) == 1
    st, pub_list, _ = pro_work.handle_pro("GET", "/api/pro/portfolio", {"pro_id": str(users["con"]["id"])}, {}, users["h1"])
    assert st == 200 and len(pub_list["items"]) == 0

    # Clients picker returns homeowners from contracts & bids
    st, j_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/jobs", {}, {"title": "Client Picker Job", "city": "Lahore"}, users["h1"]
    )
    assert st == 201
    pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": j_res["job"]["id"], "amount": 200000, "days": 20}, users["con"]
    )
    st, cl_res, _ = pro_work.handle_pro("GET", "/api/pro/clients", {}, {}, users["con"])
    assert st == 200 and any(c["id"] == users["h1"]["id"] for c in cl_res["items"])


def test_postgres_schema_for_backend(monkeypatch):
    monkeypatch.setattr(db, "backend", lambda: "postgres")
    ddl = pro_work._schema_for_backend()
    assert "AUTOINCREMENT" not in ddl
    assert "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY" in ddl
    assert "DOUBLE PRECISION" in ddl
    assert "requested_by INTEGER NOT NULL DEFAULT 0" in ddl
    assert "hidden INTEGER NOT NULL DEFAULT 0" in ddl
    stmts = [s.strip() for s in ddl.split(";") if s.strip()]
    assert len(stmts) == 9


def test_stranger_client_rejected_on_quotation_and_consultation(users):
    # arch has no contract or bid with h2 -> quotation and consultation must return 403
    st_q, q_err, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/quotations",
        {},
        {
            "client_id": users["h2"]["id"],
            "title": "Unsolicited Quote",
            "items": [{"description": "Design", "qty": 1, "unit": "job", "rate": 50000}],
        },
        users["arch"],
    )
    assert st_q == 403 and q_err["error"] == "You can only send this to your own clients."

    st_c, c_err, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/consultations",
        {},
        {"action": "request", "client_id": users["h2"]["id"], "start_at": "2026-12-20T10:00"},
        users["arch"],
    )
    assert st_c == 403 and c_err["error"] == "You can only send this to your own clients."


def test_pro_clients_privacy_email_only_for_contracts(users):
    # h1 has a contract with arch; h2 only has a job that arch bid on
    with db.connect() as c:
        now = time.time()
        c.execute(
            "INSERT INTO pro_contracts(client_id, pro_id, title, total, status, created_at, updated_at) VALUES(?,?,?,?,'active',?,?)",
            (users["h1"]["id"], users["arch"]["id"], "Contracted House", 100000, now, now),
        )
    st, j_res, _ = pro_work.handle_pro(
        "POST", "/api/pro/jobs", {}, {"title": "Bid Only Job", "city": "Islamabad"}, users["h2"]
    )
    assert st == 201
    st, _, _ = pro_work.handle_pro(
        "POST", "/api/pro/bids", {}, {"job_id": j_res["job"]["id"], "amount": 90000, "days": 10}, users["arch"]
    )
    assert st == 201

    st, cl_res, _ = pro_work.handle_pro("GET", "/api/pro/clients", {}, {}, users["arch"])
    assert st == 200
    by_id = {c["id"]: c for c in cl_res["items"]}
    assert by_id[users["h1"]["id"]]["source"] == "contract"
    assert by_id[users["h1"]["id"]].get("email") == "h1@test.pk"
    assert by_id[users["h2"]["id"]]["source"] == "bid"
    assert "email" not in by_id[users["h2"]["id"]]
