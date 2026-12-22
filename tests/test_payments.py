from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
from pathlib import Path

import pytest

from store import accounts, db, payments


class _PgLikeCursor:
    """Like store.db's Postgres cursor: not iterable, no commit (catches SQLite-only code)."""
    def __init__(self, cur):
        self._cur, self.lastrowid, self.rowcount = cur, cur.lastrowid, cur.rowcount

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()


class _PgLikeConnection:
    def __init__(self, con):
        self._con = con

    def execute(self, sql, params=()):
        return _PgLikeCursor(self._con.execute(sql, params))


@pytest.fixture(autouse=True)
def postgres_like_cursors(monkeypatch):
    from contextlib import contextmanager
    from store import db as _db, payments as _pay
    real = _db.connect

    @contextmanager
    def fake():
        with real() as con:
            yield _PgLikeConnection(con)
    monkeypatch.setattr(_pay, "connect", fake)


@pytest.fixture(autouse=True)
def no_safepay_network(monkeypatch):
    """Tests never call Safepay: order init returns a sandbox-style tracker."""
    def fake_checkout(self, order, return_url, cancel_url):
        assert return_url.startswith("http") and cancel_url.startswith("http")   # absolute, our own site
        return {"tracker": f"track_test_{order['order_ref']}", "checkout_url": "https://sandbox.api.getsafepay.com/components?beacon=x"}
    monkeypatch.setattr(payments.SafepaySandboxProvider, "create_checkout", fake_checkout)


@pytest.fixture()
def isolated_pay_env(monkeypatch):
    tmp = tempfile.mkdtemp(prefix="test_pay_")
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", tmp)
    monkeypatch.delenv("SAFEPAY_API_KEY", raising=False)
    monkeypatch.delenv("SAFEPAY_SECRET_KEY", raising=False)
    monkeypatch.delenv("SAFEPAY_WEBHOOK_SECRET", raising=False)
    payments._TABLES_READY = False
    yield Path(tmp)


