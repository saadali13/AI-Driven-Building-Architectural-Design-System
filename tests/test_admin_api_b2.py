"""Admin batch 2 (store/admin_api_b2.py): analytics, reports, templates, datasets, regulations, costs, AI services.
Uses small sample files in tmp_path; never reads or writes the real data/ files, output/ or .env."""
import json
import time

import pytest

R = {"reason": "testing batch two"}


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.setenv("ARCHAI_LOGS_DIR", str(tmp_path / "logs"))
    import os
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, admin_api, admin_api_b2 as B, knowledge, settings
    settings.invalidate()
    knowledge.invalidate()
    data = tmp_path / "data"
    data.mkdir()
    rules = [{"rule_id": "R0001", "authority": "LDA", "parameter": "front_setback_ft", "value": 5.0, "value_unit": "ft",
              "status": "verified_quote", "document": "LDA BZR 2019", "pdf_page": 12, "quote": "Less than 5-Marla 5 ft",
              "plot_min_marla": 0, "plot_max_marla": 5},
             {"rule_id": "R0002", "authority": "CDA", "parameter": "max_coverage_pct", "value": 65, "value_unit": "%",
              "status": "secondary_copy_image_read_needs_check"}]
    costs = [{"cost_id": "cost_001", "city": "Lahore", "category": "composite_rate", "item_en": "Grey structure",
              "unit": "per sq ft covered", "rate_pkr": 2874, "rate_date": "2026-10-16", "status": "published_secondary",
              "source": {"document": "which.pk guide"}},
             {"cost_id": "cost_002", "city": "Islamabad", "category": "material_only", "item_en": "Cement bag",
              "unit": "per bag", "rate_pkr": 1400, "rate_date": "2025-01-01", "status": "published_secondary"}]
    docs = [{"id": "regulations:lda_bzr2019:p1:1", "collection": "regulations", "text": "setback rules",
             "meta": {"authority": "LDA", "doc_id": "lda_bzr2019"}, "citation": {"type": "regulatory source", "document": "LDA BZR"}},
            {"id": "qa:d9_qa:1", "collection": "examples", "text": "q and a", "meta": {"doc_id": "d9_qa"},
             "citation": {"type": "synthetic"}}]
    for name, rows in (("rules.jsonl", rules), ("costs.jsonl", costs), ("docs.jsonl", docs),
                       ("factors.jsonl", [{"factor_id": "qf_001", "element": "RCC slab", "coefficient": 0.4167,
                                            "status": "needs_engineer_review"}])):
        (data / name).write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    monkeypatch.setattr(B, "RULES_PATH", data / "rules.jsonl")
    monkeypatch.setattr(B, "COSTS_PATH", data / "costs.jsonl")
    monkeypatch.setattr(B, "DOCS_PATH", data / "docs.jsonl")
    monkeypatch.setattr(B, "FACTORS_PATH", data / "factors.jsonl")
    monkeypatch.setattr(B, "VERIFIED_DIR", tmp_path / "dataset" / "verified_designs")
    monkeypatch.setattr(B, "ROOT", tmp_path)
    monkeypatch.setattr(B, "STATIC_TEMPLATES", [{"id": "tpl_5m", "name": "5 Marla Modern", "plot_width_ft": 25,
                                                 "plot_length_ft": 45, "floors": 2, "bedrooms": 3, "bathrooms": 3,
                                                 "style": "modern", "prompt": "5 marla modern house 25x45 with 3 bedrooms"}])
    monkeypatch.setattr(B, "VALIDATE_FN", lambda prompt: {"status": "PASS", "project_id": "archi_x",
                                                          "consistency": {"ok": True}, "images": {"g": "/o/g.png"}})
    monkeypatch.setattr(B, "TEST_CALL", lambda: {"ok": True, "latency_ms": 5})
    accounts.create_admin("boss@example.com", "verylongpassword1")
    accounts.create_admin("second@example.com", "verylongpassword2")
    boss = accounts.user_for_token(accounts.login("boss@example.com", "verylongpassword1")["token"])
    second = accounts.user_for_token(accounts.login("second@example.com", "verylongpassword2")["token"])
    monkeypatch.setenv("GEMINI_API_KEY", "AIza" + "x" * 35)
    yield admin_api, B, knowledge, boss, second, tmp_path
    B._set_offline(False)
    settings.invalidate()
    knowledge.invalidate()


def H(api, user, method, sub, payload=None, **q):
    return api.handle(method, "/api/admin/" + sub, {k: str(v) for k, v in q.items()}, payload or {}, user, "10.0.0.1")


def test_analytics_endpoints_answer(env):
    api, B, K, boss, second, tmp = env
    for sub in ("analytics/overview", "analytics/funnel", "analytics/quality", "analytics/engagement", "analytics/ai"):
        st, body, _ = H(api, boss, "GET", sub, compare=1)
        assert st == 200, (sub, body)
    st, body, _ = H(api, boss, "GET", "analytics/funnel")
    assert [s["step"] for s in body["steps"]][0] == "Signed up"


