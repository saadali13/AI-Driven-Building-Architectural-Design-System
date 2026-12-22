# Responsive 1 (`2026-12-07_responsive-1.md`): report

Date: 7 Dec 2026 · Branch: `feature/dec-2026-speed-design-history` · No commit made (handoff rule).
Status: **report ready** (waiting for approval before starting Phase 4b).

## What changed
1. **Responsive App Shell (`frontend-v2/src/layouts/RoleAppShell.tsx`)**:
   - Sidebar: full (`w-60`) at `>= 1280px` (`xl`), icon rail (`w-16`) at `768–1279px` (`md`), off-canvas drawer below `768px` (`hamburger` >= 44x44px, `Esc` closes, focus on open, swipe-left to close).
   - Top bar: search trigger visible on phones (44x44px icon button) alongside notifications bell and profile menu.
   - Phone bottom tab bar (`< 768px`) for the 4 main homeowner routes (`Overview`, `New design`, `Projects`, `Profile`) with `pb-24` clearance on `<main>`.
2. **Modals & Touch CSS (`frontend-v2/src/design-system/Modal.tsx`, `frontend-v2/src/index.css`)**:
   - Modals render as full-screen sheets below `640px` (`h-full sm:h-auto rounded-none sm:rounded-[12px]`).
   - Inputs/selects/textareas enforce `font-size: 16px` below `768px` (prevents iOS zoom); `.overflow-x-auto table` pins its first column sticky on phones.
3. **3D Viewer Touch & Code-Splitting (`frontend-v2/src/components/architectural/House3DViewer.tsx`, `frontend-v2/vite.config.ts`)**:
   - Added `touch-none` on the 3D canvas host, virtual left walk joystick + right drag-to-look pad on touch/narrow devices in `walk` mode, and `Quality: Eco / High` toggle (`Eco` default on `< 768px`: `512x512` shadow map, `1x` pixelRatio).
   - Split `three-vendor` (`702.09 kB` / `176.47 kB` gzip) and `charts-vendor` (`417.77 kB` / `119.57 kB` gzip) via `manualChunks`, reducing `House3DViewer` to `22.42 kB` and `CostEstimationPage` to `22.95 kB`.

## Page × Breakpoint Matrix (Playwright, isolated local SQLite `:8011` + Vite `:5175`, 3 seeded projects)
Breakpoints tested: `360x780`, `390x844`, `844x390`, `768x1024`, `1024x768`, `1366x768`, `1440x900`, `1920x1080`.
Screenshots saved in `docs/handoff/website-1/responsive/<page>_<w>x<h>.png` (**88 captures, 0 horizontal overflows**).

| Page | 360x780 | 390x844 | 844x390 | 768x1024 | 1024x768 | 1366x768 | 1440x900 | 1920x1080 |
|---|---|---|---|---|---|---|---|---|
| `landing` | OK (still hero) | OK (still hero) | OK | OK | OK (3D) | OK (3D) | OK (3D) | OK (3D) |
| `pricing` | OK | OK | OK | OK | OK | OK | OK | OK |
| `login` | OK | OK | OK | OK | OK | OK | OK | OK |
| `homeowner_dashboard` | OK (bottom bar) | OK | OK | OK (rail fixed) | OK (rail fixed) | OK | OK | OK |
| `new_design` | OK | OK | OK | OK | OK | OK | OK | OK |
| `my_projects` | OK (3 seeded) | OK | OK | OK | OK | OK | OK | OK |
| `planner_2d` | OK | OK | OK | OK | OK | OK | OK | OK |
| `elevation` | OK | OK | OK | OK | OK | OK | OK | OK |
| `viewer_3d` | OK | OK | OK | OK | OK | OK | OK | OK |
| `cost` | OK | OK | OK | OK | OK | OK | OK | OK |
| `settings` | OK | OK | OK | OK | OK | OK | OK | OK |

## Checks
- `npm --prefix frontend-v2 run build` → **passed** (`3533` modules, 0 errors).
- `npm --prefix frontend-v2 run lint` → **passed** (`oxlint`, 0 errors).
- `npm --prefix frontend-v2 test -- --pool=threads` → **10/10 files, 38/38 tests passed**.

## Known gaps
- `lighthouse` CLI is not installed on this machine, so Lighthouse mobile scores were not measured.
- 3D walkthrough touch-emulation screen recording/GIF was not captured (no generated 3D scene JSON was seeded in the fresh SQLite DB).
- Architect/contractor/admin pages are scheduled next in **Phase 4b / 4c**.
