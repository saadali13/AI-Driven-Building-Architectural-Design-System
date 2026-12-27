"""User accounts and sessions (PBKDF2 password hashes, random bearer tokens stored only as SHA-256 hashes)."""
from __future__ import annotations

import datetime
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from typing import Any, Dict, Optional

from . import settings as _settings
from .db import connect

PBKDF2_ITERATIONS = 600_000      # OWASP 2023 guidance for PBKDF2-HMAC-SHA256; older hashes upgrade at login
SESSION_DAYS = 30
SELF_SERVICE_ROLES = ("homeowner", "architect", "contractor")   # "admin" is never self-registered; "provider" is retired
ALL_ROLES = SELF_SERVICE_ROLES + ("admin",)
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,24}$")


class AuthError(ValueError):
    """A user-facing account error (bad input, wrong password, expired session)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


_DUMMY_HASH = ""   # filled below once _hash_password is defined


def _needs_rehash(stored: str) -> bool:
    try:
        return int(str(stored).split("$")[1]) < PBKDF2_ITERATIONS
    except (IndexError, ValueError):
        return False


def _check_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_hex, dk_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


ADMIN_SCOPES = ("super_admin", "user_manager", "verifier", "moderator", "support", "finance", "data_steward", "analyst")
_LAST_SEEN: Dict[int, float] = {}
_LAST_SEEN_EVERY = 300.0


def public_user(row) -> Dict[str, Any]:
    return {"id": row["id"], "email": row["email"], "name": row["name"], "role": row["role"]}


def _flags(con, user_id: int):
    return con.execute("SELECT * FROM user_flags WHERE user_id=?", (user_id,)).fetchone()


def scopes_of(role: str, flags_row) -> list:
    """Admin scopes. An admin without a scopes record (made with `python -m store.admin create-admin`) is a
    super_admin; admins created in the console get an explicit list (least privilege)."""
    if role != "admin":
        return []
    raw = flags_row["scopes"] if flags_row is not None else None
    if raw is None:
        return ["super_admin"]
    try:
        import json as _json
        vals = [s for s in _json.loads(raw) if s in ADMIN_SCOPES]
    except Exception:
        vals = []
    return vals


def is_suspended(flags_row, now: Optional[float] = None) -> bool:
    if flags_row is None or not flags_row["suspended"]:
        return False
    until = flags_row["suspended_until"]
    return until is None or float(until) > (now or time.time())


def _with_scopes(con, row) -> Dict[str, Any]:
    u = public_user(row)
    if u["role"] == "admin":
        u["scopes"] = scopes_of(u["role"], _flags(con, u["id"]))
    return u


_DUMMY_HASH = _hash_password("not-a-real-password")


TERMS_VERSION = "2026-12-07"   # docs/handoff/legal/website_copy.md


def register(email: str, password: str, name: str = "", role: str = "homeowner",
             terms_accepted: bool = False) -> Dict[str, Any]:
    email = (email or "").strip().lower()
    name = (name or "").strip()[:120]
    role = (role or "homeowner").strip().lower()
    if not EMAIL_RE.match(email):
        raise AuthError("Please enter a valid email address.")
    if not _settings.get("signups_open"):
        raise AuthError("New signups are closed at the moment. Please try again later.", 403)
    min_len = int(_settings.get("password_min_length"))
    if len(password or "") < min_len:
        raise AuthError(f"The password must be at least {min_len} characters.")
    if len(password) > 256:
        raise AuthError("The password is too long.")
    allowed = [r for r in _settings.get("signup_roles") if r in SELF_SERVICE_ROLES]
    if role not in allowed:
        raise AuthError("Choose " + " or ".join(allowed) + ".")
    with connect() as con:
        if con.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise AuthError("An account with this email already exists. Please log in.", 409)
        cur = con.execute("INSERT INTO users (email, name, role, pw_hash, created_at) VALUES (?,?,?,?,?)",
                          (email, name, role, _hash_password(password), time.time()))
        if terms_accepted:
            con.execute("UPDATE users SET terms_accepted_at=?, terms_version=? WHERE id=?",
                        (time.time(), TERMS_VERSION, cur.lastrowid))
        row = con.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    return public_user(row)


def create_admin(email: str, password: str, name: str = "Admin") -> Dict[str, Any]:
    """Operator-only (command line); the API never creates admins."""
    email = (email or "").strip().lower()
    if not EMAIL_RE.match(email) or len(password or "") < 12:
        raise AuthError("Admin needs a valid email and a password of at least 12 characters.")
    with connect() as con:
        row = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if row:
            con.execute("UPDATE users SET role='admin', pw_hash=? WHERE id=?", (_hash_password(password), row["id"]))
            uid = row["id"]
        else:
            uid = con.execute("INSERT INTO users (email, name, role, pw_hash, created_at) VALUES (?,?,?,?,?)",
                              (email, name, "admin", _hash_password(password), time.time())).lastrowid
        con.execute("INSERT INTO user_flags (user_id, scopes, suspended) VALUES (?,?,0) "
                    "ON CONFLICT(user_id) DO UPDATE SET scopes=excluded.scopes, suspended=0, suspended_until=NULL",
                    (uid, '["super_admin"]'))
        return _with_scopes(con, con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())


def check_credentials(email: str, password: str) -> Dict[str, Any]:
    """The user row for a correct email + password (generic error otherwise; same work either way)."""
    email = (email or "").strip().lower()
    with connect() as con:
        row = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not row:
            _check_password(password or "", _DUMMY_HASH)     # same work as a real account: no timing hint
            raise AuthError("Wrong email or password.", 401)
        if not _check_password(password or "", row["pw_hash"]):
            raise AuthError("Wrong email or password.", 401)
        if _needs_rehash(row["pw_hash"]):
            con.execute("UPDATE users SET pw_hash=? WHERE id=?", (_hash_password(password), row["id"]))
        if is_suspended(_flags(con, row["id"])):
            raise AuthError("This account is suspended. Please contact support.", 403)
        return dict(row)


def _new_session(con, user_id: int, mfa: bool = False) -> Dict[str, Any]:
    token = secrets.token_urlsafe(32)
    now = time.time()
    days = int(_settings.get("session_days") or SESSION_DAYS)
    con.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at, mfa) VALUES (?,?,?,?,?)",
                (_token_hash(token), user_id, now, now + days * 86400, 1 if mfa else 0))
    con.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
    return {"token": token, "expires_in_days": days}


def login(email: str, password: str, mfa: bool = False) -> Dict[str, Any]:
    row = check_credentials(email, password)
    return start_session(row["id"], mfa=mfa)


def start_session(user_id: int, mfa: bool = False) -> Dict[str, Any]:
    """A new login session for a person whose identity is already checked (password, 2FA code or Google / GitHub /
    Facebook sign-in). `mfa` records that this session passed a second factor."""
    with connect() as con:
        row = con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise AuthError("Account not found.", 404)
        sess = _new_session(con, row["id"], mfa=mfa)
        user = _with_scopes(con, row)
    _touch_last_seen(row["id"], force=True)
    clear_user_cache()
    return {"token": sess["token"], "user": user, "expires_in_days": sess["expires_in_days"]}


def revoke_sessions(user_id: int, keep_token: Optional[str] = None) -> int:
    """Sign a user out everywhere (optionally keeping one session). Returns how many sessions were removed."""
    with connect() as con:
        if keep_token:
            cur = con.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (user_id, _token_hash(keep_token)))
        else:
            cur = con.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        n = cur.rowcount if cur.rowcount is not None else 0
    clear_user_cache()
    return max(0, int(n))


def logout(token: str) -> None:
    if not token:
        return
    with connect() as con:
        con.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(token),))
    clear_user_cache()


# Signed-in user per session token, kept for a few seconds so that a page's burst of GET requests costs one
# database round-trip instead of one per request (each trip to a hosted database takes ~0.3 s).
# Only GET requests read from it; the server clears it after every non-GET request (logout, suspend, role or
# password change, profile edit ...), so a change is never served stale to the next request.
_USER_CACHE: Dict[str, Any] = {}
_USER_CACHE_LOCK = threading.Lock()
_USER_CACHE_TTL = float(os.environ.get("ARCHAI_AUTH_CACHE_SECONDS", "20"))


def clear_user_cache() -> None:
    with _USER_CACHE_LOCK:
        _USER_CACHE.clear()


def user_for_token(token: Optional[str], cached: bool = False) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    th = _token_hash(token)
    now = time.time()
    if cached and _USER_CACHE_TTL > 0:
        with _USER_CACHE_LOCK:
            hit = _USER_CACHE.get(th)
        if hit and hit[0] > now:
            return dict(hit[1])
    with connect() as con:
        # one round-trip: session, user and moderation flags together
        row = con.execute(
            "SELECT u.*, s.mfa AS _s_mfa, f.suspended AS _f_suspended, f.suspended_until AS _f_suspended_until, "
            "f.scopes AS _f_scopes "
            "FROM sessions s JOIN users u ON u.id = s.user_id LEFT JOIN user_flags f ON f.user_id = u.id "
            "WHERE s.token_hash=? AND s.expires_at > ?", (th, now)).fetchone()
        if not row:
            return None
        flags = {"suspended": row["_f_suspended"], "suspended_until": row["_f_suspended_until"],
                 "scopes": row["_f_scopes"]} if row["_f_suspended"] is not None or row["_f_scopes"] is not None else None
        if is_suspended(flags):
            return None
        user = public_user(row)
        user["session_mfa"] = bool(row["_s_mfa"])
        user["email_verified"] = row["email_verified_at"] is not None
        if user["role"] == "admin":
            user["scopes"] = scopes_of(user["role"], flags)
    if _USER_CACHE_TTL > 0:
        with _USER_CACHE_LOCK:
            if len(_USER_CACHE) > 5000:
                _USER_CACHE.clear()
            _USER_CACHE[th] = (now + _USER_CACHE_TTL, dict(user))
    _touch_last_seen(row["id"])
    return user


def _touch_last_seen(user_id: int, force: bool = False) -> None:
    now = time.time()
    if not force and now - _LAST_SEEN.get(user_id, 0.0) < _LAST_SEEN_EVERY:
        return
    _LAST_SEEN[user_id] = now
    try:
        with connect() as con:
            con.execute("INSERT INTO user_flags (user_id, last_seen_at) VALUES (?,?) "
                        "ON CONFLICT(user_id) DO UPDATE SET last_seen_at=excluded.last_seen_at", (user_id, now))
    except Exception:
        pass


def bearer_token(headers) -> Optional[str]:
    """The session token: the HttpOnly session cookie (browsers) or an Authorization: Bearer header (scripts)."""
    raw = (headers.get("Authorization") or "") if headers is not None else ""
    if raw.lower().startswith("bearer "):
        return raw[7:].strip() or None
    from .websec import session_from_cookie
    return session_from_cookie(headers)


# ---------------------------------------------------------------- daily design quota (LLM + CPU cost control)
def _today() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def daily_limit() -> int:
    try:
        return max(1, int(_settings.get("daily_design_limit")))
    except (ValueError, TypeError):
        return 20


def designs_used_today(user_id: int) -> int:
    with connect() as con:
        row = con.execute("SELECT designs FROM usage WHERE user_id=? AND day=?", (user_id, _today())).fetchone()
    return int(row["designs"]) if row else 0


def take_design_quota(user: Optional[Dict[str, Any]]) -> Optional[str]:
    """Counts one design for the user. Returns a user-facing refusal message when the day's limit is used up."""
    if not user or user.get("role") == "admin":
        return None
    if _settings.get("maintenance_mode"):
        return str(_settings.get("maintenance_message") or "New designs are paused for maintenance.")
    from .plans import daily_limit_for
    limit = daily_limit_for(user)           # paid plans: 5 x the admin's limit, at least 100 a day
    with connect() as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            row = con.execute("SELECT designs FROM usage WHERE user_id=? AND day=?",
                              (user["id"], _today())).fetchone()
            used = int(row["designs"]) if row else 0
            if used >= limit:
                con.execute("ROLLBACK")
                return (f"You have used today's {limit} designs. The limit resets at midnight UTC "
                        f"(5 am Pakistan time).")
            con.execute("INSERT INTO usage (user_id, day, designs) VALUES (?,?,1) "
                        "ON CONFLICT(user_id, day) DO UPDATE SET designs = usage.designs + 1", (user["id"], _today()))
            con.execute("COMMIT")
        except Exception:
            try:
                con.execute("ROLLBACK")
            except Exception:
                pass
            raise
    return None



