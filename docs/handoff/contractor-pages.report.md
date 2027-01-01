# Task R9d Report — Contractor Pages & R9c Review Fixes

## What Was Changed
- **Step 0a (`frontend-v2/src/features/architect/ArchitectDocumentsPage.tsx`)**: Updated upload toast to display the design title (`d.title || 'this design'`) instead of the internal `project_id`.
- **Step 0b (`frontend-v2/src/services/release2Api.ts`, `ArchitectDocumentsPage.tsx`, `DocumentVaultPage.tsx`)**: Added `has_drawings?: boolean` on `R2DesignRef` and disabled PDF/DXF/SVG/PNG/OBJ export buttons when `has_drawings === false`, with tooltip `"Drawings for this design are not on this server"`.
- **Step 0c (`frontend-v2/src/features/homeowner/DocumentVaultPage.tsx`)**: On vault files where `mine` is `false` and `uploaded_by` is present, displays `"From <uploaded_by>"` under the file name.
- **Step 1 (`frontend-v2/src/features/contractor/ContractorReportsPage.tsx`)**: Built `/app/contractor/reports` from `/api/r2/tracker` (`my_side === 'professional'`): per-contract KPIs (this week's days logged, milestones submitted/approved, approved amount in PKR), site log timeline, `"Add site log"` form (`POST /api/pro/site_logs`), and `"Print report"` (`window.print()` with `print:hidden` controls).
- **Step 2 (`frontend-v2/src/features/contractor/ContractorTeamPage.tsx`)**: Built `/app/contractor/team` with `Team` and `Equipment` tabs:
  - **Team**: Summary cards (`Active Crew`, `Active Daily Cost`, `Assigned to Sites`), add/edit/delete form + table (name, trade, phone, daily rate, contract assignment from `myContracts`, active toggle).
  - **Equipment**: Summary cards (`Available`, `On Site`, `Maintenance`), add/edit/delete form + table (name, kind, owned/rented, status chip, contract when `on_site`, notes).
  - Removed the `"Coming soon"` badge.
- **Step 3 (`frontend-v2/src/features/contractor/ContractorModulePages.tsx`, `frontend-v2/src/layouts/ContractorLayout.tsx`)**: Re-exported both pages from `ContractorModulePages.tsx`; removed `badge: 'Soon'` on `Team & equipment` and removed `comingSoon: true` on `Site Reports` in `ContractorLayout.tsx`.

## Remaining `"Coming soon"` / `"coming soon"` Occurrences in `frontend-v2/src`
1. `frontend-v2/src/features/account/SettingsPage.tsx:313` — Billing section badge (`Coming soon`, pending R6).
2. `frontend-v2/src/features/homeowner/HomeownerModulePages.tsx:44` — `BillingPlansPage` (`Safepay checkout (cards, JazzCash, Easypaisa) is coming soon.`, pending R6).
3. `frontend-v2/src/features/community/MarketplacePage.tsx:181` — Admin feature-off empty state (`title="Marketplace is coming soon"`).
4. `frontend-v2/src/features/community/MessagesPage.tsx:190` — Admin feature-off empty state (`title="Messaging is coming soon"`).
5. `frontend-v2/src/features/community/MyListingsPage.tsx:89` — Admin feature-off empty state (`title="Marketplace is coming soon"`).
6. `frontend-v2/src/features/shared/PlannedPage.tsx:60` — Generic fallback template component.
7. `frontend-v2/src/layouts/RoleAppShell.tsx:255` — Group collapse label for `comingSoon: true` groups (used only by Billing & Plans).

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 83 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (15 test files, 48 tests, exit 0).
- `python "...\scratch\take_r9d_shots.py"` (temporary local SQLite): **passed** (exit 0).

## Screenshots (`docs/handoff/r9d/`)
- `step0_vault_from_architect.png` — Homeowner Document Vault showing `"From Tariq Architect"` under the architect-uploaded drawing.
- `step1_site_reports.png` — Contractor Site Reports with weekly days, milestone metrics, approved PKR amount, and newly added site log.
- `step2a_team.png` — Contractor Team tab with summary cards and added crew member (`Usman Ali`).
- `step2b_equipment.png` — Contractor Equipment tab with status counts and added `Concrete Mixer 1-Bag`.

## Known Gaps / Decisions Needed
- None. No commit was made per instructions.
