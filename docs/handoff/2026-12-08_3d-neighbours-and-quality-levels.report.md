# Task R3e Report — Plot-Sized Neighbours, Live Compass, Quality Levels & Reloaded SUV

## Files Changed
- `frontend-v2/src/components/architectural/House3DViewer.tsx`:
  - **Plot-Sized Neighbour Houses (Instanced)**: Placed neighbour houses on the same street grid (`W × L` plot footprint, aligned to the subject's `frontSetback` building line) with 2 or 3 storeys, framed windows (`winFrameIM` + `winGlassIM`) on every street-facing and both side walls, main doors (`doorIM`), parapet coping lines (`copingIM`), boundary walls with road-side gates, front lawns, roof water tanks, yard trees, and 1-in-3 balconies or procedural porch cars — all instanced via `THREE.InstancedMesh`.
  - **Camera-Following Compass**: Computed live screen-space North angle (`north_angle_deg` minus camera azimuth via `cam.getWorldDirection`) inside `tick()` and rotated the `N` arrow directly via `compassRef` in both Orbit and Walkthrough modes.
  - **Quality: High / Medium / Low + FPS Overlay**: Replaced the `High`/`Eco` boolean with a 3-state `QualityLevel` (`high` | `medium` | `low`). `High` uses GLB cars, 2048 px `PCFSoftShadowMap`, and up to 2× DPR; `Medium` uses procedural cars, 1024 px `PCFSoftShadowMap`, and up to 1.5× DPR; `Low` uses procedural cars, 1024 px `BasicShadowMap`, and 1× DPR. Added a live FPS & Quality overlay in the bottom-left corner of the viewport.
  - **Reloaded `suv.glb`**: Verified the updated `/models/cars/suv.glb` loads cleanly with crisp windows and uniform `"paint"` body colour.

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 71 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (14 test files, 47 tests, exit 0).
- `python "...\scratch\take_r3e_shots.py"`: **passed** (exit 0), capturing 6 screenshots into `docs/handoff/3d-6/`.

## FPS Results (1 Kanal Corner Design)
- **Headless SwiftShader (CPU software WebGL)**:
  - `Quality: High`: **1 fps** (shown in overlay; software-rasterized 2048 px shadows + 3 GLB cars).
  - `Quality: Medium`: **0–1 fps** (shown in overlay).
  - `Quality: Low`: **2 fps** (shown in overlay).
- **Saad's Laptop (Chrome, hardware acceleration ON, target 45+ FPS on High)**: **Pending Saad's manual check** — open the 1 Kanal corner design on `Quality: High` and read the bottom-left FPS overlay.

## Screenshots (`docs/handoff/3d-6/`)
- `corner_angle1_high.png`, `corner_angle2_compass_rotated.png`, `corner_angle3_rear_aerial.png` — 3 angles of the 1 Kanal corner design showing plot-sized neighbour rows and the `N` arrow turning with camera azimuth.
- `porch_suv_reloaded_high.png` — Porch close-up on `Quality: High` with reloaded `suv.glb` + two sedans.
- `quality_medium.png`, `quality_low.png` — `Quality: Medium` (procedural cars) and `Quality: Low` with the live FPS overlay.

## Known Gaps / Decisions Needed
- Please read and record the hardware-accelerated Chrome FPS on Saad's laptop for `Quality: High` on the 1 Kanal corner design (`45+` target).
