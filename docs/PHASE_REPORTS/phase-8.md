# Phase 8 Report — Real Accounts & Server-Side Projects

## Implemented Changes
1. **Real Authentication (`/api/auth/*`):**
   - Replaced DEV AUTH in `src/auth/authService.ts`, `src/auth/AuthProvider.tsx`, `src/auth/ProtectedRoute.tsx`, and `src/features/auth/AuthPages.tsx` with `/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, and `/api/auth/me`.
   - `apiFetch` in `src/services/apiService.ts` attaches `Authorization: Bearer <token>` on every API request and redirects to `/login` on HTTP `401` while preserving the user's draft brief (`archicraft_v2_draft_brief`).
   - Replaced `<DevAuthBadge />` in `src/layouts/RoleAppShell.tsx` with the live quota badge (`${designsToday}/${dailyLimit} today`) and removed `<DevAuthBadge />` from `AuthLayout.tsx` and `WorkspaceLayout.tsx`.
2. **Server-Side Projects & Version History:**
   - Rewrote `src/features/workspace/DesignWorkspacePage.tsx` to load from `GET /api/project?project_id=…` (and `&version=N` when switching versions), unwrapping `payload.design` and populating Version History from `versions[]` with plain-language `source` labels (`Original`, `Edited`, `Error fixed`, `Your choice applied`, `New layout`, `Requirements refined`, `Front changed`).
   - Removed post-generation and post-choice `/api/projects/save` calls from `src/features/homeowner/NewDesignPage.tsx`.
   - Added a **Rename** modal in `src/features/homeowner/MyProjectsPage.tsx` calling `POST /api/projects/save` (`{ project_id, title }`).
3. **Queue Position, Daily Quota, & New Design Fields:**
   - Displayed `queue_position` while queued and exact HTTP `429` daily-limit messages in `NewDesignPage.tsx`.
   - Created `src/features/workspace/DesignHighlightsBar.tsx` to render `design.notices`, `design.consistency` (`Plan, elevation and 3D match` badge + any failed check), and `design.front` (`style`, `variation_label`, `gate`, `colours`, `features`, `why[]`, `not_possible[]`).
   - Updated `src/components/architectural/DesignCostPanel.tsx` to separate `"Front works (allowance - replace with a contractor quote)"` from the sourced BOQ total (`grand_total_pkr`) and display `front_works_allowance_pkr` and `grand_total_with_front_works_pkr`.

## Verification Results
- **Unit tests (`npm test`):** 2 test files, 10 tests passed (`src/__tests__/domain.test.ts`: 7, `src/__tests__/components.test.tsx`: 3).
- **Build (`npm run build`):** `tsc -b && vite build` succeeded cleanly (`index` bundle `321.22 kB`, `House3DViewer` lazy chunk `551.52 kB`).
- **Lint (`npm run lint`):** `oxlint` reported `0 warnings and 0 errors`.
- **Auth E2E (`ARCHAI_REQUIRE_AUTH=1`, temp `ARCHAI_INSTANCE_DIR`):**
  - Account A registered, generated `archi_25x45_modern_con_5a7316`, and applied an edit in AI Design Assistant to create `v2` (`POST /api/projects/save` calls: `0`).
  - Account B registered and saw `0` projects in `My Projects` (`phase8_account_b_projects.png`).
  - Logged back in as Account A: `My Projects` showed Account A's project (`phase8_account_a_projects.png`), reopening opened the workspace with the 3D model rendering (`phase8_reopened_3d.png`, canvas `1340x560`), and both `v1 (Original)` (`phase8_v1_reopened.png`) and `v2 (Edited)` (`phase8_v2_reopened.png`) reopened cleanly.
  - Console errors: `0`; page errors: `0`.
