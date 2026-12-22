# Task R10a Report — Public Site React Bits & R9d Review Fixes

## What Was Changed
- **Step 0a (`frontend-v2/src/utils/labels.ts`)**: Added shared `formatLabel()` helper (`"grey_structure"` -> `"Grey structure"`, `"on_site"` -> `"On site"`) and applied it to:
  - `BudgetPlannerPage.tsx` (category bars, category `<select>`, and table)
  - `ConstructionTrackerPage.tsx` (`latest_stage` and site-log `stage`)
  - `ContractorReportsPage.tsx` (`latest_stage` and site-log `stage`)
  - `ContractorTeamPage.tsx` (team `trade` `<select>`/table and equipment `status` `<select>`/chip)
- **Step 0b (`MarketplacePage.tsx`, `MessagesPage.tsx`, `MyListingsPage.tsx`)**: Updated admin feature-off titles from `"... is coming soon"` to `"Marketplace is switched off"` and `"Messaging is switched off"`.
- **Step 0c (`frontend-v2/src/features/shared/PlannedPage.tsx`)**: Verified `PlannedPage.tsx` is unused by any route (kept in place; flagged for Saad to delete).
- **Step 1 — `CardNav` (`frontend-v2/src/components/reactbits/CardNav/CardNav.tsx`, `CardNav.css`, `frontend-v2/src/layouts/PublicLayout.tsx`)**:
  - Ported `CardNav` to TypeScript, replaced `@hugeicons` with `lucide-react` `ArrowUpRight`, and replaced the public header + mobile drawer in `PublicLayout.tsx`.
  - Cards link strictly to existing routes (`Product`: Features, How it works, Design gallery; `For professionals`: Marketplace, Get verified; `Help`: Help & support, Privacy, Terms); `cta` (`"Start designing"`) routes to `/signup` or the signed-in user's role dashboard; follows `useTheme().resolved`, `accentColor="#C6F35E"`, `openOn="click"`.
- **Step 2 — `SpecularButton` (`frontend-v2/src/components/reactbits/SpecularButton/SpecularButton.tsx`, `SpecularButton.css`)**:
  - Ported `SpecularButton` to TypeScript and applied it ONLY to the landing hero's `"Start designing"` button (`LandingPage.tsx`) and the bottom `FinalCta` `"Start designing"` button (`LandingSections.tsx`), with `lineColor="#C6F35E"`, `tint="#C6F35E"`, `size="lg"`.
- **Step 3 — `ScrollExpand` (`frontend-v2/src/components/reactbits/ScrollExpand/ScrollExpand.tsx`, `ScrollExpand.css`, `LandingPage.tsx`)**:
  - Ported `ScrollExpand` to TypeScript and added it right after the hero in `LandingPage.tsx` (`useWindowScroll`, `src="/gallery/10m/photo_3d.webp"`, `title="From a one-line brief to a buildable house"`, short summary + `"See the gallery"` link to `/gallery`).
  - Disabled pinning/expansion (`enabled={false}`) on phones (`< 768px`) and when `prefers-reduced-motion` is enabled; compatible with Lenis smooth scroll.
- **Step 4 — `AccordionGallery` (`frontend-v2/src/components/reactbits/AccordionGallery/AccordionGallery.tsx`, `AccordionGallery.css`, `LandingSections.tsx`)**:
  - Ported `AccordionGallery` to TypeScript (GSAP-powered, no `picsum.photos` defaults) and replaced the landing page's `HouseGallery` card grid (`!asPage`) with 6 real items from `useGalleryManifest` (`"<Plot> - <Style>"`, linking to `/gallery#<id>`, `accentColor="#C6F35E"`, `grayscale`, `trigger="hover"`, `height={460}`). Full `/gallery` page (`asPage={true}`) remains unchanged.

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 89 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (15 test files, 48 tests, exit 0).
- `python "...\scratch\take_r10a_shots.py"`: **passed** (exit 0).

## Screenshots (`docs/handoff/r10/`)
- `r10a_hero_dark_desktop.png` / `r10a_hero_light_desktop.png` — Desktop (1280px) Hero + `CardNav` + `SpecularButton` in dark and light themes.
- `r10a_cardnav_open_dark.png` — Expanded `CardNav` showing `Product`, `For professionals`, and `Help` cards.
- `r10a_scrollexpand_dark.png` — `ScrollExpand` section expanding `/gallery/10m/photo_3d.webp`.
- `r10a_accordion_dark.png` / `r10a_accordion_light.png` — `AccordionGallery` on the landing page in dark and light themes.
- `r10a_hero_dark_mobile.png` / `r10a_cardnav_open_mobile.png` — Mobile (390px) hero + `CardNav` narrow menu.

## Known Gaps / Decisions Needed
- `frontend-v2/src/features/shared/PlannedPage.tsx` is no longer used by any route and can be deleted by Saad.
- No commit was made per instructions.
