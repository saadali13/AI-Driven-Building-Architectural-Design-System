# Security checklist (13 Dec 2026)

The 19 checks from the "security holes in a vibe-coded SaaS app" list, checked against this repo.
Earlier audit: `docs/SECURITY_QA_AUDIT_2026-11-30.md`. Tests named below run offline (`ARCHAI_USE_SQLITE=1`).

| # | Check | Status | Where / test |
|---|---|---|---|
| 1 | Row-level security | Done. RLS with no policies on every table in Neon. The app connects as the table owner, so it is not affected. Neon's data API and any other role see nothing. Tables made later (payments, plans, pro work, release 2, file store, design reviews) are covered too. | `store/db.py` `secure_all_tables`; tested on a real PostgreSQL 16 |
| 2 | Auth on every API route | Done. Every private route checks the session. Public routes: auth, config, templates, gallery, `/api/design-review/verify`. | `tests/test_endpoint_auth_gate.py`, `test_access_web1.py` |
| 3 | Never trust the frontend | Done. Plans, prices, DXF allowance, the review fee and admin scopes are all decided on the server. A browser redirect never marks a payment paid. | `store/plans.py`, `store/payments.py` |
| 4 | Rate limiting | Done (new). 600 API requests a minute per address, and 60 heavy calls (AI, generation, render, export) per 10 minutes per account. Login, signup, reset and 2FA limits were already in place. | `store/security.py` `throttle`; `test_security_round3.py` |
| 5 | Sanitize user input | Done. JSON shape checks. Images are re-encoded. Design text is parsed by the ArchiScript parser, never `eval`. | `store/websec.py` |
| 6 | Parameterized queries | Done. All SQL uses `?` parameters. Table names in the RLS loop are checked against a regex. | `store/*.py` |
| 7 | Lock down CORS | Done. Only the allowed origins listed in `ARCHAI_ALLOWED_ORIGINS`. | `store/websec.py` `cors_headers` |
| 8 | HTTPS everywhere | Done in code: HSTS with `ARCHAI_HTTPS=1`, Secure cookies, and TLS to Neon (`sslmode=require` is added if missing). **On Hostinger:** turn on SSL and set `ARCHAI_HTTPS=1` and `ARCHAI_TRUST_PROXY=1`. | `store/db.py` `secure_url` |
| 9 | Stop IDOR bugs | Done. Projects, drawings (`/output/`), vault files, attachments and reviews are checked by owner, share or admin. Unknown ids return 404, not 403. | `store/web_auth.py` `output_access`, `store/projects.py` `can_access` |
| 10 | Debug mode off in prod | Done. 500 responses never show exception text, only a reference id. Folder listings are now refused. | `api_server.py` `_send_json`, `list_directory` |
| 11 | CAPTCHA on public forms | Done (new). Cloudflare Turnstile on sign-up and password reset when `ARCHAI_TURNSTILE_SITE_KEY` and `ARCHAI_TURNSTILE_SECRET` are set. A hidden honeypot field is always on. | `store/captcha.py`, `components/security/HumanCheck.tsx` |
| 12 | Log admin actions | Done. Every admin write is audited, including the new design-review decisions and offline payments. | `store/admin_api.py` `audit` |
| 13 | Private storage buckets | Done. Files are stored in Neon (`file_blobs`) with their owner and served only through the owner check. Nothing is public by URL except the built template pictures. | `store/file_store.py`; `test_file_store.py` |
| 14 | Hide admin pages properly | Done. Admin bundles are lazy-loaded behind `ProtectedRoute role="admin"`, and the server requires the admin role, a scope and 2FA. | `App.tsx`, `store/admin_api.py` |
| 15 | Update vulnerable packages | npm audit (production): **0 vulnerabilities**. pip-audit flags **Pillow 12.3** and **filelock 4.1**. Their fixed versions are not on PyPI for Python 3.10, so upgrade when you move the server to Python 3.12. Uploads are size-checked and type-sniffed before Pillow opens them. | run `npm audit --omit=dev`, `python -m pip_audit -r requirements.txt` |
| 16 | Check file upload types | Done. Magic-byte sniffing, size limits, and images re-encoded. | `store/websec.py` `sniff_kind`, `reencode_image` |
| 17 | Security review | This document plus `SECURITY_QA_AUDIT_2026-11-30.md`. | |
| 18 | Security headers | Done. CSP, HSTS, X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy, COOP. The CSP allows Turnstile only when it is configured. | `store/websec.py` |
| 19 | Verify webhook signatures | Done. Safepay webhook HMAC-SHA256 with a constant-time compare, and idempotent payment records. | `store/payments.py` |

## Fixed today besides the list

- **Safepay checkout failed on Neon.** `INSERT INTO pay_orders` did not return its id on PostgreSQL (`cursor.lastrowid` was empty), so every checkout crashed. Fixed in `store/db.py` and tested on a real PostgreSQL 16 database.

## Settings to add on the live server (`.env`, never commit it)

```
ARCHAI_HTTPS=1
ARCHAI_TRUST_PROXY=1              # behind Hostinger's proxy / nginx: each visitor keeps their own address
ARCHAI_TURNSTILE_SITE_KEY=...      # optional: dash.cloudflare.com -> Turnstile (free)
ARCHAI_TURNSTILE_SECRET=...
ARCHAI_REVIEW_FEE_PKR=2500         # design verification fee
```
