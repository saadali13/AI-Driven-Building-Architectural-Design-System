# Task R25 Report — Hero 3D Only, Options Timeout & Authority Note, Opaque Top Bar

## What Changed
1. **Hero 3D Only (No Poster Ghosting)** ([frontend-v2/src/features/landing/LandingPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/landing/LandingPage.tsx), [frontend-v2/src/features/landing/HeroHouse.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/landing/HeroHouse.tsx)):
   - Removed the static poster image from the default hero render path so no two houses ever blend. Shows a plain dark placeholder frame (`bg-[#0B1014]/75`) until WebGL 3D is ready, then fades in `<HeroHouse />` over `300 ms` with R13b auto-rotate enabled on desktop and mobile.
   - Falls back to the static picture **only** when WebGL is unavailable or fails (`webglFailed`).
   - Updated `HeroHouse.prepare()` to keep the plot lawns, driveway, boundary walls, and trees, drop the oversized horizon disc/neighbour grid, and add a plot-width front street, dashed centre line, concrete kerbs, and footpath verge.
2. **Layout Options 20s Timeout + Retry & Authority Assumed Note** ([frontend-v2/src/features/homeowner/NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx), [frontend-v2/src/features/homeowner/LayoutOptionsPicker.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/LayoutOptionsPicker.tsx), [frontend-v2/src/features/homeowner/BriefReviewGate.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/BriefReviewGate.tsx)):
   - Added a `20 s` timeout to `fetchLayoutOptionsForPrompt` (and fixed a duplicate-fetch ref dependency) so `"Preparing Layout A / B / C options..."` never spins indefinitely; on timeout it displays `"Layout options are taking longer than usual"` with a **Retry** button while keeping **Approve & Generate** usable.
   - Added an amber **"Authority assumed: … Please confirm."** note with an inline authority selector (`LDA`, `CDA`, `DHA`, `RDA`, `Bahria Town`) next to the `"Rules applied"` badge whenever no authority was stated in the brief; hidden when the user states an authority.
3. **Opaque App Top Bar** ([frontend-v2/src/layouts/RoleAppShell.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/layouts/RoleAppShell.tsx)):
   - Replaced `glass-panel bg-surface` on `<header>` with solid `bg-[var(--surface-1)]` so scrolled content never bleeds through in dark or light theme.

## Verification (Four Checks)
- `npx tsc -b` (in `frontend-v2/`): **passed** (0 errors).
- `npx oxlint src` (in `frontend-v2/`): **passed** (0 errors, 121 pre-existing warnings).
- `npx vitest run --pool=threads` (in `frontend-v2/`): **28 test files passed, 108 tests passed** (added R25 authority-assumed + timeout/Retry test in `rules_applied_r24b.test.tsx`).
- `npm --prefix frontend-v2 run build`: **passed** (`tsc -b && vite build` built in `3.50s`).

## Screenshots (`docs/handoff/r25/`)
- Hero desktop `1440px` (`0.3 s`, `1.0 s`, `3.0 s`): [hero_desktop_03s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/hero_desktop_03s.png), [hero_desktop_10s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/hero_desktop_10s.png), [hero_desktop_30s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/hero_desktop_30s.png) — dark placeholder at `0.3 s`, rotating 3D house with road/kerbs/trees at `1.0 s` and `3.0 s`, never two houses.
- Hero mobile `390px` (`0.3 s`, `1.0 s`, `3.0 s`): [hero_mobile_03s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/hero_mobile_03s.png), [hero_mobile_10s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/hero_mobile_10s.png), [hero_mobile_30s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/hero_mobile_30s.png).
- Brief Review (`Layout A/B/C` loaded + `Rules applied` + `Authority assumed` + `Non-standard plot`): [brief_rules_dark.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/brief_rules_dark.png), [brief_rules_light.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/brief_rules_light.png), [brief_rules_mobile_390.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/brief_rules_mobile_390.png) (`390 px` wide).
- Opaque top bar while scrolled: [topbar_scroll_dark.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/topbar_scroll_dark.png), [topbar_scroll_light.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25/topbar_scroll_light.png).
