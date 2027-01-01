# Task R9b Report — Homeowner Release 2 Pages & Step 0 Fixes

## What Was Changed
- **Step 0a (`frontend-v2/src/features/community/MessagesPage.tsx`)**: Replaced the light selected-row background (`bg-[#E6F4F1]`) with `bg-[#C6F35E]/15 border-l-2 border-l-[#C6F35E]` and `bg-[var(--surface)]` / `hover:bg-[var(--surface-2)]` so conversation names and previews stay readable in dark and light themes.
- **Step 0b (`frontend-v2/src/features/community/ProfessionalProfileDialog.tsx`)**: Added `editingReview` state and matched the signed-in homeowner's review (`r.mine`, `r.author_id`/`r.user_id`, or `r.author === user.name`) to display `"Your review"` with star rating, review text, and an `"Edit review"` button (reopening the same review form); shows the empty `"Rate ..."` form only when no review exists yet.
- **Release 2 API Client (`frontend-v2/src/services/release2Api.ts`)**: Added typed client methods for `/api/r2/designs`, `/api/r2/budget*`, `/api/r2/tracker`, `/api/r2/vault*`, `/api/r2/validation`, `/api/r2/team*`, and `/api/r2/equipment*`.
- **Step 1 (`frontend-v2/src/features/homeowner/BudgetPlannerPage.tsx`)**: Built Budget Planner with design scope picker (`General budget` + `/api/r2/designs`), `"Import from Cost & BOQ"` with quality tier selector, 4 KPI cards (`Planned`, `Spent`, `Remaining`, `% Spent`), category progress bars (red when over budget), inline add/edit/delete with confirm, PKR formatting, and `"from BOQ"` badges.
- **Step 2 (`frontend-v2/src/features/homeowner/ConstructionTrackerPage.tsx`)**: Built Construction Tracker showing active contract cards from `/api/r2/tracker` (professional name, milestone progress bar, latest stage/percent/log date, milestones with `Approve` / `Reject` with reason on `submitted`, and site-log timeline with photos) plus empty state linking to Jobs.
- **Step 3 (`frontend-v2/src/features/homeowner/DocumentVaultPage.tsx`)**: Built Document Vault with drag-and-drop and file picker upload (PDF, PNG, JPG, DXF; strips `data:...;base64,` prefix), design & kind filters, image/PDF/DXF previews, open link, delete (`mine` only), storage-used badge, and `"Drawings from my designs"` (`PDF`, `DXF`, `PNG` export actions).
- **Step 4 (`frontend-v2/src/features/homeowner/HomeownerModulePages.tsx`, `frontend-v2/src/layouts/HomeownerLayout.tsx`)**: Re-exported the new `BudgetPlannerPage`, `ConstructionTrackerPage`, and `DocumentVaultPage` (keeping `BillingPlansPage` intact), and moved those 3 items out of `"Release 2"` (`comingSoon: true`) into `"Planning & Tracking"` without `'R2'` badges, leaving only `Billing & Plans` in `"Coming soon"`.

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 77 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (15 test files, 48 tests, exit 0).
- `python "...\scratch\take_r9b_shots.py"` (temporary local SQLite): **passed** (exit 0).

## Screenshots (`docs/handoff/r9b/`)
- `step0a_messages_selected.png` — Selected conversation row in `MessagesPage` with readable contrast.
- `step0b_your_review.png` — `"Your review"` card with `"Edit review"` button in `ProfessionalProfileDialog`.
- `step1_budget_planner.png` — Budget Planner after importing BOQ items from `10 Marla DHA Phase 6 Residence`.
- `step2_construction_tracker.png` — Construction Tracker contract card, `Approve` / `Reject` milestone actions, and site log timeline.
- `step3_document_vault.png` — Document Vault after uploading `lda_10marla_rules.png` + `"Drawings from my designs"` export row.

## Known Gaps / Decisions Needed
- None. No commit was made per instructions.