def give_back_design(user: Optional[Dict[str, Any]]) -> None:
    """A brief that ended without a design (it does not fit, or the engine failed) does not use up the day's count."""
    if not user or user.get("role") == "admin":
        return
    with connect() as con:
        con.execute("UPDATE usage SET designs = designs - 1 WHERE user_id=? AND day=? AND designs > 0", (user["id"], _today()))


def profile(user_id: int) -> Dict[str, Any]:
    with connect() as con:
        row = con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise AuthError("Account not found.", 404)
        u = _with_scopes(con, row)
        extra = con.execute("SELECT phone, city, bio FROM user_profiles WHERE user_id=?", (user_id,)).fetchone()
    u["created_at"] = row["created_at"]
    u["phone"] = extra["phone"] if extra else ""
    u["city"] = extra["city"] if extra else ""
    u["bio"] = extra["bio"] if extra else ""
    u["designs_today"] = designs_used_today(user_id)
    try:
        from .plans import entitlements
        ent = entitlements({"id": user_id, "role": u.get("role")})
        u["daily_limit"] = ent["daily_limit"] if ent["daily_limit"] is not None else daily_limit()
        u["plan"] = {"code": ent["plan_code"], "name": ent["plan_name"], "features": ent["features"]}
    except Exception:
        u["daily_limit"] = daily_limit()
    return u


