"""Safepay sandbox payments, subscriptions, billing invoices, and admin finance tools.

Security invariants:
- Sandbox only (`https://sandbox.api.getsafepay.com`); keys come strictly from environment variables
  (`SAFEPAY_API_KEY`, `SAFEPAY_WEBHOOK_SECRET` / `SAFEPAY_SECRET_KEY`). Missing keys never crash.
- Amounts are stored in integer paisa (PKR * 100). Never store card or wallet numbers.
- Browser redirects NEVER mark an order paid by themselves. A plan is unlocked only by (a) a signature-verified,
  amount-checked, idempotent webhook, or (b) the server asking Safepay itself (reporter API, merchant secret key)
  whether the order's tracker ended successfully, after the shopper comes back (/api/payments/verify). (b) makes
  the sandbox work on a laptop, where Safepay cannot reach the webhook.
- Refunds and reconciliation require admin `finance` (or `super_admin`) scope.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from .access import AccessError, require
from .db import connect

JSON = "application/json; charset=utf-8"

PRODUCTS: Dict[str, Dict[str, Any]] = {
    "plot_pass": {
        "id": "plot_pass",
        "plan_code": "plot_pass",
        "name": "Plot Pass",
        "billing": "one_time",
        "duration_days": 60,
        "amount_pkr": 2999,
        "amount_paisa": 299900,
        "description": "60 days: 5x the daily design limit (at least 100 a day), DXF export and clean PDF drawings.",
    },
    "homeowner_pro_monthly": {
        "id": "homeowner_pro_monthly",
        "plan_code": "homeowner_pro",
        "name": "Homeowner Pro (Monthly)",
        "billing": "monthly",
        "duration_days": 30,
        "amount_pkr": 1499,
        "amount_paisa": 149900,
        "description": "5x the daily design limit (at least 100 a day), DXF export and clean PDF drawings.",
    },
    "homeowner_pro_yearly": {
        "id": "homeowner_pro_yearly",
        "plan_code": "homeowner_pro",
        "name": "Homeowner Pro (Yearly)",
        "billing": "yearly",
        "duration_days": 365,
        "amount_pkr": 14999,
        "amount_paisa": 1499900,
        "description": "5x the daily design limit (at least 100 a day), DXF export and clean PDF drawings (2 months free).",
    },
    "professional_monthly": {
        "id": "professional_monthly",
        "plan_code": "professional",
        "name": "Professional Verified (Monthly)",
        "billing": "monthly",
        "duration_days": 30,
        "amount_pkr": 2499,
        "amount_paisa": 249900,
        "description": "Pro badge and listed first in the marketplace, DXF export, clean PDF drawings, 5x the daily design limit.",
    },
    "professional_yearly": {
        "id": "professional_yearly",
        "plan_code": "professional",
        "name": "Professional Verified (Yearly)",
        "billing": "yearly",
        "duration_days": 365,
        "amount_pkr": 24999,
        "amount_paisa": 2499900,
        "description": "Pro badge and listed first in the marketplace, DXF export, clean PDF drawings (2 months free).",
    },
    "studio_monthly": {
        "id": "studio_monthly",
        "plan_code": "studio",
        "name": "Studio (Monthly)",
        "billing": "monthly",
        "duration_days": 30,
        "amount_pkr": 7999,
        "amount_paisa": 799900,
        "description": "For a studio account: Pro badge and listed first, DXF export, clean PDF drawings, 5x the daily design limit.",
    },
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS pay_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_ref TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,
    plan_code TEXT NOT NULL,
    amount_paisa INTEGER NOT NULL,
    currency TEXT NOT NULL DEFAULT 'PKR',
    provider TEXT NOT NULL DEFAULT 'safepay',
    tracker TEXT NOT NULL DEFAULT '',
    checkout_url TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'created',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pay_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    provider TEXT NOT NULL DEFAULT 'safepay',
    provider_payment_id TEXT NOT NULL DEFAULT '',
    idempotency_key TEXT NOT NULL UNIQUE,
    amount_paisa INTEGER NOT NULL,
    currency TEXT NOT NULL DEFAULT 'PKR',
    method TEXT NOT NULL DEFAULT 'safepay',
    status TEXT NOT NULL DEFAULT 'paid',
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pay_refunds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_id INTEGER NOT NULL,
    order_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    admin_id INTEGER NOT NULL,
    amount_paisa INTEGER NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'completed',
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pay_subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    plan_code TEXT NOT NULL,
    product_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    current_period_start REAL NOT NULL,
    current_period_end REAL NOT NULL,
    order_id INTEGER NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pay_webhook_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    event_id TEXT NOT NULL UNIQUE,
    order_ref TEXT NOT NULL DEFAULT '',
    signature_valid INTEGER NOT NULL DEFAULT 0,
    payload_hash TEXT NOT NULL,
    raw_payload TEXT NOT NULL,
    processed_at REAL NOT NULL
);
"""

