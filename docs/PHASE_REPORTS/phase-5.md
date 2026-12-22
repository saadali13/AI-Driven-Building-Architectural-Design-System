# Phase 4 Gap Closure & Phase 5 Report (`frontend-v2`)

**Date:** 2026-11-25
**Status:** Complete — Waiting for user approval before Phase 6.

---

## 1. Phase 4 Gaps Closed (Real UI Evidence)

### 1.1 Exports (PNG, PDF, DXF from real generated project `archi_25x45_modern_con_7f5828`)
- Improved `apiService.ts` (`exportFile`) to parse backend JSON/text errors cleanly and added red `exportError` alert banner in `DesignWorkspacePage.tsx`.
- Tested all three downloads via the UI **Export** menu (`task-367`):
  - **PNG Sheet:** `archi_25x45_modern_con_7f5828_composite_two_floors.png` — **549,074 bytes**
  - **PDF Blueprint:** `archi_25x45_modern_con_7f5828_presentation.pdf` — **22,444 bytes**
  - **AutoCAD DXF:** `archi_25x45_modern_con_7f5828_blueprint.dxf` — **32,521 bytes**

### 1.2 Versions (`v1` → AI Design Assistant edit → `v2` → switch back to `v1`)
- Note: `"make the lounge bigger"` on this 5 Marla layout returned an honest backend refusal (`I could not make TV Lounge bigger: no neighbouring room or terrace with rooms below can give the space...`).
- Prompt `"Make bedroom 1 bigger"` returned a `NEEDS_USER_CHOICE` option (`1. Take 2 ...`); clicking it applied the edit and created `v2 (Choice Applied)` (`task-419`):
  - **v1 (`v1 (Saved)`):** `/output/web_generated/archi_25x45_modern_con_7f5828/archi_25x45_modern_con_7f5828_ground_floor_furnishing_2d.png?version=v1&ts=1795607724773` · `PKR 69.46 lakh`
  - **v2 (`v2 (Choice Applied)`):** `/output/web_generated/archi_25x45_modern_con_4dae9a/archi_25x45_modern_con_4dae9a_ground_floor_furnishing_2d.png` · `PKR 69.46 lakh`
  - **Switched back to v1 via Version History:** Restored `/output/web_generated/archi_25x45_modern_con_7f5828/...` (stored read-only in the workspace's `versions` state; backend `/api/plans/{id}/versions` is not implemented in `api_server.py`).
- Side-by-side screenshots saved: `phase4_v1_2d.png` and `phase4_v2_2d.png`.

---

## 2. What Was Implemented (Phase 5 Scope)
- **Templates (`TemplatesPage.tsx` at `/templates` and `/app/homeowner/templates`):**
  - Fetches live templates from `GET /api/templates`, with category & search filters and no invented plan images.
  - **"Use Template"** navigates to `/app/homeowner/new-design?templatePrompt=...`, which automatically runs `POST /api/brief/read` and opens the **Design Brief Review & Approval Gate** prefilled.
- **Architect Design Review (`ArchitectReviewsPage.tsx` at `/app/architect/reviews`):**
  - Lists projects from `GET /api/projects` and opens them read-only with backend validation checks (`quality_gate.errors`, `warnings`, `requirements_report`).
  - Pin comments on the drawing are stored locally (`localStorage` key `archicraft_v2_dev_review_pins`) and visibly labelled **`DEV DATA`** (`GAP-007`).
- **Contractor Read-Only Views (`ContractorPages.tsx` at `/app/contractor/drawings` and `/app/contractor/boq`):**
  - Displays read-only floor plan + elevation images and `DesignCostPanel` BOQ from `design_cost` for any project in `GET /api/projects`.
- **Other Shells:** `Provider`, `Admin`, `Marketplace`, `Messages`, and `Notifications` remain honest `"Planned"` states citing their GAP IDs.

---

## 3. Files Created / Modified
- **Created:** `frontend-v2/src/features/homeowner/TemplatesPage.tsx`, `frontend-v2/src/features/architect/ArchitectReviewsPage.tsx`, `frontend-v2/src/features/contractor/ContractorPages.tsx`, `docs/PHASE_REPORTS/phase-5.md`
- **Modified:** `frontend-v2/src/services/apiService.ts`, `frontend-v2/src/features/workspace/DesignWorkspacePage.tsx`, `frontend-v2/src/features/homeowner/NewDesignPage.tsx`, `frontend-v2/src/App.tsx`

---

## 4. Build, Lint & Browser Results (Real Output)

### `frontend-v2` `npm run build` (`tsc -b && vite build`) — **PASSED**
```text
✓ 2208 modules transformed.
dist/index.html                     1.27 kB │ gzip:   0.73 kB
dist/assets/index-qYrJoiRa.css     42.15 kB │ gzip:   8.25 kB
dist/assets/index-CHaYoa23.js   1,041.66 kB │ gzip: 277.96 kB
✓ built in 1.20s
```

### `frontend-v2` `npm run lint` (`oxlint`) — **PASSED (0 errors, 17 warnings)**
```text
Found 17 warnings and 0 errors.
Finished in 101ms on 54 files with 116 rules using 12 threads.
```

### Browser Screenshots & Flow Checks (`1440×900`)
- `USE_TEMPLATE_TO_BRIEF: OK` → `phase5_templates.png`
- `ARCHITECT_REVIEW: OK` → `phase5_architect_review.png`
- `CONTRACTOR_DRAWINGS_BOQ: OK` → `phase5_contractor_drawings.png`, `phase5_contractor_boq.png`

---

## 5. Proposed Next Step (Phase 6 — Hardening)
Proceed to **Phase 6**:
- Install unit test runner (`vitest`, `@testing-library/react`, `jsdom` — ask before installing per Part 0/11).
- Write unit tests for `permissions.ts`, `ProtectedRoute`, `projectStatus.ts`, `units.ts`, `currency.ts`, and `BriefReviewGate` approval requirement.
- Responsive pass (`375 px` / `768 px` / `1024 px` / `1440 px`) and final demo script.

**STOPPING HERE — Waiting for your approval to begin Phase 6.**