class ProfileError(AuthError):
    def __init__(self, field: str, message: str):
        super().__init__(message, 422)
        self.field = field


def _clean_text(v: Optional[str], limit: int, multiline: bool = False) -> str:
    v = str(v or "").replace("\r\n", "\n")
    v = "".join(ch for ch in v if ch == "\n" and multiline or ch.isprintable())
    return v.strip()[: limit + 1]


def update_profile(user_id: int, name: str, phone: Optional[str] = None, city: Optional[str] = None,
                   bio: Optional[str] = None) -> Dict[str, Any]:
    """Name (2-80), and optional phone / city / bio. Fields left as None keep their current value."""
    name = _clean_text(name, 80)
    if not 2 <= len(name) <= 80:
        raise ProfileError("name", "Your name must be 2 to 80 characters.")
    with connect() as con:
        cur = con.execute("SELECT phone, city, bio FROM user_profiles WHERE user_id=?", (user_id,)).fetchone()
        new = {"phone": cur["phone"] if cur else "", "city": cur["city"] if cur else "", "bio": cur["bio"] if cur else ""}
        if phone is not None:
            phone = _clean_text(phone, 20)
            if phone and not re.fullmatch(r"\+?[0-9][0-9 \-()]{6,18}", phone):
                raise ProfileError("phone", "Enter a phone number like 0300 1234567 or +92 300 1234567.")
            new["phone"] = phone
        if city is not None:
            city = _clean_text(city, 60)
            if len(city) > 60:
                raise ProfileError("city", "City can be at most 60 characters.")
            new["city"] = city
        if bio is not None:
            bio = _clean_text(bio, 500, multiline=True)
            if len(bio) > 500:
                raise ProfileError("bio", "About you can be at most 500 characters.")
            new["bio"] = bio
        con.execute("UPDATE users SET name=? WHERE id=?", (name, user_id))
        if cur:
            con.execute("UPDATE user_profiles SET phone=?, city=?, bio=?, updated_at=? WHERE user_id=?",
                        (new["phone"], new["city"], new["bio"], time.time(), user_id))
        else:
            con.execute("INSERT INTO user_profiles (user_id, phone, city, bio, updated_at) VALUES (?,?,?,?,?)",
                        (user_id, new["phone"], new["city"], new["bio"], time.time()))
    return profile(user_id)


