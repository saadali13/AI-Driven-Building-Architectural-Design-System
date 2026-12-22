"""Billing switched off (the live default): every account gets all exports, payment routes answer 404,
nothing about plans is deleted. ARCHAI_BILLING_ENABLED=1 turns it all back on."""
from store import plans, payments


def test_billing_off_unlocks_everything(monkeypatch):
    monkeypatch.setenv("ARCHAI_BILLING_ENABLED", "0")
    user = {"id": 987654, "role": "homeowner"}
    ent = plans.entitlements(user)
    assert ent["plan_code"] == "open"
    assert all(ent["features"][k] for k in ("dxf", "clean_pdf", "other_exports"))
    assert plans.dxf_access(user) == "plan"
    assert ent["daily_limit"] >= plans.PAID_DESIGN_MIN
    assert plans.pro_plan_users(None, [1, 2, 3]) == set()


def test_billing_off_closes_payment_routes(monkeypatch):
    monkeypatch.setenv("ARCHAI_BILLING_ENABLED", "0")
    status, body, _ = payments.handle_payment_route("GET", "/api/billing/plans", {}, {}, None)
    assert status == 404 and body["billing_enabled"] is False


def test_billing_on_keeps_the_old_plans(monkeypatch):
    monkeypatch.setenv("ARCHAI_BILLING_ENABLED", "1")
    assert plans.billing_enabled()
    assert "free" in plans.PLAN_FEATURES and "homeowner_pro" in plans.PLAN_FEATURES
