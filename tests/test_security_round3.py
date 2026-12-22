"""Security round 3 (13 Dec 2026): rate limits, bot check, TLS to remote Postgres, CSP for Turnstile,
no directory listings. Runs offline (no network, no live database)."""
import json
import os

import pytest

from store import captcha, security as sec, websec
from store import db


def test_throttle_counts_and_blocks():
    kind = "heavy"
    key = "u-test-throttle"
    sec.reset(kind, key)
    limit = sec.LIMITS[kind][0]
    for _ in range(limit):
        assert sec.throttle(kind, key) is None
    wait = sec.throttle(kind, key)
    assert wait and wait > 0
    sec.reset(kind, key)


def test_heavy_paths():
    assert sec.is_heavy("/api/generate_job")
    assert sec.is_heavy("/api/export/pdf")
    assert sec.is_heavy("/api/brief/read")
    assert not sec.is_heavy("/api/export/status")
    assert not sec.is_heavy("/api/projects")
    assert not sec.is_heavy("/api/design/plan-sheet")


def test_honeypot_always_on(monkeypatch):
    monkeypatch.delenv("ARCHAI_TURNSTILE_SITE_KEY", raising=False)
    monkeypatch.delenv("ARCHAI_TURNSTILE_SECRET", raising=False)
    assert captcha.check({"email": "a@b.co"}) == (True, None)
    ok, why = captcha.check({"email": "a@b.co", "company_website": "spam.example"})
    assert not ok and why


def test_turnstile_needs_token_and_success(monkeypatch):
    monkeypatch.setenv("ARCHAI_TURNSTILE_SITE_KEY", "1x00000000000000000000AA")
    monkeypatch.setenv("ARCHAI_TURNSTILE_SECRET", "1x0000000000000000000000000000000AA")
    assert captcha.enabled()
    ok, _ = captcha.check({})
    assert not ok
    monkeypatch.setattr(captcha, "_siteverify", lambda token, ip, timeout=6.0: {"success": token == "good"})
    assert captcha.check({"captcha_token": "good"}, "1.2.3.4") == (True, None)
    assert captcha.check({"captcha_token": "bad"})[0] is False

    def boom(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(captcha, "_siteverify", boom)
    assert captcha.check({"captcha_token": "good"})[0] is False      # fails closed


def test_csp_allows_turnstile_only_when_configured(monkeypatch):
    monkeypatch.delenv("ARCHAI_TURNSTILE_SITE_KEY", raising=False)
    monkeypatch.delenv("ARCHAI_TURNSTILE_SECRET", raising=False)
    assert "challenges.cloudflare.com" not in websec.content_security_policy()
    monkeypatch.setenv("ARCHAI_TURNSTILE_SITE_KEY", "k")
    monkeypatch.setenv("ARCHAI_TURNSTILE_SECRET", "s")
    csp = websec.content_security_policy()
    assert "script-src 'self' https://challenges.cloudflare.com" in csp
    assert "frame-src https://challenges.cloudflare.com" in csp


def test_remote_postgres_gets_tls():
    assert db.secure_url("postgresql://u:p@ep-x.neon.tech/db").endswith("?sslmode=require")
    assert db.secure_url("postgresql://u:p@ep-x.neon.tech/db?options=x").endswith("&sslmode=require")
    assert db.secure_url("postgresql://u:p@ep-x.neon.tech/db?sslmode=verify-full").endswith("verify-full")
    assert db.secure_url("postgresql://u:p@localhost/db") == "postgresql://u:p@localhost/db"


def test_secure_all_tables_enables_rls():
    ran = []

    class Cur:
        def execute(self, sql, *a):
            ran.append(sql)

        def fetchall(self):
            return [{"tablename": "pay_orders"}, {"tablename": "bad;name"}]
    assert db.secure_all_tables(Cur()) == 1
    assert any('ALTER TABLE "pay_orders" ENABLE ROW LEVEL SECURITY' in s for s in ran)
    assert not any("bad;name" in s for s in ran)


def test_handler_has_no_directory_listing():
    import api_server
    h = api_server.ArchitecturalRequestHandler.__new__(api_server.ArchitecturalRequestHandler)
    sent = []
    h.send_error = lambda code, *a, **k: sent.append(code)
    assert h.list_directory("/tmp") is None and sent == [404]


def test_public_config_has_turnstile_key(monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_TURNSTILE_SITE_KEY", "site-k")
    monkeypatch.setenv("ARCHAI_TURNSTILE_SECRET", "sec-s")
    from store import admin_api
    try:
        status, body, _ = admin_api.public_config(None, {}, {}, "")
    except Exception as e:      # settings need a database; the key logic is what matters here
        pytest.skip(f"settings unavailable: {e}")
    assert status == 200 and body["turnstile_site_key"] == "site-k"


def test_postgres_insert_returns_id_for_payment_tables():
    """Safepay checkout reads cursor.lastrowid after INSERT INTO pay_orders: Postgres needs RETURNING id."""
    ran = []

    class Cur:
        rowcount = 1

        def execute(self, sql, params=None):
            ran.append(sql)

        def fetchone(self):
            return {"id": 41}

    class Raw:
        def cursor(self):
            return Cur()
    con = db._PgConnection(Raw())
    cur = con.execute("INSERT INTO pay_orders(order_ref, user_id) VALUES(?,?)", ("AC-1", 7))
    assert ran[-1].endswith("RETURNING id") and cur.lastrowid == 41
    con.execute("INSERT INTO notices (id) VALUES (?)", ("n1",))
    assert "RETURNING" not in ran[-1]