_TABLES_READY = False


def init_payment_tables() -> None:
    global _TABLES_READY
    if _TABLES_READY:
        return
    schema = _SCHEMA
    from store import db as _db
    if _db.backend() == "postgres":       # Neon: no AUTOINCREMENT, and REAL is only float4 there
        schema = schema.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY")
        schema = schema.replace(" REAL ", " DOUBLE PRECISION ")
    with connect() as c:
        for stmt in schema.strip().split(";"):
            s = stmt.strip()
            if s:
                c.execute(s)
        if _db.backend() == "postgres":      # row-level security on the new tables too (see db.secure_all_tables)
            try:
                _db.secure_all_tables(c)
            except Exception as e_rls:
                print(f"[payments] row-level security check skipped: {type(e_rls).__name__}")
    _TABLES_READY = True


def is_payment_path(path: str) -> bool:
    return (
        path.startswith("/api/billing/")
        or path.startswith("/api/payments/")
        or path.startswith("/api/admin/payments/")
    )


def _safepay_keys() -> Tuple[str, str]:
    """(public API key used to create the order, secret used to verify payments)."""
    api_key = os.environ.get("SAFEPAY_API_KEY", "").strip()
    secret = (
        os.environ.get("SAFEPAY_SECRET_KEY", "").strip()
        or os.environ.get("SAFEPAY_WEBHOOK_SECRET", "").strip()
    )
    return api_key, secret


def _webhook_secret() -> str:
    return (os.environ.get("SAFEPAY_WEBHOOK_SECRET", "").strip()
            or os.environ.get("SAFEPAY_SECRET_KEY", "").strip())


def is_configured() -> bool:
    api_key, secret = _safepay_keys()
    return bool(api_key and secret)


def missing_settings() -> List[str]:
    """Names (never values) of the environment variables still needed, for the billing page and the admin."""
    api_key, secret = _safepay_keys()
    out = []
    if not api_key:
        out.append("SAFEPAY_API_KEY")
    if not secret:
        out.append("SAFEPAY_SECRET_KEY")
    return out


def _public_base() -> str:
    base = os.environ.get("ARCHAI_PUBLIC_URL", "").strip()
    if not base:
        try:
            from . import websec as _W
            origins = _W.allowed_origins()
            base = origins[0] if origins else ""
        except Exception:
            base = ""
    return (base or "http://localhost:5174").rstrip("/")


def _safe_return(url: str, default_path: str) -> str:
    """Absolute URL on our own site only (no open redirect through the payment page)."""
    u = str(url or "").strip()
    if not u.startswith("/") or u.startswith("//"):
        u = default_path
    return _public_base() + u


class PaymentError(Exception):
    pass


class PaymentProvider:
    name = "base"

    def create_checkout(self, order: Dict[str, Any], return_url: str, cancel_url: str) -> Dict[str, str]:
        raise NotImplementedError

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        raise NotImplementedError


