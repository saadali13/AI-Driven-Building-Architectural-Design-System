"""Paid plans change what the user can do; payments are confirmed by the server asking Safepay (no network here)."""
from __future__ import annotations

import tempfile

import pytest

from store import accounts, payments, plans


@pytest.fixture()
def env(monkeypatch):
    tmp = tempfile.mkdtemp(prefix="test_plans_")
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", tmp)
    monkeypatch.setenv("SAFEPAY_API_KEY", "sbx_pub_test")
    monkeypatch.setenv("SAFEPAY_SECRET_KEY", "sbx_sec_test")
    monkeypatch.setenv("ARCHAI_PUBLIC_URL", "https://archicraft.test")
    monkeypatch.setattr(payments.SafepaySandboxProvider, "create_checkout",
                        lambda self, o, r, c: {"tracker": f"track_{o['order_ref']}", "checkout_url": "https://x"})
    payments._TABLES_READY = False
    yield


def _buy(u, product, monkeypatch, state="TRACKER_ENDED"):
    st, chk, _ = payments.handle_payment_route("POST", "/api/payments/checkout", {}, {"product_id": product}, u)
    assert st == 200
    monkeypatch.setattr(payments.SafepaySandboxProvider, "payment_succeeded",
                        lambda self, tracker: (state == "TRACKER_ENDED", state.lower()))
    return payments.handle_payment_route("POST", "/api/payments/verify", {}, {"ref": chk["order_ref"]}, u)


def test_free_plan_limits(env):
    u = accounts.register("free@home.pk", "DemoPass123!", name="Free User", role="homeowner")
    e = plans.entitlements(u)
    assert e["plan_code"] == "free" and e["daily_limit"] == accounts.daily_limit()
    assert not plans.allows(u, "dxf") and not plans.allows(u, "clean_pdf")


def test_unpaid_return_does_not_unlock(env, monkeypatch):
    u = accounts.register("wait@home.pk", "DemoPass123!", name="Waiting User", role="homeowner")
    st, body, _ = _buy(u, "plot_pass", monkeypatch, state="TRACKER_STARTED")
    assert st == 200 and body["paid"] is False
    assert plans.plan_code_of(u["id"]) == "free"


def test_verified_payment_unlocks_plan_once(env, monkeypatch):
    u = accounts.register("paid@home.pk", "DemoPass123!", name="Paid User", role="homeowner")
    st, body, _ = _buy(u, "homeowner_pro_monthly", monkeypatch)
    assert st == 200 and body["paid"] is True and body["plan"]["plan_code"] == "homeowner_pro"
    e = plans.entitlements(u)
    assert e["daily_limit"] == max(plans.PAID_DESIGN_MIN, accounts.daily_limit() * plans.PAID_DESIGN_FACTOR)
    assert plans.allows(u, "dxf") and plans.allows(u, "clean_pdf")
    st, inv, _ = payments.handle_payment_route("GET", "/api/billing/invoices", {}, {}, u)
    assert len(inv["items"]) == 1 and inv["entitlements"]["plan_code"] == "homeowner_pro"
    # verifying the same order again adds nothing
    ref = inv["items"][0]["id"]
    st, again, _ = payments.handle_payment_route("POST", "/api/payments/verify", {}, {"ref": ref}, u)
    assert again["status"] == "paid"
    st, inv2, _ = payments.handle_payment_route("GET", "/api/billing/invoices", {}, {}, u)
    assert len(inv2["items"]) == 1


def test_other_users_order_and_open_redirect(env, monkeypatch):
    a = accounts.register("a@home.pk", "DemoPass123!", name="User A", role="homeowner")
    b = accounts.register("b@home.pk", "DemoPass123!", name="User B", role="homeowner")
    seen = {}

    def grab(self, o, r, c):
        seen.update(r=r, c=c)
        return {"tracker": "track_x", "checkout_url": "https://x"}
    monkeypatch.setattr(payments.SafepaySandboxProvider, "create_checkout", grab)
    st, chk, _ = payments.handle_payment_route("POST", "/api/payments/checkout", {},
                                               {"product_id": "plot_pass", "return_url": "https://evil.example/x"}, a)
    assert seen["r"].startswith("https://archicraft.test/") and "evil" not in seen["r"]
    st, _, _ = payments.handle_payment_route("POST", "/api/payments/verify", {}, {"ref": chk["order_ref"]}, b)
    assert st == 404


def test_professional_plan_gets_pro_badge(env, monkeypatch):
    u = accounts.register("pro@arch.pk", "DemoPass123!", name="Pro Architect", role="architect")
    _buy(u, "professional_monthly", monkeypatch)
    from store.db import connect
    with connect() as con:
        assert plans.pro_plan_users(con, [u["id"], 999999]) == {u["id"]}
    assert plans.entitlements(u)["features"]["pro_badge"] is True


def test_missing_settings_names_only(env, monkeypatch):
    monkeypatch.delenv("SAFEPAY_SECRET_KEY")
    assert payments.missing_settings() == ["SAFEPAY_SECRET_KEY"]


def test_free_plan_gets_one_dxf_and_pdf_only(env):
    u = accounts.register("once@home.pk", "DemoPass123!", name="Once User", role="homeowner")
    assert plans.dxf_access(u) == "free_once" and plans.entitlements(u)["features"]["dxf_free_left"] == 1
    assert not plans.allows(u, "other_exports")
    plans.record_feature_use(int(u["id"]), "dxf_free")
    assert plans.dxf_access(u) == "" and plans.entitlements(u)["features"]["dxf_free_left"] == 0


def test_paid_plan_dxf_is_unlimited(env, monkeypatch):
    u = accounts.register("paidx@home.pk", "DemoPass123!", name="Paid X", role="homeowner")
    _buy(u, "homeowner_pro_monthly", monkeypatch)
    assert plans.dxf_access(u) == "plan" and plans.allows(u, "other_exports")
