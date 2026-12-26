"""Website 1, Phase 2: sign-in, sessions, 2FA, email confirmation and privacy endpoints.

Called from api_server.ArchitecturalRequestHandler for the paths in PATHS. The handler supplies `_send_json`,
`_user()`, `headers`, `client_address` and `_extra_headers` (headers added to the next response, used for cookies).

Browsers get the session only as an HttpOnly cookie. A JSON "token" is returned only to non-browser clients
(scripts and tests, which send no Sec-Fetch-* headers); page script can never read it.
"""
from __future__ import annotations

import html as _html
import json
import os
import smtplib
import ssl
import threading as _threading
import time
from email.message import EmailMessage
from typing import Any, Dict, Optional

from . import accounts as A
from . import security as sec
from . import websec as W
from .db import connect

POST_PATHS = {
    "/api/auth/login", "/api/auth/register", "/api/auth/logout", "/api/auth/logout-all",
    "/api/auth/2fa/verify", "/api/auth/2fa/setup", "/api/auth/2fa/enable", "/api/auth/2fa/disable",
    "/api/auth/email/request", "/api/auth/email/confirm",
    "/api/auth/password/forgot", "/api/auth/password/reset",
    "/api/account/export", "/api/account/delete",
}
GET_PATHS = {"/api/auth/csrf", "/api/auth/2fa/status"}

# admins must pass 2FA before the admin API answers; these stay open so they can set it up
ADMIN_2FA_OPEN = {"/api/auth/2fa/setup", "/api/auth/2fa/enable", "/api/auth/2fa/status", "/api/auth/me",
                  "/api/auth/logout", "/api/auth/logout-all", "/api/auth/csrf"}


def admin_2fa_required() -> bool:
    return os.environ.get("ARCHAI_ADMIN_2FA", "1").strip().lower() not in ("0", "false", "no", "off")


def admin_blocked(user: Optional[Dict[str, Any]]) -> bool:
    """True for an admin whose current session has not passed a 2FA code (when admin 2FA is required)."""
    return bool(user) and user.get("role") == "admin" and admin_2fa_required() and not user.get("session_mfa")


def _ip(h) -> str:
    return sec.client_ip(h)


def _reply_session(h, sess: Dict[str, Any], status: int = 200, extra: Optional[Dict[str, Any]] = None) -> None:
    """Set the session + CSRF cookies; the JSON carries the user (and the token only for non-browser clients)."""
    csrf = W.new_csrf_token()
    h._extra_headers.extend(W.session_cookie_headers(sess["token"], int(sess.get("expires_in_days") or 30), csrf))
    body = {"success": True, "user": sess["user"], "expires_in_days": sess.get("expires_in_days"), "csrf_token": csrf}
    if not W.is_browser_request(h.headers):
        body["token"] = sess["token"]
    body.update(extra or {})
    h._send_json(body, status_code=status)
    send_welcome_email_async(sess["user"], _public_base(h))


def _err(h, msg: str, status: int = 400, **kw) -> None:
    h._send_json(dict({"success": False, "error": msg}, **kw), status_code=status)


def _old_session_token(h) -> Optional[str]:
    return W.session_from_cookie(h.headers)


# ------------------------------------------------------------------------------------------------ email sending
def _smtp_ready() -> bool:
    return bool(os.environ.get("ARCHAI_SMTP_HOST") and os.environ.get("ARCHAI_SMTP_FROM"))


def _send_email(to: str, subject: str, text: str, html: Optional[str] = None) -> bool:
    """SMTP with STARTTLS when ARCHAI_SMTP_HOST / _PORT / _USER / _PASSWORD / _FROM are set; False otherwise."""
    if not _smtp_ready():
        print("[email] SMTP not configured; skipping email")
        return False
    try:
        msg = EmailMessage()
        msg["From"] = os.environ["ARCHAI_SMTP_FROM"]
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(text)
        if html:
            msg.add_alternative(html, subtype="html")
        port = int(os.environ.get("ARCHAI_SMTP_PORT", "587"))
        ctx = ssl.create_default_context()
        # port 465 speaks TLS from the first byte; 587 / 25 start in clear and switch with STARTTLS
        with (smtplib.SMTP_SSL(os.environ["ARCHAI_SMTP_HOST"], port, timeout=10, context=ctx) if port == 465
              else smtplib.SMTP(os.environ["ARCHAI_SMTP_HOST"], port, timeout=10)) as s:
            if port != 465:
                s.starttls(context=ctx)
            if os.environ.get("ARCHAI_SMTP_USER"):
                s.login(os.environ["ARCHAI_SMTP_USER"], os.environ.get("ARCHAI_SMTP_PASSWORD", ""))
            s.send_message(msg)
        return True
    except Exception as e:
        print(f"[email] sending failed: {type(e).__name__}")
        return False