def operator_set_password(email: str, new: str) -> Dict[str, Any]:
    """Operator-only (command line): set a new password for an account and sign out all its sessions."""
    email = (email or "").strip().lower()
    min_len = int(_settings.get("password_min_length"))
    if len(new or "") < min_len:
        raise AuthError(f"The new password must be at least {min_len} characters.")
    if len(new) > 256:
        raise AuthError("The password is too long.")
    with connect() as con:
        row = con.execute("SELECT id, email, role FROM users WHERE email=?", (email,)).fetchone()
        if not row:
            raise AuthError("No account uses this email.", 404)
        if row["role"] == "admin" and len(new) < 12:
            raise AuthError("Administrator passwords must be at least 12 characters.")
        con.execute("UPDATE users SET pw_hash=? WHERE id=?", (_hash_password(new), row["id"]))
        con.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
    return {"id": row["id"], "email": row["email"], "role": row["role"]}


def change_password(user_id: int, current: str, new: str, mfa: bool = False) -> Dict[str, Any]:
    """Checks the current password, sets the new one, signs out every session and returns a fresh login."""
    min_len = int(_settings.get("password_min_length"))
    if len(new or "") < min_len:
        raise AuthError(f"The new password must be at least {min_len} characters.")
    if len(new) > 256:
        raise AuthError("The password is too long.")
    if new == current:
        raise AuthError("Choose a password different from the current one.")
    with connect() as con:
        row = con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        first_password = bool(row) and str(row["pw_hash"]).startswith("oauth$")   # signed up with Google etc.
        if not row or (not first_password and not _check_password(current or "", row["pw_hash"])):
            raise AuthError("The current password is wrong.", 401)
        con.execute("UPDATE users SET pw_hash=? WHERE id=?", (_hash_password(new), user_id))
        con.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        email = row["email"]
    sess = start_session(user_id, mfa=mfa)
    return {"success": True, "token": sess["token"], "user": sess["user"], "expires_in_days": sess["expires_in_days"],
            "message": "Password changed. You were signed out on your other devices."}


