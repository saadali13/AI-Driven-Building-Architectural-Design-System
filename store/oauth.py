"""Sign in with Google, GitHub or Facebook (OAuth 2.0 authorization-code flow, server side).

The browser goes to /api/auth/oauth/start?provider=google -> the provider's consent page -> back to
/api/auth/oauth/callback/google. The server swaps the code for the person's verified email and signs them into
the ArchiCraft account with that email (creating one if needed), using the same sessions as the email/password
login. Nothing here replaces the existing login: existing users keep their accounts and passwords.

Configuration (.env); a provider shows on the login page only when its two values are set:
    GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET
    GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET
    FACEBOOK_APP_ID, FACEBOOK_APP_SECRET
    ARCHAI_PUBLIC_URL   the address users open the site on (default http://localhost:5174)

Safety rules:
- `state` is random, single-use and expires after 10 minutes (stops forged callbacks); Google also uses PKCE.
- An existing account is only joined when the provider says the email is verified (Google, GitHub). Facebook does
  not say so, so a Facebook sign-in can create a new account or use an account it already signed in to, but never
  takes over an existing email/password account.
- Administrator and suspended accounts can't sign in this way.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, List, Optional

from . import accounts as A
from . import settings as _settings
from .db import connect

FB_VERSION = os.environ.get("ARCHAI_FACEBOOK_GRAPH_VERSION", "v26.0")

PROVIDERS: Dict[str, Dict[str, str]] = {
    "google": {"label": "Google", "id_env": "GOOGLE_CLIENT_ID", "secret_env": "GOOGLE_CLIENT_SECRET",
               "auth": "https://accounts.google.com/o/oauth2/v2/auth",
               "token": "https://oauth2.googleapis.com/token",
               "scope": "openid email profile"},
    "github": {"label": "GitHub", "id_env": "GITHUB_CLIENT_ID", "secret_env": "GITHUB_CLIENT_SECRET",
               "auth": "https://github.com/login/oauth/authorize",
               "token": "https://github.com/login/oauth/access_token",
               "scope": "read:user user:email"},
    "facebook": {"label": "Facebook", "id_env": "FACEBOOK_APP_ID", "secret_env": "FACEBOOK_APP_SECRET",
                 "auth": f"https://www.facebook.com/{FB_VERSION}/dialog/oauth",
                 "token": f"https://graph.facebook.com/{FB_VERSION}/oauth/access_token",
                 "scope": "email public_profile"},
}

STATE_TTL = 600
_STATES: Dict[str, Dict[str, Any]] = {}
# a first-time sign-in from the login page waits here until the person picks an account type
_PENDING: Dict[str, Dict[str, Any]] = {}
PENDING_TTL = 900
_LOCK = threading.Lock()


class OAuthError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _creds(provider: str):
    p = PROVIDERS[provider]
    return (os.environ.get(p["id_env"]) or "").strip(), (os.environ.get(p["secret_env"]) or "").strip()


def enabled_providers() -> List[Dict[str, str]]:
    return [{"id": k, "label": v["label"]} for k, v in PROVIDERS.items() if all(_creds(k))]


def public_url() -> str:
    return (os.environ.get("ARCHAI_PUBLIC_URL") or "http://localhost:5174").rstrip("/")


def redirect_uri(provider: str) -> str:
    return f"{public_url()}/api/auth/oauth/callback/{provider}"


def _safe_return(path: str) -> str:
    p = str(path or "")
    return p if p.startswith("/") and not p.startswith("//") and "\\" not in p and len(p) < 300 else ""


def start(provider: str, role: str = "", return_to: str = "") -> str:
    """The provider URL to send the browser to."""
    if provider not in PROVIDERS:
        raise OAuthError("Unknown sign-in option.", 404)
    cid, secret = _creds(provider)
    if not (cid and secret):
        raise OAuthError(f"Sign in with {PROVIDERS[provider]['label']} is not set up on this server.", 404)
    role = (role or "").strip().lower()
    if role not in A.SELF_SERVICE_ROLES:
        role = ""
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    now = time.time()
    with _LOCK:
        for k in [k for k, v in _STATES.items() if v["exp"] < now]:
            _STATES.pop(k, None)
        _STATES[state] = {"provider": provider, "role": role, "return_to": _safe_return(return_to),
                          "verifier": verifier, "exp": now + STATE_TTL}
    q = {"client_id": cid, "redirect_uri": redirect_uri(provider), "state": state,
         "scope": PROVIDERS[provider]["scope"], "response_type": "code"}
    if provider == "google":
        q["code_challenge"] = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        q["code_challenge_method"] = "S256"
        q["prompt"] = "select_account"
    if provider == "github":
        q["allow_signup"] = "true"
    return PROVIDERS[provider]["auth"] + "?" + urllib.parse.urlencode(q)


# --------------------------------------------------------------------------------------------- provider calls
def _http_json(url: str, data: Optional[Dict[str, str]] = None, headers: Optional[Dict[str, str]] = None) -> Any:
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers=dict({"Accept": "application/json",
                                                             "User-Agent": "ArchiCraft-AI"}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8") or "{}")
        except Exception:
            return {"error": f"http_{e.code}"}


HTTP: Callable[..., Any] = _http_json      # replaced in tests


def _profile(provider: str, code: str, verifier: str) -> Dict[str, Any]:
    """{subject, email, email_verified, name} from the provider."""
    cid, secret = _creds(provider)
    form = {"client_id": cid, "client_secret": secret, "code": code, "redirect_uri": redirect_uri(provider)}
    if provider == "google":
        form.update(grant_type="authorization_code", code_verifier=verifier)
    tok = HTTP(PROVIDERS[provider]["token"], form)
    access = (tok or {}).get("access_token")
    if not access:
        raise OAuthError(f"{PROVIDERS[provider]['label']} did not confirm the sign-in. Please try again.")
    auth = {"Authorization": f"Bearer {access}"}
    if provider == "google":
        u = HTTP("https://openidconnect.googleapis.com/v1/userinfo", headers=auth) or {}
        return {"subject": str(u.get("sub") or ""), "email": u.get("email"), "name": u.get("name") or "",
                "email_verified": bool(u.get("email_verified"))}
    if provider == "github":
        u = HTTP("https://api.github.com/user", headers=auth) or {}
        emails = HTTP("https://api.github.com/user/emails", headers=auth) or []
        best = None
        if isinstance(emails, list):
            ok = [e for e in emails if isinstance(e, dict) and e.get("verified")]
            best = next((e for e in ok if e.get("primary")), ok[0] if ok else None)
        return {"subject": str(u.get("id") or ""), "email": best.get("email") if best else None,
                "name": u.get("name") or u.get("login") or "", "email_verified": bool(best)}
    u = HTTP(f"https://graph.facebook.com/{FB_VERSION}/me?" + urllib.parse.urlencode({"fields": "id,name,email"}),
             headers=auth) or {}
    return {"subject": str(u.get("id") or ""), "email": u.get("email"), "name": u.get("name") or "",
            "email_verified": False}


# ------------------------------------------------------------------------------------------------- sign in
def callback(provider: str, code: str, state: str) -> Dict[str, Any]:
    """Finishes the sign-in. Returns {token, user, return_to, new_account}."""
    with _LOCK:
        st = _STATES.pop(str(state or ""), None)          # single use
    if not st or st["exp"] < time.time() or st["provider"] != provider:
        raise OAuthError("This sign-in link has expired. Please try again.")
    if not code:
        raise OAuthError("Sign-in was cancelled.")
    prof = _profile(provider, code, st["verifier"])
    label = PROVIDERS[provider]["label"]
    if not prof["subject"]:
        raise OAuthError(f"{label} did not return your account. Please try again.")
    email = (prof.get("email") or "").strip().lower()
    new_account = False
    with connect() as con:
        ident = con.execute("SELECT user_id FROM oauth_identities WHERE provider=? AND subject=?",
                            (provider, prof["subject"])).fetchone()
        row = con.execute("SELECT * FROM users WHERE id=?", (ident["user_id"],)).fetchone() if ident else None
        if row is None:
            if not email or not A.EMAIL_RE.match(email):
                raise OAuthError(f"Your {label} account has no email address we can use. Please sign up with email.")
            row = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if row is not None and not prof["email_verified"]:
                raise OAuthError("An account with this email already exists. Please log in with your email and "
                                 "password.", 409)
            if row is None and not st["role"]:
                token = secrets.token_urlsafe(32)
                with _LOCK:
                    now = time.time()
                    for k in [k for k, v in _PENDING.items() if v["exp"] < now]:
                        _PENDING.pop(k, None)
                    _PENDING[token] = {"provider": provider, "profile": dict(prof, email=email),
                                       "return_to": st["return_to"], "exp": now + PENDING_TTL}
                return {"pending": token, "return_to": st["return_to"]}
            if row is None:
                if not _settings.get("signups_open"):
                    raise OAuthError("New signups are closed at the moment. Please try again later.", 403)
                allowed = [r for r in _settings.get("signup_roles") if r in A.SELF_SERVICE_ROLES]
                role = st["role"] if st["role"] in allowed else ("homeowner" if "homeowner" in allowed else "")
                if not role:
                    raise OAuthError("New signups are closed at the moment. Please try again later.", 403)
                # no usable password: "oauth$..." never matches the password check
                uid = con.execute("INSERT INTO users (email, name, role, pw_hash, created_at) VALUES (?,?,?,?,?)",
                                  (email, (prof["name"] or "")[:120], role, "oauth$" + secrets.token_hex(16),
                                   time.time())).lastrowid
                row = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                new_account = True
            con.execute("INSERT INTO oauth_identities (provider, subject, user_id, email, created_at) VALUES (?,?,?,?,?) "
                        "ON CONFLICT(provider, subject) DO NOTHING",
                        (provider, prof["subject"], row["id"], email, time.time()))
        if row["role"] == "admin":
            raise OAuthError("Administrators sign in with their email and password.", 403)
        if A.is_suspended(A._flags(con, row["id"])):
            raise OAuthError("This account is suspended. Please contact support.", 403)
    if prof.get("email_verified") and email and email == str(row["email"]).lower():
        A.mark_email_verified(row["id"])          # the provider confirmed this address
    sess = A.start_session(row["id"])
    from .web_auth import send_welcome_email_async
    send_welcome_email_async(sess["user"], public_url())
    return {"token": sess["token"], "user": sess["user"], "return_to": st["return_to"], "new_account": new_account}


# ---------------------------------------------------------------------------------- first-time account type
def _allowed_roles() -> List[str]:
    return [r for r in _settings.get("signup_roles") if r in A.SELF_SERVICE_ROLES]


def pending_info(token: str) -> Dict[str, Any]:
    """What the "choose your account type" page shows."""
    with _LOCK:
        p = _PENDING.get(str(token or ""))
    if not p or p["exp"] < time.time():
        raise OAuthError("This sign-in has expired. Please try again.", 410)
    prof = p["profile"]
    return {"provider": PROVIDERS[p["provider"]]["label"], "email": prof["email"], "name": prof.get("name") or "",
            "roles": _allowed_roles()}


def complete_signup(token: str, role: str) -> Dict[str, Any]:
    """Creates the account with the type the person picked and signs them in."""
    role = (role or "").strip().lower()
    with _LOCK:
        p = _PENDING.get(str(token or ""))
        if not p or p["exp"] < time.time():
            _PENDING.pop(str(token or ""), None)
            raise OAuthError("This sign-in has expired. Please try again.", 410)
        if role not in _allowed_roles():
            raise OAuthError("Choose an account type.", 422)
        _PENDING.pop(token, None)                      # single use
    if not _settings.get("signups_open"):
        raise OAuthError("New signups are closed at the moment. Please try again later.", 403)
    prof, provider = p["profile"], p["provider"]
    with connect() as con:
        ident = con.execute("SELECT user_id FROM oauth_identities WHERE provider=? AND subject=?",
                            (provider, prof["subject"])).fetchone()
        if ident or con.execute("SELECT 1 FROM users WHERE email=?", (prof["email"],)).fetchone():
            raise OAuthError("An account with this email already exists. Please sign in again.", 409)
        uid = con.execute("INSERT INTO users (email, name, role, pw_hash, created_at) VALUES (?,?,?,?,?)",
                          (prof["email"], (prof.get("name") or "")[:120], role, "oauth$" + secrets.token_hex(16),
                           time.time())).lastrowid
        con.execute("INSERT INTO oauth_identities (provider, subject, user_id, email, created_at) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(provider, subject) DO NOTHING", (provider, prof["subject"], uid, prof["email"], time.time()))
    if prof.get("email_verified"):
        A.mark_email_verified(uid)
    sess = A.start_session(uid)
    from .web_auth import send_welcome_email_async
    send_welcome_email_async(sess["user"], public_url())
    return {"token": sess["token"], "user": sess["user"], "return_to": p["return_to"], "new_account": True}
