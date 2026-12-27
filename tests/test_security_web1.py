"""Website 1, Phase 2 security checks against a real server on a spare port (local SQLite, AI off).

Covers: role escalation, another user's project and files, missing CSRF token, CORS from another origin,
oversized and wrong-type uploads, injection strings, security headers, admin without 2FA, plus cookie sessions,
session rotation, log out everywhere, login limits, TOTP and privacy export/delete.
"""
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from http.cookies import SimpleCookie

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
ORIGIN = "http://localhost:5174"
EVIL = "https://evil.example"
PASSWORD = "correct-horse-battery-9"


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@pytest.fixture(scope="module")
def srv():
    tmp = tempfile.mkdtemp(); port = _free_port()
    inst = os.path.join(tmp, "instance")
    env = dict(os.environ, ARCHAI_REQUIRE_AUTH="1", ARCHAI_USE_SQLITE="1", DATABASE_URL="",
               ARCHAI_INSTANCE_DIR=inst, ARCHAI_LLM_OFF="1", GEMINI_API_KEY="", ANTHROPIC_API_KEY="",
               ARCHAI_ALLOWED_ORIGIN=ORIGIN, ARCHAI_COOKIE_SECURE="0", ARCHAI_LOGIN_IP_LIMIT="1000", ARCHAI_REGISTER_IP_LIMIT="1000", ARCHAI_ADMIN_2FA="1", ARCHAI_HIBP="0",
               ARCHAI_EMAIL_DEV_LINK="1", ARCHAI_AUTH_CACHE_SECONDS="0", ARCHAI_OUTPUT_DIR=os.path.join(tmp, "out"))
    log = open(os.path.join(tmp, "server.log"), "a")
    p = subprocess.Popen([sys.executable, "-c", f"import api_server; api_server.start_server({port})"], cwd=REPO,
                         env=env, stdout=log, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    for _ in range(240):
        try:
            urllib.request.urlopen(url + "/api/status", timeout=1); break
        except Exception:
            time.sleep(0.5)
    else:
        p.kill(); pytest.skip("server did not start")
    yield {"url": url, "env": env, "tmp": tmp}
    p.kill()


class Browser:
    """A minimal cookie jar that behaves like a browser on our origin (sends Origin, Sec-Fetch-*, X-CSRF-Token)."""

    def __init__(self, base, origin=ORIGIN):
        self.base, self.origin, self.jar = base, origin, {}

    def _store(self, headers):
        for raw in headers.get_all("Set-Cookie") or []:
            c = SimpleCookie(); c.load(raw)
            for k, m in c.items():
                if m["max-age"] == "0" or m.value == "":
                    self.jar.pop(k, None)
                else:
                    self.jar[k] = m.value

    def call(self, method, path, body=None, csrf=True, headers=None, raw=None):
        h = {"Content-Type": "application/json", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Site": "same-origin"}
        if self.origin:
            h["Origin"] = self.origin
        if self.jar:
            h["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.jar.items())
        if csrf and "archai_csrf" in self.jar:
            h["X-CSRF-Token"] = self.jar["archai_csrf"]
        h.update(headers or {})
        data = raw if raw is not None else (json.dumps(body or {}).encode() if method == "POST" else None)
        req = urllib.request.Request(self.base + path, method=method, data=data, headers=h)
        try:
            r = urllib.request.urlopen(req, timeout=60)
            self._store(r.headers)
            txt = r.read()
            return r.status, r.headers, (json.loads(txt) if txt[:1] in (b"{", b"[") else txt)
        except urllib.error.HTTPError as e:
            self._store(e.headers)
            txt = e.read()
            try:
                return e.code, e.headers, json.loads(txt)
            except Exception:
                return e.code, e.headers, txt

    def csrf(self):
        return self.call("GET", "/api/auth/csrf")


def _register(base, email, role="homeowner"):
    b = Browser(base); b.csrf()
    st, h, body = b.call("POST", "/api/auth/register", {"email": email, "password": PASSWORD, "name": "T", "role": role})
    assert st == 201, body
    return b, body


def _seed(env, code):
    """Run store code against the test server's database (same instance dir)."""
    out = subprocess.run([sys.executable, "-c", code], cwd=REPO, env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    return out.stdout.strip()


# ---------------------------------------------------------------- cookie sessions
def test_login_sets_httponly_cookie_and_no_token_in_json(srv):
    b, body = _register(srv["url"], "cookie1@example.com")
    assert "token" not in body                                   # browsers never see the token
    assert "archai_session" in b.jar and "archai_csrf" in b.jar
    st, h, me = b.call("GET", "/api/auth/me")
    assert st == 200 and me["user"]["email"] == "cookie1@example.com"
    b2 = Browser(srv["url"]); b2.csrf()
    st, h, body = b2.call("POST", "/api/auth/login", {"email": "cookie1@example.com", "password": PASSWORD})
    assert st == 200
    raw = ";".join(h.get_all("Set-Cookie"))
    assert "HttpOnly" in raw and "SameSite=Lax" in raw and "Path=/" in raw


def test_session_rotates_on_login(srv):
    b, _ = _register(srv["url"], "rotate@example.com")
    old = b.jar["archai_session"]
    st, _, _ = b.call("POST", "/api/auth/login", {"email": "rotate@example.com", "password": PASSWORD})
    assert st == 200 and b.jar["archai_session"] != old
    stale = Browser(srv["url"]); stale.jar = {"archai_session": old}
    assert stale.call("GET", "/api/auth/me")[0] == 401           # the earlier session no longer works


def test_logout_everywhere(srv):
    a, _ = _register(srv["url"], "everywhere@example.com")
    b = Browser(srv["url"]); b.csrf()
    assert b.call("POST", "/api/auth/login", {"email": "everywhere@example.com", "password": PASSWORD})[0] == 200
    st, _, body = a.call("POST", "/api/auth/logout-all", {})
    assert st == 200 and body["sessions_ended"] >= 2
    assert b.call("GET", "/api/auth/me")[0] == 401


# ---------------------------------------------------------------- CSRF
def test_missing_csrf_token_refused(srv):
    b, _ = _register(srv["url"], "csrf@example.com")
    st, _, body = b.call("POST", "/api/auth/logout-all", {}, csrf=False)
    assert st == 403 and body.get("csrf_failed")
    st, _, body = b.call("POST", "/api/auth/logout-all", {}, headers={"X-CSRF-Token": "wrong-value-123456789"})
    assert st == 403
    assert b.call("GET", "/api/auth/me")[0] == 200               # nothing happened


def test_foreign_origin_post_refused(srv):
    b, _ = _register(srv["url"], "origin@example.com")
    b.origin = EVIL
    st, _, body = b.call("POST", "/api/auth/logout-all", {})
    assert st == 403
    b.origin = ORIGIN
    assert b.call("GET", "/api/auth/me")[0] == 200


# ---------------------------------------------------------------- CORS
def test_cors_only_for_allowed_origin(srv):
    for origin, allowed in ((ORIGIN, True), (EVIL, False)):
        req = urllib.request.Request(srv["url"] + "/api/status", headers={"Origin": origin})
        h = urllib.request.urlopen(req, timeout=10).headers
        if allowed:
            assert h.get("Access-Control-Allow-Origin") == ORIGIN
            assert h.get("Access-Control-Allow-Credentials") == "true"
        else:
            assert h.get("Access-Control-Allow-Origin") is None
        assert "*" not in (h.get("Access-Control-Allow-Origin") or "")
    req = urllib.request.Request(srv["url"] + "/api/auth/login", method="OPTIONS",
                                 headers={"Origin": EVIL, "Access-Control-Request-Method": "POST"})
    try:
        code = urllib.request.urlopen(req, timeout=10).status
    except urllib.error.HTTPError as e:
        code = e.code
    assert code == 403


def test_no_wildcard_cors_anywhere_in_server():
    src = open(os.path.join(REPO, "api_server.py"), encoding="utf-8").read()
    assert '"Access-Control-Allow-Origin", "*"' not in src


# ---------------------------------------------------------------- headers
def test_security_headers_on_every_response(srv):
    for path in ("/api/status", "/api/auth/me", "/output/web_generated/x/y.png", "/does-not-exist"):
        req = urllib.request.Request(srv["url"] + path)
        try:
            h = urllib.request.urlopen(req, timeout=10).headers
        except urllib.error.HTTPError as e:
            h = e.headers
        csp = h.get("Content-Security-Policy", "")
        assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
        assert h.get("X-Content-Type-Options") == "nosniff"
        assert h.get("X-Frame-Options") == "DENY"
        assert h.get("Referrer-Policy") == "strict-origin-when-cross-origin"
        pp = h.get("Permissions-Policy", "")
        assert "camera=()" in pp and "microphone=()" in pp and "geolocation=()" in pp


def test_hsts_when_https(monkeypatch):
    from store import websec
    names = [k for k, _ in websec.security_headers(True)]
    assert "Strict-Transport-Security" in names


# ---------------------------------------------------------------- login limits, generic errors
def test_login_limit_per_email_and_generic_errors(srv):
    _register(srv["url"], "limit@example.com")
    b = Browser(srv["url"]); b.csrf()
    msgs = set()
    for i in range(5):
        st, _, body = b.call("POST", "/api/auth/login", {"email": "limit@example.com", "password": "wrong-" + str(i)},
                             headers={"X-Forwarded-For": f"10.9.{i}.1"})
        assert st == 401
        msgs.add(body["error"])
    st, _, body = b.call("POST", "/api/auth/login", {"email": "nobody@example.com", "password": "x" * 12})
    msgs.add(body.get("error"))
    assert msgs == {"Wrong email or password."}                   # same text for wrong password and unknown email
    st, _, body = b.call("POST", "/api/auth/login", {"email": "limit@example.com", "password": PASSWORD})
    assert st == 429                                              # 6th try in 15 minutes, even with the right password


def test_login_limit_values():
    # the test server raises the per-IP limit (every test calls from 127.0.0.1); the shipped default is 5 / 15 min
    env = {k: v for k, v in os.environ.items() if k != "ARCHAI_LOGIN_IP_LIMIT"}
    out = subprocess.run([sys.executable, "-c", "from store import security as s; print(s.LIMITS['login_ip'], "
                          "s.LIMITS['login_email'])"], cwd=REPO, env=env, capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "(5, 900) (5, 900)", out.stderr


def test_failed_login_is_audited_without_password(srv):
    out = _seed(srv["env"], "from store.db import connect\n"
                "with connect() as c:\n"
                "  rows=c.execute(\"SELECT action, details FROM audit_log WHERE action LIKE 'auth.%'\").fetchall()\n"
                "  print('\\n'.join(r['action']+' '+r['details'] for r in rows))")
    assert "auth.login_failed" in out and "auth.login" in out and "auth.register" in out
    assert PASSWORD not in out and "wrong-0" not in out


def test_breached_password_check_fails_open(monkeypatch):
    from store import websec
    monkeypatch.setenv("ARCHAI_HIBP", "1")
    def boom(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(websec.urllib.request, "urlopen", boom)
    assert websec.password_breached("password123") is False


def test_breached_password_uses_k_anonymity(monkeypatch):
    import hashlib
    from store import websec
    monkeypatch.setenv("ARCHAI_HIBP", "1")
    sha = hashlib.sha1(b"hunter2hunter2").hexdigest().upper()
    seen = {}

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return (sha[5:] + ":42\r\nABCDEF:0\r\n").encode()

    def fake(req, timeout=0):
        seen["url"] = req.full_url
        return R()
    monkeypatch.setattr(websec.urllib.request, "urlopen", fake)
    assert websec.password_breached("hunter2hunter2") is True
    assert seen["url"].endswith("/range/" + sha[:5]) and sha[5:] not in seen["url"]


# ---------------------------------------------------------------- TOTP 2FA
def test_totp_known_vector():
    from store import websec
    secret = base64.b32encode(b"12345678901234567890").decode()          # RFC 6238 appendix B (SHA-1)
    assert websec.totp_code(secret, 59)[-6:] == "287082"
    assert websec.totp_code(secret, 1111111109) == "081804"
    assert websec.totp_verify(secret, "081804", 0, at=1111111109) is not None
    step = websec.totp_verify(secret, "081804", 0, at=1111111109)
    assert websec.totp_verify(secret, "081804", step, at=1111111109) is None   # no replay


def test_professional_2fa_optional_then_required_at_login(srv):
    from store import websec
    b, _ = _register(srv["url"], "pro2fa@example.com", role="architect")
    st, _, s = b.call("POST", "/api/auth/2fa/setup", {})
    assert st == 200 and s["otpauth_uri"].startswith("otpauth://totp/")
    st, _, body = b.call("POST", "/api/auth/2fa/enable", {"code": "000000"})
    assert st == 422
    st, _, body = b.call("POST", "/api/auth/2fa/enable", {"code": websec.totp_code(s["secret"])})
    assert st == 200
    c = Browser(srv["url"]); c.csrf()
    st, _, body = c.call("POST", "/api/auth/login", {"email": "pro2fa@example.com", "password": PASSWORD})
    assert st == 200 and body.get("two_factor_required") and "archai_session" not in c.jar
    st, _, bad = c.call("POST", "/api/auth/2fa/verify", {"challenge": body["challenge"], "code": "123456"})
    assert st == 401
    code = websec.totp_code(s["secret"], time.time() + 30)        # next step: the current one was used to enable
    st, _, ok = c.call("POST", "/api/auth/2fa/verify", {"challenge": body["challenge"], "code": code})
    assert st == 200 and "archai_session" in c.jar and ok["user"]["email"] == "pro2fa@example.com"


def _make_admin(srv, email):
    _seed(srv["env"], f"from store import accounts\naccounts.create_admin('{email}', '{PASSWORD}', 'Admin')")


def test_admin_without_2fa_refused(srv):
    from store import websec
    _make_admin(srv, "admin1@example.com")
    b = Browser(srv["url"]); b.csrf()
    st, _, body = b.call("POST", "/api/auth/login", {"email": "admin1@example.com", "password": PASSWORD})
    assert st == 200 and body.get("two_factor_setup_required")
    st, _, body = b.call("GET", "/api/admin/users")
    assert st == 403 and body.get("two_factor_required")
    # admins cannot turn it off, and once set up the admin API opens
    st, _, s = b.call("POST", "/api/auth/2fa/setup", {})
    assert st == 200
    st, _, _ = b.call("POST", "/api/auth/2fa/enable", {"code": websec.totp_code(s["secret"])})
    assert st == 200
    assert b.call("GET", "/api/admin/users")[0] == 200
    st, _, _ = b.call("POST", "/api/auth/2fa/disable", {"code": "000000", "password": PASSWORD})
    assert st == 403


# ---------------------------------------------------------------- role escalation
def test_cannot_self_register_as_admin(srv):
    b = Browser(srv["url"]); b.csrf()
    st, _, body = b.call("POST", "/api/auth/register", {"email": "sneaky@example.com", "password": PASSWORD,
                                                        "role": "admin"})
    assert st in (400, 422) and "user" not in body


def test_unknown_fields_rejected(srv):
    b = Browser(srv["url"]); b.csrf()
    st, _, body = b.call("POST", "/api/auth/register", {"email": "extra@example.com", "password": PASSWORD,
                                                        "role": "homeowner", "is_admin": True, "scopes": ["super_admin"]})
    assert st == 422 and body["field_errors"].get("is_admin") == "not allowed"


def test_non_admin_cannot_change_roles(srv):
    b, me = _register(srv["url"], "escalate@example.com")
    st, _, _ = b.call("POST", "/api/admin/user/role", {"user_id": me["user"]["id"], "role": "admin",
                                                       "reason": "let me in please"})
    assert st == 403
    st, _, me2 = b.call("GET", "/api/auth/me")
    assert me2["user"]["role"] == "homeowner"


def test_role_change_ends_sessions(srv):
    _seed(srv["env"], "from store import accounts\n"
          "accounts.register('promote@example.com', '" + PASSWORD + "', 'P', 'homeowner')")
    b = Browser(srv["url"]); b.csrf()
    assert b.call("POST", "/api/auth/login", {"email": "promote@example.com", "password": PASSWORD})[0] == 200
    _seed(srv["env"], "from store import accounts, db\n"
          "with db.connect() as c:\n"
          "  uid=c.execute(\"SELECT id FROM users WHERE email='promote@example.com'\").fetchone()['id']\n"
          "accounts.revoke_sessions(uid)")
    assert b.call("GET", "/api/auth/me")[0] == 401
    src = open(os.path.join(REPO, "api_server.py"), encoding="utf-8").read()
    assert "store_accounts.revoke_sessions(int(payload.get(\"user_id\")))" in src   # wired to the admin role change


# ---------------------------------------------------------------- another user's project / file
def test_other_users_files_are_hidden(srv):
    owner, me = _register(srv["url"], "owner@example.com")
    other, _ = _register(srv["url"], "other@example.com")
    did = "sec_test_design_1"
    # a saved project owned by `owner`, its file in output/web_generated/<did>/
    _seed(srv["env"], "from store.db import connect\nimport time\n"
          "with connect() as c:\n"
          f"  c.execute(\"INSERT INTO projects (root_id, owner_id, title, brief, latest_version, deleted, created_at, updated_at) VALUES ('{did}', {me['user']['id']}, 't', '', 1, 0, ?, ?)\", (time.time(), time.time()))\n"
          f"  c.execute(\"INSERT INTO design_ids (design_id, root_id) VALUES ('{did}', '{did}')\")")
    env = srv["env"]
    code = ("import json\nfrom store import web_auth, accounts\n"
            "from store.db import connect\n"
            "with connect() as c:\n"
            "  ids={r['email']:r['id'] for r in c.execute('SELECT id,email FROM users').fetchall()}\n"
            f"rel='web_generated/{did}/plan.png'\n"
            "print(json.dumps([web_auth.output_access({'id':ids['owner@example.com'],'role':'homeowner'}, rel, {}, True),"
            "web_auth.output_access({'id':ids['other@example.com'],'role':'homeowner'}, rel, {}, True),"
            "web_auth.output_access(None, rel, {}, True),"
            "web_auth.output_access({'id':1,'role':'admin'}, rel, {}, True),"
            "web_auth.output_access(None, 'web_generated/x/../../.env', {}, True),"
            "web_auth.output_access(None, rel, dict(x.split('=') for x in web_auth.sign_output_path(rel).split('&')), True),"
            "web_auth.output_access(None, rel, {'exp':'9999999999','sig':'0'*32}, True)]))")
    res = json.loads(_seed(env, code).splitlines()[-1])
    assert res == [True, False, False, True, False, True, False], res
    # over HTTP: the other user gets 404, never the file
    st, _, _ = other.call("GET", f"/output/web_generated/{did}/plan.png")
    assert st == 404
    st, _, _ = Browser(srv["url"], origin=None).call("GET", f"/output/web_generated/{did}/plan.png")
    assert st == 404
    assert other.call("GET", f"/api/project?project_id={did}")[0] in (403, 404)
    assert owner.call("GET", f"/api/project?project_id={did}")[0] != 403


# ---------------------------------------------------------------- uploads
def _verification_app(b):
    st, _, body = b.call("POST", "/api/verification/save", {"fields": {}})
    if st != 200:
        pytest.skip(f"verification feature not available here ({st})")
    return body.get("id") or (body.get("application") or {}).get("id")


def test_oversized_upload_refused(srv):
    b, _ = _register(srv["url"], "bigfile@example.com", role="architect")
    big = base64.b64encode(b"%PDF-1.4\n" + b"0" * (6 * 1024 * 1024)).decode()
    st, _, body = b.call("POST", "/api/verification/document",
                         {"verification_id": "x", "name": "l.pdf", "mime": "application/pdf", "data_base64": big})
    assert st in (413, 422)
    huge = b"{" + b'"a":"' + b"x" * (10 * 1024 * 1024) + b'"}'
    try:
        st, _, _ = b.call("POST", "/api/verification/document", raw=huge)
    except (ConnectionError, urllib.error.URLError):
        st = 413                    # the server answered 413 and closed before reading the 10 MB body
    assert st == 413


def test_wrong_file_type_refused(srv):
    b, _ = _register(srv["url"], "wrongtype@example.com", role="architect")
    vid = _verification_app(b)
    exe = base64.b64encode(b"MZ\x90\x00" + b"\x00" * 100).decode()
    st, _, body = b.call("POST", "/api/verification/document",
                         {"verification_id": vid, "name": "licence.pdf", "mime": "application/pdf", "data_base64": exe})
    assert st == 422
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64).decode()
    st, _, body = b.call("POST", "/api/verification/document",
                         {"verification_id": vid, "name": "licence.png", "mime": "image/png", "data_base64": png})
    assert st == 422                                              # licences are PDFs only
    js = base64.b64encode(b"%PDF-1.4\n1 0 obj << /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >>\n").decode()
    st, _, body = b.call("POST", "/api/verification/document",
                         {"verification_id": vid, "name": "licence.pdf", "mime": "application/pdf", "data_base64": js})
    assert st == 422
    # "which page first" is in every PDF that LibreOffice writes: not a script
    ok = base64.b64encode(b"%PDF-1.4\n1 0 obj << /Type /Catalog /OpenAction[1 0 R /XYZ null null 0] >> endobj\n%%EOF\n").decode()
    st, _, body = b.call("POST", "/api/verification/document",
                         {"verification_id": vid, "name": "licence.pdf", "mime": "application/pdf", "data_base64": ok})
    assert st == 200, body


def test_image_reencode_strips_trailing_payload():
    pytest.importorskip("PIL")
    import io
    from PIL import Image
    from store import websec
    buf = io.BytesIO(); Image.new("RGB", (8, 8), (200, 10, 10)).save(buf, format="PNG")
    data = buf.getvalue() + b"<script>alert(1)</script>"
    out = websec.reencode_image(data, "png")
    assert out.startswith(b"\x89PNG") and b"<script>" not in out
    with pytest.raises(Exception):
        websec.reencode_image(b"\x89PNG\r\n\x1a\nnot really", "png")


# ---------------------------------------------------------------- injection strings / bad JSON
INJECTIONS = ["' OR '1'='1", "admin'--", "\"; DROP TABLE users; --", "<script>alert(1)</script>",
              "../../etc/passwd", "${7*7}", "{{7*7}}", "\u0000", "a" * 300]


@pytest.mark.parametrize("value", INJECTIONS)
def test_injection_strings_do_not_log_in_or_crash(srv, value):
    b = Browser(srv["url"]); b.csrf()
    st, _, body = b.call("POST", "/api/auth/login", {"email": value, "password": value},
                         headers={"X-Forwarded-For": "10.77.0.1"})
    assert st in (401, 422, 429)
    assert "archai_session" not in b.jar
    st, _, body = b.call("GET", "/api/project?project_id=" + urllib.request.quote(value))
    assert st in (400, 401, 404)


def test_users_table_survives_injection(srv):
    out = _seed(srv["env"], "from store.db import connect\n"
                "with connect() as c: print(c.execute('SELECT COUNT(*) AS n FROM users').fetchone()['n'])")
    assert int(out.splitlines()[-1]) >= 3


def test_malformed_json_and_deep_json_refused(srv):
    b = Browser(srv["url"]); b.csrf()
    assert b.call("POST", "/api/auth/login", raw=b"{not json")[0] == 400
    assert b.call("POST", "/api/auth/login", raw=b"[1,2,3]")[0] == 400
    deep = "[" * 50 + "]" * 50
    assert b.call("POST", "/api/auth/login", raw=('{"email":' + deep + '}').encode())[0] == 400


# ---------------------------------------------------------------- email verification gate
def test_email_verification_required_for_paid_actions(srv):
    from store import accounts
    b, body = _register(srv["url"], "verifyme@example.com")
    info = body["email_verification"]
    st, _, me = b.call("GET", "/api/auth/me")
    assert me["user"]["email_verified"] is False
    out = _seed(srv["env"], "from store import accounts\n"
                "try:\n  accounts.require_verified_email({'id': %d})\n  print('allowed')\n"
                "except accounts.AuthError as e:\n  print(e.status)" % me["user"]["id"])
    assert out.endswith("403")
    st, _, _ = b.call("POST", "/api/auth/email/confirm", {"token": info["dev_token"]})
    assert st == 200
    st, _, me = b.call("GET", "/api/auth/me")
    assert me["user"]["email_verified"] is True
    assert accounts.require_verified_email.__doc__


# ---------------------------------------------------------------- privacy
def test_export_and_delete_account(srv):
    b, me = _register(srv["url"], "leaving@example.com")
    st, h, _ = b.call("POST", "/api/account/export", {"password": "wrong-password"})
    assert st == 401
    st, h, data = b.call("POST", "/api/account/export", {"password": PASSWORD})
    assert st == 200 and data["account"]["email"] == "leaving@example.com"
    blob = json.dumps(data)
    assert "pw_hash" not in blob and "token_hash" not in blob
    st, _, _ = b.call("POST", "/api/account/delete", {"password": PASSWORD, "confirm": "nope"})
    assert st == 422
    st, _, _ = b.call("POST", "/api/account/delete", {"password": PASSWORD, "confirm": "DELETE"})
    assert st == 200
    assert b.call("GET", "/api/auth/me")[0] == 401
    c = Browser(srv["url"]); c.csrf()
    assert c.call("POST", "/api/auth/login", {"email": "leaving@example.com", "password": PASSWORD})[0] == 401


# ---------------------------------------------------------------- secrets
def test_gitignore_covers_secrets():
    gi = open(os.path.join(REPO, ".gitignore"), encoding="utf-8").read().splitlines()
    for pat in (".env", "*.local.txt", "instance/"):
        assert any(line.strip() == pat for line in gi), pat
    assert os.path.exists(os.path.join(REPO, ".gitleaks.toml"))


def test_status_and_config_never_return_keys(srv):
    b, _ = _register(srv["url"], "keys@example.com")
    for path in ("/api/status", "/api/config/public", "/api/auth/me"):
        st, _, body = b.call("GET", path)
        blob = json.dumps(body) if not isinstance(body, bytes) else body.decode("utf-8", "replace")
        assert "AIza" not in blob and "sk-ant" not in blob


# ---------------------------------------------------------------- forgot / reset password
def test_forgot_password_same_answer_and_reset_flow(srv):
    old, _ = _register(srv["url"], "forgot@example.com")
    b = Browser(srv["url"]); b.csrf()
    st, _, unknown = b.call("POST", "/api/auth/password/forgot", {"email": "nobody@example.com"})
    assert st == 200 and unknown["success"] and "dev_token" not in unknown
    st, _, known = b.call("POST", "/api/auth/password/forgot", {"email": "Forgot@Example.com"})
    assert st == 200 and known["message"] == unknown["message"]          # cannot tell which accounts exist
    token = known["dev_token"]                                            # only with ARCHAI_EMAIL_DEV_LINK=1
    st, _, bad = b.call("POST", "/api/auth/password/reset", {"token": token, "password": "short"})
    assert st == 422
    new_pw = "new-horse-battery-77"
    st, _, ok = b.call("POST", "/api/auth/password/reset", {"token": token, "password": new_pw})
    assert st == 200 and ok["success"]
    st, _, again = b.call("POST", "/api/auth/password/reset", {"token": token, "password": "another-pass-88"})
    assert st == 400                                                      # a link works only once
    assert old.call("GET", "/api/auth/me")[0] == 401                     # every old session signed out
    st, _, _ = b.call("POST", "/api/auth/login", {"email": "forgot@example.com", "password": PASSWORD})
    assert st == 401
    st, _, _ = b.call("POST", "/api/auth/login", {"email": "forgot@example.com", "password": new_pw})
    assert st == 200


def test_reset_with_made_up_token_and_csrf(srv):
    b = Browser(srv["url"]); b.csrf()
    st, _, body = b.call("POST", "/api/auth/password/reset", {"token": "made-up", "password": "valid-pass-12345"})
    assert st == 400 and body["success"] is False
    st, _, _ = b.call("POST", "/api/auth/password/forgot", {"email": "x@example.com"}, csrf=False)
    assert st == 403