# ---------------------------------------------------------------- Website 1, Phase 2: 2FA, email, privacy
def _token_row(con, purpose: str, token: str):
    return con.execute("SELECT * FROM auth_tokens WHERE token_hash=? AND purpose=?", (_token_hash(token or ""), purpose)).fetchone()


def new_auth_token(user_id: int, purpose: str, seconds: int) -> str:
    token = secrets.token_urlsafe(32)
    now = time.time()
    with connect() as con:
        con.execute("DELETE FROM auth_tokens WHERE (user_id=? AND purpose=? AND used_at IS NULL) OR expires_at < ?",
                    (user_id, purpose, now - 86400))
        con.execute("INSERT INTO auth_tokens (token_hash, user_id, purpose, created_at, expires_at) VALUES (?,?,?,?,?)",
                    (_token_hash(token), user_id, purpose, now, now + seconds))
    return token


def totp_row(user_id: int):
    with connect() as con:
        return con.execute("SELECT * FROM user_totp WHERE user_id=?", (user_id,)).fetchone()


def totp_enabled(user_id: int) -> bool:
    r = totp_row(user_id)
    return bool(r and r["enabled_at"])


def totp_setup(user_id: int) -> str:
    """A new (not yet enabled) TOTP secret; replaces an unfinished one. Refused when 2FA is already on."""
    from .websec import new_totp_secret
    with connect() as con:
        r = con.execute("SELECT enabled_at FROM user_totp WHERE user_id=?", (user_id,)).fetchone()
        if r and r["enabled_at"]:
            raise AuthError("Two-step sign-in is already on. Turn it off first to set a new key.", 409)
        secret = new_totp_secret()
        con.execute("INSERT INTO user_totp (user_id, secret, enabled_at, last_step, created_at) VALUES (?,?,NULL,0,?) "
                    "ON CONFLICT(user_id) DO UPDATE SET secret=excluded.secret, enabled_at=NULL, last_step=0, "
                    "created_at=excluded.created_at", (user_id, secret, time.time()))
    return secret


def totp_check(user_id: int, code: str, require_enabled: bool = True) -> bool:
    """Checks a 6-digit code against the user's key and burns its time step (no replay)."""
    from .websec import totp_verify
    with connect() as con:
        r = con.execute("SELECT * FROM user_totp WHERE user_id=?", (user_id,)).fetchone()
        if not r or (require_enabled and not r["enabled_at"]):
            return False
        step = totp_verify(r["secret"], code, int(r["last_step"] or 0))
        if step is None:
            return False
        con.execute("UPDATE user_totp SET last_step=? WHERE user_id=?", (step, user_id))
    return True


def totp_enable(user_id: int, code: str) -> bool:
    if not totp_check(user_id, code, require_enabled=False):
        return False
    with connect() as con:
        con.execute("UPDATE user_totp SET enabled_at=? WHERE user_id=?", (time.time(), user_id))
    return True


def totp_disable(user_id: int) -> None:
    with connect() as con:
        con.execute("DELETE FROM user_totp WHERE user_id=?", (user_id,))


MFA_CHALLENGE_SECONDS = 300
MFA_MAX_ATTEMPTS = 5


def mfa_challenge_user(challenge: str, code: str) -> Optional[int]:
    """User id when the code matches the pending 2FA sign-in `challenge` (5 minutes, 5 tries, single use)."""
    now = time.time()
    with connect() as con:
        r = _token_row(con, "mfa", challenge)
        if not r or r["used_at"] is not None or float(r["expires_at"]) < now or int(r["attempts"]) >= MFA_MAX_ATTEMPTS:
            return None
        con.execute("UPDATE auth_tokens SET attempts=attempts+1 WHERE token_hash=?", (r["token_hash"],))
        uid = int(r["user_id"])
    if not totp_check(uid, code):
        return None
    with connect() as con:
        con.execute("UPDATE auth_tokens SET used_at=? WHERE token_hash=?", (now, _token_hash(challenge)))
    return uid


