# Backend queue owned by Claude (supervisor) - engine work in generation/ (5 Dec 2026)
Antigravity does NOT touch generation/, data/, output/. Claude edits these directly, with backups in
_backup_6dec/, CRLF kept, tests run before/after, and a short note per item below.

1. [ ] Fix the 17 failing engine tests (style catalogue 14 -> 20, quality gate kitchen/air-well/porch sizes,
       bathroom count, synthesize_from_prompt missing "plot" key, g4 door-to-nowhere).
2. [ ] Drawing-1 (docs/handoff/2026-12-06_drawing-1.md): plan sheets are drawn by generation/drawing_renderer.py
       (car = _draw_car) and gemini_cad_engine.draw_furniture_item (line ~512). Chairs with backrests, 4/6/8-seat
       dining, furniture for every room type, user-requested furniture, dimension strings on two sides, title block.
       Known bug seen: "REAR COURT 0'-3\" x 17'" sliver room in 1 kanal plan -> drop/merge slivers < 3 ft.
3. [ ] Plan quality-1 (room sizes by plot, CDA coverage, full first floor, facing, solver called once).
4. [ ] Bench-1 script (15 briefs, speed + quality numbers).
5. [ ] Elevation-1 (materials, depth, shadows, Pakistani proportions) in generation/plan_elevation.py.
6. [ ] 3D-1 backend part: scene data (materials per element, window frames, roof types matching elevation),
       GLB export. Frontend viewer part goes to Antigravity.
7. [ ] Speed 3 backend: return the plan first, render the rest in the background (job events).
8. [ ] Real cost: city rates with dates, three finishes, ranges.

## Log
- 7 Dec: Drawing-1 part 1 DONE (Claude). Files: generation/drawing_renderer.py (_draw_car rewritten: superellipse
  body, ground shadow, tinted glass + reflection, roof, pillars, mirrors, lamps, tyres; sedan/SUV/compact),
  generation/furniture_catalog.py (dining chairs = seat + backrest, table top inner edge, 4/6/8 seats),
  generation/room_furnisher.py (_dining scans a 1 ft grid; 8-seat in big dining rooms; "TV LOUNGE / DINING"
  now gets a dining set). Backups: _backup_6dec/claude/. Checked on 1 kanal + 10 marla saved designs.
  Tests (VM): drawing model/semantics/programme tests pass except DXF export (ezdxf not installed in VM only).
