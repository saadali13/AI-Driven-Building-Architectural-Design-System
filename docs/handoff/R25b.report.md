# Task R25b Report — Live 3D Hero Matching Original Poster Diorama

## What Changed
1. **Diorama Ground, Road, Kerbs & Trees Matching Original Poster** ([frontend-v2/src/features/landing/HeroHouse.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/landing/HeroHouse.tsx)):
   - Removed the flat green horizon ground (`built.ground`) and `Floor` grid helper.
   - Added a circular sandy/stone ground disc (`#DFD4B4`), front grass verge (`#8AAF54`), front street (`#53585F`) with concrete kerbs (`#C6C2B6`) and dashed centre line (`#F3F4F6`), plus **6 trees** framing the plot and street verge (`addHeroTree`).
   - Matched the elevated front-right 3/4 camera angle (`Rig`), warm sunlight from front-left/above (`#FFF4DF`), and R13b auto-rotate (`0.5 RPM`, pause on drag/off-screen/hidden-tab, `prefers-reduced-motion` respected).
2. **Orbit-Only Loading State & Radial Vignette Mask** ([frontend-v2/src/features/landing/LandingPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/landing/LandingPage.tsx)):
   - Removed the bordered empty placeholder box; while loading (`!ready3D`), only the existing faint orbit ring (`hero-orbit`) and glow (`hero-orb`) are shown, then the 3D canvas fades in over `300 ms`.
   - Applied `[mask-image:radial-gradient(ellipse_at_center,black_44%,transparent_72%)]` to `hero-3d-container` on both desktop and mobile so the circular ground and road fade smoothly into the dark Night Studio stage with no hard cuts.
   - Static poster fallback renders **only** if WebGL is unavailable or fails (`webglFailed`).

## Unused Poster File Kept for Saad
- `frontend-v2/public/gallery/10m/3d_front_right.webp` (referenced only in `siteFacts.ts` as the WebGL-failure fallback `HERO_HOUSE.poster` and in the gallery; left untouched on disk per instructions).

## Visual Comparison: Original Poster vs Live 3D (3 s)
| Reference (`3d_front_right.webp`) | Live 3D Hero (`hero_desktop_30s.png`) |
|---|---|
| ![Original Poster](../../frontend-v2/public/gallery/10m/3d_front_right.webp) | ![Live 3D 3s](./r25b/hero_desktop_30s.png) |

## Verification (Four Checks)
- `npx tsc -b` (in `frontend-v2/`): **passed** (0 errors).
- `npx oxlint src` (in `frontend-v2/`): **passed** (0 errors, 121 pre-existing warnings).
- `npx vitest run --pool=threads` (in `frontend-v2/`): **28 test files passed, 108 tests passed**.
- `npm --prefix frontend-v2 run build`: **passed** (`tsc -b && vite build` built in `3.88s`).

## Timed Screenshots (`docs/handoff/r25b/`)
- Desktop `1440px`: [hero_desktop_03s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25b/hero_desktop_03s.png) (`0.3 s`, orbit only), [hero_desktop_10s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25b/hero_desktop_10s.png) (`1.0 s`, 3D faded in), [hero_desktop_30s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25b/hero_desktop_30s.png) (`3.0 s`), [hero_desktop_100s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25b/hero_desktop_100s.png) (`10.0 s`, rotated).
- Mobile `390px`: [hero_mobile_03s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25b/hero_mobile_03s.png) (`0.3 s`), [hero_mobile_10s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25b/hero_mobile_10s.png) (`1.0 s`), [hero_mobile_30s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25b/hero_mobile_30s.png) (`3.0 s`), [hero_mobile_100s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25b/hero_mobile_100s.png) (`10.0 s`, rotated).
