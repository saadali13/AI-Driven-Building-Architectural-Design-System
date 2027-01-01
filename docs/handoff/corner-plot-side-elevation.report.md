# Task R11 Report

## Step 0 — R6b/R7 Review Fixes
- Captured R6b password-reset screenshots in `docs/handoff/r11/` against a temporary SQLite server with `ARCHAI_EMAIL_DEV_LINK=1`:
  - `r6b_forgot_sent.png` — Forgot password confirmation message after submitting email.
  - `r6b_reset_form.png` — Reset password form with strength meter, rules checklist, and confirm-match tick (hash `#token=` cleared from address bar).
  - `r6b_reset_done.png` — Redirect to `/login` with `"Password changed, please log in"` banner.
  - `r6b_link_expired.png` — Expired/invalid reset token showing 400 inline error with `"Request a new reset link"` link.
- Verified `python -m pytest -q tests/test_admin_api.py` with no local server running: **11 passed** in 46.95s.

---

## R11a — Side Elevation of a Corner Plot
### What Changed
- **Elevation Tab ([ElevationWorkspacePanel.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/workspace/ElevationWorkspacePanel.tsx))**:
  - Added `images.elevation_side` support with a two-option segmented control (`"Front (main road)"` | `"Side (link road)"`, defaulting to Front) shown only when `images.elevation_side` is present.
  - Shares the exact same `TransformWrapper` zoom/pan controls and works identically in both the main workspace and shared read-only workspace (`readOnly`).
- **Export Menu ([WorkspaceLayout.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/WorkspaceLayout.tsx), [DesignWorkspacePage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/workspace/DesignWorkspacePage.tsx))**:
  - Passed `sideElevationUrl={design.images?.elevation_side || undefined}` to `WorkspaceLayout` and added `"Side elevation (PNG)"` to both desktop and mobile Export menus when present.

