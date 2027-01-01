# Task R22 Report — Forgot-Password SMTP Investigation & One-Time Welcome Email

## A. Investigation: Why "Forgot password" shows "reset link sent" without an email arriving
- **SMTP configuration check** ([store/web_auth.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/store/web_auth.py#L70-L75)):
  - `_smtp_ready()` requires `ARCHAI_SMTP_HOST` and `ARCHAI_SMTP_FROM` (with optional `ARCHAI_SMTP_PORT` defaulting to `587`, `ARCHAI_SMTP_USER`, and `ARCHAI_SMTP_PASSWORD`).
- **Send function** ([store/web_auth.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/store/web_auth.py#L77-L103)):
  - `_send_email()` returns `False` immediately when `_smtp_ready()` is `False`. Previously it logged nothing when unconfigured; now it logs `[email] SMTP not configured; skipping email`.
  - When SMTP **is** configured, it opens `smtplib.SMTP(host, port, timeout=10)`, calls `starttls()`, logs in if `ARCHAI_SMTP_USER` is set, and sends the `EmailMessage`. On any exception, it logs `[email] sending failed: <ExceptionType>` (never logging tokens, passwords, or keys) and returns `False`.
- **Why the UI still says "reset link sent"** ([store/web_auth.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/store/web_auth.py#L316-L347)):
  - `/api/auth/password/forgot` always returns `200` with `{"success": True, "message": "If an account uses this email, a reset link has been sent. It works once, for 30 minutes.", "email_configured": _smtp_ready()}` to avoid leaking whether an email exists. The `sent` boolean is recorded only in `audit_event(..., details={"email_sent": sent})`, so when SMTP is unconfigured or fails, the user still sees the generic confirmation while no email is delivered.

## B. One-Time Welcome Email Implementation
- **Idempotent schema migration** ([store/db.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/store/db.py#L411)):
  - Added `("users", "welcome_sent_at", "DOUBLE PRECISION")` to `_ADDED_COLUMNS`, which applies non-destructively on both SQLite and Postgres (Neon) at startup.
- **Account helpers** ([store/accounts.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/store/accounts.py#L607-L616)):
  - Added `welcome_sent(user_id)` and atomic `mark_welcome_sent(user_id)` (`UPDATE users SET welcome_sent_at=? WHERE id=? AND welcome_sent_at IS NULL`).
- **Background welcome sender** ([store/web_auth.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/store/web_auth.py#L106-L164)):
  - `send_welcome_email_async(user, base_url)` checks `welcome_sent(uid)` and `sec.blocked("email_send", f"u{uid}")`, deduplicates concurrent in-flight sends, records `sec.hit("email_send", f"u{uid}")`, and sends in a daemon `threading.Thread` so login/signup never wait on SMTP.
  - Subject: `"Welcome to ArchiCraft"`; includes plain-text + simple HTML in English with the user's name and a dashboard link (`/app`), and zero secrets, passwords, or tokens.
  - Marks `welcome_sent_at` **only** when `_send_email()` returns `True`. If SMTP is missing or fails, logs a short warning and returns cleanly without affecting login.
- **Triggers**:
  - `_reply_session()` in [store/web_auth.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/store/web_auth.py#L61) (covers password login, 2FA login, and sign-up).
  - `callback()` and `complete_signup()` in [store/oauth.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/store/oauth.py#L227-L228) (covers OAuth sign-in and OAuth sign-up).

## C & D. Backups & Test Results
- Backed up `store/db.py`, `store/accounts.py`, `store/web_auth.py`, `store/oauth.py` to `_backup_8dec/claude/store/`.
- Added [tests/test_welcome_email.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/tests/test_welcome_email.py) using a fake `smtplib.SMTP` object covering:
  1. First login sends 1 welcome email (`Subject: Welcome to ArchiCraft`, plain + HTML, name + dashboard link, no password) and sets `welcome_sent_at`; second login sends none.
  2. SMTP failure (`OSError`) does not block login and leaves `welcome_sent_at` unset.
  3. `ARCHAI_BILLING_ENABLED=0` does not affect welcome email delivery.
- Ran `python -m pytest -q tests/test_welcome_email.py tests/test_security_round3.py` (server stopped, SQLite temp DB): **13 passed in 6.58s**.
