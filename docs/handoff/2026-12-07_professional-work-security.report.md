# R1 Report: Professional Work Security Fixes

**Date:** 2026-12-07
**Task:** R1 from `docs/handoff/2026-12-07_frontend-remaining.md`
**Report:** `docs/handoff/2026-12-07_professional-work-security.report.md`
**Screenshots:** `docs/handoff/R1_pro-security/`

## What Changed

### Backend (`store/pro_work.py`)
1. **Consultation participant & role enforcement**:
   - `POST /api/pro/consultations` (`action=request`) now forces `pro_id = uid` for professionals (`architect`/`contractor`) and `client_id = uid` for homeowners (`homeowner`/`customer`).
   - Rejects payloads that include both `pro_id` and `client_id` or spoof the caller's own ID with **403**.
   - Verifies the target user exists in `users` and holds the opposite required role (homeowner for pro callers; architect/contractor for homeowner callers), returning **403** otherwise.
   - Enforces `notes <= 2000` characters (**400** if exceeded).
2. **Milestone state machine**:
   - Enforces transitions: `pending -> submitted` (pro only), `submitted -> approved | rejected` (client only), `rejected -> submitted` (pro only), `approved -> paid` (`mark_paid`, client only).
   - `approved` is final for review/edits; `update` is blocked with **409** once `approved` or `paid` (title and amount cannot change).
   - Any illegal state transition returns **409** with a clear status message.
3. **Evidence & site log validation**:
   - `_validate_evidence_list` enforces list type, max 10 items, max 500 characters per item, rejects `data:` URIs, and requires `http://`, `https://`, or `/output/...` paths (**400** otherwise) on milestone `submit` and `site_logs`.
   - Enforces `note <= 2000` characters on `site_logs` (**400** otherwise).
4. **Bid rules & notifications**:
   - Rejects bids on own jobs (**403**) and non-`open` jobs (**400**).
   - Enforces one bid per professional per job (a second submission updates the existing bid).
   - Accepting a bid rejects if the job is no longer `open` (**409**), sets the job to `awarded`, marks competing `sent`/`shortlisted` bids `rejected`, and notifies those professionals.
   - Fixed `_notify` to match the `notices` table schema (`id, user_id, kind, title, body, link, created_at`) so notifications actually persist.
5. **Verified professionals only**:
   - Uses `store.access.is_verified_professional` (`verifications` table `status='approved'`) on `POST /api/pro/bids` and `POST /api/pro/quotations`. Unverified professionals receive **403** `"Get verified first"` (`verification_required: true`).
6. **Pro stats endpoint (`/api/pro/stats`)**:
   - Added `active_bids`, `milestones_waiting`, and `earnings_this_month_pkr` alongside existing fields.

### Frontend
- `frontend-v2/src/services/proWorkApi.ts`: Added `active_bids`, `milestones_waiting`, `earnings_this_month_pkr` to `getStats` typing.
- `frontend-v2/src/features/dashboards/RoleDashboards.tsx`: Added the 5 Pro Work Overview cards (`Open jobs`, `My active bids`, `Active contracts`, `Milestones waiting`, `Earnings this month`) showing real `/api/pro/stats` numbers (0 when empty, never hidden).
- `frontend-v2/src/layouts/RoleAppShell.tsx`: Added `min-h-0` on the sidebar flex container and `<nav>` plus `overflow-hidden` on `<aside>` so the sidebar footer never overlaps the menu on 768px-tall screens and the menu scrolls inside.
- `frontend-v2/src/features/architect/ArchitectModulePages.tsx`: Updated milestone `submit` to pass `evidence` as an array (empty when no URL is provided) instead of a plain text string; added `Get Verified` link to the `"Get verified first"` error banner on Find Work.
- `frontend-v2/src/features/contractor/ContractorModulePages.tsx`: Wrapped milestone `submit`, `submitBid`, and quotation `handleSave` in `try/catch` with error banners and `Get Verified` links when verification is required; updated milestone `submit` to pass `evidence: []`.
- `frontend-v2/src/features/homeowner/HomeownerJobsPage.tsx`: Added `Reject` button next to `Approve` for `submitted` milestones.

## Verification
- **Backend unit tests**: `python -m pytest tests/test_pro_work.py -v` — **8 passed in 4.82s** (covering auth/role/ownership, happy paths, consultation spoofing, all milestone state transitions & post-approval lock, `data:` URI & length limits, unverified pro 403, owner self-bid, duplicate bid update, closed job bid, and bid acceptance notifications).
- **Build**: `npm --prefix frontend-v2 run build` (`tsc -b && vite build`) — **passed** (exit code 0).
- **Lint**: `npm --prefix frontend-v2 run lint` (`oxlint`) — **passed** (0 errors, 59 pre-existing warnings).
- **Vitest**: `npm --prefix frontend-v2 test -- --pool=threads` — **13 test files passed, 45 tests passed** (exited with code 1 in sandbox due to `EPERM: operation not permitted, open 'C:\Users\m\package.json'` when probing parent `package.json` outside the workspace).

## Screenshots (`docs/handoff/R1_pro-security/`)
- `architect_overview_laptop.png`, `architect_overview_phone.png`, `architect_overview_768h.png`
- `contractor_overview_laptop.png`, `contractor_overview_phone.png`
- `find_work_unverified_laptop.png`, `find_work_unverified_phone.png`
- `milestones_laptop.png`, `milestones_phone.png`