- 7 Dec: Diversity/validity check (program_solver.solve, variants 0-2):
  5 marla LDA: all PASS (score 0.985); variants 1 and 2 have identical room sizes (mirror only).
  10 marla LDA: all PASS (score 1.0, 0 errors, 0 warnings, no slivers); positions differ but bedroom sizes are
  identical in all 3 (11'2"x15', 12'6"x9'6", 12'6"x13'6", 11'2"x15') - typology ids differ only in mirror (m0/m1),
  porch side (p0/p1) and kitchen side (KL/KR). => "new variation" = flips, not new designs.
  ~60 s per solve in the VM. TODO in plan-quality-1: variants must differ in zoning (stair position, kitchen
  front/back, lounge-centred vs corridor, courtyard/OTS position); offer mirror as a separate "flip" button;
  vary room proportions within size targets; dedupe variants that are mirrors of each other.
- 7 Dec (2): 2D drawing part 2 DONE. drawing_model.py: upper-floor TERRACE/BALCONY/ROOF -> "terrace_tiles"
  (paved 2 ft grid), upper-floor OPEN/lawn -> "open_below" (plain, dashed outline) - fixes "terrace looks like
  grass". drawing_renderer.py: lawn = soft green wash + grass tufts (LineCollection, fast), new _draw_tree
  (shadow, layered canopy, trunk). room_furnisher.py: trees along every lawn (1 per ~14 ft), prayer room
  (mats with mihrab arch + low shelf), gym (treadmill, bench, dumbbell rack), store/pantry shelving.
  furniture_catalog.py: prayer_mat, low_shelf, storage_shelving, treadmill, weight_bench, dumbbell_rack.
  Render time per floor unchanged (~6 s GF at 110 dpi in VM). Drawing tests: 13 passed, 14 skipped.
NEXT: label collision with furniture, dimension strings on two sides, title block; then plan-quality-1;
      then 3D scene data (materials, terrace vs lawn, trees, cars, furniture) + elevation-1; speed 3.
- 7 Dec (3): room labels avoid furniture (drawing_model adds room_bbox to labels; drawing_renderer moves a
  label to the nearest furniture-free spot on a 0.5 ft grid inside the room). Checked 1 kanal + 10 marla.
  Demo hosting: frontend-v2/vite.config.ts allowedHosts '.trycloudflare.com' for server + preview (preview
  reuses the /api proxy). Backup _backup_6dec/claude/vite.config.ts.bak.
- 7 Dec (4): program_solver.py: _room_set_key + _diverse_order. Valid layouts are re-ordered so variants
  0..k each show a different room set (rooms + sizes per floor, mirror/flip-invariant); mirrors/flips of a set
  already shown come only after all distinct sets. Check (5 marla LDA, variants 0-3): 0 and 1 are different
  room sets, 2 and 3 are their mirrors -> the search currently yields only 2 distinct room sets for 5 marla.
  Real variety needs new zoning families in the generator (plan-quality-1). Backup _backup_6dec/claude/.
- 7 Dec (5): program_solver._variants: tiered order - every arrangement (suites, service stack, porch side,
  rear stair use, porch overlap) in the preferred orientation first, mirror images after. Result 5 marla:
  variants 0-3 are 4 non-mirror layouts (2 room-size sets x 2 suite arrangements); before, 2 of 4 were mirrors.
  10 marla variant 0 unchanged (same chosen layout, PASS 1.0). Solve time unchanged or lower.
  STILL TODO (variety): bedroom widths are the same in every variant (band solver fixes column widths) ->
  add width/proportion alternatives per band and new zoning families (stair centre vs side, kitchen front).
  Saad to run the 4 solver test files on the laptop.
- 7 Dec (6): plan_elevation.py text sizes raised (datum labels 11 pt, height/plot width 11 pt, title 13 pt,
  opening tags 7.5 pt; xlim widened) - "front elevation text is not visible" fixed. Backup in _backup_6dec/claude.
  Floor-plan issues seen in Saad's new 1 kanal (Spanish, CDA): small-room label clutter (bath/dressing dims
  overlapping), bedrooms 10'8" x 13' on 1 kanal, first floor only 2 bedrooms + huge front terrace, 50'x4'
  corridor, dining 10'4" x 20'. -> plan-quality-1 + small-room label rule (shrink font / drop dims line /
  abbreviate when the room is under ~8 ft wide).
NEXT (major): elevation-2 overhaul (materials, depth, shadows, real proportions, per-style detailing) and
  3D scene data overhaul (materials per element, roofs matching the elevation style).
- 7 Dec (7): Saad's small-plot tests.
  * brief_parser.normalise_brief: "2.5 storeys" / "2 and a half storey" -> "2 storeys with a roof room"
    (was read as "5 storeys" -> "RDA allows at most 3"). CRLF kept.
  * plan_geometry_engine: a lounge/dining/drawing room whose only open wall is taken by its door (>= 4 ft onto a
    verandah) is now a WARNING "DAYLIGHT_VIA_GLAZED_DOOR" instead of a LANDLOCKED error -> 4 marla 18x50 Karachi
    3 storeys now designs (was "TV lounge touches verandah... no window fits"). Bedrooms still need windows.
  * program_solver.plan_bands: compact minimum bands for no-car/no-drawing plots (4 + 9.5 + 10 ft).
  * STILL FAILS: 3 marla 20x34 (24 ft buildable after 5+5 ft setbacks). Cause: narrow-plot mode puts the kitchen
    in the front band (min 11 ft) -> needs >= 30.5 ft. TODO: tiny-plot typology (kitchen/open kitchen at the
    rear or beside the lounge, stair at the side, bedrooms upstairs) for plots < ~26 ft buildable depth.
  * Website shows only "Use a larger plot or reduce the number of rooms." -> the engine should return concrete
    options (e.g. "drop the ground-floor bedroom", "3 storeys") - part of the same TODO.