### Commands Run & Test Results
- `npm --prefix frontend-v2 run build` -> **passed** (`tsc -b && vite build`, 0 errors).
- `npm --prefix frontend-v2 run lint` -> **passed** (`oxlint`, 0 errors, 107 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` -> **passed** (17 test files, 58 tests passed, including `billing_plans.test.tsx`).
- `python -m pytest -q tests/test_admin_api.py` -> **passed** (11 passed in 46.95s).
- Playwright verification (`take_r11b_step0_shots.py` with `ARCHAI_LLM_OFF=1`, `ARCHAI_USE_SQLITE=1`) -> **passed** with `CONSOLE_ERRORS: []`.

### Screenshots (`docs/handoff/r11/` and `docs/handoff/r12/`)
- `r11/side_elevation_toggle.png` — Real generated corner plot (`archi_40x68_modern_con_051e6a`, `"corner plot 40x68, link road on the right, 2 storey, 5 bedrooms"`) with `"Front (main road)"` | `"Side (link road)"` segmented control switched to Side (`*_side_elevation_2d_modern_box_frame.png`, caption `"SIDE ELEVATION (RIGHT LINK ROAD)"`).
- `r11/no_toggle_normal_plot.png` — Normal plot (`archi_35x65_modern_con_0137e5`) with no side-elevation toggle.
- `r11/r6b_forgot_sent.png`, `r11/r6b_reset_form.png`, `r11/r6b_reset_done.png`, `r11/r6b_link_expired.png` — R6b flow screenshots.
- `r12/table_dark.png`, `r12/table_light.png`, `r12/billing_not_configured.png` — R12 table & billing screenshots.

---

## R11b — Motion by Frequency of Use
### What Changed
- Created unified motion token file [motion.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/design-system/motion.ts) (`MOTION_DURATIONS`, `MOTION_EASE_OUT`, `MOTION_TRANSITIONS`) exported from [index.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/design-system/index.ts) and CSS custom properties (`--motion-fast: 120ms`, `--motion-medium-in: 180ms`, `--motion-medium-out: 120ms`, `--motion-rare: 500ms`, `--ease-out-expo`) in [index.css](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/index.css).
- Updated `@media (prefers-reduced-motion: reduce)` in [index.css](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/index.css) with `animation-play-state: paused !important` alongside `0.01ms` durations.

### Frequency Audit Table
| Component | Frequency | Before | After |
|---|---|---|---|
| [RoleAppShell.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/RoleAppShell.tsx) route transitions | High | `<AnimatePresence mode="wait"><motion.main>` 150ms fade + 6px rise on every route | Instant `<main>` render (zero entrance animation) |
| [RoleAppShell.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/RoleAppShell.tsx) sidebar & chevron | High | `transition-[width] duration-200` (layout animation) + `duration-200` | Removed width layout transition; chevron `duration-[120ms] ease-out` |
| [PublicLayout.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/PublicLayout.tsx) & `.animate-page-fade` | High | `page-fade 0.2s ease-out` on every route | `animation: none` (instant route swap) |
| [ElevationWorkspacePanel.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/workspace/ElevationWorkspacePanel.tsx) Front/Side switch | High | `<AnimatePresence mode="wait"><motion.img>` fade on switch | Instant `<img>` swap (zero tab-switch delay) |
| [LayoutPrimitives.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/design-system/LayoutPrimitives.tsx) `StatCard` hover | High | `duration-200` | `duration-[120ms] ease-out` (`transform` only) |
| [Modal.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/design-system/Modal.tsx) | Medium | Spring `stiffness: 400, damping: 30` + `0.16s` backdrop | `MOTION_TRANSITIONS.mediumIn` (180ms ease-out) / `mediumOut` (120ms) |
| [DetailDrawer.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/admin/components/DetailDrawer.tsx) & `.animate-slide-in-right` | Medium | Spring `stiffness: 380, damping: 32` / `0.35s` slide-in | `MOTION_TRANSITIONS.mediumIn` (180ms) / `mediumOut` (120ms) |
| Landing hero / `.animate-fade-rise` / `RefineFrame` | Rare | 0.5s–2s expressive animations | Preserved via `--motion-rare` (500ms) & paused under `prefers-reduced-motion` |

---

## R11c — Hick's Law & Postel's Law (incl. Step 0 R12 Review Fixes)
### Step 0 — R12 Review Fixes (built before screenshots)
- Ran `npm --prefix frontend-v2 run build` **first** before capturing Playwright screenshots against the freshly built `frontend-v2/dist`:
  - `docs/handoff/r12/table_dark.png` & `docs/handoff/r12/table_light.png` — Uniform row surfaces (`bg-[var(--surface-1)]`, no zebra striping) with tabular numerals.
  - `docs/handoff/r12/billing_not_configured.png` — Homeowner Billing & Plans showing `"Not set up"` badge and disabled `"Not available yet"` buttons.
  - `docs/handoff/r12/billing_architect.png` — Architect Billing & Plans showing only `Professional Verified` and `Studio` plans, with `Billing & Plans` visible in the sidebar.

### What Changed (Hick's Law)
- **New Design ([NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx))**:
  - Marked `"Write brief"` as `"Recommended"` among the three start methods (`Write brief`, `Guided form`, `AI interview`).
  - Tucked advanced overrides (`Authority override`, `Plot facing`, `Setbacks`) behind a collapsible `"More options"` toggle, keeping a single primary CTA (`Prepare design brief`).
- **Style Picker ([ElevationWorkspacePanel.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/workspace/ElevationWorkspacePanel.tsx))**:
  - Shows the top 5 styles matching the current style/family first, with a `"Show all 20 styles"` toggle button when more than 5 styles exist.
- **Sidebars ([RoleAppShell.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/RoleAppShell.tsx), [HomeownerLayout.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/HomeownerLayout.tsx), [ArchitectLayout.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/ArchitectLayout.tsx), [ContractorLayout.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/ContractorLayout.tsx), [AdminLayout.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/AdminLayout.tsx))**:
  - Added collapsible `SidebarGroup` support (auto-expanding when the active route is inside a collapsed group).
  - Limited top-level visible items to at most 7 per role (`Design` 7 / `Work` 7 / `Work & Contracts` 7), grouping `Account` (`Profile`, `Settings`, `Billing & Plans`, `Get Verified`/`Help`) and `More` for secondary pages.
  - Grouped Admin console into `Overview` (2) + `People` (4, default open) + collapsible `Content` (7), `Money` (2), `System` (5).

### What Changed (Postel's Law)
- Created [postel.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/utils/postel.ts) and [postel.test.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/__tests__/postel.test.ts) (22 Vitest tests):
  - `parsePlotInput`: accepts `"40x68"`, `"40 x 68"`, `"40'x68'"`, `"40×68"`, `"40 by 68"`, `"12 marla"`, `"1 kanal"`, returning `"40 ft x 68 ft, about 12 marla"` or explanatory errors.
  - `normalizePhone`: accepts `+92`, `0092`, `03xx` with spaces/dashes; explains digit count on error.
  - `normalizeCnic`: accepts 13 digits with or without dashes (`XXXXX-XXXXXXX-X`).
  - `parsePkrAmount`: accepts commas, `"Rs"`/`"PKR"`, `"lakh"`, `"crore"`, `"k"`, `"m"`.
  - `normalizeEmail` & `trimInput`: trims and lowercases emails, trims pasted inputs, explains what is missing instead of `"invalid"`.
- Wired normalisers into [NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx) (live plot preview under the plot input + trim on blur), [AuthPages.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/auth/AuthPages.tsx) (login, signup, forgot password emails), [ProfilePage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/account/ProfilePage.tsx) (phone), [VerificationPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/community/VerificationPage.tsx) (phone & CNIC), and [BudgetPlannerPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/BudgetPlannerPage.tsx) (PKR `"lakh"`/`"crore"`/commas with live parsed preview).

### Commands Run & Test Results
- `npm --prefix frontend-v2 run build` -> **passed** (`tsc -b && vite build`, 3.23s, run before all R11c screenshots).
- `npm --prefix frontend-v2 run lint` -> **passed** (`oxlint`, 0 errors, 109 warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` -> **passed** (18 test files, 80 tests passed, including 22 tests in `postel.test.ts`).
- Playwright R11c (`take_r11c_shots.py`, built `dist`) -> **passed** with `CONSOLE_ERRORS: []`.

### Screenshots (`docs/handoff/r11/` & `docs/handoff/r12/`)
- `r11/r11c_new_design_hick_postel.png` — `"Write brief RECOMMENDED"`, `40x68` -> `"Understood: 40 ft x 68 ft, about 12 marla"`, collapsed `"More options"`, grouped Homeowner sidebar.
- `r11/r11c_new_design_more_options.png` — `"More options"` expanded (`Authority override`, `Plot facing`, `Setbacks`) and `"1 kanal"` -> `"50 ft x 90 ft, about 1 kanal (20 marla)"`.
- `r11/r11c_budget_postel.png` — Budget Planner with `MORE (12)` auto-expanded on active route and `"8.5 lakh"` parsed live to `"PKR 850,000"`.
- `r11/r11c_sidebar_admin_grouped.png` — Admin sidebar grouped into `Overview`, `People`, `Content`, `Money`, `System`.
- **Templates (`r11c/templates_built.png`, `r11c/templates_viewer.png`)**: Not taken because no template card has built drawings yet (`python tools/build_templates.py` has not been run yet; verified on `/app/homeowner/templates` that 0 `"View design"` buttons are rendered).

---

## R11d — Doherty Threshold (< 400 ms) & Overall Appeal
### What Changed
- **30s Stale-While-Revalidate GET Cache ([swrCache.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/services/swrCache.ts), [swr_cache.test.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/__tests__/swr_cache.test.ts))**:
  - Added 30s TTL SWR cache with concurrent in-flight deduplication and prefix invalidation (`invalidateCache`).
  - Wired into [apiService.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/services/apiService.ts) (`getProjects`, `getTemplates`), [communityApi.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/services/communityApi.ts) (`getNotices`, `getMarketplaceCategories`, `getMarketplaceListings`, `getConversations`), and [release2Api.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/services/release2Api.ts) (`getDesigns`, `getBudget`, `getTracker`, `getVault`).
- **Sidebar Hover/Focus Prefetch ([routePrefetch.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/services/routePrefetch.ts), [RoleAppShell.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/RoleAppShell.tsx))**:
  - Prefetches both the lazy route chunk and its primary GET request on `onMouseEnter` / `onFocus` of sidebar links.
- **Content-Sized Route Skeleton ([App.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/App.tsx))**:
  - Upgraded `PageFallback` to render header + 4 KPI card skeletons + main panel skeleton instead of two plain bars.
- **Optimistic UI with Rollback & Error Toast**:
  - [ThreadPanel.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/community/ThreadPanel.tsx): appends optimistic message immediately on send; removes and restores draft + calls error toast on failure.
  - [NotificationsPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/community/NotificationsPage.tsx): marks one or all notices read immediately; rolls back items/unread count + shows danger toast on failure.
  - [BudgetPlannerPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/BudgetPlannerPage.tsx): updates/adds/deletes budget items and summary totals optimistically; rolls back + shows error toast on failure.

### Performance Before vs After (Playwright headless Chromium, local SQLite, built `frontend-v2/dist`)
| Page / Transition | Before `ready_ms` (FCP) | After `ready_ms` (FCP) | Notes |
|---|---|---|---|
| Landing (`/`) | 1729.0 ms (1640 ms) | **1107.9 ms** (1072 ms) | Cold first browser load; `HeroHouse` 3D deferred |
| Dashboard (`/app/homeowner`) | 1163.0 ms (244 ms) | **958.5 ms** (112 ms) | FCP 112 ms |
| Workspace (`/app/homeowner/new-design`) | 1022.6 ms (164 ms) | **1169.6 ms** (292 ms) | Hover-prefetched SPA click: **128.5 ms** |
| Marketplace (`/app/homeowner/marketplace`) | 760.5 ms (272 ms) | **716.8 ms** (192 ms) | SWR cached listings |
| Messages / Notices (`/app/homeowner/notifications`) | 1021.1 ms (136 ms) | **618.1 ms** (176 ms) | SWR cached notices |
| Admin Dashboard (`/admin`) | 801.5 ms (128 ms) | **840.4 ms** (196 ms) | FCP 196 ms |

### Commands Run & Test Results
- `npm --prefix frontend-v2 run build` → **passed** (`tsc -b && vite build`, 6.87s, run before after-measurements & screenshots).
- `npm --prefix frontend-v2 run lint` → **passed** (`oxlint`, 0 errors, 115 warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` → **passed** (21 test files, 93 tests passed, including 4 new tests in `swr_cache.test.ts`).
- Playwright R11d (`measure_r11d_after.py`) → **passed** (`CONSOLE_ERRORS: []`).

### Screenshots (`docs/handoff/r11/`)
- `r11/r11d_desktop_dark.png` — Homeowner dashboard at `1440x900` dark mode.
- `r11/r11d_desktop_light.png` — Homeowner dashboard at `1440x900` light mode.
- `r11/r11d_mobile_390.png` — Homeowner dashboard at `390x844` mobile viewport.

---

## R11e — Solid Drawing in the 3D Viewer (incl. Step 0)
- See full details in [solid-drawing-in-3d-viewer.report.md](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/solid-drawing-in-3d-viewer.report.md).
- **Step 0**: Fixed [Counter.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/components/reactbits/Counter/Counter.tsx) and [LayoutPrimitives.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/design-system/LayoutPrimitives.tsx) (`r11/r11d_mobile_390_fixed.png`).
- **3D Solid Drawing ([House3DViewer.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/components/architectural/House3DViewer.tsx))**: 42° FOV camera (`near: 0.5, far: 2200`), orbit damping & ground/wall clamping, soft contact shadow plane, `SSAOPass` behind `Quality: High` (off on phones), far-zoom `EdgesGeometry` outlines, and verified corner link road (`r11/solid3d_after.png`, `r11/corner_3d.png`).
- **Four checks**: `npx tsc -b` (0 errors), `npx vitest run --pool=threads` (26 files, 102 tests passed), `npm run build` (passed), `npx oxlint src` (0 errors, 118 warnings).



