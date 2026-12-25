<div align="center">

# ArchiCraft AI

**AI-assisted residential architectural design, bylaw checking, 3D visualization, and cost estimation for Pakistani plots.**

[![Live Demo](https://img.shields.io/badge/Live_Demo-archicraft.site-0f766e?style=for-the-badge)](https://archicraft.site)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](deploy/Dockerfile.api)
[![React](https://img.shields.io/badge/React-19.3-61DAFB?style=flat-square&logo=react&logoColor=black)](frontend-v2/package.json)
[![TypeScript](https://img.shields.io/badge/TypeScript-7.0-3178C6?style=flat-square&logo=typescript&logoColor=white)](frontend-v2/package.json)
[![Vite](https://img.shields.io/badge/Vite-8.3-646CFF?style=flat-square&logo=vite&logoColor=white)](frontend-v2/package.json)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=flat-square&logo=postgresql&logoColor=white)](deploy/DEPLOY.md)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)](deploy/docker-compose.yml)
[![Azure](https://img.shields.io/badge/Hosted_on-Azure_VM-0078D4?style=flat-square&logo=microsoftazure&logoColor=white)](deploy/DEPLOY.md)

<br />

<img src="frontend-v2/public/gallery/10m/photo_3d.webp" alt="ArchiCraft AI — 10 Marla Modern Box-Frame house visualization" width="88%" />

<sub>10 Marla (35' × 65') · Modern Box-Frame · DHA Islamabad · 2 storey · 4 bed</sub>

</div>

<br />

<table>
  <tr>
    <td align="center" width="33%">
      <img src="frontend-v2/public/gallery/5m/photo_3d.webp" alt="5 Marla Modern Minimal White" width="100%" /><br />
      <strong>5 Marla (25' × 45')</strong><br />
      <sub>Modern Minimal White · CDA Islamabad</sub>
    </td>
    <td align="center" width="33%">
      <img src="frontend-v2/public/gallery/7m/photo_3d.webp" alt="7 Marla Spanish Revival Villa" width="100%" /><br />
      <strong>7 Marla (30' × 55')</strong><br />
      <sub>Spanish Revival Villa · LDA Lahore</sub>
    </td>
    <td align="center" width="33%">
      <img src="frontend-v2/public/gallery/1k/photo_3d.webp" alt="1 Kanal Classical Pakistani" width="100%" /><br />
      <strong>1 Kanal (50' × 90')</strong><br />
      <sub>Classical Pakistani · CDA Islamabad</sub>
    </td>
  </tr>
</table>

## Table of Contents

- [About](#about)
- [Features by Role](#features-by-role)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Configuration](#configuration)
- [Deployment](#deployment)
- [Security](#security)
- [Data and Knowledge Base](#data-and-knowledge-base)
- [Roadmap](#roadmap)
- [Team and Supervisor](#team-and-supervisor)
- [License](#license)

## About

Designing a house in Pakistan requires juggling non-uniform plot sizes (from 3 Marla to 2 Kanal and custom or corner plots), differing authority bylaws across cities and housing societies, mandatory setbacks, and multi-storey spatial constraints. ArchiCraft AI turns a plain-English brief or guided form into validated residential floor plans, front elevations, interactive 3D models, bills of quantities (BOQ), and CAD-ready exports. It combines deterministic geometric solving with hybrid retrieval over local bylaw and cost data, plus optional LLM assistance for brief parsing, layout intent, and photorealistic visualization. Beyond generation, it provides dedicated workspaces for homeowners, architects, contractors, and administrators.

## Features by Role

Based on the routes implemented in [`frontend-v2/src/App.tsx`](frontend-v2/src/App.tsx):

- **Homeowner**
  - Guided and prompt-based design creation (`new-design`), layout variant selection, and brief review gate
  - Full-screen Design Workspace with 2D floor plan viewer, front elevation panel, interactive Three.js 3D viewer, and assistant tab
  - Saved designs, design history, templates, and project management
  - Cost estimation, budget planner, construction tracker, and document vault
  - Shared projects, marketplace browsing (architects & contractors), jobs posting, messaging, notifications, and complaints
- **Architect**
  - Dashboard, find-work feed, my bids, proposals/quotations, earnings, and portfolio
  - Client list, design reviews, and consultations
  - Shared 2D CAD viewer, 3D viewer, and front elevation viewer
  - Validation reports, regulations browser, technical documents, verification, and marketplace listings
- **Contractor**
  - Dashboard, assigned projects, drawings viewer, progress tracking, and site reports
  - BOQ viewer, materials, labour, contractor prices, budget, and quotations
  - Team and equipment management, find-work feed, bids, portfolio, earnings, verification, and messaging
- **Administrator**
  - Dashboard, analytics, reports, audit logs, system status, and admin guide
  - User and role management, projects overview, templates, datasets, regulations, and cost tables
  - AI provider configuration/monitoring (`admin/ai`)
  - Architect and contractor verification queues, marketplace oversight, moderation, and complaints

## How It Works

```mermaid
flowchart LR
    A["Prompt or\nGuided Form"] --> B["Brief Parser &\nReview Gate"]
    B --> C["Site Planner &\nBylaw Envelope"]
    C --> D["Hybrid RAG\nRetrieval"]
    D --> E["Layout Solver &\nVariant Generator"]
    E --> F["Validation &\nCompliance Check"]
    F --> G["Furnishing &\nAnnotation"]
    G --> H["2D Plans, Elevation,\n3D Model, BOQ & Exports"]
```

- Supports offline deterministic generation (`ARCHAI_LLM_OFF=1`) as well as LLM-assisted brief reading and visualization.
- Hybrid retrieval combines BM25, SQLite FTS, and optional vector embeddings (`data/rag_index/`).
- Exports include DXF, SVG, PNG sheets, PDF drawing sets, and 3D model files (GLB / OBJ / BLEND where enabled).

## Architecture

```mermaid
flowchart TD
    Browser["Browser\n(React 19 + Vite + Three.js)"] -->|HTTPS 443| Caddy["Caddy 2 Reverse Proxy\n(Automatic TLS + Static /srv/www)"]
    Caddy -->|/api/*, /output/*, /export*| API["Python API Server\n(api_server.py :8000)"]
    API --> DB["Neon PostgreSQL\n(or local SQLite)"]
    API --> RAG["Local Knowledge Base\n(data/db/archicraft.sqlite +\ndata/rag_index/)"]
    API --> AI["AI Providers\n(Gemini Key Pool / optional Claude)"]
    API --> Disk["Docker Volumes\n(archi_output, archi_instance)"]
```

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Frontend** | React 19.3, TypeScript 7.0, Vite 8.3, Tailwind CSS 4.3 | Studio SPA, role portals, responsive UI |
| **3D & Visualization** | Three.js 0.172, `@react-three/fiber`, Recharts 3.11 | Interactive 3D house viewer, walkthrough, hero scene, charts |
| **UI & Forms** | Radix UI, Lucide icons, React Hook Form, Zod, TanStack Table, Sonner | Accessible components, validation, tables, toasts |
| **Backend API** | Python 3.12 (`http.server` in `api_server.py`), Pydantic 2.5+ | REST endpoints, job queue, auth, exports |
| **Geometry & CAD** | Shapely, ezdxf, Matplotlib (Agg), NetworkX, NumPy, Pillow | Spatial solver, setbacks, 2D rendering, DXF/PDF generation |
| **RAG & Embeddings** | SQLite FTS5, BM25 (`bm25_v2.json`), FastEmbed (`>=0.4`) | Hybrid retrieval over bylaws, rules, costs, and reference plans |
| **AI Providers** | `google-genai` (Gemini key pool) and optional Anthropic Claude router | Brief parsing, layout intent, optional photorealistic views |
| **Database** | PostgreSQL (Neon, via `psycopg[binary]`) / SQLite (local dev & tests) | Accounts, projects, sessions, files backup, audit logs |
| **Deployment** | Docker Compose, `caddy:2`, Azure VM (Ubuntu 24.04) | Containerized API, static frontend, automatic HTTPS |
| **Testing** | pytest (Python), Vitest + Testing Library (frontend), oxlint | Unit, integration, solver, and UI tests |

## Project Structure

```text
.
├── api_server.py          # Main Python HTTP server, API routes, and static serving
├── adapter/               # Reserved pipeline adapter directory (.gitkeep)
├── cad/                   # Reserved CAD module directory (.gitkeep)
├── config/                # Backend configuration modules
├── data/                  # SQLite reference DB (data/db/archicraft.sqlite) & RAG index (untracked)
├── dataset/               # Reserved dataset directory (.gitkeep)
├── deploy/                # Dockerfile.api, docker-compose.yml, Caddyfile, DEPLOY.md
├── docs/                  # Project documentation and handoff reports
├── frontend/              # Secondary legacy management dashboard (preserved)
├── frontend-v2/           # Primary ArchiCraft AI Studio frontend (React + Vite + Three.js)
├── generation/            # Layout solver, bylaw engine, RAG retrieval, elevation & 3D engines
├── knowledge/             # Domain knowledge assets
├── layout_engine/         # Reserved layout engine directory (.gitkeep)
├── pipeline/              # Reserved pipeline directory (.gitkeep)
├── requirements.txt       # Full local Python dependencies (incl. pytest, OCR, OR-Tools)
├── retrieval/             # Reserved retrieval directory (.gitkeep)
├── scripts/               # Utility, verification, profiling, and secret-scan scripts
├── store/                 # Auth, security, DB access, jobs, marketplace, payments, release 2
├── tests/                 # Backend pytest test suite
├── three_d/               # Reserved 3D directory (.gitkeep)
└── LICENSE                # MIT License
```

## Getting Started

### Prerequisites

- Python `3.12+` (local dev also tested on `3.14`)
- Node.js `22+` and `npm`
- Git

### 1. Clone and Configure

```bash
git clone https://github.com/saadali13/AI-Driven-Building-Architectural-Design-System.git
cd AI-Driven-Building-Architectural-Design-System
cp .env.example .env
```

For local offline development without PostgreSQL or Gemini credits, set:

```env
ARCHAI_USE_SQLITE=1
ARCHAI_LLM_OFF=1
```

### 2. Run the Backend

```bash
python -m pip install -r requirements.txt
python api_server.py --port 8000
```

The API listens on `http://127.0.0.1:8000`.

### 3. Run the Frontend

```bash
cd frontend-v2
npm ci
npm run dev
```

Open the URL printed by Vite (default dev server origin configured in backend CORS is `http://localhost:5174` or `http://127.0.0.1:5174`; set `ARCHAI_ALLOWED_ORIGIN` in `.env` if your Vite port differs).

### 4. Run Tests

Stop the running API server before running backend tests so SQLite files are not locked.

```bash
# Backend (offline, SQLite only — no Gemini credits, no live Postgres)
ARCHAI_USE_SQLITE=1 ARCHAI_LLM_OFF=1 python -m pytest tests -q -k "not live"

# Frontend
cd frontend-v2
npm test -- --pool=threads
```

On Windows PowerShell:

```powershell
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest tests -q -k "not live"
```

## Configuration

See [`.env.example`](.env.example) for a complete template with comments. Never commit real values.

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
| `ARCHAI_SMTP_HOST`, `ARCHAI_SMTP_PORT`, `ARCHAI_SMTP_USER`, `ARCHAI_SMTP_PASSWORD`, `ARCHAI_SMTP_FROM` | No | SMTP settings for verification, welcome, and password-reset emails |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | No | Google OAuth sign-in |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | No | GitHub OAuth sign-in |
| `FACEBOOK_APP_ID` / `FACEBOOK_APP_SECRET` | No | Facebook OAuth sign-in |
| `ARCHAI_TURNSTILE_SITE_KEY` / `ARCHAI_TURNSTILE_SECRET` | No | Cloudflare Turnstile bot protection on sign-up |
| `ARCHAI_BILLING_ENABLED` / `VITE_BILLING_ENABLED` | No | Toggle plans/billing (`0` off by default) |
| `SAFEPAY_API_KEY`, `SAFEPAY_SECRET_KEY`, `SAFEPAY_WEBHOOK_SECRET`, `SAFEPAY_BASE_URL`, `SAFEPAY_CHECKOUT_URL` | No | Safepay payment integration (when billing is enabled) |
| `ARCHAI_FILE_DB_CAP_MB`, `ARCHAI_FILE_DB_MAX_MB`, `ARCHAI_DRAWINGS_IN_DB`, `ARCHAI_FILES_IN_DB` | No | Control file backup/storage in PostgreSQL |
| `ARCHAI_VECTOR_INDEX` | No | Path override for RAG vector index |

## Deployment

Production runs on an **Azure VM (Ubuntu 24.04)** using **Docker Compose** and **Caddy 2** with automatic HTTPS on **`archicraft.site`**. See [`deploy/DEPLOY.md`](deploy/DEPLOY.md) for the full step-by-step guide.

Quick overview on the server:

```bash
git clone https://github.com/saadali13/AI-Driven-Building-Architectural-Design-System.git archicraft-app
cd archicraft-app
# Create .env manually on the server (chmod 600 .env) and deploy/.env.site (SITE_DOMAIN=archicraft.site)
# Copy data/rag_index/ (bm25_v2.json, corpus.jsonl) onto the server separately — it is git-ignored.
docker run --rm -v "$PWD/frontend-v2":/w -w /w node:22 sh -c "npm ci && npm run build"
docker compose --env-file deploy/.env.site -f deploy/docker-compose.yml up -d --build
```

- **Important:** `data/rag_index/` is excluded from Git and must be copied to the server separately (e.g. via `scp`).
- **Important:** Create `.env` directly on the server — never commit it to Git.
- Generated files and local instance state persist in Docker volumes `archi_output` and `archi_instance` (avoid `docker compose down -v`).

## Security

Implemented controls verified in [`store/websec.py`](store/websec.py), [`store/security.py`](store/security.py), and [`generation/ai_provider.py`](generation/ai_provider.py):

- **Session & CSRF protection:** Sessions are stored in an `HttpOnly` cookie (`archai_session`), paired with a double-submit `archai_csrf` cookie echoed in `X-CSRF-Token` for state-changing requests.
- **Secure cookies by default:** `ARCHAI_COOKIE_SECURE=1` marks auth and CSRF cookies `Secure` behind HTTPS.
- **Strict Origin & CORS enforcement:** Cross-site browser requests are rejected; wildcard `*` is never honoured for `Access-Control-Allow-Origin`.
- **Security headers & CSP:** Applied on every response, with optional `ARCHAI_CSP_EXTRA` for external gateways.
- **Admin 2FA:** RFC 6238 TOTP two-factor authentication is implemented with stdlib only and required for admin API routes by default (`ARCHAI_ADMIN_2FA=1`).
- **Rate limiting:** Per-IP and per-account sliding-window limits cover logins (`5/15m`), registrations (`10/h`), MFA attempts (`10/15m`), password resets (`3/h` per account, `10/h` per IP), general `/api/` traffic (`600/min`), and heavy generation/AI/export endpoints (`60/10m`).
- **Optional hardening:** Breached-password checks via k-anonymity (`ARCHAI_HIBP=1`) and Cloudflare Turnstile on sign-up.
- **Secret hygiene:** `.env*`, keys, and `data/rag_index/` are git-ignored; a pre-commit secret scan hook exists in `.githooks/`; API keys are rotated across the pool and masked in logs (`generation/ai_provider.py`).

## Data and Knowledge Base

Reference data in `data/db/archicraft.sqlite` (read-only verified counts):

- **604 bylaw rules** (`rules` table), including **202** with `verified_quote` status (`7` `verified_quote_ocr_needs_human_check`, `5` `verified_quote_unofficial_copy`, `52` `read_from_page_image_needs_check`, `257` `secondary_copy_image_read_needs_check`, `81` `reference_only_superseded`).
- **Authorities covered:**
  - **CDA** (Islamabad) — `345` rules
  - **LDA** (Lahore) — `83` rules
  - **Bahria Town Rawalpindi/Islamabad** (`BAHRIA_RWP_ISB`) — `57` rules
  - **DHA Lahore** (`DHA_LAHORE`) — `52` rules
  - **DHA Islamabad–Rawalpindi** (`DHA_ISB_RWP`) — `37` rules
  - **RDA** (Rawalpindi) — `30` rules
- **Additional reference tables:** `1,502` regulation clauses, `1,423` code clauses, `1,397` indexed source documents (`source_docs_fts`), `378` seismic zone rows, `82` cost items, `64` quantity factors, `45` reference plans, `38` CAD plans, `25` BOQ materials, and `18` facade definitions.

> **Disclaimer:** ArchiCraft AI provides software-assisted design validation and cost estimation for educational and conceptual planning purposes. It is **not** a substitute for official municipal approval or licensed structural/architectural certification. Always verify setbacks, bylaws, and structural drawings directly with the relevant authority and a registered architect/engineer.

## Roadmap

Items documented in [`docs/handoff/FRONTEND_MASTER_PLAN.md`](docs/handoff/FRONTEND_MASTER_PLAN.md), [`deploy/DEPLOY.md`](deploy/DEPLOY.md), and [`store/security.py`](store/security.py):

- Verify and promote remaining image-read / OCR bylaw quotes in `data/db/archicraft.sqlite`.
- Move in-memory rate-limiting counters (`store/security.py`) to a shared store (Redis/Postgres) if scaling beyond a single backend process.
- Optional activation of paid plans and live Safepay checkout (`ARCHAI_BILLING_ENABLED=1` / `VITE_BILLING_ENABLED=1`) once business approval is complete.
- Expanded end-to-end QA, accessibility, and performance audits across all role portals.

## Team and Supervisor

- **Saad Ali Qureshi** — `BSE223018`
- **Osama Ishaq** — `BSE231002`
- **Muhammad Fraz Asif** — `BSE231053`
- **Supervisor:** Dr. Aamer Nadeem
- **Institution:** Capital University of Science and Technology (CUST), Islamabad

## License

This repository includes a [`LICENSE`](LICENSE) file under the **MIT License** (`Copyright (c) 2026 Saad Ali`). Developed as an academic Final Year Project at CUST, Islamabad.