## 7 Dec (8) — 2 kanal fix, speed, elevation text
- 2 kanal (75x120, DHA) failed "no arrangement fits 64.25 ft". Cause: with a 64 ft wide house every room must open off one lounge (max 24 ft), impossible. Fix (program_solver): `_narrow_site` + `WIDE_HOUSE_W=(52,46)`: a plot wider than 52 ft inside setbacks is planned 52 then 46 ft wide, the rest is a SIDE LAWN (`Site.lawn_strips`, drawn by `_outdoor_frame`). Result: designs in 42 s (was a 129 s failure).
- Speed: profiler showed 80% of each layout check was furniture collision tests in shapely. `plan_geometry_engine._Placer._ok` now uses rectangle arithmetic first (`_collides_bb`, cached obstacle bounds), same answers. Layout check 1.48 s -> 0.47 s.
- Solver stops once `ENOUGH_VALID=8` valid layouts are found (after max_evals//3). 12 marla solve 15 s.
- Render: 3D views and roof+composite sheets drawn in 2 spawn worker processes while the main process draws floor plans (`_render_pool`, ARCHAI_PARALLEL_RENDER=0 to turn off). Package 24 s -> 11-15 s.
- Elevation: text sized to the sheet (`FS = max(14, fig_w*1.15)`), sky gradient, tinted glass with curtains, colours pulled 22% to warm grey (`_real`), opening tags hidden on the website elevation.
- tests/test_narrow_plots: unbuildable case changed to 15x30 / 4 bedrooms (18x45 / 3 bedrooms is now buildable).
- Still failing, NOT from these changes (same with the old file): 4 in test_plan_geometry_engine (five_rooms windowless, first_floor_portion, edited_script, prompt_only). Part of the old failing set.
- Next: 2 kanal room sizes (house uses 54 of 99 ft depth, bedrooms 10x17 -> deepen bands on long plots), 3 marla tiny-plot typology, 3D roof stacking (scene data), elevation realism round 2.

## 7 Dec (9) — AI visualisation, trees, 3D slabs, frontend master plan
- NEW generation/photoreal.py + POST /api/design/photoreal: turns the elevation or a 3D view into a photo-like
  render with the Gemini image model (gemini-3.1-flash-image, fallback gemini-2.5-flash-image, or ARCHAI_IMAGE_MODEL).
  Keeps geometry by prompt, crops annotations, cached per picture, 10/user/day (ARCHAI_PHOTOREAL_DAILY).
  Labelled "AI visualisation - for ideas only". Not tested live (VM has no Google access): Saad runs
  `python scripts/try_photoreal.py <design id> elevation`. tests/test_photoreal.py (3 pass).
- Plan trees: irregular canopy, lit clusters, leaf ticks, palm and shrub variants (drawing_renderer._draw_tree).
- Elevation trees: tapered trunk, branches, 16 shaded leaf clusters (plan_elevation._tree).
- scene3d: slabs merged per level (43 -> 15 on 1 kanal), holes kept; fixes stacked roofs once the viewer
  roofs only the outline (F2 in FRONTEND_MASTER_PLAN.md). Scene/elevation/render tests: 51 pass.
- docs/handoff/FRONTEND_MASTER_PLAN.md: F1-F8 with prompts and Saad's approval checklist.

### Backend left for this week (Claude), in order
1. Long-plot room sizes (deeper bands when the plot is long: 2 kanal uses 54 of 99 ft).
2. 3 marla tiny-plot typology + concrete suggestions.
3. POST /api/design/flip (mirror layout + re-render).
4. Elevation realism round 2 (shadows, wall texture, landscaping).
5. Building types design doc (school, restaurant, gym, clinic) - doc only.

## 7 Dec (10) — new website pictures, tile eaves, terms record
- scripts/build_gallery.py: rebuilds frontend-v2/public/gallery (5m, 7m, 10m, 1k: plans, first floor, elevation,
  two 3D views; webp + png, 2200 px) and hero/scene3d_10m.json from the current engine. Old files in
  _backup_6dec/gallery_old and _backup_6dec/features_old. features/*.jpg remade at 1440x900 from the gallery.
- front_compose tiled_roof: the "hip roof as 5 stepped boxes over the bounding box" (the stacked-slab look in 3D)
  replaced by a clay-tile eave along every outside edge of the top floor's rooms. Tests 45 pass.
- store: users.terms_accepted_at + terms_version; register(..., terms_accepted) from /api/auth/register JSON.
- BUG found: 10 marla 35x65 DHA brief with "dining" fails "TV LOUNGE / DINING: dining table does not fit".
  Gallery brief drops "dining" for now. Fix next (dining in lounge needs a deeper lounge or a separate dining).
- test_admin_api::test_roles_matrix fails before and after (expects 7 scopes, there are 8 since Phase 2).

## 7 Dec (11) — 3D roof top, mumty, terraces; 8-style gallery
- massing_render: upstairs terraces get a `terrace_floor` solid (tiles, 2 ft joints in render3d) instead of showing
  the bare top of the room below; mumty gets a door to the roof terrace, a side window, an overhead water `tank`
  (cylinder) and a `mumty_rail`. Elevation draws the same tank on the mumty. Tests 45 pass.
- Gallery now 8 designs / 8 styles: 5m Modern Minimal White, 7m Spanish Revival, 8m Brick Vernacular, 10m Modern
  Box-Frame, 12m Modern Stone & Wood, 1k Pakistani Classic, 1k Spanish Mediterranean, 2k Tropical Modern.
  Manifest style = the style the engine actually drew (front_spec.style_name).
- Known: "brick and steel industrial" and "classical neoclassical" briefs resolve to neighbouring recipes
  (vernacular brick / Pakistani classic) - recipe matching to fix. 2k elevation: GROUND FFL label overlaps ROAD.

## 7 Dec (12) — 3D realism round, terrace edges, elevation shading; reviews
- massing_render: terrace edges per style - Spanish / classical / Pakistani / brick: solid 3 ft parapet + coping;
  modern: 0.9 ft masonry upstand + glass. render3d: parapets/mumty in the wall plaster colour, lower camera (16 deg),
  deeper sky, warm light, ambient darkening at wall feet, grain on floors, softer outlines, street trees + grass verge.
- plan_elevation: shadow under every slab/sunshade, darker wall foot, window reveal shadows; tank no longer clipped.
- Gallery rebuilt (8 designs). Tests: render3d/scene3d/geometry 14 + plan_elevation 31 pass.
- Reviewed website-2 Part C: approved. Reviewed website-3 (pro_work): fix list given (consultation spoofing,
  milestone state machine, evidence size, accept on closed job, verified-only bids, tests per endpoint).

## 7 Dec (13) — Spanish identity in 3D, boundary details; auth-pages-2 approved
- render3d: Spanish/Mediterranean/classical -> clay-tile hip roof on the stair mumty (tower), arched heads on
  windows and main door with stone surround, water tank moved to a steel stand on the roof terrace; all styles:
  wall lanterns beside street-side doors, pier caps with lanterns, side/rear boundary pillars every 10 ft,
  planting bed with shrubs and flowers behind the front wall, potted plants on terraces. Tests 11 pass.
- Gallery re-rendered for 7m, 1k, 1kc. Others: run `python scripts/build_gallery.py` on the laptop.
- auth-pages-2 approved (Antigravity also fixed websec RegisterBody to allow terms_accepted - my store change
  alone would have been rejected by the strict schema).
- Saad's review table (10 areas): done in 3D: roofline/parapets, rooftop integration, boundary wall/pillars/gate
  lights, Spanish elements (tower roof, arches), balcony parapets. Still open: facade depth / projections, stone
  and wood material zones in 3D, window alignment rules, porch column placement rules, photoreal via F3.

## 7 Dec (14) — AI visualisation is the realism path
- Saad's reference picture is our own 7m 3D render passed through an AI image model: exactly photoreal.py.
- photoreal prompt: authentic Spanish Revival words (barrel tiles on tower + eaves, stucco, arches with stone
  surrounds, wrought iron, wood gate, lanterns, pergola, bougainvillea), believable supports for every projection,
  real trees instead of blobs, real street. Style words matched most-specific first.
- scripts/photoreal_gallery.py: photo_3d / photo_elevation for every gallery design + manifest fields.
- Frontend: F3 now calls the AI visualisation automatically on first opening of 3D / Elevation tab.
  New task auth-pages-3 (F1c): auth redesign from Saad's references, pictures from gallery photo_3d.

## 7 Dec (15) — always-on hosting
- deploy/: Dockerfile.api (python 3.12-slim, x86 + ARM), requirements-server.txt, docker-compose.yml (api + Caddy
  with automatic HTTPS), Caddyfile (static frontend + proxy of /api, /output and the other vite proxy paths),
  DEPLOY.md (Oracle Always Free ARM recommended, Azure for Students fallback, DuckDNS name). Root .dockerignore
  keeps .env, output, backups, node_modules out of the image. Import check of the image's file set passed.

## 7 Dec (16) — photoreal quota, gallery title strip
- Saad's run: all AI renders failed with 429 RESOURCE_EXHAUSTED. Gemini image models have no free tier; the key
  needs billing (about $0.045-0.067 per 1024 px image). photoreal.py now stops at the first 429 with
  quota_problem=True (API returns 503 + quota_problem); photoreal_gallery.py exits with the message.
- Gallery 3D views: the white title strip removed (all 16 files cropped; build_gallery crops from now on) so the
  auth picture panel shows no caption text.
- auth-pages-3 reviewed: fix list (mobile double title, verify-code screenshot, picture caption).

## 7 Dec (17) — photoreal tries every key
- photoreal.py used only GEMINI_API_KEY; the laptop has 6 Gemini keys (GEMINI_API_KEY, _1.._9, GOOGLE_API_KEY,
  ARCHAI_AI_KEYS). Now it loads .env and tries every key, newest first; a 429 moves to the next key; success
  returns key_number (index only, never the key). quota_problem only when no key has image quota.
- auth-pages-3 fixes and F3 (AiVisualisationCard, auto on first 3D/Elevation open, before/after slider) approved.

## 7 Dec (18) — live Neon bugs in pro_work (the "Something went wrong" pages)
- store/pro_work.py created its tables with SQLite DDL (INTEGER PRIMARY KEY AUTOINCREMENT): on Neon/Postgres the
  CREATE fails, so every /api/pro/* call was a 500. Now _schema_for_backend() converts to IDENTITY + DOUBLE
  PRECISION on Postgres, and init runs once per process.
- store/db.py _PgConnection only returned lastrowid for INSERT INTO users; pro_work reads lastrowid after every
  insert (jobs, bids, contracts, milestones ...). Now also for INSERT INTO pro_*.
- Tests pass on SQLite (4); not run on Postgres from the VM (no network to Neon) - Saad checks live.
- Admin dashboard 403: the page shows Access denied when any admin call is 403; the admin account needs an admin
  scope (super_admin) in user_flags. Fix: `python -m store.admin create-admin <email>` (sets super_admin).

## 7 Dec (19) — AI pictures work
- Saad ran photoreal_gallery.py: all 16 AI pictures made with key 1 (gemini-3.1-flash-image). Quality is good
  (Spanish towers, tiles, wood gates, planting, real street).
- Fixes: the 3D title strip was copied into photos -> _drop_title_strip() on the 3D source and on the 7 saved
  photos; prompt now asks for exactly ONE photo of ONE house filling the frame (12m elevation came back as a
  3-image collage, 8m too small). photoreal_gallery.py --force re-makes cached pictures.
- Forgot password: needs ARCHAI_SMTP_HOST/PORT/USER/PASSWORD/FROM in .env (Gmail app password works).

## 8 Dec (Claude) - done
- DXF export rebuilt: generation/dxf_export.py (all floors side by side, layers A-WALL/A-DOOR/A-GLAZ/A-FURN/
  A-FURN-CARS/A-FURN-PLNT/A-STRS/A-SITE/A-GRID/A-ANNO-*, furniture as named blocks, feet units).
  /api/export/dxf takes {project_id}; the workspace sends only the id (fixes "too many fields").
  Test: tests/test_dxf_export.py.
- "build only a 5 marla house on a 10 marla plot, front setback 15 ft": the word "only" no longer drops the
  porch / drawing room; the house sits in the client's setbacks, the rest is lawn.
- Refine "apply CDA / DHA Lahore / Bahria setbacks": layout_editor.change_authority keeps the layout when it
  meets the new society's setbacks (says so when both societies have the same setbacks), re-plans otherwise.
  Works from Refine and from Regenerate with that message. Test: tests/test_authority_switch.py.
- generation/plot_context.py: facing (north/east/south/west...), corner plots (link road side, 5 ft kept open
  on that side, flagged as an assumption), triangle / tapered / corner-point plots (house in the largest
  rectangle inside the setbacks). Layout gets site_context; drawings rotate the N arrow, label the roads and
  grey out the area outside a shaped plot; scene3d.json gets site_context for the 3D roads.
  Test: tests/test_plot_context.py.
- Cars for the 3D viewer: frontend-v2/public/models/cars/{sedan,suv,supercar}.glb + README.md.

## 8 Dec evening (Claude) - done
- Exports built on the server from the saved design (generation/design_export.py): PDF drawing set, PNG plan
  sheet, SVG vector plans, OBJ/BLEND 3D zip; DXF now also has the front elevation. Workspace sends {project_id}.
- Earnings / pro stats 500 on Neon: Postgres rows are dicts; store/pro_work.py reads them with _one().
- Admin page /admin/account (own SettingsPage: two-step sign-in), route added in App.tsx.
- AI pictures: opening a tab only loads a cached picture (cached_only); a new one only on click.
- 1 Kanal brief fixes: "double kitchen" = kitchen + dirty kitchen; bedrooms split with the larger share upstairs
  (5 on 2 storeys = 2 + 3); a wide shallow dirty-kitchen slot becomes dirty kitchen + pantry; corridors cost in
  the layout score. Test: test_program_solver::test_1_kanal_double_kitchen_bedrooms_upstairs_no_corridor.
- Known, not from these changes: tests/test_typology_matrix.py item0 (legacy typology engine, 5m LDA) fails the
  same way with the old code.
- Rules applied (generation/rules_applied.py): CDA and Bahria setbacks now come from their table rows for the plot
  size + frontage (needs-check, labelled) instead of guessed defaults - CDA 50x90 = Detached Type C: front 15, rear
  10, sides 5 + 5 (was side 0). Report on every design (rules_applied), GET /api/design/rules, PDF page, DXF block,
  official links (LDA, DHA Lahore, DHA I&R, CDA). Test: tests/test_rules_applied.py.
- Known, not from these changes: tests/test_bylaws_rag.py::test_end_to_end_10_marla_lahore fails the same way
  with the morning code (BATH 3 aspect 2.83 in its fixed script).

## 9 Dec 2026 - Release 2 pages backend (done)
store/release2.py (new), routing + _release2_route in api_server.py, upload path allowed 9 MB body,
tests/test_release2.py (8 pass). Endpoints listed in 2026-12-07_frontend-remaining.md, task R9.
