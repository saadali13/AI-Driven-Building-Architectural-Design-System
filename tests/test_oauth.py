"""Sign in with Google / GitHub / Facebook: the flow, account linking rules and safety checks (provider calls faked)."""
import urllib.parse

import pytest


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET"):
        monkeypatch.setenv(k, "x-" + k.lower())
    monkeypatch.delenv("FACEBOOK_APP_ID", raising=False)
    from store import accounts, oauth, settings
    settings.invalidate()
    profiles = {}

    def fake_http(url, data=None, headers=None):
        if data is not None:                                   # token exchange
            return {"access_token": "tok-" + data["code"]}
        code = (headers or {}).get("Authorization", "").split("tok-")[-1]
        p = profiles[code]
        if "googleapis" in url:
            return {"sub": p["sub"], "email": p["email"], "email_verified": p.get("verified", True), "name": p["name"]}
        if url.endswith("/user/emails"):
            return [{"email": p["email"], "verified": p.get("verified", True), "primary": True}]
        if "api.github.com/user" in url:
            return {"id": p["sub"], "name": p["name"], "login": "gh"}
        return {"id": p["sub"], "name": p["name"], "email": p["email"]}  # facebook

    monkeypatch.setattr(oauth, "HTTP", fake_http)
    return accounts, oauth, profiles, monkeypatch


def _sign_in(oauth, provider, code, role="", return_to=""):
    url = oauth.start(provider, role, return_to)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
    return q, oauth.callback(provider, code, q["state"])


def test_only_configured_providers_are_offered(env):
    accounts, oauth, profiles, mp = env
    assert [p["id"] for p in oauth.enabled_providers()] == ["google", "github"]
    with pytest.raises(oauth.OAuthError):
        oauth.start("facebook")
    mp.setenv("FACEBOOK_APP_ID", "1"); mp.setenv("FACEBOOK_APP_SECRET", "s")
    assert "facebook" in [p["id"] for p in oauth.enabled_providers()]


def test_google_creates_account_then_signs_in_again(env):
    accounts, oauth, profiles, _ = env
    profiles["c1"] = {"sub": "g-1", "email": "Ayesha@Gmail.com", "name": "Ayesha"}
    q, res = _sign_in(oauth, "google", "c1", role="architect", return_to="/app/architect")
    assert q["code_challenge_method"] == "S256" and q["redirect_uri"].endswith("/api/auth/oauth/callback/google")
    assert res["new_account"] and res["user"]["email"] == "ayesha@gmail.com" and res["user"]["role"] == "architect"
    assert res["return_to"] == "/app/architect"
    assert accounts.user_for_token(res["token"])["id"] == res["user"]["id"]          # a normal session
    profiles["c2"] = dict(profiles["c1"])
    _, again = _sign_in(oauth, "google", "c2")
    assert not again["new_account"] and again["user"]["id"] == res["user"]["id"]
    # no password yet: password login fails, setting a first password works without a current one
    with pytest.raises(accounts.AuthError):
        accounts.login("ayesha@gmail.com", "")
    accounts.change_password(res["user"]["id"], "", "a-new-password-123")
    assert accounts.login("ayesha@gmail.com", "a-new-password-123")["token"]


def test_verified_email_joins_existing_account_but_facebook_cannot(env):
    accounts, oauth, profiles, mp = env
    u = accounts.register("home@example.com", "longpassword", "Hamid", "homeowner")
    profiles["gh"] = {"sub": "77", "email": "home@example.com", "name": "Hamid"}
    _, res = _sign_in(oauth, "github", "gh")
    assert res["user"]["id"] == u["id"] and not res["new_account"]
    mp.setenv("FACEBOOK_APP_ID", "1"); mp.setenv("FACEBOOK_APP_SECRET", "s")
    profiles["fb"] = {"sub": "fb-9", "email": "home@example.com", "name": "Someone"}
    with pytest.raises(oauth.OAuthError) as e:
        _sign_in(oauth, "facebook", "fb")
    assert e.value.status == 409                                            # no takeover via unverified email
    profiles["fb2"] = {"sub": "fb-10", "email": "new.person@example.com", "name": "New"}
    _, fbres = _sign_in(oauth, "facebook", "fb2", role="homeowner")
    assert fbres["new_account"] and fbres["user"]["role"] == "homeowner"


