# Task Report: Remove All Demo Data & Wire AI Gallery Pictures

## What Changed
1. **Removed `frontend-v2/src/demo/demoData.ts`** and every import/usage of it across the codebase (`0` remaining matches for `demoData` or `Demo data`).
2. **Replaced demo data with real API data or empty states with action buttons**:
   - `frontend-v2/src/features/homeowner/HomeownerModulePages.tsx`:
     - `BudgetPlannerPage`: loads real `apiService.getProjects()` cost estimates, or shows `"No project cost estimates yet"` with `"Create New Design"`.
     - `ConstructionTrackerPage`: loads real milestones from `proWorkApi.myContracts()`, or shows `"No construction milestones yet"` with `"Open Jobs & Bids"`.
     - `DocumentVaultPage`: loads real saved projects from `apiService.getProjects()`, or shows `"No documents yet"` with `"Create New Design"`.
     - `BillingPlansPage`: removed `DEMO_INVOICES` and `"Demo data"` chips; shows `"No invoices yet"` with `"View Plans"`.
   - `frontend-v2/src/features/architect/ArchitectModulePages.tsx`:
     - `ArchitectValidationPage`, `ArchitectRegulationsPage`, `ArchitectDocumentsPage`: replaced demo tables with clean empty states and action buttons.
     - `ArchitectHistoryPage`: wired to real `proWorkApi.myContracts()`, with empty state + `"Find Work"`.
   - `frontend-v2/src/features/contractor/ContractorModulePages.tsx`:
     - `ContractorDocumentsPage`: clean empty state + `"Open Approved Drawings"`.
     - `ContractorReportsPage`: wired to real `proWorkApi.myContracts()` + `proWorkApi.listSiteLogs()`, with empty state + `"Open Sites & Progress"`.
3. **Documented missing endpoints in `docs/handoff/BACKEND_REQUESTS.md`**:
   - `GET /api/pro/validation_reports`, `GET /api/bylaws`, `GET /api/pro/documents`, `GET /api/billing/invoices`.
4. **Removed `"Demo"` chips** from `frontend-v2/src/layouts/AuthLayout.tsx` (kept legal pages' `"Draft - not yet reviewed by a lawyer"` notice).
5. **Wired AI gallery pictures (`photo3d` / `photo_elevation` with `view3d` / `elevation` fallback + `"AI visualisation"` label)** across:
   - `frontend-v2/src/features/landing/useGalleryManifest.ts`
   - `frontend-v2/src/layouts/AuthLayout.tsx`
   - `frontend-v2/src/features/landing/DesignGallerySection.tsx`
   - `frontend-v2/src/features/landing/LandingSections.tsx` (`HouseGallery`)
   - `frontend-v2/src/features/landing/PublicInfoPages.tsx` (`GalleryPage` & `AboutPage`)

## Commands & Test Results
- `npm --prefix frontend-v2 run build` -> **passed** (`tsc -b && vite build`)
- `npm --prefix frontend-v2 run lint` -> **passed** (0 errors, 57 pre-existing warnings)
- `npm --prefix frontend-v2 test -- --pool=threads` -> **13 test files passed (45 tests)**

## Screenshots (`docs/handoff/no-demo-data/`)
- `login.png`, `about.png`, `gallery.png`, `homeowner_budget.png`, `homeowner_tracker.png`, `homeowner_documents.png`, `homeowner_billing.png`, `architect_validation.png`, `architect_regulations.png`, `architect_documents.png`, `architect_history.png`, `contractor_documents.png`, `contractor_reports.png`
