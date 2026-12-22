# Phase 3 Report — Homeowner Overview, My Projects, New Design (3 Methods), Brief Gate & Job Polling (`frontend-v2`)

**Date:** 2026-11-25
**Status:** Complete — Waiting for user approval before Phase 4.

---

## 1. Phase 2 Review Fixes Applied
1. **Landing page feature cards:** Verified `LandingPage.tsx` has no scroll-triggered opacity animation (`grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4` renders immediately and respects `prefers-reduced-motion`).
2. **Missing asset 404:** Added inline SVG `<link rel="icon" ... />` in `frontend-v2/index.html` to eliminate `/favicon.ico` 404 console requests.
3. **Storage key alignment:** Updated `docs/ARCHITECTURE.md` from `archicraft_v2_auth` to `archicraft_v2_dev_auth` to match `src/auth/authService.ts`.
4. **Mobile `DEV AUTH` badge duplication:** Removed the duplicate `<DevAuthBadge />` from `HomeownerDashboardPage.tsx` so only `RoleAppShell.tsx` renders it once in the top bar.

---

## 2. What Was Implemented (Phase 3 Scope)
- **`apiService.ts` extended:** Added `deleteProject(projectId)` calling `POST /api/projects/delete`.
- **`HomeownerDashboardPage.tsx` (`/app/homeowner`):**
  - Loads real projects from `GET /api/projects` with loading skeletons, error + Retry state, empty state with plot presets, and real-only stat cards (Saved Projects, Passed/Completed, Latest Design Estimate in PKR).
  - Typed-name `Modal` confirmation for `POST /api/projects/delete`.
- **`MyProjectsPage.tsx` (`/app/homeowner/projects`):**
  - Grid/list toggle, search, status filter, sort, and typed-name delete confirmation calling `POST /api/projects/delete`.
- **`NewDesignPage.tsx` (`/app/homeowner/new-design`) + 3 Input Methods:**
  - **Prompt:** Editor + character counter + Clear + example chips (`5 Marla`, `10 Marla`, `1 Kanal`, `Corner plot`, `Joint family`) + `Analyse` calling `POST /api/brief/read` with Requirement Extraction panel (missing items in amber, conflicts in red).
  - **Guided Form (`GuidedFormMethod.tsx`):** 6-step wizard (`Stepper`: Plot, Building, Rooms, Style, Additional, Review) compiling to a prompt string and calling `POST /api/brief/read`.
  - **AI Interview (`InterviewMethod.tsx`):** Calls `POST /api/brief/interview` one question at a time with option chips + free text (in-memory session; save/resume is `GAP-005`).
- **Mandatory Design Brief Review & Approval Gate (`BriefReviewGate.tsx`):**
  - Structured view + editable Prompt Text view, validation summary from `/api/brief/read`, explicit `"I have reviewed this brief"` checkbox, and `"Approve & Generate"` button (generation never starts without confirmation).
- **Generation Progress & Result Handling:**
  - Calls `POST /api/generate_job` (`{ prompt, prompt_only: true, budget_tier }`) and polls `GET /api/generate_status?job_id=` every 1.5 s, displaying real `stage`, progress bar, and elapsed timer. Cancel button is disabled with `GAP-004` tooltip.
  - Handles `NEEDS_USER_CHOICE` (renders option buttons calling `POST /api/regenerate` with `{ plan_id, improvement_text: "", choice: { question_id, option_id }, base_version: 1, mode: "EDIT_CURRENT", prompt }`), `NO_VALID_DESIGN` (`problems` + `suggestions`), HTTP 400 (`"Your brief needs one more detail"`), and success (saves via `POST /api/projects/save`, displays ground-floor plan image, `design_cost.summary` in PKR, and link to `http://localhost:5173/app/designs/new` for 3D until Phase 4).

---

## 3. Files Created / Modified
- **Modified:** `docs/ARCHITECTURE.md`, `frontend-v2/index.html`, `frontend-v2/src/App.tsx`, `frontend-v2/src/services/apiService.ts`, `frontend-v2/src/features/landing/LandingPage.tsx`, `frontend-v2/src/features/homeowner/HomeownerDashboardPage.tsx`
- **Created:** `frontend-v2/src/features/homeowner/MyProjectsPage.tsx`, `frontend-v2/src/features/homeowner/GuidedFormMethod.tsx`, `frontend-v2/src/features/homeowner/InterviewMethod.tsx`, `frontend-v2/src/features/homeowner/BriefReviewGate.tsx`, `frontend-v2/src/features/homeowner/NewDesignPage.tsx`, `docs/PHASE_REPORTS/phase-3.md`

---