class SafepaySandboxProvider(PaymentProvider):
    """Safepay hosted checkout (sandbox): order/v1/init gives a tracker; the shopper pays on Safepay's page
    (components?beacon=tracker); the server then checks the tracker with the reporter API."""
    name = "safepay"
    SANDBOX_URL = "https://sandbox.api.getsafepay.com"

    @staticmethod
    def _env_url(name: str) -> str:
        """SAFEPAY_BASE_URL / SAFEPAY_CHECKOUT_URL from .env (live keys from Safepay), only https getsafepay.com hosts."""
        v = (os.environ.get(name) or "").strip().rstrip("/")
        host = urllib.parse.urlparse(v).hostname or ""
        ok = v.startswith("https://") and (host == "getsafepay.com" or host.endswith(".getsafepay.com"))
        return v if ok else ""

    @property
    def BASE_URL(self) -> str:  # noqa: N802 (kept as a name the rest of the class uses)
        return self._env_url("SAFEPAY_BASE_URL") or self.SANDBOX_URL

    @property
    def CHECKOUT_URL(self) -> str:  # noqa: N802
        return self._env_url("SAFEPAY_CHECKOUT_URL") or f"{self.BASE_URL}/components"

    def create_checkout(self, order: Dict[str, Any], return_url: str, cancel_url: str) -> Dict[str, str]:
        api_key, _ = _safepay_keys()
        if not api_key:
            raise PaymentError("Payments not configured")
        amount_pkr = round(int(order["amount_paisa"]) / 100.0, 2)
        payload = json.dumps({"client": api_key, "amount": amount_pkr, "currency": "PKR",
                              "environment": "sandbox"}).encode("utf-8")
        req = urllib.request.Request(f"{self.BASE_URL}/order/v1/init", data=payload,
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as e:
            raise PaymentError(f"Safepay refused the order (HTTP {e.code}). Check SAFEPAY_API_KEY is the sandbox key.")
        except Exception as e:
            raise PaymentError(f"Safepay sandbox could not be reached ({type(e).__name__}). Try again.")
        tracker = str((body.get("data") or {}).get("token") or "")
        if not tracker:
            raise PaymentError("Safepay did not return a payment tracker.")
        q = urllib.parse.urlencode({"env": "sandbox", "beacon": tracker, "source": "archicraft",
                                    "order_id": order["order_ref"], "redirect_url": return_url,
                                    "cancel_url": cancel_url})
        return {"tracker": tracker, "checkout_url": f"{self.CHECKOUT_URL}?{q}"}

    def payment_succeeded(self, tracker: str) -> Tuple[bool, str]:
        """Asks Safepay (server to server, merchant secret key) whether this tracker's payment ended."""
        _, secret = _safepay_keys()
        if not secret or not tracker:
            return False, "not configured"
        req = urllib.request.Request(f"{self.BASE_URL}/reporter/api/v1/payments/{urllib.parse.quote(tracker)}",
                                     headers={"X-SFPY-MERCHANT-SECRET": secret, "Accept": "application/json"},
                                     method="GET")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as e:
            return False, f"Safepay answered HTTP {e.code}"
        except Exception as e:
            return False, f"Safepay could not be reached ({type(e).__name__})"
        data = body.get("data") if isinstance(body.get("data"), dict) else body
        trk = data.get("tracker") if isinstance(data.get("tracker"), dict) else data
        state = str(trk.get("state") or data.get("state") or "").upper()
        return state == "TRACKER_ENDED", state.lower() or "unknown"

    def verify_redirect_signature(self, tracker: str, signature: str) -> bool:
        """Classic Safepay redirect: signature = HMAC-SHA256(tracker, secret key), hex."""
        _, secret = _safepay_keys()
        if not secret or not tracker or not signature:
            return False
        expected = hmac.new(secret.encode("utf-8"), tracker.encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected.lower(), signature.strip().lower())

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        secret = _webhook_secret()
        if not secret or not signature:
            return False
        sig = signature.strip()
        if sig.lower().startswith("sha256="):
            sig = sig[7:].strip()
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected.lower(), sig.lower())


def get_provider() -> PaymentProvider:
    return SafepaySandboxProvider()


def _row_dict(r: Any) -> Dict[str, Any]:
    return dict(r) if r is not None else {}


def _reply(status: int, data: Dict[str, Any]) -> Tuple[int, Dict[str, Any], str]:
    return status, data, JSON


