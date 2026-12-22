# Task R3d Report — Roads, Compass, Shaped Plots, GLB Cars, Neighbours, Brief Box & Authority Chip

## Files Changed
- `frontend-v2/src/components/architectural/House3DViewer.tsx`:
  - **Roads & Corner Plots**: Added `site_context` to `Scene3D`. Rendered the main front road (`y < 0`) with `width_ft`, kerbs, footpath, and instanced dashed centre line; on corner plots (`site_context.corner`), added the left/right `link` road meeting the main road at the front corner with its own kerbs, footpath, and dashed centre line. Gate remains on the main road only.
  - **Compass & Sun**: Added `North-facing` / `<Facing>-facing` chip beside the time-of-day buttons, top-left `N` compass arrow rotated by `-north_angle_deg`, and `getSunPosForCompass()` orienting morning (East) and evening (West) sun directions from `site_context.north_angle_deg`.
  - **Shaped Plots**: Added `site_context.plot_polygon` support for polygon lawn extrusion and perimeter boundary wall segments (with front gate cutout).
  - **Real GLB Cars**: Added cached `loadCarGlb()` for `/models/cars/sedan.glb`, `suv.glb`, and `supercar.glb`; selects `suv.glb` for `car_suv`, `supercar.glb` for first car when brief mentions `"sports car"` / `"super car"`, alternates `sedan`/`suv` when 2+ cars share a porch, recolours only `"paint"`, clamps scale within the porch/furniture bounds, and keeps procedural car as fallback.
  - **Instanced Neighbour Rows**: Replaced 5 plain boxes with `InstancedMesh` rows of 2-storey neighbour houses (muted stucco/brick facades, parapets, balconies, window grids, roof water tanks, boundary walls + gates on their road side, and yard trees) that skip roads and the subject plot.
- `frontend-v2/src/features/workspace/BriefBanner.tsx`:
  - Styled "Your brief" as a dark `#14181C` card with `1px` `rgba(255,255,255,0.08)` border, `3px` `#C6F35E` left accent bar, `#E8ECEF` text, and `#8A949C` `"YOUR BRIEF"` label (used in both Workspace and New Design).
- `frontend-v2/src/features/workspace/DesignWorkspacePage.tsx`:
  - Fixed authority chip to read `design.authority || design.site_plan?.bylaw?.authority || design.bylaws_authority` and append `(assumed)` only when `design.notices` contains an assumption notice.
  - Updated refine/variation toast to read `res?.summary || res?.assistant_message` so society-switch summaries display accurately.
  - Passed `brief={design.brief || design.prompt}` to `House3DViewer`.

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 71 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (14 test files, 47 tests, exit 0).
- `python "...\scratch\take_r3d_shots.py"`: **passed** (exit 0):
  - **1 Kanal DXF Export** (`POST /api/export/dxf` with `{project_id}`): downloaded `archi_50x90_modern_con_0adf02_plans.dxf` (`232,647` bytes, `672` entities, 14 layers including `A-DOOR`, `A-GLAZ`, `A-FURN`, `A-FURN-CARS`, `A-WALL`, `A-STRS`), rendered to `dxf_viewer_1kanal.png`.
  - **Performance (`Quality: High`, SwiftShader headless software WebGL)**: `1k_modern` (corner + instanced neighbours + 3 GLB cars) = **3 FPS**; `7m_spanish` (1 GLB sedan) = **7 FPS** (hardware GPU will be substantially higher; neighbour rows use `InstancedMesh`).

## Screenshots (`docs/handoff/3d-5/`)
- `cda_header_and_brief_box.png` — `Authority: CDA` chip + dark `#14181C` `"YOUR BRIEF"` card.
- `dxf_viewer_1kanal.png` — 1 Kanal DXF rendered with doors, windows, furniture, and 3 cars.
- `corner_north_facing.png` — Corner plot (main + left link road), `North-facing` chip, `N` arrow pointing down.
- `porch_suv_sedan.png` — Porch close-up showing GLB SUV + 2 sedans with distinct `"paint"` colours.
- `neighbour_rows.png` — Aerial view of instanced 2-storey neighbour rows, balconies, tanks, and trees.
- `south_facing.png` — South-facing Spanish design (`N` arrow pointing up) with GLB sedan.

## Known Gaps / Decisions Needed
- SwiftShader software WebGL reports 3–7 FPS on `Quality: High` with 23–25k-triangle GLB car models + 2048px shadows; hardware GPU FPS should be checked on Saad's laptop.
- `plot_polygon` rendering was implemented from `scene3d.py`'s `site_context.plot_polygon` contract; no irregular polygon design existed in `output/web_generated/` to screenshot directly.
