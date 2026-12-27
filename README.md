<div align="center">

<img src="frontend-v2/public/icon-192.png" alt="ArchiCraft AI logo" width="84" height="84" />

# ArchiCraft AI

**House design for Pakistani plots: floor plans checked against the bylaws, a front elevation, a 3D house, a CAD file and a PKR bill of quantities, from one brief.**

[**archicraft.site**](https://archicraft.site) · [How it works](#how-it-works) · [Run it locally](#run-it-locally) · [Deploy](#deploy) · [Security](#security)

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](deploy/Dockerfile.api)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](frontend-v2/package.json)
[![Three.js](https://img.shields.io/badge/Three.js-0.172-000000?style=flat-square&logo=threedotjs&logoColor=white)](frontend-v2/package.json)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=flat-square&logo=postgresql&logoColor=white)](deploy/DEPLOY.md)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)](deploy/docker-compose.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-97CA00?style=flat-square)](LICENSE)

<img src="docs/images/landing.webp" alt="The ArchiCraft landing page with a 10 marla house in 3D" width="92%" />

</div>

## What you get

| | |
|---|---|
| **An architect's interview** | One question at a time, each worked out from the last answer. It counts the bedrooms your family needs, asks for the real shape of an uneven plot, and tries the plan on your plot before it writes the brief. If something will not fit, you choose what gives. English or Roman Urdu. |
| **Layouts to choose from** | Ask for a new layout and get three checked plans of different shapes: rooms round a lounge, a bedroom wing along a gallery, a front or rear courtyard. What you pick becomes the next version. Two clients with the same brief get two different houses. |
| **Slanted and round walls** | An angled entrance, half-octagon front rooms and cut lounge corners, each with its own window or door, checked like every other wall and drawn the same in the plan, DXF, elevation and 3D. |
| **Bylaw checks with the clause** | Setbacks, coverage and storeys for LDA, CDA, DHA, RDA and Bahria, each with its document, clause and page. |
| **Front elevation** | A square-on view of the 3D model with real materials and shadows, level marks and dimensions. |
| **3D house** | Orbit it, open the floors, walk inside, change the time of day or the car's colour, save a picture or a GLB. |
| **CAD file** | DXF with A2 sheets: plans, roof, front and street elevation, door and window schedule, real dimension objects. |
| **PKR estimate, two ways** | What named builders print on their own websites and what verified contractors list here, beside a bill of quantities measured from the plan. Each rate has its date and link. |
| **People to build it** | Portals for architects, contractors and administrators, with jobs, bids, reviews and messages. |

<table>
  <tr>
    <td width="50%"><img src="docs/images/interview.webp" alt="The interview asks about a ground-floor bedroom because the client's mother will live there" /><br /><sub>The interview follows what the client says</sub></td>
    <td width="50%"><img src="docs/images/layouts.webp" alt="Checked layouts side by side with their real plans" /><br /><sub>Real plans to choose from, not names</sub></td>
  </tr>
  <tr>
    <td><img src="frontend-v2/public/gallery/7m/elevation.webp" alt="Front elevation of a 7 marla Spanish villa" /><br /><sub>Front elevation, 7 marla Spanish villa</sub></td>
    <td><img src="docs/images/result.webp" alt="The finished design page with the 3D house" /><br /><sub>The finished design</sub></td>
  </tr>
</table>

## How it works

```mermaid
flowchart LR
    A["Interview, form<br/>or free text"] --> B["Brief reader"]
    B --> C["Client approves<br/>the brief"]
    C --> D["Bylaw envelope<br/>from the rules table"]
    D --> E["Layout solver"]
    E --> F{"Hard validator"}
    F -- fails --> E
    F -- passes --> G["Best plan, or three<br/>to choose from"]
    G --> H["One 3D model"]
    H --> I["Plans, elevation, 3D,<br/>DXF, quantities, cost"]
```

Three rules hold the system together:

1. **The language model never draws.** It reads text and may word a question. Coordinates, sizes and legal limits come from the deterministic engine and the rules table. A model answer that contains a figure nobody gave is thrown away.
2. **One model, every drawing.** The plan, the elevation, the 3D house, the CAD file and the quantities are read from the same solids, so they cannot disagree.
3. **No invented rules.** Every number in [`data/rules/rules_table.csv`](data/rules/rules_table.csv) carries its source. What could not be verified is marked so and shown as unverified.

Without a Gemini key the whole design path still works, interview included.

```mermaid
flowchart TD
    Browser["Browser: React, Three.js"] -->|HTTPS| Caddy["Caddy: TLS, security headers, static site"]
    Caddy -->|/api, /output| API["Python API, unprivileged container"]
    API --> DB[("PostgreSQL on Neon")]
    API --> Engine["Solver, validator, renderers"]
    API -.->|optional| Gemini["Gemini"]
    API --> Vol[("Volumes: designs, instance")]
```

## Project layout

```text
api_server.py       HTTP API and job queue
generation/         the design engine
  architect_interview.py   the interview
  program_solver.py        rooms to plan
  plan_geometry_engine.py  the validator
  variety.py               different layouts, and building the one that was picked
  massing_render.py        the solids every drawing is made from
  roof_extras.py           tank, spiral stair, terrace roofs, roof doors
  render3d.py              3D pictures
  elevation_photo.py       front elevation sheet
  dxf_export.py            CAD file and sheets
store/              accounts, sessions, security, projects, jobs, marketplace
frontend-v2/        the website (React, TypeScript, Vite, Tailwind, Three.js)
data/               rules, regulations, costs, reference plans
deploy/             Docker, Caddy, server guide, update script
tests/              backend tests
docs/               decisions and reports
frontend/           the earlier dashboard, kept as it was
```

## Run it locally

You need Python 3.12 or newer, Node.js 22 or newer, and Git.

```bash
git clone https://github.com/saadali13/AI-Driven-Building-Architectural-Design-System.git
cd AI-Driven-Building-Architectural-Design-System
cp .env.example .env          # works as it is: SQLite, no AI key needed
python -m pip install -r requirements.txt
python api_server.py --port 8000
```

In a second terminal:

```bash
cd frontend-v2
npm ci
npm run dev                   # open the address it prints
```

If your browser address is not `http://localhost:5174`, put it in `ARCHAI_ALLOWED_ORIGIN` in `.env`.

### Tests

Stop the API first, so the SQLite files are not locked.

```bash
ARCHAI_USE_SQLITE=1 ARCHAI_LLM_OFF=1 python -m pytest tests -q -k "not live"
cd frontend-v2 && npx tsc -p tsconfig.app.json --noEmit && npx vitest run
```

PowerShell: `$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest tests -q -k "not live"`

## Deploy

Production is one Ubuntu server with Docker Compose. Caddy gets the certificate and serves the website; the API runs beside it and is not reachable from outside. [`deploy/DEPLOY.md`](deploy/DEPLOY.md) has every step, from a new server to a running site.

To update a running site, on the server and in the project folder:

```bash
bash deploy/update.sh
```

It builds first and restarts after. If the new version does not answer, it starts the previous one again.

- `.env` is written on the server and never committed.
- `data/rag_index/` is not in Git: the server image builds it with `python scripts/build_rag.py`.
- Designs live in Docker volumes. Never run `docker compose down -v`.

<details>
<summary><b>All settings</b></summary>

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | Prod | PostgreSQL (Neon) connection string |
| `ARCHAI_USE_SQLITE` | Local | Set `1` to store accounts/projects in local SQLite |
| `ARCHAI_INSTANCE_DIR` | No | Override directory for local SQLite instance data |
| `ARCHAI_OUTPUT_DIR` | No | Override directory for generated outputs |
| `GEMINI_API_KEY` | Yes (AI) | Primary Google Gemini API key (`GEMINI_API_KEY_1`..`_9` supported for key pool) |
| `GOOGLE_API_KEY` | No | Alternative Gemini key name read by `generation/ai_provider.py` |
| `ANTHROPIC_API_KEY` | No | Optional Claude API key when using `ARCHAI_AI_PROVIDER=claude` |
| `ARCHAI_AI_PROVIDER` | No | `auto` (default), `gemini`, or `claude` |
| `ARCHAI_AI_KEYS` | No | Comma-separated extra AI keys merged into the pool |
| `ARCHAI_LLM_OFF` | No | Set `1` to disable LLM calls during offline dev/testing |
| `ARCHAI_AI_OFFLINE` | No | Admin offline mode flag for AI routes |
| `GEMINI_REQUIREMENT_MODELS` / `GEMINI_SCRIPT_MODELS` | No | Override Gemini model lists |
| `ANTHROPIC_FAST_MODEL` / `ANTHROPIC_STRONG_MODEL` | No | Override Claude model names |
| `ARCHAI_IMAGE_MODEL` / `ARCHAI_INTENT_MODEL` | No | Override image generation / layout intent models |
| `ARCHAI_HOST` | No | Bind host (Docker sets `0.0.0.0`) |
| `ARCHAI_ALLOWED_ORIGIN` | Prod | Comma-separated allowed browser origins (set by Compose from `SITE_DOMAIN`) |
| `ARCHAI_PUBLIC_URL` | Prod | Public base URL for OAuth callbacks, emails, and webhooks (set by Compose) |
| `ARCHAI_TRUST_PROXY` | Prod | Set `1` behind Caddy/reverse proxy to read `X-Forwarded-For` |
| `ARCHAI_HTTPS` | Prod | Set `1` behind HTTPS terminator |
| `ARCHAI_REQUIRE_AUTH` | Prod | Require authentication on protected API routes (`1` in Compose) |
| `ARCHAI_COOKIE_SECURE` | Prod | Mark auth/CSRF cookies `Secure` (default `1`) |
| `ARCHAI_ADMIN_2FA` | No | Require TOTP 2FA for admin API access (default `1`) |
| `ARCHAI_CSP_EXTRA` | No | Extra Content-Security-Policy sources (e.g. payment gateway) |
| `ARCHAI_HIBP` | No | Set `1` to enable k-anonymity breached-password checks (default `0`) |
| `ARCHAI_LOGIN_IP_LIMIT` | No | Failed login limit per IP / 15 min (default `5`) |
| `ARCHAI_REGISTER_IP_LIMIT` | No | Registrations per IP / hour (default `10`) |
| `ARCHAI_API_IP_LIMIT` | No | `/api/` requests per IP / min (default `600`) |
| `ARCHAI_HEAVY_LIMIT` | No | Heavy generate/AI/export POSTs per 10 min (default `60`) |
| `ARCHAI_MAX_BODY_BYTES` | No | Maximum HTTP request body size |
| `ARCHAI_SOLVER_WORKERS` / `ARCHAI_DESIGN_WORKERS` | No | Worker concurrency (set `1` on smaller 2-core VMs) |
| `ARCHAI_PHOTOREAL_DAILY` | No | Daily photorealistic generation limit per user (default `10`) |
| `ARCHAI_SMTP_HOST`, `ARCHAI_SMTP_PORT`, `ARCHAI_SMTP_USER`, `ARCHAI_SMTP_PASSWORD`, `ARCHAI_SMTP_FROM` | No | SMTP settings for all emails: password reset, messages, quotations, receipts. Run `python scripts/setup_email.py` to fill and test them |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | No | Google OAuth sign-in |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | No | GitHub OAuth sign-in |
| `FACEBOOK_APP_ID` / `FACEBOOK_APP_SECRET` | No | Facebook OAuth sign-in |
| `ARCHAI_TURNSTILE_SITE_KEY` / `ARCHAI_TURNSTILE_SECRET` | No | Cloudflare Turnstile bot protection on sign-up |
| `ARCHAI_BILLING_ENABLED` / `VITE_BILLING_ENABLED` | No | Toggle plans/billing (`0` off by default) |
| `SAFEPAY_API_KEY`, `SAFEPAY_SECRET_KEY`, `SAFEPAY_WEBHOOK_SECRET`, `SAFEPAY_BASE_URL`, `SAFEPAY_CHECKOUT_URL` | No | Safepay payment integration (when billing is enabled) |
| `ARCHAI_FILE_DB_CAP_MB`, `ARCHAI_FILE_DB_MAX_MB`, `ARCHAI_DRAWINGS_IN_DB`, `ARCHAI_FILES_IN_DB` | No | Control file backup/storage in PostgreSQL |
| `ARCHAI_VECTOR_INDEX` | No | Path override for RAG vector index |

</details>

## Security

- **Sessions** are `HttpOnly`, `Secure`, `SameSite=Lax` cookies. Every change also needs a CSRF token and an allowed origin.
- **Passwords** are stored with PBKDF2-SHA256 at 600,000 rounds. Reset links work once, for 30 minutes, and sign out every other device.
- **Administrators** need a second factor (TOTP).
- **Limits** per address and per account cover sign-in, sign-up, reset emails, the API as a whole and the heavy design calls.
- **The browser** runs only this site's own scripts: a strict Content-Security-Policy, HSTS and no framing, on the pages ([`deploy/Caddyfile`](deploy/Caddyfile)) and on the API ([`store/websec.py`](store/websec.py)).
- **The containers** have no spare Linux capabilities and cannot gain privileges. The API runs as an ordinary user.
- **Files** of a design are served only to its owner and to people it was shared with.

Found a weakness? Please report it privately through [GitHub security advisories](https://github.com/saadali13/AI-Driven-Building-Architectural-Design-System/security/advisories/new), not in a public issue.

## Data

The rules the design engine uses are in `data/rules/rules_table.csv`: **1,031 rows for 15 authorities**. 389 are `verified_quote` (the quote was found in the document's text) and 240 are `official_page_read` (the table was read on the page of the PDF on the authority's own website). The rest are marked for checking or kept for reference only.

| City | Authorities |
|---|---|
| Lahore | LDA, DHA Lahore |
| Islamabad and Rawalpindi | CDA, RDA, DHA, Bahria Town |
| Karachi | SBCA (KDA areas), DHA Karachi |
| Faisalabad, Multan, Gujranwala | FDA, DHA Multan, DHA Gujranwala |
| Peshawar | PDA, DHA Peshawar |
| Quetta | Balochistan Rules 2022 (QDA areas), DHA Quetta |

After changing `data/rules/` or `data/d2_regulations/`, rebuild the rules search with `python scripts/build_rag.py` and check it with `python scripts/eval_rules_search.py`: it asks about every authority and plot size and compares the answer with the rule the engine uses. All the rules in one readable list: [`docs/BUILDING_RULES_PAKISTAN.md`](docs/BUILDING_RULES_PAKISTAN.md).

Reference data in `data/db/archicraft.sqlite`, the older search copy (read-only verified counts):

- **604 bylaw rules** (`rules` table), including **202** with `verified_quote` status (`7` `verified_quote_ocr_needs_human_check`, `5` `verified_quote_unofficial_copy`, `52` `read_from_page_image_needs_check`, `257` `secondary_copy_image_read_needs_check`, `81` `reference_only_superseded`).
- **Authorities covered:**
  - **CDA** (Islamabad) — `345` rules
  - **LDA** (Lahore) — `83` rules
  - **Bahria Town Rawalpindi/Islamabad** (`BAHRIA_RWP_ISB`) — `57` rules
  - **DHA Lahore** (`DHA_LAHORE`) — `52` rules
  - **DHA Islamabad–Rawalpindi** (`DHA_ISB_RWP`) — `37` rules
  - **RDA** (Rawalpindi) — `30` rules
- **Additional reference tables:** `1,502` regulation clauses, `1,423` code clauses, `1,397` indexed source documents (`source_docs_fts`), `378` seismic zone rows, `82` cost items, `64` quantity factors, `45` reference plans, `38` CAD plans, `25` BOQ materials, and `18` facade definitions.

## Before you build

ArchiCraft prepares the design set. A PCATP-registered architect and a structural engineer must check it, add the structural design and stamp it for your authority before submission or construction. Estimates are not quotations.

## Team

Saad Ali Qureshi (BSE223018), Osama Ishaq (BSE231002) and Muhammad Fraz Asif (BSE231053), supervised by Dr. Aamer Nadeem at the Capital University of Science and Technology, Islamabad.

## License

[MIT](LICENSE). The car models in `frontend-v2/public/models/cars` come from third parties; see the [note there](frontend-v2/public/models/cars/README.md).