EMAIL_TOKEN_SECONDS = 2 * 86400
RESET_TOKEN_SECONDS = 30 * 60            # password-reset links work for 30 minutes, once


def user_for_reset(email: str) -> Optional[Dict[str, Any]]:
    """{id, email, name} of an active account with this email, else None (suspended or anonymised: None)."""
    e = str(email or "").strip().lower()
    if not e or "@" not in e or len(e) > 254 or e.endswith("@anonymised.invalid"):
        return None
    with connect() as con:
        row = con.execute("SELECT id, email, name FROM users WHERE lower(email)=?", (e,)).fetchone()
        if not row or is_suspended(_flags(con, row["id"])):
            return None
        return {"id": int(row["id"]), "email": row["email"], "name": row["name"] or ""}


def reset_password_with_token(token: str, new: str) -> int:
    """Sets a new password from a valid, unused, unexpired reset token; signs out every session. Returns user id."""
    min_len = int(_settings.get("password_min_length"))
    if len(new or "") < min_len:
        raise AuthError(f"The new password must be at least {min_len} characters.", 422)
    if len(new) > 256:
        raise AuthError("The password is too long.", 422)
    now = time.time()
    with connect() as con:
        r = _token_row(con, "reset", token)
        if not r or r["used_at"] is not None or float(r["expires_at"]) < now:
            raise AuthError("This reset link is not valid or has expired. Ask for a new one.", 400)
        uid = int(r["user_id"])
        if is_suspended(_flags(con, uid)):
            raise AuthError("This account is suspended. Please contact support.", 403)
        # one use only, even when two requests arrive together: whoever marks the token first wins
        cur = con.execute("UPDATE auth_tokens SET used_at=? WHERE token_hash=? AND used_at IS NULL",
                          (now, r["token_hash"]))
        if cur.rowcount != 1:
            raise AuthError("This reset link is not valid or has expired. Ask for a new one.", 400)
        con.execute("DELETE FROM auth_tokens WHERE user_id=? AND purpose='reset' AND used_at IS NULL", (uid,))
        con.execute("UPDATE users SET pw_hash=? WHERE id=?", (_hash_password(new), uid))
        con.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    return uid


def mark_email_verified(user_id: int) -> None:
    with connect() as con:
        con.execute("UPDATE users SET email_verified_at=? WHERE id=? AND email_verified_at IS NULL",
                    (time.time(), user_id))
    clear_user_cache()


def confirm_email_token(token: str) -> Optional[int]:
    now = time.time()
    with connect() as con:
        r = _token_row(con, "email", token)
        if not r or r["used_at"] is not None or float(r["expires_at"]) < now:
            return None
        con.execute("UPDATE auth_tokens SET used_at=? WHERE token_hash=?", (now, r["token_hash"]))
        uid = int(r["user_id"])
    mark_email_verified(uid)
    return uid


def email_verified(user_id: int) -> bool:
    with connect() as con:
        r = con.execute("SELECT email_verified_at FROM users WHERE id=?", (user_id,)).fetchone()
    return bool(r and r["email_verified_at"] is not None)


def welcome_sent(user_id: int) -> bool:
    with connect() as con:
        r = con.execute("SELECT welcome_sent_at FROM users WHERE id=?", (user_id,)).fetchone()
    return bool(r and r["welcome_sent_at"] is not None)


def mark_welcome_sent(user_id: int) -> None:
    with connect() as con:
        con.execute("UPDATE users SET welcome_sent_at=? WHERE id=? AND welcome_sent_at IS NULL",
                    (time.time(), user_id))
    clear_user_cache()


def require_verified_email(user: Optional[Dict[str, Any]]) -> None:
    """Gate for paid actions (Phase 5): raises 403 until the account's email is confirmed."""
    if not user or not email_verified(int(user["id"])):
        raise AuthError("Please confirm your email address before paying.", 403)


def check_password_for(user_id: int, password: str) -> bool:
    """Re-authentication for sensitive actions. Accounts created through Google etc. have no password: they pass
    with an empty one only if they also have no 2FA (the caller asks for a code in that case)."""
    with connect() as con:
        row = con.execute("SELECT pw_hash FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        return False
    if str(row["pw_hash"]).startswith("oauth$"):
        return True
    return _check_password(password or "", row["pw_hash"])