def _active_plan(c: Any, user_id: int) -> Dict[str, Any]:
    now = time.time()
    row = c.execute(
        "SELECT * FROM pay_subscriptions WHERE user_id=? AND status='active' ORDER BY updated_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if not row:
        return {"plan_code": "free", "name": "Free", "status": "active", "current_period_end": None}
    d = _row_dict(row)
    if float(d.get("current_period_end") or 0) < now:
        c.execute("UPDATE pay_subscriptions SET status='expired', updated_at=? WHERE id=?", (now, d["id"]))
        return {"plan_code": "free", "name": "Free", "status": "expired", "current_period_end": d["current_period_end"]}
    prod = PRODUCTS.get(d["product_id"]) or {}
    return {
        "plan_code": d["plan_code"],
        "product_id": d["product_id"],
        "name": prod.get("name") or d["plan_code"].replace("_", " ").title(),
        "status": d["status"],
        "current_period_end": d["current_period_end"],
    }


def _apply_paid_webhook(c: Any, order: Dict[str, Any], provider_payment_id: str, method: str) -> bool:
    """Idempotently mark an order paid and activate/extend the subscription. Returns True if newly paid."""
    now = time.time()
    idem_key = f"{order['provider']}:{order['order_ref']}"
    existing = c.execute("SELECT id FROM pay_payments WHERE idempotency_key=?", (idem_key,)).fetchone()
    if existing or order["status"] == "paid":
        return False

    c.execute(
        "UPDATE pay_orders SET status='paid', updated_at=? WHERE id=?",
        (now, order["id"]),
    )
    c.execute(
        """INSERT INTO pay_payments(order_id, user_id, provider, provider_payment_id, idempotency_key,
                                    amount_paisa, currency, method, status, created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (
            order["id"],
            order["user_id"],
            order["provider"],
            provider_payment_id[:120],
            idem_key,
            int(order["amount_paisa"]),
            order["currency"],
            (method or "safepay")[:40],
            "paid",
            now,
        ),
    )

    prod = PRODUCTS.get(order["product_id"]) or {}
    days = int(prod.get("duration_days") or 30)
    period_end = now + days * 86400
    sub = c.execute("SELECT * FROM pay_subscriptions WHERE user_id=?", (order["user_id"],)).fetchone()
    if sub:
        sub_d = _row_dict(sub)
        base = max(now, float(sub_d.get("current_period_end") or now))
        period_end = base + days * 86400
        c.execute(
            """UPDATE pay_subscriptions
               SET plan_code=?, product_id=?, status='active', current_period_start=?, current_period_end=?,
                   order_id=?, updated_at=?
               WHERE user_id=?""",
            (order["plan_code"], order["product_id"], now, period_end, order["id"], now, order["user_id"]),
        )
    else:
        c.execute(
            """INSERT INTO pay_subscriptions(user_id, plan_code, product_id, status,
                                             current_period_start, current_period_end, order_id, updated_at)
               VALUES(?,?,?,'active',?,?,?,?)""",
            (order["user_id"], order["plan_code"], order["product_id"], now, period_end, order["id"], now),
        )
    return True


def _receipt(order: Dict[str, Any]) -> None:
    try:
        from .community import notify
        prod = PRODUCTS.get(order["product_id"]) or {}
        amt_pkr = int(order["amount_paisa"]) // 100
        notify(int(order["user_id"]), "billing", f"Payment receipt: {prod.get('name', order['plan_code'])}",
               f"Received Rs {amt_pkr:,} for order {order['order_ref']}. Your plan is now active.",
               "/app/homeowner/billing")
    except Exception:
        pass


def handle_payment_route(
    method: str,
    path: str,
    query: Dict[str, str],
    payload: Dict[str, Any],
    user: Optional[Dict[str, Any]],
    headers: Optional[Dict[str, str]] = None,
    raw_body: bytes = b"",
    ip: str = "",
) -> Tuple[int, Dict[str, Any], str]:
    from .plans import billing_enabled
    if not billing_enabled():
        return 404, {"success": False, "error": "Payments are turned off on this site.", "billing_enabled": False}, \
            "application/json"
    init_payment_tables()
    hdrs = {str(k).lower(): str(v) for k, v in (headers or {}).items()}

    # 1. Webhook (unauthenticated server-to-server, verified strictly by HMAC-SHA256 signature)
    if path == "/api/payments/webhook/safepay" and method == "POST":
        sig = hdrs.get("x-sfpy-signature") or hdrs.get("x-safepay-signature") or ""
        provider = get_provider()
        if not is_configured():
            return _reply(503, {"success": False, "error": "Payments not configured"})
        body_bytes = raw_body if raw_body else json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if not provider.verify_webhook_signature(body_bytes, sig):
            return _reply(401, {"success": False, "error": "Invalid webhook signature"})

        data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        event_id = str(payload.get("id") or data.get("event_id") or data.get("tracker") or "").strip()
        order_ref = str(data.get("order_id") or data.get("order_ref") or payload.get("order_ref") or "").strip()
        tracker = str(data.get("tracker") or "").strip()
        currency = str(data.get("currency") or "PKR").upper().strip()
        raw_amount = data.get("amount_paisa")
        if raw_amount is None and data.get("amount") is not None:
            raw_amount = round(float(data["amount"]) * 100)
        amount_paisa = int(raw_amount) if raw_amount is not None else -1
        pay_method = str(data.get("method") or "safepay")
        provider_pid = str(data.get("reference") or data.get("payment_id") or tracker or event_id)
        payload_hash = hashlib.sha256(body_bytes).hexdigest()

        if not event_id:
            event_id = f"evt_{payload_hash[:24]}"

        with connect() as c:
            seen = c.execute("SELECT id FROM pay_webhook_events WHERE event_id=?", (event_id,)).fetchone()
            if seen:
                return _reply(200, {"success": True, "replayed": True})

            order_row = None
            if order_ref:
                order_row = c.execute("SELECT * FROM pay_orders WHERE order_ref=?", (order_ref,)).fetchone()
            if not order_row and tracker:
                order_row = c.execute("SELECT * FROM pay_orders WHERE tracker=?", (tracker,)).fetchone()
            if not order_row:
                return _reply(404, {"success": False, "error": "Order not found"})

            order = _row_dict(order_row)
            if currency != order["currency"] or amount_paisa != int(order["amount_paisa"]):
                return _reply(422, {"success": False, "error": "Amount or currency mismatch"})

            c.execute(
                """INSERT INTO pay_webhook_events(provider, event_id, order_ref, signature_valid,
                                                  payload_hash, raw_payload, processed_at)
                   VALUES(?,?,?,1,?,?,?)""",
                ("safepay", event_id, order["order_ref"], payload_hash, body_bytes.decode("utf-8", errors="replace")[:4000], time.time()),
            )
            newly_paid = _apply_paid_webhook(c, order, provider_pid, pay_method)

        if newly_paid:
            _receipt(order)
        return _reply(200, {"success": True, "order_ref": order["order_ref"], "already_paid": not newly_paid})

    # 2. Signed-in Billing & Checkout routes
    try:
        if path == "/api/billing/invoices" and method == "GET":
            require(user)
            uid = int(user["id"])  # type: ignore[index]
            with connect() as c:
                plan = _active_plan(c, uid)
                rows = c.execute(
                    """SELECT p.id, p.order_id, p.amount_paisa, p.currency, p.method, p.status, p.created_at,
                              o.order_ref, o.product_id, o.plan_code
                       FROM pay_payments p
                       JOIN pay_orders o ON o.id = p.order_id
                       WHERE p.user_id=?
                       ORDER BY p.created_at DESC LIMIT 100""",
                    (uid,),
                ).fetchall()
                items = []
                for r in rows:
                    d = _row_dict(r)
                    prod = PRODUCTS.get(d["product_id"]) or {}
                    items.append({
                        "id": d["order_ref"],
                        "payment_id": d["id"],
                        "date": d["created_at"],
                        "plan": prod.get("name") or d["plan_code"],
                        "amount_pkr": int(d["amount_paisa"]) // 100,
                        "amount_paisa": int(d["amount_paisa"]),
                        "currency": d["currency"],
                        "method": d["method"],
                        "status": d["status"],
                    })
            from .plans import entitlements
            return _reply(200, {
                "success": True,
                "configured": is_configured(),
                "missing_settings": missing_settings(),
                "environment": "sandbox",
                "plan": plan,
                "entitlements": entitlements(user),
                "products": list(PRODUCTS.values()),
                "items": items,
            })

        if path == "/api/payments/checkout" and method == "POST":
            require(user)
            uid = int(user["id"])  # type: ignore[index]
            if not is_configured():
                return _reply(503, {"success": False, "error": "Payments not configured", "not_configured": True})
            product_id = str(payload.get("product_id") or "").strip()
            prod = PRODUCTS.get(product_id)
            if not prod:
                return _reply(422, {"success": False, "error": "Unknown plan selected"})
            now = time.time()
            order_ref = f"AC-{int(now)}-{secrets.token_hex(3).upper()}"
            with connect() as c:
                cur = c.execute(
                    """INSERT INTO pay_orders(order_ref, user_id, product_id, plan_code, amount_paisa,
                                              currency, provider, status, created_at, updated_at)
                       VALUES(?,?,?,?,?,'PKR','safepay','created',?,?)""",
                    (order_ref, uid, prod["id"], prod["plan_code"], prod["amount_paisa"], now, now),
                )
                order_id = cur.lastrowid
                order = _row_dict(c.execute("SELECT * FROM pay_orders WHERE id=?", (order_id,)).fetchone())
                back = "/app/homeowner/billing" if (user or {}).get("role") == "homeowner" else \
                    f"/app/{(user or {}).get('role') or 'homeowner'}/billing"
                sep = "&" if "?" in str(payload.get("return_url") or back) else "?"
                return_url = _safe_return(str(payload.get("return_url") or back) + f"{sep}checkout=returned&ref={order_ref}",
                                          back + f"?checkout=returned&ref={order_ref}")
                cancel_url = _safe_return(str(payload.get("cancel_url") or back) + f"{sep}checkout=cancelled&ref={order_ref}",
                                          back + f"?checkout=cancelled&ref={order_ref}")
                try:
                    session = get_provider().create_checkout(order, return_url, cancel_url)
                except PaymentError as e:
                    c.execute("UPDATE pay_orders SET status='failed', updated_at=? WHERE id=?", (time.time(), order_id))
                    return _reply(502, {"success": False, "error": str(e), "order_ref": order_ref})
                c.execute(
                    "UPDATE pay_orders SET tracker=?, checkout_url=?, status='pending', updated_at=? WHERE id=?",
                    (session["tracker"], session["checkout_url"], time.time(), order_id),
                )
            return _reply(200, {
                "success": True,
                "order_ref": order_ref,
                "tracker": session["tracker"],
                "checkout_url": session["checkout_url"],
                "amount_pkr": prod["amount_pkr"],
                "environment": "sandbox",
            })

        if path == "/api/payments/verify" and method == "POST":
            # the shopper came back from Safepay: the SERVER asks Safepay whether the tracker ended (or checks the
            # redirect signature with the secret key). The browser's word alone never unlocks a plan.
            require(user)
            uid = int(user["id"])  # type: ignore[index]
            ref = str(payload.get("ref") or payload.get("order_ref") or "").strip()
            with connect() as c:
                row = c.execute("SELECT * FROM pay_orders WHERE order_ref=? AND user_id=?", (ref, uid)).fetchone()
                if not row:
                    return _reply(404, {"success": False, "error": "Order not found"})
                order = _row_dict(row)
                if order["status"] == "paid":
                    return _reply(200, {"success": True, "status": "paid", "plan": _active_plan(c, uid)})
                if not is_configured():
                    return _reply(503, {"success": False, "error": "Payments not configured", "not_configured": True})
                prov = get_provider()
                tracker = order.get("tracker") or ""
                paid, why = False, ""
                sig = str(payload.get("sig") or payload.get("signature") or "")
                if sig and hasattr(prov, "verify_redirect_signature") and \
                        prov.verify_redirect_signature(tracker, sig):  # type: ignore[attr-defined]
                    paid, why = True, "signature"
                elif hasattr(prov, "payment_succeeded"):
                    paid, why = prov.payment_succeeded(tracker)  # type: ignore[attr-defined]
                if not paid:
                    return _reply(200, {"success": True, "status": order["status"], "paid": False,
                                        "detail": f"Safepay has not confirmed this payment yet ({why})."})
                newly = _apply_paid_webhook(c, order, tracker, "safepay")
                plan = _active_plan(c, uid)
            if newly:
                _receipt(order)
            return _reply(200, {"success": True, "status": "paid", "paid": True, "plan": plan})

        if path == "/api/payments/order" and method == "GET":
            require(user)
            uid = int(user["id"])  # type: ignore[index]
            ref = (query.get("ref") or "").strip()
            with connect() as c:
                row = c.execute("SELECT * FROM pay_orders WHERE order_ref=? AND user_id=?", (ref, uid)).fetchone()
                if not row:
                    return _reply(404, {"success": False, "error": "Order not found"})
                d = _row_dict(row)
                # Read-only status check: never marks anything paid here.
                return _reply(200, {
                    "success": True,
                    "order": {
                        "order_ref": d["order_ref"],
                        "product_id": d["product_id"],
                        "plan_code": d["plan_code"],
                        "amount_pkr": int(d["amount_paisa"]) // 100,
                        "status": d["status"],
                    },
                })

        # 3. Admin finance routes (refunds & daily reconciliation)
        if path == "/api/admin/payments/reconciliation" and method == "GET":
            require(user, roles="admin", admin_scope="finance")
            with connect() as c:
                orders_n = c.execute("SELECT COUNT(*) AS n FROM pay_orders").fetchone()["n"]
                paid_row = c.execute("SELECT COUNT(*) AS n, COALESCE(SUM(amount_paisa), 0) AS s FROM pay_payments WHERE status='paid'").fetchone()
                ref_row = c.execute("SELECT COUNT(*) AS n, COALESCE(SUM(amount_paisa), 0) AS s FROM pay_refunds").fetchone()
                recent = c.execute(
                    """SELECT p.id, p.order_id, p.user_id, p.amount_paisa, p.method, p.status, p.created_at, o.order_ref, o.product_id
                       FROM pay_payments p JOIN pay_orders o ON o.id = p.order_id
                       ORDER BY p.created_at DESC LIMIT 50"""
                ).fetchall()
            gross = int(paid_row["s"] or 0)
            refunded = int(ref_row["s"] or 0)
            return _reply(200, {
                "success": True,
                "summary": {
                    "orders_total": int(orders_n or 0),
                    "paid_count": int(paid_row["n"] or 0),
                    "refund_count": int(ref_row["n"] or 0),
                    "gross_pkr": gross // 100,
                    "refunded_pkr": refunded // 100,
                    "net_pkr": max(0, gross - refunded) // 100,
                },
                "items": [_row_dict(r) for r in recent],
            })

        if path == "/api/admin/payments/refund" and method == "POST":
            scope = require(user, roles="admin", admin_scope="finance")
            admin_id = int(user["id"])  # type: ignore[index]
            payment_id = int(payload.get("payment_id") or 0)
            reason = str(payload.get("reason") or "").strip()
            if len(reason) < 5:
                return _reply(422, {"success": False, "error": "Refund reason must be at least 5 characters."})
            with connect() as c:
                prow = c.execute("SELECT * FROM pay_payments WHERE id=?", (payment_id,)).fetchone()
                if not prow:
                    return _reply(404, {"success": False, "error": "Payment not found"})
                pmt = _row_dict(prow)
                if pmt["status"] == "refunded":
                    return _reply(409, {"success": False, "error": "Payment is already refunded"})
                now = time.time()
                c.execute(
                    """INSERT INTO pay_refunds(payment_id, order_id, user_id, admin_id, amount_paisa, reason, status, created_at)
                       VALUES(?,?,?,?,?,?,'completed',?)""",
                    (pmt["id"], pmt["order_id"], pmt["user_id"], admin_id, pmt["amount_paisa"], reason[:500], now),
                )
                c.execute("UPDATE pay_payments SET status='refunded' WHERE id=?", (pmt["id"],))
                c.execute("UPDATE pay_orders SET status='refunded', updated_at=? WHERE id=?", (now, pmt["order_id"]))
            try:
                from .admin_api import audit
                audit(user, "payment.refund", "payment", str(payment_id), reason[:500], scope, ip=ip)
            except Exception:
                pass
            return _reply(200, {"success": True, "payment_id": payment_id, "status": "refunded"})

        return _reply(404, {"success": False, "error": "Unknown payment endpoint"})
    except AccessError as e:
        return _reply(e.status, {"success": False, "error": e.error, **e.extra})
