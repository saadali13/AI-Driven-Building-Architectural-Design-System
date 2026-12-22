# ADR web1-002: Cookie sessions, CSRF, CORS, 2FA and request validation

Date: 5 Dec 2026. Status: proposed (Phase 2 of docs/handoff/2026-12-06_website-1.md, waiting for approval)

## Context
Real user data comes in from Phase 2 on. The browser kept a 30-day bearer token in localStorage, where any
script on the page could read it. Three responses sent `Access-Control-Allow-Origin: *`. Project drawings
under `/output/` were served to anyone with the URL. Admins signed in with only a password.

## Decisions
1. **HttpOnly cookie session.** `archai_session` is HttpOnly, SameSite=Lax, Path=/, Secure, and lasts 30 days.
   The tokens are still random 256-bit values, stored as SHA-256 hashes (`sessions` table, unchanged). Browsers never
   receive the token in JSON or in a URL. The OAuth callback sets the cookie and redirects to `#signed_in=1`.
   Scripts and tests can still send `Authorization: Bearer`, and they get the token in JSON only when they send
   no `Sec-Fetch-*` headers.
   - Browsers accept Secure cookies on `http://localhost`. `ARCHAI_COOKIE_SECURE=0` exists only for non-browser
     clients over plain http.
2. **CSRF: double-submit token plus an Origin check.** A readable `archai_csrf` cookie must match the
   `X-CSRF-Token` header. The rule covers every POST that carries the session cookie, and every browser POST
   (identified by `Sec-Fetch-Mode`) that has no bearer header. Separately, any POST whose `Origin` is not ours is
   refused before routing. The server has no PUT, PATCH or DELETE.
3. **Session rotation.**
   - Login, 2FA verification and registration always start a new session and delete any session cookie the
     browser sent.
   - Turning 2FA on ends every session and starts a fresh one.
   - A password change ends all sessions and sets a fresh cookie.
   - An admin role change ends all of that person's sessions.
   - `POST /api/auth/logout-all` signs the person out everywhere.
4. **CORS.** `ARCHAI_ALLOWED_ORIGIN` is a comma list. When it is empty, the default is the Vite dev origins.
   `*` is ignored. `end_headers` echoes the request's Origin, with credentials, only when the Origin is in that
   list. A pre-flight from any other origin gets 403.
5. **Headers on every response** (`store/websec.py`):
   - CSP is `default-src 'self'` and `script-src 'self'`, with no inline script.
   - `style-src` adds `'unsafe-inline'`, because React and the 3D viewer set style attributes.
   - Images allow the Google, GitHub and Facebook avatar hosts. Fonts are self-hosted (ADR web1-001).
   - The payment gateway origin comes from `ARCHAI_CSP_EXTRA` in Phase 5.
   - The other headers are HSTS (with `ARCHAI_HTTPS=1`), nosniff, `X-Frame-Options: DENY`, Referrer-Policy and
     Permissions-Policy (camera, microphone and geolocation off).
6. **Two-step sign-in (TOTP, RFC 6238).** It uses only the standard library and is tested against the RFC
   vectors. It accepts one step of clock drift either way, and each code works once.
   - A correct password on a 2FA account returns a challenge, which is valid for 5 minutes and 5 tries.
   - It is optional for homeowners and professionals.
   - For admins it is required: the admin API answers 403 until the current session has passed a code
     (`sessions.mfa`). Admins cannot turn it off. `ARCHAI_ADMIN_2FA=0` exists only for the older test suites.
   - The setup screen shows the key as text plus an `otpauth://` link. No QR library was added (no new
     dependencies).
7. **Login limits.** Both limits are 5 failed tries per 15 minutes: per email, and per IP (the IP limit was 20).
   Every failure shows the same message. The breached-password check uses the k-anonymity range API: it is off
   by default (`ARCHAI_HIBP=1`), and if the API cannot be reached, signup goes ahead and the miss is logged.
8. **Email verification.** The new `users.email_verified_at` column is set from the email link (a single-use
   token, valid for 2 days) or from an OAuth provider that has verified the address. `require_verified_email()` is
   the gate Phase 5 calls before any payment.
   - Emails go out over SMTP when `ARCHAI_SMTP_*` is set. No email account is configured yet.
9. **Validation.**
   - Every JSON body must be a JSON object; anything else gets 400. Depth, field-count and string-length limits
     apply.
   - Auth, account, 2FA, licence-upload and role-change bodies have pydantic schemas with `extra="forbid"`.
   - Licence uploads are PDF only. They are checked by magic bytes, limited to 5 MB, and refused when they
     contain scripts or attachments.
   - Image uploads are re-encoded with Pillow.
10. **Files.** Requests to `/output/` are checked against the project:
    - Allowed: the owner, a person the project is shared with (the hired professional), an admin, or a valid
      short-lived HMAC-signed URL (`exp`/`sig`, 10 minutes by default).
    - Everyone else gets 404.
    - Only `web_generated/<design id>/` is served.
    - Licence PDFs already used signed URLs.
11. **Audit.** The audit log records login, failed login, 2FA changes, logout-all, password change, export,
    account deletion, role changes and every admin action, with a masked IP.
    - `redact()` blanks any detail whose key looks like a password, token, code, key or prompt, before it is
      stored.
    - Payment and refund events use the same `audit_event()` helper once Phase 5 adds them.
12. **Secrets.**
    - `.gitleaks.toml` adds the project's key formats to the gitleaks defaults.
    - The `.githooks/pre-commit` hook runs gitleaks, or the `scripts/secret_scan.py` fallback, which only reports
      the file name and the rule.
    - `core.hooksPath` is set in this clone.
    - `*.local.txt` is now git-ignored. `.env` and `instance/` already were.

## Consequences
- The frontend no longer reads or stores any token. On load it asks `/api/auth/me` once (the "Checking
  session" state), and `isAuthenticated` comes from the user object.
- A browser on an origin that is not allowed can no longer call the API. Production needs
  `ARCHAI_ALLOWED_ORIGIN=https://<site>` and `ARCHAI_HTTPS=1`.
- Every POST from a browser needs the CSRF cookie: `services/csrf.ts` fetches it once when it is missing.
- Admins must set up an authenticator app before they can use the admin console.