def _button_email(name: str, lines, button: str, link: str, foot: str) -> str:
    """A small HTML email with one button (the plain-text part always goes with it)."""
    p = "".join(f"<p style=\"margin:0 0 14px;\">{_html.escape(x)}</p>" for x in lines)
    btn = (f"<p style=\"margin:22px 0;\"><a href=\"{_html.escape(link, quote=True)}\" style=\"display:inline-block;"
           "padding:12px 20px;background:#0E1113;color:#C6F35E;text-decoration:none;border-radius:8px;"
           f"font-weight:600;\">{_html.escape(button)}</a></p>"
           "<p style=\"margin:0 0 14px;color:#666;font-size:12px;\">If the button does not work, copy this address into "
           f"your browser:<br><span style=\"word-break:break-all;\">{_html.escape(link)}</span></p>") if link else ""
    return ("<!doctype html><html><body style=\"font-family:Arial,sans-serif;color:#111;line-height:1.55;"
            "max-width:520px;\">"
            f"<p style=\"margin:0 0 14px;\">Hello {_html.escape(name or 'there')},</p>{p}{btn}"
            f"<p style=\"margin:0;color:#666;font-size:12px;\">{_html.escape(foot)}</p></body></html>")


def _send_in_background(fn) -> _threading.Thread:
    t = _threading.Thread(target=fn, daemon=True)
    t.start()
    return t


def _send_reset_email(target: Dict[str, Any], link: str, ip: str) -> bool:
    mins = A.RESET_TOKEN_SECONDS // 60
    sent = _send_email(
        target["email"], "Reset your ArchiCraft password",
        f"Hello {target['name'] or 'there'},\n\nSomeone asked to reset the password of your ArchiCraft account. "
        f"Open this link to choose a new password (it works once, for {mins} minutes):\n\n{link}\n\n"
        "If this was not you, ignore this email; your password stays the same.",
        html=_button_email(target["name"], [
            "Someone asked to reset the password of your ArchiCraft account.",
            f"Use the button to choose a new password. It works once, for {mins} minutes."],
            "Choose a new password", link, "If this was not you, ignore this email; your password stays the same."))
    W.audit_event({"id": target["id"], "role": ""}, "auth.password_reset_requested", ip, "user", target["id"],
                  details={"email_sent": sent})
    return sent


def _send_password_changed(uid: int) -> bool:
    """Tells the owner that the password was changed (they may not be the one who did it)."""
    with connect() as con:
        r = con.execute("SELECT email, name FROM users WHERE id=?", (uid,)).fetchone()
    if not r:
        return False
    lines = ["The password of your ArchiCraft account was just changed, and every device was signed out.",
             "If this was you, there is nothing to do. If it was not, reset your password again now and check who can "
             "read your email."]
    return _send_email(r["email"], "Your ArchiCraft password was changed",
                       f"Hello {r['name'] or 'there'},\n\n" + "\n\n".join(lines),
                       html=_button_email(r["name"], lines, "", "", "ArchiCraft account security"))


_welcome_lock = _threading.Lock()
_welcome_inflight: set[int] = set()


