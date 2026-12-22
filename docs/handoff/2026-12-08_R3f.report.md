# Task R3f Report — "House only" View, Speed Optimizations & Slow-Graphics Note

## Files Changed
- `frontend-v2/src/components/architectural/House3DViewer.tsx`:
  - **"House only" Toggle**: Added a `"House only"` button in the 3D toolbar next to `Show floors:` (persisted per design in `localStorage` via `archicraft_house_only_<sceneUrl>` inside `try/catch`, default `false`). Toggling it hides/shows `surroundGroup` (neighbour houses, roads, kerbs, footpaths, centre lines), the outer 1500 ft `ground` ring, and `cloudsGroup`, swaps to a plain neutral `#D5D9DF` ground pad (`plainGround`), and frames the orbit camera tightly on the house without rebuilding geometry. Walkthrough remains walkable on `plainGround`.
  - **Speed Optimizations**:
    - Added `mergeStaticGroup()` using `BufferGeometryUtils.mergeGeometries` (`three/examples/jsm/utils/BufferGeometryUtils.js`) to merge static road/kerb/footpath meshes per material inside `surroundGroup`.
    - Disabled neighbour shadow casting (`castShadow = false` on all neighbour `InstancedMesh`es) so shadows come only from the subject house.
    - Capped `devicePixelRatio` at `1.5` (`1.0` on `Quality: Low`).
    - Skipped expensive `PMREMGenerator(new RoomEnvironment())` IBL on `Quality: Low` (boosting `hemi` fill by `+0.35` instead).
    - Eliminated per-frame `new THREE.Vector3()` allocations in `tick()` using pre-allocated scratch vectors.
  - **Slow-Graphics Note**: Added a 5-second streak tracker (`nextFps < 15` for 5 consecutive ticks) that renders `"Slow graphics: turn on hardware acceleration in Chrome settings, or use Quality: Low / House only."` below the viewer.

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 71 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (14 test files, 47 tests, exit 0).
- `python "...\scratch\take_r3f_shots.py"`: **passed** (exit 0), capturing 4 screenshots into `docs/handoff/3d-7/`.

## FPS Before / After (1 Kanal Corner Design)
- **Headless SwiftShader (CPU software WebGL, Playwright)**:
  - Before (`R3e`): `Quality: High` = **1 fps**, `Quality: Low` = **2 fps**.
  - After (`R3f`): `Quality: High` (Full street / House only) = **1 fps**, `Quality: Low` (House only) = **2 fps**, `Quality: Low` (Full street) = **3 fps** (SwiftShader software rasterizer is CPU-bound on 1440×900 WebGL fragments).
- **Saad's Laptop (Chrome, hardware acceleration ON)**: **Pending Saad's manual check** (target: `30+` fps on `Low`, `45+` fps on `High` with `"House only"`).

## Screenshots (`docs/handoff/3d-7/`)
- `full_street_high.png`, `house_only_high.png` — `"House only"` OFF vs ON on `Quality: High` with FPS overlay.
- `house_only_low.png`, `full_street_low.png` — `"House only"` ON vs OFF on `Quality: Low` with FPS overlay.

## Known Gaps / Decisions Needed
- Hardware-accelerated laptop FPS (`30+` on Low, `45+` on High with House only) needs to be confirmed on Saad's Chrome session.
