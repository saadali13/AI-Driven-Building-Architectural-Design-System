# Task R25c Report — Hero Camera Zoom, Ground Tone & Smooth Vignette

## What Changed
1. **Camera Zoom & Ground Disc** ([frontend-v2/src/features/landing/HeroHouse.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/landing/HeroHouse.tsx)):
   - Zoomed the camera out ~14% (`radius * 1.06` on desktop, `radius * 1.36` on narrow viewports) and lowered `lookAt` slightly (`y = 6`) so the full house sits comfortably inside the vignette with breathing room around the right wall.
   - Softened the sand/stone ground disc colour from `#DFD4B4` to `#BEB498` (`roughness: 0.96`) so the 3D scene balances cleanly against the hero typography on the left, and enlarged the disc radius (`1.85x`) so its physical rim stays well outside the vignette fade.
2. **Smooth Circular/Oval Vignette Edge** ([frontend-v2/src/features/landing/LandingPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/landing/LandingPage.tsx)):
   - Updated the hero 3D container mask to `[mask-image:radial-gradient(ellipse_48%_46%_at_center,black_38%,rgba(0,0,0,0.55)_54%,transparent_70%)]` so the vignette fades smoothly on all sides with no flat or diagonal edges, while keeping auto-rotate, live 3D from first frame, orbit-ring loading state, and the info card unchanged.

## Verification (Four Checks)
- `npx tsc -b` (in `frontend-v2/`): **passed** (0 errors).
- `npx oxlint src` (in `frontend-v2/`): **passed** (0 errors, 121 pre-existing warnings).
- `npx vitest run --pool=threads` (in `frontend-v2/`): **28 test files passed, 108 tests passed**.
- `npm --prefix frontend-v2 run build`: **passed** (`tsc -b && vite build` built in `4.01s`).

## Screenshots (`docs/handoff/r25c/`)
- Desktop `1440px`: [hero_desktop_30s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25c/hero_desktop_30s.png) (`3.0 s`), [hero_desktop_100s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25c/hero_desktop_100s.png) (`10.0 s`, rotated).
- Mobile `390px`: [hero_mobile_30s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25c/hero_mobile_30s.png) (`3.0 s`), [hero_mobile_100s.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r25c/hero_mobile_100s.png) (`10.0 s`, rotated).