def test_unverified_google_email_and_admin_and_bad_state_are_refused(env):
    accounts, oauth, profiles, _ = env
    accounts.register("taken@example.com", "longpassword", "T", "homeowner")
    profiles["u"] = {"sub": "g-2", "email": "taken@example.com", "name": "X", "verified": False}
    with pytest.raises(oauth.OAuthError):
        _sign_in(oauth, "google", "u")
    accounts.create_admin("boss@example.com", "verylongpassword1")
    profiles["a"] = {"sub": "g-3", "email": "boss@example.com", "name": "Boss"}
    with pytest.raises(oauth.OAuthError) as e:
        _sign_in(oauth, "google", "a")
    assert e.value.status == 403
    url = oauth.start("google")
    state = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))["state"]
    profiles["z"] = {"sub": "g-4", "email": "z@example.com", "name": "Z"}
    oauth.callback("google", "z", state)
    with pytest.raises(oauth.OAuthError):
        oauth.callback("google", "z", state)                               # state is single-use
    with pytest.raises(oauth.OAuthError):
        oauth.callback("google", "z", "forged-state")
    assert oauth._safe_return("//evil.com") == "" and oauth._safe_return("https://evil.com") == ""


def test_first_sign_in_from_login_page_asks_for_account_type(env):
    """No account type chosen yet (login page): nothing is created until the person picks one."""
    accounts, oauth, profiles, _ = env
    profiles["p1"] = {"sub": "g-7", "email": "bilal@gmail.com", "name": "Bilal"}
    _, res = _sign_in(oauth, "google", "p1", return_to="/app/contractor")
    assert set(res) == {"pending", "return_to"}                                     # no session yet
    info = oauth.pending_info(res["pending"])
    assert info["email"] == "bilal@gmail.com" and info["provider"] == "Google"
    assert set(info["roles"]) >= {"homeowner", "architect", "contractor"} and "admin" not in info["roles"]
    with pytest.raises(oauth.OAuthError) as e:
        oauth.complete_signup(res["pending"], "admin")                            # never an admin
    assert e.value.status == 422
    done = oauth.complete_signup(res["pending"], "contractor")
    assert done["user"]["role"] == "contractor" and done["return_to"] == "/app/contractor"
    assert accounts.user_for_token(done["token"])["email"] == "bilal@gmail.com"
    with pytest.raises(oauth.OAuthError):
        oauth.complete_signup(res["pending"], "homeowner")                        # single use
    profiles["p2"] = dict(profiles["p1"])
    _, again = _sign_in(oauth, "google", "p2")                                     # next time: straight in
    assert again["user"]["id"] == done["user"]["id"] and "pending" not in again


def test_admin_role_can_never_be_requested(env):
    accounts, oauth, profiles, _ = env
    profiles["r"] = {"sub": "g-5", "email": "r@example.com", "name": "R"}
    _, res = _sign_in(oauth, "google", "r", role="admin")
    assert "pending" in res                                                       # "admin" is ignored: asked instead
    with pytest.raises(oauth.OAuthError):
        oauth.pending_info("expired-or-made-up")


def test_http_routes_redirect_correctly():
    """The real server: provider list, start -> Google with state, bad callback -> back to /login with a message."""
    import json, os, socket, subprocess, sys, tempfile, time, urllib.request, urllib.error
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    tmp = tempfile.mkdtemp()
    env = dict(os.environ, ARCHAI_USE_SQLITE="1", DATABASE_URL="", ARCHAI_INSTANCE_DIR=os.path.join(tmp, "instance"),
               ARCHAI_LLM_OFF="1", GEMINI_API_KEY="", ANTHROPIC_API_KEY="", GOOGLE_CLIENT_ID="cid-123",
               GOOGLE_CLIENT_SECRET="sec", GITHUB_CLIENT_ID="", FACEBOOK_APP_ID="",
               ARCHAI_PUBLIC_URL="http://localhost:5174")
    p = subprocess.Popen([sys.executable, "-c", f"import api_server; api_server.start_server({port})"], cwd=repo,
                         env=env, stdout=open(os.path.join(tmp, "server.log"), "a"), stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)

    def get(path):
        try:
            r = op.open(base + path, timeout=20); return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()
    try:
        for _ in range(240):
            try:
                st_ready, _, _ = get("/api/status")
                if st_ready == 200:
                    break
            except Exception:
                pass
            time.sleep(0.5)
        st, _, body = get("/api/auth/oauth/providers")
        assert st == 200 and json.loads(body)["providers"] == [{"id": "google", "label": "Google"}]
        st, h, _ = get("/api/auth/oauth/start?provider=google&role=homeowner&returnTo=/app/homeowner")
        loc = h.get("Location", "")
        assert st == 302 and loc.startswith("https://accounts.google.com/o/oauth2/v2/auth?") and "state=" in loc
        assert "client_id=cid-123" in loc and "secret" not in loc
        st, h, _ = get("/api/auth/oauth/callback/google?code=x&state=forged")
        assert st == 302 and h["Location"].startswith("/login?oauth_error=")
        st, h, _ = get("/api/auth/oauth/start?provider=github")
        assert st == 302 and h["Location"].startswith("/login?oauth_error=")              # not set up
    finally:
        p.kill()