def test_reports_generate_and_signed_download(env):
    api, B, K, boss, second, tmp = env
    st, body, _ = H(api, boss, "POST", "reports/generate", {"type": "users", "format": "csv"})
    assert st == 200 and body["rows"] == 2
    rid = body["id"]
    st, body, _ = H(api, boss, "GET", "report/download", id=rid)
    url = body["url"]
    q = dict(p.split("=") for p in url.split("?", 1)[1].split("&"))
    st, text, ctype = api.handle("GET", "/api/admin/report/file", q, {}, None)       # no login needed, signed
    assert st == 200 and ctype.startswith("text/csv") and "boss@example.com" in text
    q["sig"] = "0" * 32
    assert api.handle("GET", "/api/admin/report/file", q, {}, None)[0] == 403
    st, body, _ = H(api, boss, "POST", "reports/generate", {"type": "nope"})
    assert st == 422
    st, body, _ = H(api, boss, "GET", "reports")
    assert body["total"] == 1 and all(t["available"] for t in body["types"])   # community reports are registered


def test_templates_validate_gate_publish(env):
    api, B, K, boss, second, tmp = env
    st, body, _ = H(api, boss, "GET", "templates")
    assert st == 200 and body["total"] == 1 and body["items"][0]["status"] == "published"
    st, body, _ = H(api, boss, "POST", "template/save", dict(R, template={"name": "7 Marla Duplex", "plot_width_ft": 30,
                                                                           "plot_length_ft": 55, "floors": 2, "bedrooms": 4,
                                                                           "bathrooms": 4, "prompt": "7 marla duplex 30x55 4 bed"}))
    assert st == 200
    tid = body["id"]
    st, body, _ = H(api, boss, "POST", "template/publish", dict(R, id=tid))
    assert st == 409                                              # not validated yet
    st, body, _ = H(api, boss, "POST", "template/validate", {"id": tid})
    assert st == 200
    for _ in range(50):
        st, body, _ = H(api, boss, "GET", "template", id=tid)
        if body["validation"]["status"] not in ("queued", "running"):
            break
        time.sleep(0.1)
    assert body["validation"]["status"] == "PASS" and body["can_publish"]
    assert H(api, boss, "POST", "template/publish", dict(R, id=tid))[0] == 200
    assert any(t["id"] == tid for t in B.public_templates())
    st, body, _ = H(api, boss, "POST", "template/delete", dict(R, id=tid))
    assert st == 202                                              # ever published -> second admin
    assert H(api, second, "POST", "pending-change/approve", dict(R, id=body["pending_change_id"]))[0] == 200
    assert all(t["id"] != tid for t in B.public_templates())


def test_template_field_validation(env):
    api, B, K, boss, second, tmp = env
    st, body, _ = H(api, boss, "POST", "template/save", dict(R, template={"name": "x", "floors": 9}))
    assert st == 422 and {"name", "prompt", "floors"} <= set(body["field_errors"])


def test_datasets_lock_and_verified(env, monkeypatch):
    api, B, K, boss, second, tmp = env
    monkeypatch.setattr(B, "_run_vector_rebuild_job", lambda live_dir=None, backend="auto": B._REBUILD_STATE.update({"running": False}))
    st, body, _ = H(api, boss, "GET", "datasets/sources")
    by = {i["doc_id"]: i for i in body["items"]}
    assert by["lda_bzr2019"]["status"] == "indexed" and by["d9_qa"]["locked"] and by["d9_qa"]["status"] == "excluded"
    assert H(api, boss, "POST", "datasets/source/upload", R)[0] == 501
    assert H(api, boss, "POST", "datasets/index/rebuild", R)[0] == 202
    st, body, _ = H(api, boss, "GET", "datasets/index")
    assert st == 200 and body["rebuild_available"] is True


def test_regulation_change_needs_quote_and_second_admin(env):
    api, B, K, boss, second, tmp = env
    st, body, _ = H(api, boss, "GET", "regulations", verified=1)
    assert body["total"] == 1 and body["items"][0]["id"] == "R0001"
    st, body, _ = H(api, boss, "POST", "regulation/propose", dict(R, id="R0001", value=6, effective_date="2026-12-01",
                                                                  citation={"type": "verified_quote", "source_doc": "LDA"}))
    assert st == 422 and "citation.quote" in body["field_errors"]
    st, body, _ = H(api, boss, "POST", "regulation/propose", dict(R, id="R0001", value=6, effective_date="2026-12-01",
                                                                  citation={"type": "engineering_default"}))
    assert st == 202
    assert H(api, boss, "POST", "pending-change/approve", dict(R, id=body["pending_change_id"]))[0] == 409
    assert H(api, second, "POST", "pending-change/approve", dict(R, id=body["pending_change_id"]))[0] == 200
    rule = [r for r in K.overlay_rules([{"rule_id": "R0001", "value": 5.0, "status": "verified_quote"}])][0]
    assert rule["value"] == 6.0 and rule["status"] == "engineering_default_unverified"   # no quote -> not verified
    st, body, _ = H(api, boss, "GET", "regulation", id="R0001")
    assert body["value"] == 6.0 and not body["verified_quote"] and body["history"][0]["status"] == "published"


