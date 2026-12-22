# ArchiCraft AI — Security, QA and Quality Audit (30 Nov 2026)

Scope: the code in `C:\Users\m\OneDrive\Desktop\New folder` (backend `api_server.py`, `store/`, `generation/`;
frontend `frontend-v2/`) and the running dev site at `http://localhost:5174` (public pages only; signed-in pages
were checked by compiling them, not by clicking through, because no test login was available).

Labels: **Confirmed** = seen in code and/or reproduced by a test · **Likely** = strong evidence, not exploited ·
**Needs verification** = could not be checked here.

---

## 1. Executive summary

Overall posture after today's fixes: **reasonable for a final-year project going to real users, not yet
production-hardened.** Passwords, sessions, uploads, community permissions and admin routes are solid. The weak
spots were endpoints that skipped the login check (anyone could spend your AI credits or overwrite another
user's drawings); those are fixed and covered by a test against a real server.

Top five risks (before today's fixes):
1. **H-01** Anonymous users could call AI endpoints on the server's keys (`/api/brief/read`, `/api/brief/interview`, `/api/gemini/market-rates`) → credit abuse. *Fixed.*
2. **H-02** `/api/design/style` used `project_id` as a raw path with no ownership check → overwrite other users' elevation images / write files outside the project folder. *Fixed.*
3. **M-01** `/api/elevation` rendered any project without login or ownership check (IDOR). *Fixed.*
4. **M-05** Generated drawings under `/output/web_generated/<id>/` are served to anyone with the URL; ids are partly guessable. *Open — needs signed links.*
5. **M-06** CORS allows any origin (`*`) by default. *Mitigated by Bearer tokens (no cookies); set the real origin in production.*

---

## 2. Stack and endpoint inventory

| Layer | What |
|---|---|
| Backend | Python 3.10, standard-library `ThreadingHTTPServer` (`api_server.py`, `start_server`), no framework |
| Database | PostgreSQL on Supabase (Session pooler) via `store/db.py`; SQLite for local/dev; app's own `users` table (not Supabase Auth); RLS enabled on all tables |
| Auth | Email + password (PBKDF2-SHA256), random session token sent as `Authorization: Bearer`, stored hashed in `sessions` |
| AI | Google Gemini / Anthropic Claude through `generation/ai_provider.py` (now a key pool) |
| Frontend | React 19, Vite 8, TypeScript 7, Tailwind 4, three.js 0.172, `motion` 14, React Router 7 |
| Hosting | **unknown** (local only) |

Endpoints (from `api_server.py`, `_do_GET` / `_do_POST`; community and admin routes are in `store/community.py`
and `store/admin_api*.py` and all go through role checks):

| Method | Path | Access after fixes |
|---|---|---|
| GET | `/api/status`, `/api/templates`, `/api/explain_rule`, `/api/auth/me` | public (no private data) |
| GET | `/output/...` | public files, path-checked (`store/security.safe_output_path`) — see M-05 |
| GET | `/api/projects`, `/api/project`, `/api/project/versions`, `/api/design/plan-model`, `/api/design/plan-sheet`, `/api/projects/costs`, `/api/fronts` | login + ownership |
| GET | `/api/elevation` | login + ownership (**fixed**) |
| GET | `/api/generate_status` | job owner only |
| GET | `/api/export/status` | login, id cleaned (**fixed**) |
| POST | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | public, rate-limited |
| POST | `/api/generate`, `/api/generate_job`, `/api/rag/llm-generate`, `/api/regenerate`, `/api/refine`, `/api/design/update`, `/api/projects/save`, `/api/projects/delete` | login (+ ownership in the handler) |
| POST | `/api/design/style`, `/api/style/swap` | login + **owner** (**fixed**) |
| POST | `/api/design/front` | login + owner |
| POST | `/api/brief/read`, `/api/brief/interview`, `/api/gemini/market-rates`, `/api/script/run`, `/api/script/converse`, `/api/cost-estimation`, `/api/cost/estimate`, `/api/export/{dxf,svg,obj,pdf,png,blend}` | login (**fixed**) |
| POST | `/api/brief/check`, `/api/cost/quick`, `/api/prompt/improve`, `/api/plot/read-image` | login |
| POST | `/api/config/api-key` | admin, and loopback-only when auth is off |
| GET/POST | `/api/admin/*` | admin roles (`A._need`) |
| GET/POST | `/api/verification/*`, `/api/marketplace/*`, `/api/messages/*`, `/api/complaint*`, `/api/report*`, `/api/me/*`, `/api/reviews/*` | login; ownership checked per call |

No GraphQL, no API docs endpoint, no debug mode. `Server` header is `ArchiCraft` (no Python version).

---

## 3. Findings

| ID | Sev. | Category | File / endpoint | Risk | Status |
|---|---|---|---|---|---|
| H-01 | High | AuthZ / cost abuse | `api_server.py` `/api/brief/read`, `/api/brief/interview`, `/api/gemini/market-rates` | anonymous AI calls on the server's keys | **Confirmed → fixed, tested** |
| H-02 | High | Path traversal / IDOR | `api_server.py` `/api/design/style`, `/api/style/swap` | `project_id` joined into a path unchecked; no owner check → overwrite others' renders, write outside folder | **Confirmed → fixed, tested** |
| M-01 | Medium | IDOR | `api_server.py` GET `/api/elevation` | any project rendered without login; writes into its folder | **Confirmed → fixed, tested** |
| M-02 | Medium | DoS / abuse | `/api/script/*`, `/api/export/*`, `/api/cost-estimation`, `/api/cost/estimate` | anonymous CPU-heavy engine runs and file writes | **Confirmed → fixed, tested** |
| M-03 | Medium | Path probing | GET `/api/export/status` | `plan_id` unsanitised in `os.path.join` (file-existence probing) | **Confirmed → fixed** |
| M-04 | Medium | Missing headers | `store/security.py` | no CSP / HSTS | **Confirmed → CSP added; HSTS when `ARCHAI_HTTPS=1`** |
| M-05 | Medium | Data exposure | `/output/web_generated/<id>/*` | drawings readable by anyone with the URL; ids like `archi_25x45_modern_con_805257` (6 hex) | **Likely — open** |
| M-06 | Medium | CORS | `api_server.py:77` `ALLOWED_ORIGIN="*"` | any site may call the API with a stolen token | **Confirmed — warning added; set `ARCHAI_ALLOWED_ORIGIN`** |
| M-07 | Medium | Weak hashing cost | `store/accounts.py` PBKDF2 240 000 | below OWASP 2023 (600 000) | **Confirmed → fixed (rehash on login)** |
| M-08 | Medium | Supply chain | `requirements.txt` | 15 packages, all `>=` (none pinned) → unreviewed upgrades | **Confirmed — open** |
| L-01 | Low | User enumeration | `store/accounts.login` | unknown email returned faster (no hash) | **Confirmed → fixed** |
| L-02 | Low | User enumeration | `store/accounts.register` | "account already exists" | **Confirmed — accepted (usual UX trade-off), rate-limited** |
| L-03 | Low | Token storage | `frontend-v2/src/auth/authService.ts:105` | session token in `localStorage` (readable by XSS) | **Confirmed — accepted; no `dangerouslySetInnerHTML` with user data found** |
| L-04 | Low | Feature gap | `/forgot-password` page | no reset flow (page says so honestly) | **Confirmed — open (needs an email provider)** |
| L-05 | Low | Server | `ThreadingHTTPServer` | not a production web server | **Confirmed — put Caddy/nginx with TLS in front** |
| C-01 | Info | AI config | `.env` | 4 Gemini keys were named `api key 1…4` (invalid names, ignored) | **Fixed: `GEMINI_API_KEY_1…4`, key pool with fall-through** |
| C-02 | Info | AI config | `.env` `ANTHROPIC_API_KEY` | value starts `sk-ant-usr…`, not the API-key format `sk-ant-api03-…` | **Needs verification: run `python -m store.admin ai-keys`** |
| Q-01 | Medium | Feature not reachable | `frontend-v2` | 20 front styles × 5 variations existed in the backend but no UI used `/api/fronts` / `/api/design/front`; the old panel listed 4 styles whose ids don't exist | **Fixed: new picker in the workspace** |
| Q-02 | Medium | Performance | `public/gallery/*.png` | 20 PNGs, 6.3 MB | **Fixed: WebP, 1.5 MB** |
| Q-03 | Low | SEO | `public/` | no robots.txt; robots/sitemap/manifest returned the SPA page | **robots.txt added; sitemap needs your domain** |
| Q-04 | Low | Accessibility | landing page | inline links 19–20 px tall (< 24 px, WCAG 2.2 2.5.8) | **Confirmed — open** |
| Q-05 | Info | Cost | result vs. dashboard | three different totals for one house | **Fixed: one total everywhere** |

Checked and fine (no finding): password hashing salt/compare (`hmac.compare_digest`), session token entropy
(256 bit) and hashing, logout invalidation, suspended accounts, login/register rate limits, `/output/` path
traversal and private files, verification uploads (type by magic bytes, 5 MB, 6 files), plot-image upload, message
privacy (third party gets 404), reviews require a reply, admin role checks, generic 5xx errors with an error id,
no secrets in tracked files (`.env` never committed; `data/db/archicraft.sqlite` holds only rules and costs).

---

## 4. Fixes (code)

**H-01, M-02** — one login gate for every endpoint that spends AI credits, runs the engine or writes files
(`api_server.py`, `_do_POST`):
```python
if path in ("/api/generate_job", "/api/generate", ..., "/api/projects/delete",
            "/api/brief/read", "/api/brief/interview", "/api/gemini/market-rates",
            "/api/script/run", "/api/script/converse", "/api/cost-estimation", "/api/cost/estimate",
            "/api/export/dxf", "/api/export/svg", "/api/export/obj", "/api/export/pdf",
            "/api/export/png", "/api/export/blend") and not self._require_user():
    return
```

**H-02** — style swap: owner only, cleaned id:
```python
project_id = str(payload.get("project_id") or payload.get("plan_id") or "")
if not project_id:
    return 400 "project_id is required."
_found_style = self._design_dir_or_deny(project_id, write=True)   # owner only; id cleaned
if not _found_style:
    return
project_id = _found_style[0]
```

**M-01** — `/api/elevation`: `self._require_user()` then `self._design_dir_or_deny(pid)`.

**M-03** — `/api/export/status`: `plan_id = "".join(c for c in plan_id if c.isalnum() or c in "-_")` + login.

**M-04** — `store/security.py`: `Content-Security-Policy: frame-ancestors 'none'; object-src 'none'; base-uri 'self'`;
`transport_headers()` adds `Strict-Transport-Security: max-age=31536000; includeSubDomains` when `ARCHAI_HTTPS=1`.

**M-07, L-01** — `store/accounts.py`: `PBKDF2_ITERATIONS = 600_000`; `_needs_rehash()` upgrades a stored hash at
the next successful login; an unknown email runs `_check_password` against a dummy hash so both paths take the
same time.

**M-06** — startup warning when `ARCHAI_ALLOWED_ORIGIN` is `*` with auth on. In production set e.g.
`ARCHAI_ALLOWED_ORIGIN=https://your-domain`.

**C-01** — `generation/ai_provider.py`: `gemini_keys()` / `claude_keys()` read `GEMINI_API_KEY`,
`GEMINI_API_KEY_1…9`, `GOOGLE_API_KEY…`, `ANTHROPIC_API_KEY…`, `ARCHAI_AI_KEYS`; `PoolClient` retries the same call
with the next key when one is invalid (rested 6 h) or out of quota (rested 10 min); request errors are not retried.
Keys are masked in every message (`Gemini AQ.Ab…wXyZ`). Admin → AI → Test now tests each key.
`python -m store.admin ai-keys` tests every key from the command line.

**Q-01** — `frontend-v2/src/features/workspace/ElevationWorkspacePanel.tsx` rewritten: family tabs (Modern, Spanish,
Classical, Traditional), 20 style thumbnails drawn on the user's house, 5 variations per style, gate and colour
swatches, "Apply this front" → new version (elevation, 3D and cost together). `apiService.getFronts / applyFront`.

**M-05 (open)** — recommended: serve `/output/web_generated/<id>/…` only with a short-lived signed query
(`?exp=…&sig=HMAC(id|exp)`) issued by `/api/project`, or require the Bearer token for that path.

**M-08 (open)** — pin versions: `pip freeze > requirements.lock`, install from it, and run `pip-audit` /
`npm audit` before each release.

---

## 5. Plan

**Immediate (today)**
- Restart the backend. Run `python -m store.admin ai-keys`; delete or replace any key it reports as not working.
- Set `ARCHAI_ALLOWED_ORIGIN` to your frontend's address when you deploy.

**This week**
- M-05 signed output links. M-08 pin dependencies + `pip-audit` + `npm audit`.
- Q-04 tap-target sizes; password-reset by email (L-04) once an email provider is chosen.
- Run the signed-in UI walkthrough (all roles) — not done here, needs a test login.

**Later**
- Production server: Caddy/nginx with TLS, `ARCHAI_HTTPS=1`, gzip/brotli, long cache for `/assets` and `/gallery`.
- Sitemap with the real domain; automated backups of the Supabase database (enable PITR or daily dumps).

---

## 6. QA checklist

| # | Feature / fix | Steps | Expected |
|---|---|---|---|
| 1 | AI keys | `python -m store.admin ai-keys` | each key listed masked with OK or the reason; a bad key is skipped automatically during generation |
| 2 | Anonymous gate | signed out: `POST /api/brief/read` | 401 "Please log in to continue." (`tests/test_endpoint_auth_gate.py`) |
| 3 | Style swap ownership | user B calls `/api/design/style` with user A's project id | 404 Project not found |
| 4 | Elevation IDOR | signed out `GET /api/elevation?project_id=…` | 401 |
| 5 | Headers | any response | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Content-Security-Policy`, `Referrer-Policy`; HSTS when `ARCHAI_HTTPS=1` |
| 6 | Password upgrade | log in with an old account | succeeds; its stored hash now shows 600000 |
| 7 | Front styles | Workspace → Front Elevation → pick Spanish → a variation → Apply | thumbnails appear (first time ~20 s), new version created, elevation + 3D + cost change together |
| 8 | Choice loop | Test 1 brief with guest washroom → click "No separate guest powder room" | a design is produced (not the same question) |
| 9 | 3D porch | open 3D of a house with a porch | driveway ramps from the gate up to the porch; porch below house floor; cars on the porch |
| 10 | One cost | compare Dashboard card, My Projects, result page, workspace cost tab | same total everywhere |
| 11 | Requirements report | Test 3 brief | "prayer room on ground floor", "kitchen on first floor", "outside staircase" shown as not met |
| 12 | Gallery | home page | gallery images load as `.webp` |
| 13 | Messages | homeowner → architect → reply | unread badges, one notice per burst, third party can't read |
| 14 | Verification | admin approves with checklist + date | badge live; missing ticks give a clear 409 |

Not checked here (list for you): live AI output quality (keys blocked from this machine), signed-in UI of every
role in the browser, production hosting/TLS, Supabase backups, `npm audit` / `pip-audit` results.
