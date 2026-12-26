"""Password reset by email, what the site says when it cannot
send email, one-time tokens, and the Postgres pool after the database has closed idle connections."""
import os
import queue
import re
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)


class _H:
    """The parts of the request handler that web_auth uses."""

    def __init__(self):
        self.headers, self.client_address, self._extra_headers, self.out = {}, ("127.0.0.1", 1), [], None

    def _user(self):
        return None

    def _send_json(self, body, status_code=200):
        self.out = (status_code, body)


@pytest.fixture()
def auth(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_HIBP", "0")
    monkeypatch.setenv("ARCHAI_PUBLIC_URL", "https://archicraft.test")
    for k in ("ARCHAI_EMAIL_DEV_LINK", "ARCHAI_SMTP_HOST", "ARCHAI_SMTP_FROM", "ARCHAI_TURNSTILE_SITE_KEY"):
        monkeypatch.delenv(k, raising=False)
    from store import accounts, security, web_auth
    security._EVENTS.clear()
    accounts.register("owner@example.com", "first-horse-battery-1", "Owner", "homeowner", terms_accepted=True)
    # run "background" work at once so the test can look at the result
    monkeypatch.setattr(web_auth, "_send_in_background", lambda fn: fn())
    return web_auth, accounts


def _post(web_auth, path, body):
    h = _H()
    web_auth.handle(h, "POST", path, body)
    return h.out


def test_says_so_when_email_is_not_set_up(auth):
    web_auth, _ = auth
    a = _post(web_auth, "/api/auth/password/forgot", {"email": "owner@example.com"})
    b = _post(web_auth, "/api/auth/password/forgot", {"email": "nobody@example.com"})
    assert a[0] == 503 and a[1]["success"] is False and "sent" not in a[1]["error"]
    assert a == b                                    # and still does not reveal which accounts exist


def test_email_has_a_working_one_time_link(auth, monkeypatch):
    web_auth, accounts = auth
    monkeypatch.setenv("ARCHAI_SMTP_HOST", "smtp.test")
    monkeypatch.setenv("ARCHAI_SMTP_FROM", "ArchiCraft <no-reply@archicraft.test>")
    sent = []
    monkeypatch.setattr(web_auth, "_send_email", lambda to, subject, text, html=None: sent.append((to, subject, text, html)) or True)
    st, known = _post(web_auth, "/api/auth/password/forgot", {"email": "Owner@Example.com"})
    st2, unknown = _post(web_auth, "/api/auth/password/forgot", {"email": "nobody@example.com"})
    assert st == st2 == 200 and known == unknown and "dev_token" not in known
    assert len(sent) == 1 and sent[0][0] == "owner@example.com"
    link = re.search(r"https://archicraft\.test/reset-password#token=(\S+)", sent[0][2])
    assert link and link.group(0) in sent[0][3]
    new = "second-horse-battery-2"
    st, _b = _post(web_auth, "/api/auth/password/reset", {"token": link.group(1), "password": new})
    assert st == 200
    assert sent[-1][1] == "Your ArchiCraft password was changed" and new not in sent[-1][2]
    assert _post(web_auth, "/api/auth/password/reset", {"token": link.group(1), "password": "third-one-333"})[0] == 400
    assert accounts.check_credentials("owner@example.com", new)
    with pytest.raises(accounts.AuthError):
        accounts.check_credentials("owner@example.com", "first-horse-battery-1")


def test_port_465_uses_tls_from_the_start(auth, monkeypatch):
    web_auth, _ = auth
    used = []

    class Fake:
        def __init__(self, host, port, **kw):
            used.append((type(self).__name__, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, **kw):
            used.append("starttls")

        def send_message(self, m):
            used.append("sent")

    class Ssl(Fake):
        pass

    monkeypatch.setenv("ARCHAI_SMTP_HOST", "smtp.test")
    monkeypatch.setenv("ARCHAI_SMTP_FROM", "a@b.test")
    monkeypatch.delenv("ARCHAI_SMTP_USER", raising=False)
    monkeypatch.setattr(web_auth.smtplib, "SMTP", Fake)
    monkeypatch.setattr(web_auth.smtplib, "SMTP_SSL", Ssl)
    monkeypatch.setenv("ARCHAI_SMTP_PORT", "465")
    assert web_auth._send_email("x@y.test", "s", "t") and used[0][0] == "Ssl" and "starttls" not in used
    used.clear()
    monkeypatch.setenv("ARCHAI_SMTP_PORT", "587")
    assert web_auth._send_email("x@y.test", "s", "t") and used[0][0] == "Fake" and "starttls" in used


def test_dead_pooled_connection_is_replaced(monkeypatch):
    from store import db

    class Raw:
        closed = broken = False

        def __init__(self, alive=True):
            self.alive = alive

        def execute(self, sql):
            if not self.alive:
                raise RuntimeError("terminating connection due to idle timeout")

        def close(self):
            self.closed = True

    dead, fresh = Raw(alive=False), Raw()
    pool = queue.LifoQueue()
    pool.put(dead)                                    # rested in the pool; the database has closed it since
    monkeypatch.setattr(db, "database_url", lambda: "postgres://test")
    monkeypatch.setattr(db, "_POOL", pool)
    monkeypatch.setattr(db, "_POOL_URL", "postgres://test")
    monkeypatch.setattr(db, "_pg_init", lambda raw, url: None)
    monkeypatch.setattr(db, "_pg_new_connection", lambda url: fresh)
    with db._connect_pg() as con:
        assert con.raw is fresh
    assert dead.closed
