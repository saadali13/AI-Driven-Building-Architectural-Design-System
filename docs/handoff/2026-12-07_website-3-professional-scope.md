# Task: website-3 — Bigger scope for Architects and Contractors (do AFTER website-2 Part C is approved)

Owner: Antigravity. Approver: Saad. Report: `docs/handoff/2026-12-07_website-3-professional-scope.report.md`
Same rules as FRONTEND_MASTER_PLAN.md. Exception for this task: you MAY add backend code in a NEW file
`store/pro_work.py` (tables + functions) and route it from `api_server.py` (CRLF!) the same way
`store/community.py` is routed. Do not change existing tables except by adding new tables. No changes to `generation/`.

## Why
Today an architect can only review shared designs and a contractor can only post material prices. For the FYP and
for real users, professionals need a full work cycle: find work -> quote -> get hired -> deliver -> get paid -> get rated.

## What already exists (reuse, do not rebuild)
`/api/shares/*` (share, hire, close), `/api/reviews/*` (comments on a design), `/api/messages/*`, `/api/marketplace/*`
(listings, reviews), `/api/verification/*` (licence documents), `/api/contractor/prices*`, `/api/cost/estimate`,
`/api/projects/costs`, `/api/me/notices`.

## New backend (store/pro_work.py) — tables and endpoints
All endpoints: signed-in, CSRF on POST, owner/participant checks with `store/access.py require()`, 404 for others'
ids, rate limits like other POST routes. Money in PKR integers. Every state change writes a notice to the other party.

| Table | Fields (plus id, created_at, updated_at) |
|---|---|
| `jobs` | owner_id (homeowner), project_id, kind (`design_review`, `full_design`, `construction`, `renovation`, `consultation`), title, city, plot_size, budget_min, budget_max, deadline, status (`open`,`awarded`,`closed`), description |
| `bids` | job_id, pro_id, amount, days, message, status (`sent`,`shortlisted`,`accepted`,`rejected`,`withdrawn`) |
| `quotations` | job_id or project_id, pro_id, client_id, items_json (description, qty, unit, rate, amount), total, valid_until, status (`draft`,`sent`,`accepted`,`declined`) |
| `contracts` | job_id, client_id, pro_id, bid_id or quotation_id, total, status (`active`,`completed`,`cancelled`) |
| `milestones` | contract_id, title, amount, due_date, status (`pending`,`submitted`,`approved`,`paid`), evidence_json (photo/file ids) |
| `site_logs` | contract_id, author_id, date, stage (`excavation`,`foundation`,`plinth`,`structure_gf`,`structure_ff`,`roof`,`plaster`,`finishing`), percent, note, photos_json |
| `consultations` | pro_id, client_id, project_id, start_at, minutes, mode (`video`,`office`,`site`), status (`requested`,`confirmed`,`done`,`cancelled`), notes |
| `portfolio_items` | pro_id, title, city, year, plot_size, images_json, description |
| `availability` | pro_id, weekday, start_hhmm, end_hhmm |

Endpoints (`/api/pro/...`): `jobs` (GET list with filters city/kind/budget, POST create), `jobs/detail`, `jobs/close`,
`bids` (POST), `bids/mine`, `bids/decide` (owner: shortlist/accept/reject; accept creates a contract and closes the
job), `quotations` (CRUD + send/accept/decline), `contracts/mine`, `milestones` (POST create by pro or client, submit by
pro with evidence, approve by client, mark paid by client — payment itself is Phase 5), `site_logs` (POST by contractor,
GET by both), `consultations` (request/confirm/cancel/done), `portfolio` (CRUD own, GET public by pro id),
`availability` (GET/PUT own), `pro/stats` (KPIs for the dashboard).
Tests: `tests/test_pro_work.py` — every endpoint happy path + one "other user gets 404" + one "wrong role gets 403".

## Architect pages (sidebar group order)
1. **Overview** — KPIs: open jobs matching me, bids sent, active contracts, earnings this month, rating; review queue.
2. **Find work** — job board (filters, save job), job detail, "Send bid" sheet.
3. **My bids** — table with status chips; withdraw.
4. **Clients & contracts** — list; contract page with milestones timeline, messages, shared design link.
5. **Design reviews** — existing review page (keep), plus "Mark changes on drawing" (comments already exist).
6. **Proposals & quotations** — quotation builder (line items, auto total, PKR, validity), PDF preview with my logo, send.
7. **Consultations** — calendar list, availability editor, confirm/cancel.
8. **Portfolio** — add projects with images; public profile preview.
9. **Bylaw tools** — authority rules lookup (reuse `/api/explain_rule`), setback calculator for a plot.
10. **Earnings** — milestones paid/pending, simple chart.
11. Profile, Verification, Messages, Notifications, Settings (existing).

## Contractor pages
1. **Overview** — KPIs: jobs near me, bids won, active sites, pending milestone payments.
2. **Find work** — construction / renovation jobs; bid sheet with amount and days.
3. **My bids**.
4. **Quotations / BOQ** — build a quotation from a project's BOQ (`/api/projects/costs` or `/api/cost/estimate`) with my
   rates from my price list (`/api/contractor/prices`); edit lines; send.
5. **Sites (contracts)** — per site: milestones, daily site log (stage, %, photos, note), progress bar by stage.
6. **Material prices** — existing page (keep).
7. **Team & equipment** — not in this task: a "Coming soon" card only.
8. **Portfolio**, **Earnings**, Profile, Verification, Messages, Notifications, Settings.

## Homeowner side (needed so the cycle works)
- "Post a job" button on a project (kind, budget, deadline) -> `/api/pro/jobs`.
- Job page: received bids, compare table (amount, days, rating, verified), shortlist, accept.
- Contract page: milestones approve, site logs feed with photos, message the pro, rate when completed
  (reuse marketplace review).

## Done when
- `python -m pytest tests/test_pro_work.py -q` passes, plus build, lint, vitest.
- Demo flow works on local SQLite with seeded users and is shown in screenshots (390 and 1440 wide):
  homeowner posts job -> architect bids -> homeowner accepts -> milestone created -> architect submits ->
  homeowner approves -> contractor (second job) posts site log with photo -> homeowner sees it.
- `scripts/seed_pro_demo.py` creates that demo data locally (never on Neon).
- Report lists every new endpoint and table. Then STOP.
