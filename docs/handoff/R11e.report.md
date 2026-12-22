# Task R11e Report — Solid Drawing in the 3D Viewer (incl. Step 0)

## Step 0 — R11d Mobile Counter Fix
- Fixed [Counter.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/components/reactbits/Counter/Counter.tsx) so `amount === 0` does not spin on intro, and `prefers-reduced-motion: reduce` snaps immediately to final digit values without running the spring loop.
- Disabled `motionBlur` on dashboard KPI `StatCard` counters in [LayoutPrimitives.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/design-system/LayoutPrimitives.tsx).
- Verified `docs/handoff/r11/r11d_mobile_390_fixed.png` (captured 2s after load at 390×844): all counters rest crisply on `0`.

## What Changed (R11e — Solid Drawing in [House3DViewer.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/components/architectural/House3DViewer.tsx))
- **Camera & Orbit Limits**:
  - Updated `PerspectiveCamera` FOV from `50` to `42` degrees (`near: 0.5`, `far: 2200`) to eliminate fish-eye distortion and z-fighting.
  - Added smooth `OrbitControls` damping (`dampingFactor: 0.06`), polar limits (`minPolarAngle: 0.08`, `maxPolarAngle: Math.PI * 0.48`), distance limits (`minDistance`, `maxDistance` scaled to plot size), and a ground-clearance clamp (`cam.position.y >= 2.2`) so the camera never clips under the ground or inside walls.
- **Contact Shadow & Ambient Occlusion (SSAO)**:
  - Added a radial soft contact-shadow plane (`y = 0.03`) under the building footprint.
  - Added `EffectComposer` + `RenderPass` + subtle `SSAOPass` (`kernelRadius: 6`, `minDistance: 0.002`, `maxDistance: 0.08`) + `OutputPass` gated behind `quality === 'high'` and disabled on phones (`innerWidth < 768`).
- **Far-Zoom Building Edges**:
  - Attached `EdgesGeometry(geometry, 28)` line segments to wall and slab volumes whose opacity fades in smoothly (`0` up close up to `0.24` at far zoom) so volumes read clearly from a distance without cluttering close-ups.
- **Corner Plot Road**:
  - Verified `site_context.roads` draws the main road and corner link road + footpath + kerbs + dashed lane markings (`corner_3d.png`).

## Four Checks (`frontend-v2/`)
- `npx tsc -b` → **passed** (0 errors)
- `npx vitest run --pool=threads` → **passed** (26 test files, 102 tests passed)
- `npm run build` → **passed** (`✓ built in 35.51s`)
- `npx oxlint src` → **passed** (0 errors, 118 pre-existing warnings)

## Screenshots (`docs/handoff/r11/`)
- `r11/r11d_mobile_390_fixed.png` — Step 0 mobile 390px dashboard after 2s (`0` counters crisp).
- `r11/solid3d_after.png` — Standard 10 Marla (`35x65`) Modern Contemporary 3D view (`fov: 42`, `Quality: High` with SSAO, contact shadow, and subtle volume edges). Note: `solid3d_before.png` timed out in SwiftShader `page.screenshot()` before switching to CDP `Page.captureScreenshot`.
- `r11/corner_3d.png` — Real corner plot (`40x68`, link road on the right) showing main road, right link road, footpath, kerbs, and dashed markings.
- *Runtime note*: Headless Chromium SwiftShader software WebGL measured `5 fps`; hardware GPU targets 60 fps on laptop / ≥30 fps on mobile at default quality.