def send_welcome_email_async(user: Optional[Dict[str, Any]], base_url: str = "") -> Optional[_threading.Thread]:
    """Send a one-time welcome email in a background thread. Never blocks or fails login."""
    if not user or not user.get("id") or not user.get("email"):
        return None
    uid = int(user["id"])
    email = str(user["email"]).strip()
    name = str(user.get("name") or "").strip() or "there"
    try:
        if A.welcome_sent(uid):
            return None
        if sec.blocked("email_send", f"u{uid}"):
            print(f"[email] welcome email rate-limited (user_id={uid})")
            return None
    except Exception as e:
        print(f"[email] welcome check skipped: {type(e).__name__}")
        return None

    with _welcome_lock:
        if uid in _welcome_inflight:
            return None
        _welcome_inflight.add(uid)

    clean_base = (base_url or os.environ.get("ARCHAI_PUBLIC_URL") or "").rstrip("/")
    dash_url = f"{clean_base}/app" if clean_base else "/app"
    safe_name = _html.escape(name)
    safe_url = _html.escape(dash_url, quote=True)
    text_body = (
        f"Hello {name},\n\n"
        "Welcome to ArchiCraft! Your account is ready.\n\n"
        f"Open your dashboard to start designing or connect with professionals:\n{dash_url}\n\n"
        "— The ArchiCraft Team"
    )
    html_body = (
        "<!doctype html><html><body style=\"font-family:sans-serif;color:#111;line-height:1.5;\">"
        f"<p>Hello {safe_name},</p>"
        "<p>Welcome to <strong>ArchiCraft</strong>! Your account is ready.</p>"
        f"<p><a href=\"{safe_url}\" style=\"display:inline-block;padding:10px 16px;background:#0E1113;"
        "color:#C6F35E;text-decoration:none;border-radius:6px;font-weight:600;\">Open your dashboard</a></p>"
        "<p style=\"color:#666;font-size:12px;\">— The ArchiCraft Team</p>"
        "</body></html>"
    )

    def _worker() -> None:
        try:
            sec.hit("email_send", f"u{uid}")
            sent = _send_email(email, "Welcome to ArchiCraft", text_body, html=html_body)
            if sent:
                A.mark_welcome_sent(uid)
            else:
                print(f"[email] welcome email not sent (user_id={uid})")
        except Exception as exc:
            print(f"[email] welcome email error ({type(exc).__name__})")
        finally:
            with _welcome_lock:
                _welcome_inflight.discard(uid)

    t = _threading.Thread(target=_worker, name=f"welcome-email-{uid}", daemon=True)
    t.start()
    return t


def _public_base(h) -> str:
    origins = W.allowed_origins()
    return (os.environ.get("ARCHAI_PUBLIC_URL") or (origins[0] if origins else "")).rstrip("/")


def _issue_email_token(h, user: Dict[str, Any]) -> Dict[str, Any]:
    token = A.new_auth_token(int(user["id"]), "email", A.EMAIL_TOKEN_SECONDS)
    link = f"{_public_base(h)}/verify-email#token={token}"
    sent = _send_email(user["email"], "Confirm your ArchiCraft email",
                       "Confirm your email address for ArchiCraft by opening this link (valid for 2 days):\n\n"
                       f"{link}\n\nIf you did not create an account, ignore this email.")
    out: Dict[str, Any] = {"email_sent": sent}
    if not sent:
        out["email_not_configured"] = not _smtp_ready()
        if os.environ.get("ARCHAI_EMAIL_DEV_LINK") == "1":       # local testing only, never in production
            out["dev_token"] = token
    return out


# ------------------------------------------------------------------------------------------------ data export
_USER_TABLES = (
    ("user_profiles", "user_id"), ("user_flags", "user_id"), ("usage", "user_id"), ("notices", "user_id"),
    ("projects", "owner_id"), ("project_shares", "owner_id"), ("project_shares", "user_id"),
    ("project_comments", "author_id"), ("mk_listings", "owner_id"), ("mk_reviews", "author_id"),
    ("verifications", "user_id"), ("verification_documents", "user_id"), ("complaints", "reporter_id"),
    ("abuse_reports", "reporter_id"), ("price_submissions", "user_id"), ("oauth_identities", "user_id"),
    ("jobs", "owner_id"), ("audit_log", "actor_id"),
)
_DROP_COLS = {"pw_hash", "token_hash", "secret", "file_path", "sha256"}


def _rows(con, sql, args):
    out = []
    for r in con.execute(sql, args).fetchall():
        d = {k: r[k] for k in r.keys() if k not in _DROP_COLS}
        out.append(d)
    return out