def _sign(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_missing_keys_no_crash(isolated_pay_env):
    u = accounts.register("pay1@home.pk", "DemoPass123!", name="Pay User", role="homeowner")
    st, body, _ = payments.handle_payment_route("GET", "/api/billing/invoices", {}, {}, u)
    assert st == 200
    assert body["configured"] is False
    assert body["plan"]["plan_code"] == "free"
    assert body["items"] == []

    st2, body2, _ = payments.handle_payment_route(
        "POST", "/api/payments/checkout", {}, {"product_id": "homeowner_pro_monthly"}, u
    )
    assert st2 == 503
    assert "not configured" in body2["error"].lower()


def test_webhook_security_and_idempotency(isolated_pay_env, monkeypatch):
    monkeypatch.setenv("SAFEPAY_API_KEY", "sbx_pub_test_123")
    monkeypatch.setenv("SAFEPAY_WEBHOOK_SECRET", "sbx_whsec_test_456")

    u = accounts.register("pay2@home.pk", "DemoPass123!", name="Ayesha Pay", role="homeowner")
    st, chk, _ = payments.handle_payment_route(
        "POST", "/api/payments/checkout", {}, {"product_id": "homeowner_pro_monthly"}, u
    )
    assert st == 200
    order_ref = chk["order_ref"]
    assert chk["amount_pkr"] == 1499
    assert "sandbox.api.getsafepay.com" in chk["checkout_url"]

    # Browser status check never marks an order paid
    st_ord, ord_body, _ = payments.handle_payment_route(
        "GET", "/api/payments/order", {"ref": order_ref}, {}, u
    )
    assert st_ord == 200
    assert ord_body["order"]["status"] == "pending"

    # 1. Bad signature -> 401
    payload = {
        "id": "evt_1",
        "data": {
            "order_id": order_ref,
            "amount_paisa": 149900,
            "currency": "PKR",
            "method": "jazzcash",
            "reference": "sfpy_ref_1",
        },
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    st_bad, _, _ = payments.handle_payment_route(
        "POST",
        "/api/payments/webhook/safepay",
        {},
        payload,
        None,
        headers={"X-SFPY-SIGNATURE": "deadbeef"},
        raw_body=raw,
    )
    assert st_bad == 401

    # 2. Amount mismatch -> 422
    bad_amt = {
        "id": "evt_bad_amt",
        "data": {
            "order_id": order_ref,
            "amount_paisa": 100,
            "currency": "PKR",
            "method": "card",
        },
    }
    raw_bad_amt = json.dumps(bad_amt, separators=(",", ":")).encode("utf-8")
    st_amt, amt_body, _ = payments.handle_payment_route(
        "POST",
        "/api/payments/webhook/safepay",
        {},
        bad_amt,
        None,
        headers={"X-SFPY-SIGNATURE": _sign("sbx_whsec_test_456", raw_bad_amt)},
        raw_body=raw_bad_amt,
    )
    assert st_amt == 422
    assert "mismatch" in amt_body["error"].lower()

    # 3. Valid webhook -> marks paid once and unlocks plan
    st_ok, ok_body, _ = payments.handle_payment_route(
        "POST",
        "/api/payments/webhook/safepay",
        {},
        payload,
        None,
        headers={"X-SFPY-SIGNATURE": _sign("sbx_whsec_test_456", raw)},
        raw_body=raw,
    )
    assert st_ok == 200
    assert ok_body["already_paid"] is False

    # 4. Replay (same event_id) -> replayed=True, no duplicate payment
    st_rep, rep_body, _ = payments.handle_payment_route(
        "POST",
        "/api/payments/webhook/safepay",
        {},
        payload,
        None,
        headers={"X-SFPY-SIGNATURE": _sign("sbx_whsec_test_456", raw)},
        raw_body=raw,
    )
    assert st_rep == 200
    assert rep_body.get("replayed") is True

    # 5. Double delivery (new event_id, same order_ref) -> already_paid=True, still 1 payment
    payload2 = dict(payload, id="evt_2")
    raw2 = json.dumps(payload2, separators=(",", ":")).encode("utf-8")
    st_dup, dup_body, _ = payments.handle_payment_route(
        "POST",
        "/api/payments/webhook/safepay",
        {},
        payload2,
        None,
        headers={"X-SFPY-SIGNATURE": _sign("sbx_whsec_test_456", raw2)},
        raw_body=raw2,
    )
    assert st_dup == 200
    assert dup_body.get("already_paid") is True

    st_inv, inv_body, _ = payments.handle_payment_route("GET", "/api/billing/invoices", {}, {}, u)
    assert st_inv == 200
    assert inv_body["plan"]["plan_code"] == "homeowner_pro"
    assert len(inv_body["items"]) == 1
    assert inv_body["items"][0]["amount_pkr"] == 1499
    assert inv_body["items"][0]["status"] == "paid"


def test_refund_requires_finance_scope(isolated_pay_env, monkeypatch):
    monkeypatch.setenv("SAFEPAY_API_KEY", "sbx_pub_test_123")
    monkeypatch.setenv("SAFEPAY_WEBHOOK_SECRET", "sbx_whsec_test_456")

    u = accounts.register("pay3@home.pk", "DemoPass123!", name="Bilal Pay", role="homeowner")
    _, chk, _ = payments.handle_payment_route(
        "POST", "/api/payments/checkout", {}, {"product_id": "plot_pass"}, u
    )
    payload = {
        "id": "evt_ref_1",
        "data": {"order_id": chk["order_ref"], "amount_paisa": 299900, "currency": "PKR", "method": "easypaisa"},
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    payments.handle_payment_route(
        "POST",
        "/api/payments/webhook/safepay",
        {},
        payload,
        None,
        headers={"X-SFPY-SIGNATURE": _sign("sbx_whsec_test_456", raw)},
        raw_body=raw,
    )
    _, inv, _ = payments.handle_payment_route("GET", "/api/billing/invoices", {}, {}, u)
    payment_id = inv["items"][0]["payment_id"]

    # Non-finance admin -> 403
    non_fin_admin = {"id": 999, "role": "admin", "scopes": ["moderator", "verifier"]}
    st_deny, _, _ = payments.handle_payment_route(
        "POST", "/api/admin/payments/refund", {}, {"payment_id": payment_id, "reason": "Duplicate charge"}, non_fin_admin
    )
    assert st_deny == 403

    # Finance admin -> 200
    fin_admin = {"id": 998, "role": "admin", "scopes": ["finance"]}
    st_ok, ref_body, _ = payments.handle_payment_route(
        "POST", "/api/admin/payments/refund", {}, {"payment_id": payment_id, "reason": "Duplicate charge"}, fin_admin
    )
    assert st_ok == 200
    assert ref_body["status"] == "refunded"

    st_rec, rec_body, _ = payments.handle_payment_route(
        "GET", "/api/admin/payments/reconciliation", {}, {}, fin_admin
    )
    assert st_rec == 200
    assert rec_body["summary"]["refund_count"] == 1
    assert rec_body["summary"]["refunded_pkr"] == 2999
