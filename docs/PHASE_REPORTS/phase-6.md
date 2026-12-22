# Phase 6 Report — Real-User Hardening, Refresh-Safe Generation, Responsive Pass & Unit Tests (`frontend-v2`)

**Date:** 2026-11-25
**Status:** Complete — Ready for University Demo (Tue 1 Dec 2026).

---

## 1. What Was Implemented
1. **Plain Language for Homeowners:**
   - Replaced raw internal codes in homeowner-facing views (`NewDesignPage.tsx`, `HomeownerDashboardPage.tsx`, `MyProjectsPage.tsx`, `WorkspaceLayout.tsx`, `InterviewMethod.tsx`):
     - `NEEDS_USER_CHOICE` → **"We need one decision from you"**
     - `NO_VALID_DESIGN` → **"This brief can't be built as asked — here are options that fit"**
     - `PASS` → **"Design ready"**
     - Removed raw `GAP-xxx` codes from homeowner UI copy (codes remain only in developer/audit docs).
2. **Actionable Error States:**
   - Failed generation → clear error message + **Retry Generation** + **Edit Brief**.
   - HTTP 400 → **"Your brief needs one more detail"** + server reason + **Edit Brief**.
   - Server offline / network error → **"Design server is offline"** while preserving brief text in `localStorage` (`archicraft_v2_draft_brief`) + **Retry**.
   - No valid design → **"This brief can't be built as asked — here are options that fit"** + `problems` + `suggestions` + **Edit Brief**.
3. **Refresh-Safe Generation:**
   - Saved `{ jobId, prompt, budgetTier, startedAt }` to `localStorage` (`archicraft_v2_active_job`) when `/api/generate_job` starts.
   - On mount/refresh of `NewDesignPage.tsx`, automatically resumes `Designing Your House` progress, recalculates elapsed time from `startedAt`, and polls `GET /api/generate_status` until completion.
4. **Concept Design Notice:**
   - Added visible banner in `NewDesignPage.tsx` result view, `WorkspaceLayout.tsx` header bar, and the Export dropdown:
     *"Concept design for discussion. Approval and construction drawings must be prepared and signed by a PCATP-registered architect/engineer."*
5. **Unit & Component Tests (`vitest` + `@testing-library/react` + `jsdom`):**
   - `src/__tests__/domain.test.ts`: `permissions.ts`, `projectStatus.ts`, `units.ts`, `currency.ts`.
   - `src/__tests__/components.test.tsx`: `ProtectedRoute` (unauthenticated → `/login`, homeowner on `/app/admin` → `403`), `BriefReviewGate` (blocks `Approve & Generate` until `"I have reviewed this brief"` is checked).

---

## 2. Files Created / Modified
- **Created:** `frontend-v2/vitest.config.ts`, `frontend-v2/src/__tests__/domain.test.ts`, `frontend-v2/src/__tests__/components.test.tsx`, `docs/PHASE_REPORTS/phase-6.md`
- **Modified:** `frontend-v2/package.json`, `frontend-v2/src/features/homeowner/NewDesignPage.tsx`, `frontend-v2/src/features/homeowner/HomeownerDashboardPage.tsx`, `frontend-v2/src/features/homeowner/MyProjectsPage.tsx`, `frontend-v2/src/features/homeowner/InterviewMethod.tsx`, `frontend-v2/src/layouts/WorkspaceLayout.tsx`

---

## 3. Build, Lint & Test Results (Real Output)

### `npm test` (`vitest run`) — **PASSED (10/10 tests)**
```text
 ✓ src/__tests__/domain.test.ts (7 tests) 27ms
 ✓ src/__tests__/components.test.tsx (3 tests) 222ms

 Test Files  2 passed (2)
      Tests  10 passed (10)
```

### `npm run build` (`tsc -b && vite build`) — **PASSED**
```text
✓ 2208 modules transformed.
dist/index.html                     1.27 kB │ gzip:   0.73 kB
dist/assets/index-DOBj2lxL.css     42.20 kB │ gzip:   8.27 kB
dist/assets/index-DKigb9wy.js   1,044.37 kB │ gzip: 278.63 kB
✓ built in 682ms
```

### `npm run lint` (`oxlint`) — **PASSED (0 errors, 17 warnings)**
```text
Found 17 warnings and 0 errors.
Finished in 71ms on 57 files with 116 rules using 12 threads.
```

---

## 4. Browser Verification: Responsive Pass & Refresh-Safe Generation (`task-454`)
- **Responsive Overflow Check (`scrollWidth <= innerWidth`):**
  - Landing (`375`, `768`, `1024`, `1440` px): `overflow=False` on all 4 (`resp_landing_{375,768,1024,1440}.png`)
  - New Design (`375`, `768`, `1024`, `1440` px): `overflow=False` on all 4 (`resp_newdesign_{375,768,1024,1440}.png`)
  - Workspace (`375`, `768`, `1024`, `1440` px): `overflow=False` on all 4 (`resp_workspace_{375,768,1024,1440}.png`)
- **Refresh-Safe Generation Proof:**
  - Started generation, waited 5 s, executed `page.reload()`, confirmed progress resumed (`REFRESH_RESUMED_PROGRESS: OK`, `phase6_resumed_progress.png`), waited for completion (`REFRESH_RESUMED_RESULT: ready=True notice=True`, `phase6_resumed_result.png`).

---

**STOPPING HERE — Phase 6 Complete.**
