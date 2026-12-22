# Website 3 — Professional Scope Report

## Summary
Implemented the full professional work cycle (`jobs`, `bids`, `quotations`, `contracts`, `milestones`, `site_logs`, `consultations`, `portfolio`, `availability`, and `stats`) backed by SQLite/PostgreSQL in `store/pro_work.py`, wired all Architect, Contractor, and Homeowner pages to `/api/pro/*`, added local SQLite demo seeding, and captured desktop (`1440x900`) and mobile (`390x844`) Playwright screenshots.

## New Database Tables (`store/pro_work.py`)
Prefixed `pro_` to avoid colliding with `store/db.py`'s existing `jobs` generation table:
1. `pro_jobs` — homeowner briefs (`owner_id`, `project_id`, `kind`, `title`, `city`, `plot_size`, `budget_min`, `budget_max`, `deadline`, `status`, `description`)
2. `pro_bids` — professional proposals (`job_id`, `pro_id`, `amount`, `days`, `message`, `status`)
3. `pro_quotations` — itemized PKR quotations (`pro_id`, `client_id`, `job_id`, `project_id`, `title`, `items_json`, `total`, `valid_until`, `status`)
4. `pro_contracts` — accepted engagements (`job_id`, `bid_id`, `client_id`, `pro_id`, `title`, `total`, `status`)
5. `pro_milestones` — staged deliverables (`contract_id`, `title`, `amount`, `due_date`, `status`, `evidence`)
6. `pro_site_logs` — daily site progress (`contract_id`, `pro_id`, `date`, `stage`, `percent`, `note`, `photos_json`)
7. `pro_consultations` — scheduled calls/site visits (`client_id`, `pro_id`, `start_at`, `minutes`, `mode`, `status`, `notes`)
8. `pro_portfolio_items` — completed projects (`pro_id`, `title`, `city`, `year`, `plot_size`, `images_json`, `description`)
9. `pro_availability` — weekly consultation slots (`pro_id`, `weekday`, `start_hhmm`, `end_hhmm`)

## New Endpoints (`api_server.py` -> `store/pro_work.py`)
- `GET/POST /api/pro/jobs`, `GET /api/pro/jobs/detail`, `POST /api/pro/jobs/close`
- `POST /api/pro/bids`, `GET /api/pro/bids/mine`, `POST /api/pro/bids/decide`
- `GET/POST /api/pro/quotations`, `POST /api/pro/quotations/decide`
- `GET /api/pro/contracts/mine`
- `POST /api/pro/milestones` (`create`, `submit`, `approve`, `mark_paid`)
- `GET/POST /api/pro/site_logs`
- `GET/POST /api/pro/consultations` (`request`, `confirm`, `done`, `cancel`)
- `GET/POST /api/pro/portfolio` (`create`, `update`, `delete`)
- `GET/POST /api/pro/availability`
- `GET /api/pro/stats`

## Files Changed
- Backend & Tests: `store/pro_work.py`, `api_server.py` (CRLF preserved), `tests/test_pro_work.py`
- Demo Seed: `scripts/seed_pro_demo.py` (refuses to run if `DATABASE_URL` is set; local SQLite only)
- Frontend:
  - `frontend-v2/src/services/proWorkApi.ts`
  - `frontend-v2/src/features/architect/ArchitectModulePages.tsx`
  - `frontend-v2/src/features/contractor/ContractorModulePages.tsx`
  - `frontend-v2/src/features/homeowner/HomeownerJobsPage.tsx`
  - `frontend-v2/src/features/homeowner/MyProjectsPage.tsx`
  - `frontend-v2/src/features/dashboards/RoleDashboards.tsx`
  - `frontend-v2/src/layouts/HomeownerLayout.tsx`, `frontend-v2/src/layouts/ArchitectLayout.tsx`
  - `frontend-v2/src/App.tsx`

## Commands & Test Results
- `python -m pytest tests/test_pro_work.py -q` -> **4 passed** (401 unauthenticated, 403 wrong role, 404 other user's ID, full E2E happy paths)
- `npm --prefix frontend-v2 run build` -> **passed** (`tsc -b && vite build`)
- `npm --prefix frontend-v2 run lint` -> **passed** (0 errors, 54 pre-existing warnings)
- `npm --prefix frontend-v2 test -- --pool=threads` -> **10 test files passed (38 tests)**

## Screenshots
- Saved at `docs/handoff/website-3/` (both `_desktop.png` at `1440x900` and `_mobile.png` at `390x844`):
  - `homeowner_jobs_*`, `architect_overview_*`, `architect_find_work_*`, `architect_my_bids_*`, `architect_clients_*`, `architect_consultations_*`, `architect_portfolio_*`, `architect_earnings_*`, `contractor_overview_*`, `contractor_find_work_*`, `contractor_quotations_*`, `contractor_sites_*`, `contractor_team_*`, `contractor_earnings_*`

## Known Gaps
- `ContractorTeamPage` (`Team & equipment`) remains a `"Coming soon"` placeholder card per spec.
- In `scripts/seed_pro_demo.py`, the `pro_site_logs` inline SVG data URI used `%26` (`&`), which rendered a broken image box in the site-log preview; `architect_portfolio_desktop.png` SVG rendered cleanly. Real uploaded photo URLs render normally.