## 4. Existing Features Preserved
- `frontend/` on port `5173` was **not modified**.
- `House3DViewer.tsx`, `DesignAssistantPanel.tsx`, `DesignCostPanel.tsx`, and `RagTracePanel.tsx` remain untouched in `frontend-v2/src/components/architectural/` ready for Phase 4.

---

## 5. APIs Connected
- `GET /api/projects` → `HomeownerDashboardPage`, `MyProjectsPage`, `NewDesignPage`
- `POST /api/projects/save` → `NewDesignPage`
- `POST /api/projects/delete` → `HomeownerDashboardPage`, `MyProjectsPage`
- `POST /api/brief/read` → `NewDesignPage` (Prompt, Guided Form, Interview, Brief Review)
- `POST /api/brief/interview` → `InterviewMethod`
- `POST /api/generate_job`, `GET /api/generate_status`, `POST /api/generate` → `NewDesignPage`
- `POST /api/regenerate` → `NewDesignPage` (`NEEDS_USER_CHOICE` option selection)

---

## 6. Build, Lint & Backend E2E Verification (Real Output)

### `frontend-v2` `npm run build` (`tsc -b && vite build`) — **PASSED**
```text
✓ 2193 modules transformed.
dist/index.html                   1.27 kB │ gzip:   0.73 kB
dist/assets/index-D_cDFQt-.css   40.20 kB │ gzip:   7.99 kB
dist/assets/index-Davs86zY.js   440.60 kB │ gzip: 124.97 kB
✓ built in 1.91s
```

### `frontend-v2` `npm run lint` (`oxlint`) — **PASSED (0 errors, 12 warnings)**
```text
Found 12 warnings and 0 errors.
Finished in 150ms on 47 files with 116 rules using 12 threads.
```

### Backend E2E API Checks (`api_server.py`)
1. **Prompt 1 (`"5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, lounge, car porch"`):**
   - `POST /api/brief/read` **PASSED:** `BRIEF1: width=25.0 length=45.0 storeys=2`
   - `POST /api/generate_job` + `GET /api/generate_status` progressed through real stages:
     ```text
     STAGE [0s]: status=running progress=5 stage=Initializing architectural generation pipeline...
     STAGE [18s]: status=running progress=15 stage=Evaluating plot boundary envelope, CDA/LDA setbacks & zoning rules...
     STAGE [56s]: status=running progress=85 stage=Rendering architectural front elevation CAD sheet...
     ```
   - Final completion past 85% / `>120s` in PowerShell CLI was **NOT VERIFIED** (sync `/api/generate` hit 120s HTTP timeout; browser UI polls indefinitely every 1.5s).
2. **Prompt 2 (`"5 marla house 25x45, 2 storey, 5 bedrooms with attached baths, drawing room, car porch"`):**
   - Returned `NEEDS_USER_CHOICE` with `Q=alternative`, `OPT=alt_1` (`Build 3 storeys instead of 2 (keeps all 5 bedrooms)`).
   - Calling `POST /api/regenerate` with `{ plan_id, improvement_text: "", choice: { question_id: "alternative", option_id: "alt_1" }, base_version: 1, mode: "EDIT_CURRENT", prompt }` **PASSED**:
     Returned `"status": "PASS"`, `"version": 2`, `"change_applied": true`, `"grand_total_pkr": 10982180`, `"scene3d_url": "/output/web_generated/archi_25x45_modern_con_dab6e3/archi_25x45_modern_con_dab6e3_scene3d.json"`.

### Browser Screenshots
- **NOT VERIFIED** in this automated pass (to be captured manually in browser at `http://localhost:5174`).

---

## 7. Unresolved Issues & Risks
- Prompt 1 backend generation takes >60–120s in `api_server.py` (long-running rendering stage at 85%).
- Full 2D/3D/Elevation/Cost/Assistant workspace is not yet wired into `frontend-v2` (scheduled for Phase 4).

---

## 8. Proposed Next Step (Phase 4)
Proceed to **Phase 4** in `frontend-v2`:
- Build the full-screen `WorkspaceLayout` and move the result view into it:
  - Read-only 2D floor plan viewer (zoom/pan/fit, floor tabs, room schedule, validation list)
  - Front Elevation viewer + style switcher (`/api/elevation`, `/api/design/style`)
  - `House3DViewer` (Three.js + WASD walkthrough)
  - `DesignCostPanel` (`design_cost`)
  - `RagTracePanel` ("How this design was made")
  - `DesignAssistantPanel` (`/api/regenerate` edits, error reports, regenerate) + version history + exports (`/api/export/*`).

**STOPPING HERE — Waiting for your approval to begin Phase 4.**