def export_data(user_id: int) -> Dict[str, Any]:
    with connect() as con:
        u = con.execute("SELECT id, email, name, role, created_at, email_verified_at FROM users WHERE id=?",
                        (user_id,)).fetchone()
        data: Dict[str, Any] = {"exported_at": time.time(), "account": dict(u) if u else {}}
        for table, col in _USER_TABLES:
            try:
                data.setdefault(table, []).extend(_rows(con, f"SELECT * FROM {table} WHERE {col}=?", (user_id,)))
            except Exception:
                pass
        roots = [p["root_id"] for p in data.get("projects", [])]
        data["versions"] = []
        for root in roots:
            data["versions"].extend(_rows(con, "SELECT * FROM versions WHERE root_id=?", (root,)))
        convs = _rows(con, "SELECT * FROM conversations WHERE a_id=? OR b_id=?", (user_id, user_id))
        data["conversations"] = convs
        data["messages"] = []
        for c in convs:
            data["messages"].extend(_rows(con, "SELECT id, conversation_id, sender_id, text, created_at FROM messages "
                                               "WHERE conversation_id=?", (c["id"],)))
        t = con.execute("SELECT enabled_at FROM user_totp WHERE user_id=?", (user_id,)).fetchone()
        data["two_factor_enabled"] = bool(t and t["enabled_at"])
        data["active_sessions"] = con.execute("SELECT COUNT(*) AS n FROM sessions WHERE user_id=? AND expires_at>?",
                                              (user_id, time.time())).fetchone()["n"]
    return data


def delete_account(user_id: int) -> None:
    """Removes the person's sign-in, profile and private data; projects are marked deleted; messages, reviews and
    licence records stay for the other party and for legal records, with the account anonymised."""
    now = time.time()
    with connect() as con:
        for table, col in (("sessions", "user_id"), ("auth_tokens", "user_id"), ("user_totp", "user_id"),
                           ("oauth_identities", "user_id"), ("user_profiles", "user_id"), ("notices", "user_id"),
                           ("conversation_reads", "user_id"), ("usage", "user_id"), ("mk_listings", "owner_id")):
            try:
                con.execute(f"DELETE FROM {table} WHERE {col}=?", (user_id,))
            except Exception as e:
                print(f"[privacy] delete {table}: {type(e).__name__}")
        con.execute("UPDATE project_shares SET revoked_at=? WHERE (owner_id=? OR user_id=?) AND revoked_at IS NULL",
                    (now, user_id, user_id))
        con.execute("UPDATE projects SET deleted=1, updated_at=? WHERE owner_id=?", (now, user_id))
        con.execute("UPDATE users SET email=?, name='', pw_hash=?, email_verified_at=NULL WHERE id=?",
                    (f"deleted-{user_id}@deleted.invalid", "deleted$" + os.urandom(8).hex(), user_id))
    A.clear_user_cache()


