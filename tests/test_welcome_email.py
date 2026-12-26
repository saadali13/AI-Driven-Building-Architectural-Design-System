import json
import smtplib
from pathlib import Path
from typing import List


class _FakeHandler:
    def __init__(self):
        self.headers = {"User-Agent": "pytest"}
        self.client_address = ("127.0.0.1", 12345)
        self._extra_headers = []
        self.status = 0
        self.body = None

    def _user(self):
        return None

    def _send_json(self, obj, status_code=200):
        self.status = status_code
        self.body = obj


def _setup_temp_db(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_PUBLIC_URL", "https://app.archicraft.test")
    monkeypatch.setenv("ARCHAI_SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("ARCHAI_SMTP_PORT", "587")
    monkeypatch.setenv("ARCHAI_SMTP_FROM", "noreply@archicraft.test")
    monkeypatch.setenv("ARCHAI_SMTP_USER", "user")
    monkeypatch.setenv("ARCHAI_SMTP_PASSWORD", "pass")

    from store import db, accounts
    accounts.clear_user_cache()
    return db, accounts


def test_welcome_email_first_and_second_login(monkeypatch, tmp_path):
    _, accounts = _setup_temp_db(monkeypatch, tmp_path)
    from store import web_auth

    sent_msgs: List[object] = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=10):
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self, **kwargs):
            pass

        def login(self, user, pw):
            pass

        def send_message(self, msg):
            sent_msgs.append(msg)

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    accounts.register("ayesha@example.com", "StrongPass99!", name="Ayesha Khan", role="homeowner")
    # 1st login -> sends 1 welcome email
    h1 = _FakeHandler()
    web_auth.handle(h1, "POST", "/api/auth/login", {"email": "ayesha@example.com", "password": "StrongPass99!"})
    assert h1.status == 200
    assert h1.body["success"] is True

    # Wait briefly for daemon thread to finish
    uid = int(h1.body["user"]["id"])
    import time
    for _ in range(50):
        if accounts.welcome_sent(uid):
            break
        time.sleep(0.02)

    assert len(sent_msgs) == 1
    msg = sent_msgs[0]
    assert msg["Subject"] == "Welcome to ArchiCraft"
    assert msg["To"] == "ayesha@example.com"
    plain = msg.get_body(preferencelist=("plain",)).get_content()
    html = msg.get_body(preferencelist=("html",)).get_content()
    assert "Ayesha Khan" in plain
    assert "https://app.archicraft.test/app" in plain
    assert "StrongPass99!" not in plain
    assert "Ayesha Khan" in html
    assert "https://app.archicraft.test/app" in html
    assert accounts.welcome_sent(uid) is True

    # 2nd login -> sends NO welcome email
    h2 = _FakeHandler()
    web_auth.handle(h2, "POST", "/api/auth/login", {"email": "ayesha@example.com", "password": "StrongPass99!"})
    assert h2.status == 200
    time.sleep(0.08)
    assert len(sent_msgs) == 1


def test_welcome_email_smtp_failure_does_not_block_login(monkeypatch, tmp_path):
    _, accounts = _setup_temp_db(monkeypatch, tmp_path)
    from store import web_auth

    class FailingSMTP:
        def __init__(self, *args, **kwargs):
            raise OSError("SMTP unreachable")

    monkeypatch.setattr(smtplib, "SMTP", FailingSMTP)
    accounts.register("tariq@example.com", "StrongPass99!", name="Tariq", role="architect")

    h = _FakeHandler()
    web_auth.handle(h, "POST", "/api/auth/login", {"email": "tariq@example.com", "password": "StrongPass99!"})
    assert h.status == 200
    assert h.body["success"] is True

    import time
    time.sleep(0.1)
    uid = int(h.body["user"]["id"])
    # welcome_sent_at must remain NULL after failed send
    assert accounts.welcome_sent(uid) is False


def test_welcome_email_ignores_billing_flag(monkeypatch, tmp_path):
    monkeypatch.setenv("ARCHAI_BILLING_ENABLED", "0")
    _, accounts = _setup_temp_db(monkeypatch, tmp_path)
    from store import web_auth

    sent_msgs: List[object] = []

    class FakeSMTP:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, **kwargs):
            pass

        def login(self, u, p):
            pass

        def send_message(self, msg):
            sent_msgs.append(msg)

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    accounts.register("bilal@example.com", "StrongPass99!", name="Bilal", role="contractor")

    h = _FakeHandler()
    web_auth.handle(h, "POST", "/api/auth/login", {"email": "bilal@example.com", "password": "StrongPass99!"})
    assert h.status == 200

    import time
    uid = int(h.body["user"]["id"])
    for _ in range(50):
        if accounts.welcome_sent(uid):
            break
        time.sleep(0.02)
    assert len(sent_msgs) == 1