def test_cost_change_rejected_is_not_applied(env):
    api, B, K, boss, second, tmp = env
    st, body, _ = H(api, boss, "POST", "cost/propose", dict(R, id="cost_001", value=3100, effective_date="2026-12-01",
                                                            source={"type": "quotation", "ref": "Contractor quote #12",
                                                                    "date": "2026-11-20"}))
    assert st == 202
    assert H(api, second, "POST", "pending-change/reject", dict(R, id=body["pending_change_id"]))[0] == 200
    assert K.overlay_costs([{"cost_id": "cost_001", "rate_pkr": 2874}])[0]["rate_pkr"] == 2874
    st, body, _ = H(api, boss, "GET", "cost", id="cost_001")
    assert body["history"][0]["status"] == "rejected"


def test_cost_change_published_and_stale_flag(env):
    api, B, K, boss, second, tmp = env
    st, body, _ = H(api, boss, "GET", "costs/rates", stale=1)
    assert [i["id"] for i in body["items"]] == ["cost_002"]
    st, body, _ = H(api, boss, "GET", "cost/impact", id="cost_001", value=3161.4)
    assert body["change_pct"] == 10.0
    st, body, _ = H(api, boss, "POST", "cost/propose", dict(R, id="cost_001", value=3100, effective_date="2026-12-01",
                                                            source={"type": "quotation", "ref": "Contractor quote #12"}))
    H(api, second, "POST", "pending-change/approve", dict(R, id=body["pending_change_id"]))
    row = K.overlay_costs([{"cost_id": "cost_001", "rate_pkr": 2874}])[0]
    assert row["rate_pkr"] == 3100 and row["status"] == "sourced_admin_update"


def test_bulk_upload_all_or_nothing(env):
    api, B, K, boss, second, tmp = env
    bad = "cost_id,rate_pkr,effective_date,source_type,source_ref,source_date\ncost_001,abc,2026-12-01,,,\n"
    st, body, _ = H(api, boss, "POST", "costs/bulk-upload", dict(R, csv=bad))
    assert st == 422 and body["rows"][0]["ok"] is False
    good = "cost_id,rate_pkr,effective_date,source_type,source_ref,source_date\ncost_001,3000,2026-12-01,url,https://x.pk,2026-11-01\n"
    st, body, _ = H(api, boss, "POST", "costs/bulk-upload", dict(R, csv=good))
    assert st == 202 and body["rows"][0]["ok"]


def test_ai_offline_and_key_never_returned(env, monkeypatch):
    api, B, K, boss, second, tmp = env
    st, body, _ = H(api, boss, "GET", "ai")
    assert st == 200 and body["key_configured"] and "AIza" not in json.dumps(body)
    import os
    genai = pytest.importorskip("google.genai")
    real = genai.Client
    assert H(api, boss, "POST", "ai/settings", dict(R, offline_mode=True))[0] == 200
    with pytest.raises(RuntimeError, match="offline"):               # every AI call now fails fast -> offline path
        genai.Client(api_key="x").models.generate_content(model="m", contents="hi")
    assert os.environ.get("GEMINI_API_KEY", "").startswith("AIza")  # the key itself is untouched
    assert H(api, boss, "POST", "ai/settings", dict(R, offline_mode=False))[0] == 200
    assert genai.Client is real
    assert H(api, boss, "POST", "ai/settings", dict(R, daily_cap=100))[0] == 422
    st, body, _ = H(api, boss, "POST", "ai/key", dict(R, key="not-a-key"))
    assert st == 422
    new = "AIza" + "y" * 35
    st, body, _ = H(api, boss, "POST", "ai/key", dict(R, key=new))
    assert st == 200 and new not in json.dumps(body)
    assert (tmp / ".env").read_text().strip() == f"GEMINI_API_KEY={new}"
    st, audit, _ = H(api, boss, "GET", "audit")
    assert new not in json.dumps(audit)
    monkeypatch.setattr(B, "TEST_CALL", lambda: {"ok": False, "error": "403"})
    st, body, _ = H(api, boss, "POST", "ai/key", dict(R, key="AIza" + "z" * 35))
    assert st == 409 and os.environ["GEMINI_API_KEY"] == new         # failed key -> old key kept


def test_scopes_enforced_for_batch2(env):
    api, B, K, boss, second, tmp = env
    H(api, boss, "POST", "admin/scopes", dict(R, user_id=second["id"], scopes=["analyst"]))
    from store import accounts
    analyst = accounts.user_for_token(accounts.login("second@example.com", "verylongpassword2")["token"])
    assert H(api, analyst, "GET", "regulations")[0] == 200
    assert H(api, analyst, "POST", "cost/propose", dict(R, id="cost_001", value=1, effective_date="2026-12-01"))[0] == 403
    assert H(api, analyst, "POST", "ai/settings", dict(R, offline_mode=True))[0] == 403