# ------------------------------------------------------------------------------------------------ dispatcher
def handle(h, method: str, path: str, payload: Dict[str, Any]) -> None:
    ip = _ip(h)
    user = h._user()

    if method == "GET" and path == "/api/auth/csrf":
        csrf = W.new_csrf_token()
        h._extra_headers.append(W.csrf_cookie_header(csrf))
        h._send_json({"success": True, "csrf_token": csrf})
        return
    if method == "GET" and path == "/api/auth/2fa/status":
        if not user:
            return _err(h, "Please log in to continue.", 401, auth_required=True)
        h._send_json({"success": True, "enabled": A.totp_enabled(int(user["id"])),
                      "required": user.get("role") == "admin" and admin_2fa_required(),
                      "session_verified": bool(user.get("session_mfa"))})
        return

    # ---------------------------------------------------------------- login (step 1: password)
    if path == "/api/auth/login":
        email = str(payload.get("email", "")).strip().lower()
        wait = sec.blocked("login_ip", ip) or sec.blocked("login_email", email)
        if wait:
            return _err(h, f"Too many attempts. Please try again in {max(1, wait // 60)} minute(s).", 429,
                        rate_limited=True, retry_after=wait)
        try:
            row = A.check_credentials(email, str(payload.get("password", "")))
        except A.AuthError as e:
            if e.status == 401:
                sec.hit("login_ip", ip)
                sec.hit("login_email", email)
                W.audit_event(None, "auth.login_failed", ip, "user", "", "failure",
                              details={"email": W.mask_email(email)})
            return _err(h, str(e), e.status)
        sec.reset("login_email", email)
        old = _old_session_token(h)
        if old:                                   # session fixation: a sign-in never reuses an earlier session
            A.logout(old)
        if A.totp_enabled(int(row["id"])):
            challenge = A.new_auth_token(int(row["id"]), "mfa", A.MFA_CHALLENGE_SECONDS)
            W.audit_event({"id": row["id"], "email": row["email"]}, "auth.login_password_ok", ip, "user", row["id"])
            h._send_json({"success": True, "two_factor_required": True, "challenge": challenge})
            return
        sess = A.start_session(int(row["id"]))
        W.audit_event(sess["user"], "auth.login", ip, "user", row["id"], details={"two_factor": False})
        extra = {}
        if row["role"] == "admin" and admin_2fa_required():
            extra["two_factor_setup_required"] = True
        return _reply_session(h, sess, extra=extra)

    # ---------------------------------------------------------------- login (step 2: 2FA code)
    if path == "/api/auth/2fa/verify":
        wait = sec.blocked("mfa_ip", ip)
        if wait:
            return _err(h, f"Too many attempts. Please try again in {max(1, wait // 60)} minute(s).", 429,
                        rate_limited=True, retry_after=wait)
        uid = A.mfa_challenge_user(str(payload.get("challenge", "")), str(payload.get("code", "")))
        if not uid:
            sec.hit("mfa_ip", ip)
            W.audit_event(None, "auth.2fa_failed", ip, "user", "", "failure")
            return _err(h, "That code is not right, or the sign-in has expired. Please try again.", 401)
        sess = A.start_session(uid, mfa=True)
        W.audit_event(sess["user"], "auth.login", ip, "user", uid, details={"two_factor": True})
        return _reply_session(h, sess)

    # ---------------------------------------------------------------- register
    # ---------------------------------------------------------------- forgot / reset password (signed out)
    if path == "/api/auth/password/forgot":
        # Same answer whether or not the account exists, so the form cannot be used to find accounts.
        dev_link = os.environ.get("ARCHAI_EMAIL_DEV_LINK") == "1"             # local testing only
        generic = {"success": True, "message": "If an account uses this email, a reset link has been sent. "
                   "It works once, for 30 minutes.", "email_configured": _smtp_ready()}
        email = str(payload.get("email", "")).strip().lower()
        if not email or "@" not in email or len(email) > 254:
            return _err(h, "Enter the email address of your account.", 422, field_errors={"email": "invalid"})
        from . import captcha as _cap
        ok_cap, why_cap = _cap.check(payload, ip)
        if not ok_cap:
            return _err(h, why_cap, 400, captcha_failed=True)
        wait = sec.blocked("reset_ip", ip) or sec.blocked("reset_email", email)
        if wait:
            return _err(h, f"Too many requests. Please try again in {max(1, wait // 60)} minute(s).", 429,
                        rate_limited=True, retry_after=wait)
        if not _smtp_ready() and not dev_link:
            # The server cannot send email at all. Saying "a link has been sent" would leave people waiting for
            # nothing. The answer is the same for every address, so it tells nobody whether an account exists.
            print("[email] password reset asked for, but SMTP is not configured (ARCHAI_SMTP_HOST / _FROM)", flush=True)
            return _err(h, "Password reset emails are not available on this site right now. Please contact "
                        "support to get back into your account.", 503, email_configured=False)
        sec.hit("reset_ip", ip)
        sec.hit("reset_email", email)
        target = A.user_for_reset(email)
        if target:
            token = A.new_auth_token(target["id"], "reset", A.RESET_TOKEN_SECONDS)
            link = f"{_public_base(h)}/reset-password#token={token}"
            if dev_link:
                if not _send_reset_email(target, link, ip):
                    generic = dict(generic, dev_token=token)
            else:
                # in the background: the answer takes the same time whether or not the account exists
                _send_in_background(lambda: _send_reset_email(target, link, ip))
        h._send_json(generic)
        return
    if path == "/api/auth/password/reset":
        if sec.blocked("sensitive", f"ip{ip}"):
            return _err(h, "Too many attempts. Please try again later.", 429, rate_limited=True)
        new = str(payload.get("password", ""))
        if W.password_breached(new):
            return _err(h, "This password has appeared in a data breach. Please choose another one.", 422,
                        field_errors={"password": "breached"})
        try:
            uid = A.reset_password_with_token(str(payload.get("token", "")), new)
        except A.AuthError as e:
            if e.status == 400:
                sec.hit("sensitive", f"ip{ip}")
            return _err(h, str(e), e.status)
        W.audit_event({"id": uid, "role": ""}, "auth.password_reset", ip, "user", uid)
        if _smtp_ready():
            _send_in_background(lambda: _send_password_changed(uid))
        h._send_json({"success": True, "message": "Password changed. Please log in with your new password. "
                      "You were signed out on every device."})
        return

    if path == "/api/auth/register":
        wait = sec.blocked("register_ip", ip)
        if wait:
            return _err(h, f"Too many attempts. Please try again in {max(1, wait // 60)} minute(s).", 429,
                        rate_limited=True, retry_after=wait)
        from . import captcha as _cap
        ok_cap, why_cap = _cap.check(payload, ip)
        if not ok_cap:
            sec.hit("register_ip", ip)
            return _err(h, why_cap, 400, captcha_failed=True)
        if W.password_breached(str(payload.get("password", ""))):
            return _err(h, "This password has appeared in a data breach. Please choose another one.", 422,
                        field_errors={"password": "breached"})
        sec.hit("register_ip", ip)
        try:
            A.register(payload.get("email", ""), payload.get("password", ""), payload.get("name", ""),
                       payload.get("role", "homeowner"), terms_accepted=payload.get("terms_accepted") is True)
            row = A.check_credentials(payload.get("email", ""), payload.get("password", ""))
        except A.AuthError as e:
            return _err(h, str(e), e.status)
        old = _old_session_token(h)
        if old:
            A.logout(old)
        sess = A.start_session(int(row["id"]))
        W.audit_event(sess["user"], "auth.register", ip, "user", row["id"], details={"role": row["role"]})
        info = _issue_email_token(h, sess["user"])
        return _reply_session(h, sess, 201, extra={"email_verification": info})

    # ---------------------------------------------------------------- logout
    if path == "/api/auth/logout":
        A.logout(A.bearer_token(h.headers) or "")
        if user:
            W.audit_event(user, "auth.logout", ip, "user", user["id"])
        h._extra_headers.extend(W.clear_cookie_headers())
        h._send_json({"success": True})
        return
    if path == "/api/auth/logout-all":
        if not user:
            return _err(h, "Please log in to continue.", 401, auth_required=True)
        n = A.revoke_sessions(int(user["id"]))
        W.audit_event(user, "auth.logout_all", ip, "user", user["id"], details={"sessions": n})
        h._extra_headers.extend(W.clear_cookie_headers())
        h._send_json({"success": True, "sessions_ended": n})
        return

    # everything below needs a signed-in user
    if not user:
        return _err(h, "Please log in to continue.", 401, auth_required=True)
    uid = int(user["id"])

    # ---------------------------------------------------------------- 2FA setup
    if path == "/api/auth/2fa/setup":
        try:
            secret = A.totp_setup(uid)
        except A.AuthError as e:
            return _err(h, str(e), e.status)
        h._send_json({"success": True, "secret": secret, "otpauth_uri": W.otpauth_uri(secret, user["email"])})
        return
    if path == "/api/auth/2fa/enable":
        if not A.totp_enable(uid, str(payload.get("code", ""))):
            sec.hit("mfa_ip", ip)
            return _err(h, "That code is not right. Check the time on your phone and try the newest code.", 422,
                        field_errors={"code": "wrong code"})
        # rotate: every other session ends, this device gets a fresh session that counts as 2FA-verified
        A.revoke_sessions(uid)
        sess = A.start_session(uid, mfa=True)
        W.audit_event(user, "auth.2fa_enabled", ip, "user", uid, before={"two_factor": False},
                      after={"two_factor": True})
        return _reply_session(h, sess)
    if path == "/api/auth/2fa/disable":
        if user.get("role") == "admin" and admin_2fa_required():
            return _err(h, "Administrators must keep two-step sign-in on.", 403)
        if sec.blocked("sensitive", f"u{uid}"):
            return _err(h, "Too many attempts. Please try again later.", 429, rate_limited=True)
        if not A.check_password_for(uid, str(payload.get("password", ""))) or \
                not A.totp_check(uid, str(payload.get("code", ""))):
            sec.hit("sensitive", f"u{uid}")
            return _err(h, "The password or the code is not right.", 401)
        A.totp_disable(uid)
        W.audit_event(user, "auth.2fa_disabled", ip, "user", uid, before={"two_factor": True},
                      after={"two_factor": False})
        h._send_json({"success": True})
        return

    # ---------------------------------------------------------------- email confirmation
    if path == "/api/auth/email/request":
        if A.email_verified(uid):
            h._send_json({"success": True, "already_verified": True})
            return
        if sec.blocked("email_send", f"u{uid}"):
            return _err(h, "Too many emails asked for. Please try again in an hour.", 429, rate_limited=True)
        sec.hit("email_send", f"u{uid}")
        h._send_json(dict({"success": True}, **_issue_email_token(h, user)))
        return
    if path == "/api/auth/email/confirm":
        got = A.confirm_email_token(str(payload.get("token", "")))
        if not got or got != uid:
            return _err(h, "This link is not valid or has expired. Ask for a new one.", 400)
        W.audit_event(user, "auth.email_verified", ip, "user", uid)
        h._send_json({"success": True})
        return

    # ---------------------------------------------------------------- privacy: export and delete
    if path in ("/api/account/export", "/api/account/delete"):
        if sec.blocked("sensitive", f"u{uid}"):
            return _err(h, "Too many attempts. Please try again later.", 429, rate_limited=True)
        if not A.check_password_for(uid, str(payload.get("password", ""))):
            sec.hit("sensitive", f"u{uid}")
            return _err(h, "The password is not right.", 401, field_errors={"password": "wrong password"})
        if path == "/api/account/export":
            W.audit_event(user, "privacy.export", ip, "user", uid)
            body = json.dumps(export_data(uid), default=str, indent=1).encode("utf-8")
            h.send_response(200)
            h.send_header("Content-Type", "application/json; charset=utf-8")
            h.send_header("Content-Disposition", 'attachment; filename="archicraft-my-data.json"')
            h.send_header("Cache-Control", "no-store")
            h.send_header("Content-Length", str(len(body)))
            h.end_headers()
            h.wfile.write(body)
            return
        if str(payload.get("confirm", "")) != "DELETE":
            return _err(h, 'Type DELETE to confirm.', 422, field_errors={"confirm": "type DELETE"})
        if user.get("role") == "admin":
            return _err(h, "Administrator accounts are removed by the operator, not from the website.", 403)
        W.audit_event(user, "privacy.delete_account", ip, "user", uid, before={"email": W.mask_email(user["email"]),
                                                                            "role": user.get("role")})
        delete_account(uid)
        h._extra_headers.extend(W.clear_cookie_headers())
        h._send_json({"success": True})
        return

    _err(h, "Not found.", 404)


# ------------------------------------------------------------------------------------------------ project files
OUTPUT_URL_SECONDS = 600


def sign_output_path(rel_path: str, seconds: int = OUTPUT_URL_SECONDS) -> str:
    """Query string that lets anyone holding it read one /output/ file for `seconds` (default 10 minutes)."""
    from .community import _sign
    exp = int(time.time()) + int(seconds)
    return f"exp={exp}&sig={_sign('of', rel_path, exp)}"


def _job_owner(design_id: str) -> Optional[int]:
    """Owner of a generated design that was never saved as a project (the job that made it)."""
    with connect() as con:
        r = con.execute("SELECT owner_id FROM jobs WHERE result LIKE ? ORDER BY created_at DESC LIMIT 1",
                        (f'%"{design_id}%',)).fetchone()
    return int(r["owner_id"]) if r and r["owner_id"] is not None else None


def output_access(user: Optional[Dict[str, Any]], rel_path: str, query: Dict[str, str], require_auth: bool) -> bool:
    """May this request read output/<rel_path>? Files are design drawings under web_generated/<design id>/.
    Allowed: a valid short-lived signature, the project owner, someone it is shared with (the hired pro), an admin.
    Nothing else under output/ is served."""
    import hmac as _hmac
    from . import projects as P
    from .community import _sign
    rel = rel_path.replace("\\", "/").lstrip("/")
    exp, sig = str(query.get("exp", "")), str(query.get("sig", ""))
    if exp.isdigit() and sig and int(exp) >= time.time() and int(exp) - time.time() <= 86400:
        if _hmac.compare_digest(_sign("of", rel, int(exp)), sig):
            return True
    parts = rel.split("/")
    if len(parts) < 3 or parts[0] != "web_generated":
        return bool(user) and user.get("role") == "admin"
    did = parts[1]
    from .template_designs import public_design_ids
    if did in public_design_ids():          # built templates are catalogue pictures, shown to everyone
        return True
    root = P.root_for(did)
    if root:
        return P.can_access(user, root, require_auth)
    if user and user.get("role") == "admin":
        return True
    owner = _job_owner(did)
    if owner is not None:
        return bool(user) and int(user["id"]) == owner
    return not require_auth            # local/dev mode: designs made before accounts stay viewable
