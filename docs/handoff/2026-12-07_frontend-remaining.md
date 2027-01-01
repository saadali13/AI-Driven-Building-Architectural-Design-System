# Frontend: remaining work (R1-R9)

Written by Claude, 7 Dec 2026. Do these in order, one task per Antigravity chat.
Paste the "Ground rules" from frontend-master-plan.md at the start of every chat.
Each task ends with a report `docs/handoff/<date>_<task>.report.md` and screenshots, then STOP.
Saad approves with the checklist in frontend-master-plan.md ("How Saad approves a report").

Rules for every task:
- Never delete, commit, push or restore files. If a file is no longer needed, list it in the report; Saad removes it.
- Do not touch generation/, data/, output/, deploy/. Only store/pro_work.py is allowed on the backend (R1, R2).
- Preserve CRLF in api_server.py, NewDesignPage.tsx, apiService.ts and the other CRLF files.
- No new npm/pip packages without asking Saad.
- Tests use a temporary local SQLite database. Never run tests against Neon.
- No fake numbers. Empty states never mention "API", "endpoint" or "backend".
- Missing backend features go in docs/handoff/backend-requests.md, not in a mock.

---

## R1: Professional work security fixes (store/pro_work.py + pages)  [size M, MOST IMPORTANT]
Current code still trusts the request body in places. Fix:
1. Consultations (around line 679): the caller is always one side. A professional books as pro_id = own id;
   a homeowner books as client_id = own id. The other side comes from the payload and must exist with the right role
   (pro_id must be an architect/contractor; client_id must be a homeowner). Never accept both ids from the payload.
   Otherwise 403.
2. Milestone state machine: pending -> submitted (pro only) -> approved | rejected (client only);
   rejected -> submitted (pro only); approved is final. Any other move returns 409 with a clear message.
   Amount and title cannot change after approved.
3. Evidence on milestones and site logs: only http(s) URLs or /output/... paths, no data: URIs,
   at most 10 items of at most 500 characters each; notes at most 2000 characters. Otherwise 400.
4. Bids: only on jobs with status 'open'; a job owner cannot bid on their own job; one bid per professional per job
   (a second submit updates the first); accepting a bid sets the job to 'awarded', marks other bids 'rejected'
   and notifies those professionals.
5. Verified professionals only: bidding, quotations and accepting contracts need an admin-verified profile
   (use the same verification field the admin verification queue sets; find it in store/, do not invent a new one).
   Unverified -> 403 "Get verified first"; the page shows that message with a link to Get Verified.
6. Dashboards: architect and contractor Overview cards show real numbers from the pro stats call
   (open jobs, my active bids, active contracts, milestones waiting, earnings this month). Empty = 0, not hidden.
7. Sidebar: on short screens (768 px tall) the sidebar footer must not overlap the menu; the menu scrolls inside.
Tests: extend tests/test_pro_work.py: one test per rule above (spoofed consultation, every illegal milestone move,
data: URI rejected, bid on closed job, owner bids own job, unverified pro bids, accept bid closes job).
Screenshots: architect + contractor overview, find work (unverified message), milestone page, phone + laptop.
Report: docs/handoff/2026-12-07_professional-work-security.report.md

## R1b: small fixes after R1 review  [size S, do before R2]
1. Milestone "update": only allowed while status is pending or rejected (not submitted, approved or paid), so nobody
   can change the amount of a milestone that is waiting for approval. Notify the other side when it changes. 409 otherwise.
2. Consultation actions follow rules too: store who requested it (add a requested_by column in the same
   CREATE/ALTER style the file already uses). "confirm" only by the OTHER side and only from requested;
   "done" only by the professional and only from confirmed; "cancel" by either side from requested or confirmed.
   Anything else 409.
3. Notification links: use the receiver's role (/app/architect/... or /app/contractor/... or /app/homeowner/...),
   not /app/architect for everyone.
4. Find Work for an unverified professional: show the "Get verified first" banner with the link when the page
   loads (from the verification status already used on Overview) and disable "Submit Bid" with that reason,
   instead of showing the error only after submitting.
5. Job kind chips show readable words ("Full design", "Design review"), not slugs like full_design.
Tests: add tests for 1 and 2 in tests/test_pro_work.py. Screenshot: Find Work as unverified, consultations page.
Report: docs/handoff/2026-12-07_professional-work-security-fixes.report.md

## R2: Live data polish  [size M]
1. Contractor "Portfolio" page shows the contractor's own portfolio items (add, edit, hide);
   the public marketplace listing is a separate page. Do not mix them.
2. Every page that loads data shows an error banner with a "Try again" button when a request fails
   (one shared component), instead of a blank page or a raw error.
3. Earnings (architect + contractor): a monthly bar chart (last 6 months) and a table of paid milestones
   from real contracts. No data = empty state.
4. Wherever a professional must pick a client (quotations, consultations), use a searchable picker
   of the clients they already have contracts or bids with, not a free text id.
5. Make store/pro_work.py tests also run on the Postgres code path where possible
   (check the SQL with the _schema_for_backend() output); do not connect to Neon.
6. Gallery performance: on the landing page HouseGallery, load the first 2 images eagerly and the rest with
   loading="lazy"; keep the gallery page as it is.
Report: docs/handoff/2026-12-07_live-data-polish.report.md

## R2b: small fixes after R2 review  [size S, do before R3]
1. Server-side client check: when a professional creates a quotation or books a consultation, the client_id must be
   one of the clients returned by GET /api/pro/clients for that professional (contract or bid relation).
   Otherwise 403 "You can only send this to your own clients." The picker in the page is not enough on its own.
2. Privacy in GET /api/pro/clients: return email only for clients with a contract (source "contract").
   For clients known only from a bid, return the name only.
3. Quotation line items: add small column labels above the inputs (Item, Quantity, Unit, Rate (PKR)) on laptop,
   and stacked labels on phone, so the numbers are understandable.
Tests: one test for 1 (quotation and consultation to a stranger homeowner -> 403) and one for 2.
Screenshot: quotations page laptop and phone. Report: docs/handoff/2026-12-08_live-data-polish-fixes.report.md

## R3: 3D viewer fixes (F2 follow-up)  [size M]
1. The 3D report screenshots must use a real generated design (open one from My Projects), not a test scene.
2. Walkthrough starts outside the front gate, facing the house, at eye height (5.5 ft), not inside a wall.
3. Viewer buttons (Orbit, Walk, Floors, Export GLB, Day/Evening) have readable contrast on light and dark sky
   (WCAG AA: 4.5:1), with a solid dark pill behind them.
4. Windows: glass panes with frames, set back into the wall, with the sill; no flat painted rectangles.
5. Keep: tiled/pitched roofs only on the top roof outline and mumty (see frontend-master-plan.md F2).
Screenshots: same 3 cameras before/after, on a 7 Marla Spanish and a 10 Marla modern design.
Report: docs/handoff/2026-12-08_3d-2.report.md

## R3b: 3D realism - scene, light, materials, Spanish style  [size L, do before R4]
File: frontend-v2/src/components/architectural/House3DViewer.tsx. Problems seen in docs/handoff/3d-2 screenshots:
washed-out white/pale background, endless flat pale-green ground with visible grid lines, neon orange slab edges,
yellow columns, a big stepped orange "box" roof over the whole Spanish house, stripes (shadow acne) on trees and car.

A. Background and light (all styles)
1. Sky: replace the flat pale colour with a vertical gradient sky dome (big sphere, BackSide, shader or CanvasTexture):
   noon #4F86C6 at the top -> #A9C8E6 -> #E6EEF3 at the horizon; morning warmer horizon (#F3D9B8);
   evening #2E3A5C top -> #E89A5C horizon. A few soft cloud blobs (sprites, opacity 0.5) are welcome.
2. Ground: the plot and street stay; beyond them a neighbourhood ring: grass #6F8F4E with darker noise patches,
   the asphalt road with kerbs and a footpath, and 4-6 simple neighbour house blocks (plain stucco boxes with a
   parapet, muted colours, 25-40 ft away) so the house is not floating on an empty field. No visible grid lines.
3. Fog the same colour as the sky horizon, start 120 ft, end 420 ft, so the ground fades into the sky.
4. Renderer: ACESFilmic, exposure 0.9 (noon), 1.0 (morning/evening); sun DirectionalLight shadow mapSize 2048
   (4096 on Quality: High), shadow.bias = -0.0004, shadow.normalBias = 0.04, shadow camera fitted to the plot.
   This removes the stripes. Keep the hemisphere light but lower it (0.45) so walls get real shade.
5. Ambient occlusion: if the postprocessing that ships with three (examples/jsm SAOPass or GTAOPass, no new
   package) runs at 45+ fps on Saad's laptop, enable it on Quality: High only.

B. Materials (all styles)
6. Muted, real colours. Slab edges/fascia use the wall colour or a light stone tone, never saturated orange.
   Columns use the wall colour or stone, never yellow. Take colours from scene.front (same as the elevation).
7. Better canvas textures (no downloads needed): plaster with fine noise + faint trowel marks, brick with mortar
   lines, stone cladding, wood grain, paving with joints, barrel clay tiles (rows of half-cylinders shading:
   light top, dark bottom edge, slight colour variation per tile #A0522D/#B5653A/#8E4425). Use roughness 0.85-0.95
   for plaster, 0.6 for tiles, metal 0.6 for railings and gates.

C. How to build the Spanish (Mediterranean / Spanish Revival) house - follow this recipe
8. Main roof: NO hip box over the whole house bounding box (remove pitchedRoofCap over topMainLv).
   The top floor is a flat roof terrace with a low stucco parapet (3 ft, rounded cap). Along the OUTSIDE edges
   of the top floor rooms, add a sloped clay-tile eave band: 3 ft deep, 25 degrees slope, barrel tile texture,
   with a thin fascia under it - the same idea as the elevation drawing (generation/front_compose.py tiled_roof).
   Build the band per edge segment of the top-floor outline (scene levels / walls), mitred at corners.
9. Mumty (stair tower) and any tower: a proper four-sided hip roof with barrel tiles and 1.5 ft overhang,
   small clay ridge caps. The water tank sits behind the parapet on the terrace (on a short steel stand), not on
   the tile roof.
10. Walls: warm white stucco #EFE6D6 / #F2E8D5 with plaster texture; a 2 ft stone/terracotta base (plinth) band.
11. Openings: windows and main door with round arches (semicircle top), dark walnut wood frames #4A2E1F,
   small wrought-iron grilles on ground floor windows, a 6 inch stucco surround around each arch.
12. Balconies: wrought-iron railing (black, thin bars with a top rail), supported by curved wooden or stucco
   corbels underneath (2-3 per balcony). Projections must always have visible supports.
13. Details: exposed wooden beam ends (vigas) under eaves on the front, wall lanterns beside the door and gate,
   terracotta pots with plants on the terrace and porch, boundary wall in stucco with tile coping and arched
   gate pillars, wrought-iron gate.
14. Planting for Spanish: 1-2 palms + bougainvillea (magenta) on the boundary wall + an olive tree (see R3c).
Modern style keeps flat roofs with glass railings and box frames, but gets the same scene, light and materials.

Screenshots: same 3 cameras, 7 Marla Spanish (archi_30x55_spanish_vi_5e0516) and 10 Marla Modern
(archi_35x65_modern_con_0137e5), noon and evening, before/after. fps on Quality: High in the report.
Report: docs/handoff/2026-12-08_3d-3.report.md

## R3c: 3D realism - no fog, GLB car, and trees  [size M, after R3b]
1. NO FOG: remove scene.fog completely (all times of day). The view must be clear to the horizon.
   Hide the ground edge instead with a large ground disc (radius 1500 ft) whose colour fades to the sky
   horizon colour at the rim, and keep the gradient sky dome. Exposure: noon 0.85, morning/evening 0.95.
2. CAR MODEL: load /models/cars/sedan.glb once (cache the promise), clone it for every car in the scene.
   Units are metres -> scale 3.2808 to feet. Front of the car = +X, origin = bottom centre (wheels on y=0).
   Rotate so the car faces the gate, centred in the porch, parallel to the side walls.
   Recolour only the material named "paint" (white, silver, dark grey, maroon; pick by seed so two cars differ).
   castShadow/receiveShadow on all meshes. If the file fails to load, fall back to the existing car code.
   Read frontend-v2/public/models/cars/README.md.
3. TREES: do items 7-12 of the old R3c (branchy broadleaf trees with clustered noisy leaf blobs in two greens,
   palm, olive, bougainvillea on the boundary wall, shrubs). No sphere-on-a-stick trees.
Screenshots (docs/handoff/3d-4/): Spanish and Modern designs, noon + evening, full house, porch close-up
with the car, walkthrough street view. Report fps on Quality: High.
Report: docs/handoff/2026-12-08_3d-4.report.md

## R3d: roads, facing, corner and shaped plots, real cars, neighbour houses, brief box  [size L, do before R5]
Backend done by Claude (8 Dec): scene3d.json now has `site_context`:
`{facing, compass: {front, rear, left, right}, north_angle_deg, corner, roads: [{side: "front"|"left"|"right",
kind: "main"|"link", width_ft}], plot_polygon: [[x,y],...] | null}`. Plan axes: y = 0 is the main road edge,
y grows into the plot, x grows to the right as seen from the main road. Cars: frontend-v2/public/models/cars/
sedan.glb, suv.glb, supercar.glb (read README.md there: metres, front = +X, recolour material "paint").
1. Roads in 3D: the main road along the front (y < 0) with its width_ft, kerbs, a footpath and a dashed centre
   line; on a corner plot a second (link) road along the left (x < 0) or right (x > plot w) side, with the
   junction at the front corner. The boundary wall gets the gate only on the main road.
2. Compass: a small N arrow in the viewer corner rotated by north_angle_deg (degrees counter-clockwise from +y),
   and a chip "North-facing" (from facing) beside the time-of-day buttons. Sun direction: morning sun from the
   east, evening from the west, using compass (when facing is null keep the current sun).
3. Shaped plots: when plot_polygon is set, the boundary wall and the lawn follow that outline; outside it is the
   neighbours' ground. The house stays where the scene puts it.
4. Cars: use the three GLB files. Car furniture type car_suv -> suv.glb, car_sedan / car -> sedan.glb; if the
   design brief mentions "sports car" or "super car", the first car is supercar.glb. Two or more cars in one porch:
   alternate sedan / SUV with different paints. Keep the procedural car only as the fallback. Car sits inside the
   porch rectangle, never through walls or the gate.
5. Neighbour houses (much more real): rows of 2-storey houses on both sides and behind the plot, and across each
   road: stucco or brick facades in muted colours, window grids with dark glass and frames, parapets, some with
   balconies, water tanks on the roof, boundary walls with gates on their road side, a few trees. They never sit
   on a road. Low detail is fine (instanced boxes + textures) - keep 45+ fps on Quality: High.
6. Workspace header: the authority chip must show the design's real authority (CDA, DHA Lahore ...). Today a CDA
   design shows "LDA (assumed)". Use the design's authority / site_plan.bylaw.authority; show "(assumed)" only when
   the design notices say the authority was assumed.
7. "Your brief" box (workspace and New Design page): the light grey gradient looks washed out on Night Studio.
   Use a dark card (#14181C), 1 px border rgba(255,255,255,0.08), a 3 px lime (#C6F35E) bar on the left,
   text #E8ECEF, the label "YOUR BRIEF" in muted #8A949C. No white gradient.
8. Refine messages: when a refine changes the society ("apply CDA setbacks"), show the server summary in the toast
   (it says when the two societies have the same setbacks and the layout is unchanged).
9. DXF: the export button now sends only {project_id}; check that DXF downloads for a 1 Kanal design and that
   it opens in a DXF viewer with doors, windows and furniture (screenshot of the viewer).
Screenshots: corner plot design (two roads, N arrow), a north-facing and a south-facing design (arrow differs),
porch close-ups with SUV and sedan, neighbour rows, the brief box, the authority chip on a CDA design.
Report: docs/handoff/2026-12-08_3d-roads-compass-and-cars.report.md

## R3e: small fixes after R3d review  [size M, do before R5]
1. Neighbour houses still read as plain boxes (several have no windows at all). Make every neighbour a plot-sized
   house on the same street grid as the design: same plot width as the subject plot, the same front building line
   (front setback), 2 or 3 storeys, windows with frames on every street-facing and side wall, a main door,
   a parapet with a coping line, a boundary wall with a gate on the road side, a small front lawn, and 1 in 3 with
   a balcony or a car in the porch (procedural car is fine there). Muted colours, slight variety. Keep instancing.
2. Compass: the N arrow must turn with the camera (arrow angle = north_angle_deg minus the camera azimuth), so it
   points to real north on screen while orbiting and in Walkthrough.
3. Performance: Quality: Medium and Low use the procedural car instead of the GLB cars and 1024 px shadows;
   Quality: High keeps the GLBs. Ask Saad to read the fps on his laptop (Chrome, hardware acceleration on) for
   the 1 Kanal corner design and put the number in the report; target 45+ on High.
4. suv.glb was re-exported by Claude (cleaner windows, one body colour); just reload it.
Screenshots: the corner design from 3 angles (neighbour rows visible), compass at two camera angles, the fps
overlay on each quality level. Report: docs/handoff/2026-12-08_3d-neighbours-and-quality-levels.report.md

## R3f: "House only" view and speed  [size S/M, do before R5]
1. Add a toggle button "House only" in the 3D toolbar (next to Show floors). When on, hide everything that is
   not the house: neighbour houses, roads, footpaths, street trees, the outer ground ring, sky clouds; keep the
   house, its plot (boundary wall, gate, lawn, porch, cars, its own trees) on a plain neutral ground, and frame the
   camera on the house. When off, show the full street again. Remember the choice per design (localStorage in
   try/catch). Default: off. Walkthrough keeps working in both.
2. Speed: Saad's laptop showed 2 fps on Quality: Low for the 1 Kanal corner design. Find the cost with the browser
   performance panel and fix it, for example: build the scene once (not on every React render), merge static
   meshes per material (BufferGeometryUtils.mergeGeometries is in three/examples), one InstancedMesh per neighbour
   part, shadows only from the house (neighbours castShadow=false), shadowMap.autoUpdate=false except when time of
   day changes, pixel ratio capped at 1.5 (1.0 on Low), no per-frame allocations in tick(). Target on Saad's
   laptop: 30+ fps on Low, 45+ on High with "House only". Put the before/after fps in the report.
3. Add a one-line note under the viewer when fps stays below 15 for 5 seconds: "Slow graphics: turn on hardware
   acceleration in Chrome settings, or use Quality: Low / House only."
Screenshots: House only on and off, fps overlay before/after. Report: docs/handoff/2026-12-08_3d-house-only-view-and-speed.report.md

## R3g: admin two-step message, export menu, 500 messages  [size S, do before R5]
1. Admin pages: when an /api/admin call answers 403 with `two_factor_required: true`, do not show "Access denied".
   Show "Two-step sign-in needed: administrators must sign in with an authenticator code. Set it up in
   Settings > Security, then sign out and sign in again." with a button to the Security settings page.
   (The server requires admin 2FA by default; Saad's admin account has not set it up yet.)
2. Export menu in the workspace (the server now builds every format from the saved design; the page sends only
   {project_id} - already done in DesignWorkspacePage): label the items clearly:
   PDF "Drawing set (PDF)", PNG "Plan sheet (PNG)", SVG "Vector plans (SVG)", DXF "AutoCAD plans + front
   elevation (DXF)", OBJ "3D model (OBJ, zip)", BLEND "3D model for Blender (zip)". Show the file size after the
   download as today. Check each format downloads for a 1 Kanal and a 5 Marla design (report the sizes).
3. Earnings pages showed "Something went wrong on our side": fixed on the server by Claude (Postgres rows);
   re-check architect and contractor Earnings and Overview on Neon and add the screenshots.
4. Claude added the route /admin/account (the admin's own SettingsPage: password, two-step sign-in). Add
   "My account & security" to the admin's top-right user menu and to the admin sidebar under SYSTEM, linking there.
Report: docs/handoff/2026-12-08_admin-2fa-and-export-menu.report.md

## R3h: "Rules applied" on the design page + cross-check links  [size M, do before R5]
Backend done by Claude: every new design has `rules_applied` in its layout, and for any design (old ones too)
GET /api/design/rules?project_id=<id> returns
`{rules: {authority, city, source_quality, items: [{label, required, design, unit, met, rule_id, document, clause,
page, quote, status, status_label, verified, links: {official?, copy?, search}, plot_band}], note, warnings}}`.
The PDF drawing set has a "Rules applied" page and the DXF a text block with the same lines.
1. Design workspace: a "Rules applied" panel (in the "How This Design Was Made" tab, and a small chip next to the
   authority chip: "CDA rules - 3 of 4 verified" that opens it). Table: Rule, Required, In this design, Met (green
   tick / red cross), Source. Source shows rule id, document, clause and page, the status label as a badge
   (green "Verified", amber "Needs check", grey "Engineering default"), the quote in a small expandable line, and
   two links: "Official document" (links.official, opens in a new tab) and "Search online" (links.search).
   Show `note` and `warnings` under the table in amber. Never hide an unverified line.
2. Admins also get "Open in admin console" per line -> /admin/regulations?q=<rule_id>. In AdminRegulationsPage read
   `q` (and `authority`) from the URL on load and fill the search box, so the rule is found at once; clicking a
   row already opens its detail (regulation/get) with the quote and history.
3. Architect "Bylaw tools / Regulations" page: same table for a chosen client design (project picker), read-only.
4. Empty / error states as elsewhere (ErrorBanner with Try again).
Tests: one vitest for the panel (verified + needs-check + default lines render with the right badges and links).
Screenshots: a CDA 1 Kanal design (needs-check lines), an LDA 10 Marla design (verified lines), the admin page
opened from a rule link. Report: docs/handoff/2026-12-08_rules-applied-panel.report.md

## R4: Generation progress screen (F4)
Do F4 in frontend-master-plan.md exactly (stages from /api/generate_status, elapsed time, no Flip button).
Report: docs/handoff/design-progress-screen.report.md

## R5: Admin console (F5)
Step 0 - small fixes from the R10d review first (ClientManagementHub.tsx):
   a. "Client sources" card: the API has no source field, so every client shows "Contract" - remove the card
      (and the "Source" line on client cards) until the backend sends a real source.
   b. Client card "Value" is cut off ("Rs 850,..."): use a short PKR format there (Rs 8.5 lakh, Rs 1.2 crore);
      full numbers stay in the contract section.
   c. Status chips ("active", "completed", "paid", "pending") through formatLabel from src/utils/labels.ts.
"Read docs/handoff/2026-12-06_website-1.md, do Phase 4c only." Include the professional verification queue
that R1 depends on (approve/reject with reason, notification to the professional).
Report: docs/handoff/2026-12-06_website-1.phase4c.report.md

## R6: Payments, Safepay sandbox (F6)
Step 0 - from the R5 review: GET /api/admin/pro_jobs now exists (admin only; filters status, q, page,
   page_size; items have bids [{pro_name, pro_role, amount, days, status}], bids_count, lowest_bid, owner_name,
   owner_email_masked; plus status_counts). In AdminProjectsPage "Jobs & Bids": use it instead of
   /api/pro/jobs, add status tabs (All / Open / Awarded / Closed with status_counts), and let a row expand to
   show its bids (professional, amount in PKR, days, status). Remove the fallback note from the page.
Follow F6 in frontend-master-plan.md. Sandbox only, keys only from environment variables, webhook signature
checked on the server. Billing page then shows real invoices; remove /api/billing/invoices from backend-requests.md
when done. Report: docs/handoff/2026-12-06_website-1.phase5.report.md

## R9: Finish every "Coming soon" page  [do after R6, before R7; one sub-task per Antigravity chat]
Goal: no page in any dashboard says "Coming soon" when the viva starts. Every page shows the user's real data,
or a clear empty state with a button to add the first item. No fake numbers, no sample rows.

BACKEND IS DONE BY CLAUDE (9 Dec 2026): store/release2.py + routing in api_server.py, tests in
tests/test_release2.py. R9 is FRONTEND ONLY (designs also return has_drawings since 9 Dec). Do not edit store/, api_server.py, generation/, data/, output/,
deploy/. If an endpoint is missing or wrong, write it in docs/handoff/backend-requests.md and stop that part.
Add the calls to apiService.ts (CRLF!). All calls send the session cookie like the other calls.

### API reference (all need a signed-in user; errors are {success:false, error, field?})
Designs I can work on (owned + shared with me):
- GET  /api/r2/designs -> {designs:[{project_id, design_id, title, plot, style, version, covered_area_sqft,
       total_cost_pkr, relation:"owner"|"shared", owner_name, updated_at}]}
Budget planner (project_id "" = a general budget not tied to a design):
- GET  /api/r2/budget?project_id= -> {items:[{id, category, title, planned_pkr, spent_pkr, paid_on, notes,
       source:"user"|"boq"}], summary:{planned_pkr, spent_pkr, remaining_pkr, percent_spent, over_budget,
       by_category:[{category, planned_pkr, spent_pkr, remaining_pkr, over_budget}]}, categories:[...]}
- POST /api/r2/budget {id?, project_id, category, title, planned_pkr, spent_pkr, paid_on:"YYYY-MM-DD", notes}
       (no id = new line; with id = edit) -> {item}
- POST /api/r2/budget/delete {id}
- POST /api/r2/budget/import {project_id, quality_tier?: economy|standard|premium|luxury}
       -> replaces earlier imported lines (source "boq": grey structure, labour, finishing, contingency) from the
       same cost engine as the Cost & BOQ tab; lines the user typed are kept. Returns items, summary, estimate.
Construction tracker / site reports (contracts where I am the client or the professional):
- GET  /api/r2/tracker -> {contracts:[{contract, my_side:"client"|"professional", client_name, pro_name,
       milestones:[{id,title,amount,due_date,status,evidence}], site_logs:[{id,date,stage,percent,note,photos}],
       progress:{milestones_total, milestones_approved, milestones_submitted, percent_milestones,
       approved_amount_pkr, latest_stage, latest_percent, last_log_date}, this_week:{days_logged, logs}}]}
  Actions use the EXISTING endpoints: approve/reject milestone, add site log (/api/pro/milestones,
  /api/pro/site_logs - see store/pro_work.py).
Document vault (PDF, PNG, JPG, DXF; max 6 MB per file; 500 files / 500 MB per user):
- GET  /api/r2/vault?project_id=  (no project_id = my files + files others added to my designs)
       -> {files:[{id, project_id, title, kind, file_name, mime, size, created_at, mine, uploaded_by, url}],
       kinds:[plot, approval, contract, receipt, drawing, photo, other], used_bytes, max_file_bytes}
- POST /api/r2/vault/upload {project_id?, title, kind, file_name, data_base64}  (read the file with FileReader,
       send base64 WITHOUT the "data:...;base64," prefix) -> {file}
- GET  /api/r2/vault/file?id=  (open in a new tab or as <img>; DXF downloads)
- POST /api/r2/vault/delete {id}  (only the uploader; hide the button when mine is false)
Validation reports:
- GET  /api/r2/validation?filter=all|failed|unverified -> {reports:[{project_id, design_id, title, relation, plot,
       available, reason?, authority, city, source_quality, rules_count, met_count, verified_count,
       failed:[labels], has_failed, has_unverified, warnings}]}
       Full detail of one design: the existing GET /api/design/rules?project_id= (R3h panel).
Team & equipment (contractor only, others get 403):
- GET  /api/r2/team -> {members:[{id,name,trade,phone,daily_rate_pkr,contract_id,active}], trades:[...],
       summary:{active, daily_cost_pkr, on_contracts}}
- POST /api/r2/team {id?, name, trade, phone, daily_rate_pkr, contract_id?, active}; POST /api/r2/team/delete {id}
- GET  /api/r2/equipment -> {equipment:[{id,name,kind,owned,status,contract_id,notes}], statuses:[available,
       on_site, maintenance], summary:{available, on_site, maintenance}}
- POST /api/r2/equipment {id?, name, kind, owned, status, contract_id?, notes}; POST /api/r2/equipment/delete {id}
  (contract_id is kept only when status is on_site; contract must be one of the contractor's contracts)

### R9a: Check Marketplace and Messages (no new backend)  [size S]
Both already have a backend (store/community.py: /api/marketplace/*, /api/messages/*). They only show
"Coming soon" when the admin setting feature_marketplace / feature_messaging is off, or the call fails.
1. Check the settings are on (admin Settings page), then test with two real accounts: send a message both ways,
   with an image; create a marketplace listing as a verified professional; leave a review as a homeowner.
2. Fix any frontend bug you find. If a call fails, show the real error message, not "Coming soon".
3. "Coming soon" stays only when an admin turned the feature off; then the text says
   "Messaging is switched off by the site admin."
Report: docs/handoff/marketplace-and-messages-check.report.md with screenshots of both accounts.

### R9b: Homeowner pages  [size L]
0. Two small fixes from the R9a review first:
   a. Messages inbox (all roles): the selected conversation row has a light background and a near-white name,
      so the name is unreadable (see docs/handoff/r9a/architect_messages_reply.png). Use the same readable text
      colours as the other rows (or a dark accent background) in light and dark theme.
   b. Marketplace profile dialog: after the homeowner has already reviewed this professional, the
      "Rate Tariq Architect" form still shows empty. Show "Your review" with their stars and text and an
      "Edit review" button instead (the same save endpoint updates it); show the empty form only if they have
      not reviewed yet.
1. Budget Planner (/app/homeowner/budget-planner): design picker (from /api/r2/designs, plus "General budget"),
   "Import from Cost & BOQ" button with quality tier, editable table (add / edit inline / delete with confirm),
   cards for planned / spent / remaining / % spent, a bar per category (red when over budget).
   PKR with thousands separators (e.g. Rs 1,200,000). Imported lines show a small "from BOQ" tag.
2. Construction Tracker (/app/homeowner/construction-tracker): one card per contract from /api/r2/tracker:
   professional name, progress bar (percent_milestones), latest stage and %, last log date; milestone list with
   status chips and Approve / Reject buttons on "submitted" ones (existing endpoint, with reason on reject);
   site-log timeline with photos. Empty state: "No contractor hired yet" + link to Jobs.
3. Document Vault (/app/homeowner/documents): upload (drag and drop + button; title, kind, optional design),
   filter by kind and design, list with preview for images / PDF icon / DXF icon, open, delete (own only),
   storage used. Second section "Drawings from my designs": PDF / DXF / PNG buttons using the existing export calls.
4. Remove the 'R2' badges and the comingSoon flag for these three in layouts/HomeownerLayout.tsx.
   Billing & Plans is done by R6; if R6 is not done yet, leave only Billing in "Coming soon".
Report: docs/handoff/homeowner-release-2-pages.report.md

### R9c: Architect pages  [size M]
1. Validation Reports (/app/architect/validation): table from /api/r2/validation with filter tabs
   (All / Has a failed rule / Has unverified rules): design, authority, "x of y met", verified count,
   failed rule names in red. Clicking a row opens the R3h Rules applied panel (reuse that component, do not copy
   it) for that design. "Download PDF" uses the existing PDF export (its first pages contain the rules).
   available=false rows show their reason in grey.
2. Technical Documents (/app/architect/documents): per design from /api/r2/designs: export buttons
   (PDF set, DXF, SVG, PNG, OBJ - existing calls by project_id) and the vault files of that design
   (/api/r2/vault?project_id=) with upload (kind "drawing" by default). The homeowner sees these files in their vault.
3. Remove comingSoon for these two in layouts/ArchitectLayout.tsx.
Report: docs/handoff/architect-reports-and-documents-pages.report.md

### R9d: Contractor pages  [size M]
0. Small fixes from the R9c review first:
   a. Technical Documents: after an upload the message says "Uploaded x to p_real_1" - show the design title,
      never the internal project id.
   b. /api/r2/designs now returns has_drawings (true/false). When false, disable the PDF/DXF/SVG/PNG/OBJ
      buttons (Technical Documents and the Vault's "Drawings from my designs") with the tooltip
      "Drawings for this design are not on this server".
   c. Document Vault: on files where mine is false, show "From <uploaded_by>" under the file name so the
      homeowner knows the architect added it.
1. Site Reports (/app/contractor/reports): from /api/r2/tracker (my_side "professional"): per contract the
   log list, this week's days logged, milestones submitted/approved, approved amount. "Add site log" uses the
   existing POST /api/pro/site_logs. "Print report" opens a clean printable view (window.print, no package).
2. Team & Equipment (Contractor Team page): two tabs. Team: table + form (name, trade, phone, daily rate,
   assign to contract from my contracts, active toggle), summary cards (active, daily cost). Equipment: table +
   form (name, kind, owned/rented, status chip, contract when on site, notes), counts per status.
3. Remove comingSoon in layouts/ContractorLayout.tsx and the "Coming soon" badge in ContractorTeamPage.
Report: docs/handoff/contractor-pages.report.md

After R9d: search frontend-v2/src for "Coming soon" and "coming soon". The only places left may be
Billing (if R6 is not done) and the admin feature-off messages. List every remaining one in the R9d report.
Also remove the Billing "Coming soon" badge in SettingsPage when R6 is done.

## R10: React Bits components in the right places  [after R9d, before R7; one sub-task per chat]
Saad chose 11 components. Their full source (JSX + CSS + props) is in docs/handoff/component-notes/<Name>.md.
Each one goes in exactly ONE place below - do not sprinkle them anywhere else.

Rules for every R10 task:
- Put each component in frontend-v2/src/components/reactbits/<Name>/<Name>.tsx + <Name>.css (TypeScript, typed
  props), like the existing reactbits components (BlurText, CountUp, GlassSurface...).
- NO new packages. `motion` and `gsap` are already installed. `@hugeicons/*` is NOT: replace every Hugeicons icon
  with the matching lucide-react icon (Tick02 -> Check, Star -> Star, Favourite -> Heart, Flash -> Zap,
  Alert02 -> AlertTriangle, Loading03 -> Loader2, Refresh -> RefreshCw, ArrowUpRight01 -> ArrowUpRight,
  PlusSign -> Plus, Mic01 -> Mic, Cancel01 -> X, File02 -> FileText, ArrowDown01 -> ChevronDown,
  Sparkles -> Sparkles, HelpCircle -> HelpCircle, Attachment01 -> Paperclip, Globe02 -> Globe).
- Use the site's colours, not the demo colours: accent var(--accent) #C6F35E, text on accent var(--on-accent),
  surfaces var(--surface-1)/var(--border)/var(--ink)/var(--muted). Must look right in dark AND light theme.
- Remove every demo default: no picsum images, no "Nova" models, no sample clients, no Upwork/Fiverr/Freelancer
  logos, no "21st.dev" links. Only real data and the project's own images (frontend-v2/public/gallery/*).
- Keep prefers-reduced-motion support. Keyboard and screen-reader behaviour must stay at least as good as now.
- Do not break existing features or tests; keep CRLF files CRLF (DesignWorkspacePage is not CRLF, apiService.ts is).
- Report with before/after screenshots (dark + light, laptop + phone width) in docs/handoff/r10/.

### R10a: Public site  [size M]
0. Small fixes from the R9d review first:
   a. Add one shared helper (e.g. src/utils/labels.ts: "grey_structure" -> "Grey structure",
      "on_site" -> "On site") and use it for site-log stages and equipment status (ContractorReportsPage,
      ContractorTeamPage, ConstructionTrackerPage) and budget categories (BudgetPlannerPage - this replaces the
      R10d follow-up).
   b. MarketplacePage, MessagesPage, MyListingsPage: when the admin switched the feature off, the TITLE still says
      "... is coming soon". Change the title to "Marketplace is switched off" / "Messaging is switched off".
   c. src/features/shared/PlannedPage.tsx is no longer used by any route: list it in the report so Saad can
      delete it (do not delete it yourself).
1. CardNav -> the public header in layouts/PublicLayout.tsx (replace the current header + mobile menu).
   logo = the ArchiCraft logo; cards ONLY with routes that exist:
   "Product" (Features, How it works, Design gallery), "For professionals" (Marketplace, Get verified),
   "Help" (Help & support, Privacy, Terms). cta = "Start designing" -> /signup (or the user's dashboard when
   signed in). theme follows the site theme; accentColor = var(--accent) value; openOn="click".
2. SpecularButton -> ONLY the landing hero's main button ("Start designing") and the final call-to-action
   button at the bottom of the landing page. lineColor = accent, tint subtle, size "lg". Nowhere else.
3. ScrollExpand -> one new landing section right after the hero (in LandingPage.tsx), useWindowScroll,
   src = the best real 3D/photo render from public/gallery (pick from manifest.json), title
   "From a one-line brief to a buildable house", children = one short line + a "See the gallery" link.
   It must work with the existing smooth scroll (smoothScroll.ts / Lenis). On phones (< 768 px) or reduced
   motion use enabled={false} (shows the full image, no pinning).
4. AccordionGallery -> replace the card grid in DesignGallerySection.tsx on the landing page (NOT the full
   gallery page). Items from useGalleryManifest: 5-6 real designs (5 Marla, 7 Marla, 10 Marla, 1 Kanal,
   2 Kanal...), label like "10 Marla - Modern", link to that design in the gallery. accentColor = accent,
   grayscale on, trigger hover (tap on phones), height 460.
Report: docs/handoff/public-site-components.report.md

### R10b: Sign-in, account and reviews  [size M]
0. Small fixes from the R10a review first:
   a. Landing hero: the SpecularButton "Start designing" looks dark olive and weaker than "See how it works" and
      the lime header button. Make it the strongest button on the page: lime fill (tintOpacity ~0.9 with
      tint = accent, textColor = var(--on-accent)) keeping the moving edge light. Same for the final CTA.
   b. CardNav has no way to sign in. Add a "Sign in" link (left of "Start designing" on desktop; inside the
      menu on phones). When signed in, show "Dashboard" instead and the CTA goes to the user's dashboard.
1. CodeSlots -> every 6-digit authenticator code entry: the two-step sign-in screen (AuthPages.tsx, the
   verifyTwoFactor step) and Security settings enable/disable (SecuritySection.tsx, replaces the 6 separate
   inputs). length 6, autoFocus on the sign-in step, status "success" when the server accepts, "error" when
   it refuses (the slots drain and clear), then back to "idle" on the next digit. Paste of a 6-digit code
   must work. Keep the existing error text under it.
2. PeekRating -> the rating control in ProfessionalProfileDialog.tsx "Rate <name>" / "Edit review" form,
   labels Poor / Fair / Good / Very good / Excellent, activeColor amber like the existing stars, allowClear off.
   The read-only stars in the review list stay as they are.
3. PixelCard -> the role cards on sign-up (AuthPages.tsx, around the role selection: Homeowner / Architect /
   Contractor). Keep the same click/keyboard selection; selected card uses trigger "always", others "hover";
   colours from the accent; opacity ~0.35 and fade ~0.7 so the text stays readable; size the cards to the
   current layout (not 300x400 fixed).
Report: docs/handoff/sign-in-and-account-components.report.md

### R10c: Design workspace  [size M]
1. PillNav -> the workspace tab bar in DesignWorkspacePage.tsx (2D Floor Plan, Front Elevation, 3D Model & Walk,
   Cost & BOQ, How This Design Was Made, AI Design Assistant). layout "joined", itemStyle "plain",
   hoverEffect "glide", indicator "pill", highlightColor = accent, no logo, collapse "auto" (folds to a menu
   on phones). Give each item href "#<tabId>" and activeHref "#<current tab>"; onItemClick calls
   preventDefault and switches the tab exactly like today (URL/state behaviour unchanged). Keep tab
   semantics: aria-current on the active item, arrow keys still work.
2. PromptBar -> the message input of the AI Design Assistant tab only (not the New Design brief box).
   models = [] and efforts = [] (hide both pickers), no onDictate (no mic). commands = the assistant's real
   actions only, e.g. /refine, /style, /society, /setbacks, /rooms - each inserts a starter phrase the
   assistant already understands. sources: only "Attach my plot image" if the assistant accepts an image
   today; otherwise sources = []. busy = the existing assistantBusy; onSend calls the existing send function.
   width 100%.
3. RefineFrame -> AiVisualisationCard.tsx, around the AI photo-realistic render: status queued/generating while
   the request runs, complete when the image arrives, error with onRetry = the existing "generate" action.
   aspectRatio from the image (16 / 9 default), width = card width. The cached-only first load must still
   NOT spend Gemini credits.
Report: docs/handoff/design-workspace-components.report.md

### R10d: Architect Clients & contracts page  [size M]
Step 0 - small fixes from the R10c review first:
   a. Authority names: the rules report (GET /api/design/rules, layout rules_applied) and /api/r2/validation now
      also return authority_name ("DHA Lahore", "CDA (Islamabad)"). Show authority_name (fallback authority)
      in the workspace chips ("Authority: ...", "<...> rules - x of y verified"), the Rules applied panel title
      line and the Validation Reports table. Never show codes like DHA_LAHORE / DHA_ISB_RWP to users.
   b. AiVisualisationCard: when nothing has been generated yet (cached-only answer not_cached), show the normal
      "Generate AI visualisation" state - not RefineFrame with a "Ready" chip on an empty frame and not the
      error state. RefineFrame only appears once the user clicks Generate (generating) or an image exists.
   c. Check the error state text once with a real failing call: it should keep the server's message.
ClientManagementHub (from 21st.dev, file docs/handoff/component-notes/ClientManagementHub.md) -> the layout of
ArchitectClientsPage (/app/architect/clients), rebuilt with REAL data only:
- Client list = /api/pro/clients (and contracts from /api/pro/contracts/mine): name, avatar initials, project,
  status, last activity; Message button opens the existing Messages thread; Bookmark only if it can be saved
  (otherwise remove it).
- "Agreements overview" = signed contracts vs pending quotations (real counts).
- REMOVE the "Clients source" platform card, all Upwork/Freelancer/Fiverr badges and logos, "Add platform
  integration", the 21st.dev link and all default sample data. If you want a source card, use real sources
  only: Marketplace, Jobs & bids, Shared design - and only if the API gives that field (else leave it out
  and add a line to backend-requests.md).
- Copilot box: keep only if it sends to the existing AI assistant; otherwise remove it.
- Empty state when there are no clients yet: "No clients yet" + link to Find work.
Report: docs/handoff/architect-clients-and-contracts.report.md

## R6b: Forgot password + Reset password pages  [size S, after R6, before R7]
Backend done by Claude (10 Dec 2026): store/web_auth.py, store/accounts.py, tests in tests/test_security_web1.py.
Frontend only - replace the "Support assisted" placeholders in AuthPages.tsx (ForgotPasswordPage, ResetPasswordPage).
API (both are signed-out POSTs, send the CSRF token like login):
- POST /api/auth/password/forgot {email} -> always 200 {success, message, email_configured} (the same answer
  whether the account exists or not). 422 for an empty/invalid email, 429 when asked too often.
- POST /api/auth/password/reset {token, password} -> 200 {success, message}; 400 link invalid/expired/used,
  422 password too short / breached (field_errors.password), 403 suspended, 429 too many tries.
Pages:
1. /forgot-password: email field + "Send reset link". After submit always show the message from the server
   ("If an account uses this email ...") and "Back to log in". If email_configured is false, add one muted line:
   "Email is not set up on this server yet - contact support to reset your password." Keep the support link.
2. /reset-password#token=...: read the token from the URL hash (like VerifyEmailPage), then "New password" +
   "Confirm password" (must match, show the minimum length rule, show/hide eye), submit -> success screen
   "Password changed" + "Log in" button. On 400 show "This link is not valid or has expired" + "Ask for a new
   link" (to /forgot-password). No token in the URL -> the same message.
3. Never put the token in a query string or console log; clear it from the address bar after reading.
4. Make sure /reset-password is routed in App.tsx (public, no login needed).
Test locally with ARCHAI_EMAIL_DEV_LINK=1 (forgot returns dev_token) on a temporary SQLite server only.
Report: docs/handoff/R6b.report.md with screenshots (forgot sent, reset form, reset done, expired link).

## R7: Full check (F7)
"Read docs/handoff/2026-12-06_website-1.md, do Phase 6 only." Plus: confirm no "Coming soon" page is left (R9); every role, every menu item, phone and laptop;
Lighthouse on landing, gallery, login, new design (performance and accessibility 90+ target).
Report: docs/handoff/2026-12-06_website-1.phase6.report.md

## R8: Viva runbook (F8, updated)
Hosting is now the Docker setup in deploy/ (see deploy/DEPLOY.md, Oracle or Azure server), not a Cloudflare
quick tunnel. Write docs/DEMO_RUNBOOK.md: how to check the hosted site is up, demo accounts (no passwords in the
file), 5 demo prompts (5 Marla, 7 Marla Spanish, 10 Marla, 1 Kanal, 2 Kanal) with expected time, the fallback
(run locally with start_all.ps1), and what to do if the Gemini quota runs out. Report: docs/handoff/viva-and-demo-runbook.report.md

## R11: UX laws, motion by frequency of use, solid 3D, side elevation  [size L, after R8; one sub-task per chat]
Use the skills in .agents/skills (emil-ui-skills for motion, ui-ux-pro-max for the UX rules). No new npm
packages (motion, gsap and three are already installed). Keep CRLF in NewDesignPage.tsx and apiService.ts. Do not
touch generation/, data/, output/. Do not commit.

0. Small fixes from the R6b/R7 review first:
   - R6b had no screenshots: add docs/handoff/r11/r6b_forgot_sent.png, r6b_reset_form.png, r6b_reset_done.png,
     r6b_link_expired.png (temporary SQLite server, ARCHAI_EMAIL_DEV_LINK=1).
   - Never run the pytest suite while a local server is generating designs (the R7 "TEST ISOLATION VIOLATION"
     came from the Playwright server writing archi_50x90_modern_con_daa1f6 during the test run).
     tests/test_admin_api.py already expects 8 scopes and passes (11 passed).

### R11a: Side elevation of a corner plot (new backend field)  [size S]
The backend now returns `images.elevation_side` (PNG) for a corner plot: the elevation seen from the link road,
in the same style, colours and water-tank position as the front elevation and the 3D views. It is absent for
other plots.
- Design workspace, Elevation tab: when `images.elevation_side` exists show a two-option segmented control
  "Front (main road) | Side (link road)"; default Front. No control when it is absent. Same zoom/pan as the front.
- Download / export menu: add "Side elevation (PNG)" when present.
- Shared read-only workspace (architect / contractor Client Designs): same control.
Screenshots: r11/side_elevation_toggle.png (a corner design: type "corner plot 40x68, link road on the right"
in a brief on the temporary server) and r11/no_toggle_normal_plot.png.

### R11b: Motion by frequency of use  [size M]
0. Small fixes from the R11a review first (12 Dec):
   - r11/side_elevation_toggle.png is still not valid. It again shows the fake project "corner_40x68_demo" (title
     "40xundefined Residence", "Project not found" in Try another front), and the picture under "Side (link road)"
     is a FRONT elevation (its caption reads "FRONT ELEVATION | MODERN BOX-FRAME"). Do not mock the API or reuse a
     front image. Generate a real corner design on a temporary server with the AI switched off (no Gemini credits):
     set ARCHAI_LLM_OFF=1 and ARCHAI_USE_SQLITE=1, brief "corner plot 40x68, link road on the right, 2 storey,
     5 bedrooms". The side picture must be the backend file *_side_elevation_2d_*.png whose caption reads
     "SIDE ELEVATION (RIGHT LINK ROAD)". Retake side_elevation_toggle.png and no_toggle_normal_plot.png.
   - Your test count (16 files / 52 tests) is from before the R12 work: the suite is now 17 files / 58 tests
     (billing_plans.test.tsx). Re-run and report the real numbers.
   - Also take the R12 screenshots listed under R12 (tables dark/light, billing states).
Rule: the more often an action is used, the less it is animated.
- Used many times a day (sidebar links, workspace tabs Plan/Elevation/3D/Cost, dropdowns, table rows, chat
  messages, filters, typing): no entrance animation; state changes at most 120-150 ms, ease-out, opacity or
  transform only. Remove page-enter fades / slide-ins on every dashboard route and on tab switches.
- Used now and then (dialogs, drawers, toasts, menus): 150-220 ms, ease-out in, faster out (~120 ms).
- Rare moments (landing hero, design finished, verified badge granted, payment done, first project):
  expressive animation allowed (up to ~600 ms, spring), once, never blocking input.
- One motion token file (durations + easings) used everywhere; delete one-off timings.
- `prefers-reduced-motion`: every animation off or reduced to opacity; React Bits effects paused.
- Nothing animates layout (width/height/top/left); no animation on keyboard-driven navigation.
Report a table: component, frequency (high/medium/rare), before, after.

### R11c: Hick's law and Postel's law  [size M]
0. Small fixes from the R11b review first (12 Dec):
   - The R12 screenshots were taken from an OLD build: frontend-v2/dist was rebuilt only after the screenshots
     (dist/index.html is newer than table_dark.png). billing_not_configured.png still shows the old page ("Free tier
     (2 designs / month)", "set SAFEPAY_API_KEY and SAFEPAY_WEBHOOK_SECRET", Professional plans shown to a homeowner),
     and table_dark.png still shows the old light-grey second row. Run `npm --prefix frontend-v2 run build` FIRST,
     then retake r12/table_dark.png, r12/table_light.png and r12/billing_not_configured.png, and add
     r12/billing_architect.png (architect sees Professional / Studio only, Billing in the sidebar).
   - Always build before any screenshot from now on, and say in the report that you did.
   - Templates page (done by Claude, 12 Dec: features/homeowner/TemplatesPage.tsx shows each template's built design,
     "View design" and "Use this design" open a copy in the workspace). Do NOT change its logic. Only take
     r11c/templates_built.png and r11c/templates_viewer.png AFTER Saad has run `python tools/build_templates.py`
     (if no card has drawings yet, write that in the report instead of faking it).
Hick's law (fewer choices = faster decisions):
- New Design: the three ways to start (write brief / guided form / AI interview) with ONE marked "Recommended";
  advanced options (authority override, facing, setbacks) behind "More options".
- Style picker: show the 5 styles that fit the brief first + "Show all 20 styles".
- Sidebars: at most 7 top-level items per role; group the rest (e.g. Account: Profile, Settings, Billing,
  Help) and put rarely used pages under "More". Admin console: group into People, Content, Money, System.
- Every page has one primary button; secondary actions are text/outline buttons or in a "..." menu.
Postel's law (accept what users type, send one clean format):
- Plot size accepts "40x68", "40 x 68", "40'x68'", "40×68", "40 by 68", "12 marla", "1 kanal"; show the
  understood value under the field ("40 ft x 68 ft, about 12 marla") before submit.
- Phone accepts +92 / 0092 / 03xx with spaces or dashes; CNIC with or without dashes; PKR amounts with commas,
  "lakh"/"crore" words; emails trimmed and lower-cased; pasted text trimmed. Normalise in one util with tests.
- Errors say what was understood and how to fix it, never just "invalid".
Vitest tests for the normaliser (at least 15 cases).

### R11d: Doherty threshold (< 400 ms) and overall appeal  [size M]
- Every click answers within 100 ms (pressed state / spinner in the button); every view shows something useful
  within 400 ms: skeletons sized like the real content for dashboards, lists, workspace tabs.
- Optimistic UI for: send message, mark notice read, pin/resolve comment, budget line edit, tracker update
  (roll back with a toast on error).
- Prefetch the route chunk and its first GET on hover/focus of sidebar links; cache GETs for 30 s
  (stale-while-revalidate) so going back is instant.
- Generation: the progress card appears instantly with the first stage, never a blank wait.
- Measure: report the time to first useful content for 6 pages (landing, dashboard, workspace, marketplace,
  messages, admin dashboard) before and after, from the Performance panel (laptop, no throttling) and Lighthouse.
- Overall appeal: one spacing scale, one radius, one shadow scale, consistent icon size and weight; check every
  role at 1440x900 and 390x844 in dark and light; fix anything that looks unfinished (clipped text, uneven
  cards, mixed button heights).

### R11e: Solid drawing in the 3D viewer  [size M]
"Solid drawing" (animation principle): forms must read as solid volumes with weight, in correct perspective.
In the three.js viewer (design workspace 3D tab and walkthrough):
- Camera: perspective FOV 35-45 deg (no fish-eye), sensible near/far so nothing z-fights; orbit limited so
  the camera never goes under the ground or inside a wall; smooth damping.
- Light: one sun (directional, soft shadow map, shadows on the ground and between storeys) + hemisphere sky
  light; tone mapping ACES, sRGB output; no flat unlit faces.
- Contact: soft contact shadow under the house; slight ambient occlusion (SSAO from three/examples/jsm, which is
  part of the installed three package) behind a "High quality" toggle, off on phones.
- Edges: thin outline on building edges at the far zoom so volumes read clearly; no gaps between walls and
  slabs; the tank, railings and tiled roofs as the scene file gives them (`front.boxes`, `palette.rail_type`,
  `palette.roof_type`).
- Corner plot: the scene file has `site_context.roads` with the link road; draw it (road + footpath) on that
  side as the 3D images now do.
- Performance: keep 60 fps on the laptop and >= 30 fps on a phone at default quality.
Screenshots: r11/solid3d_before.png, r11/solid3d_after.png (same camera), r11/corner_3d.png.

Report: docs/handoff/corner-plot-side-elevation.report.md (one section per sub-task, tests, screenshots in docs/handoff/r11/).

## R12: Billing, plans and table rows  [size M, after R11a; one chat]
STATUS 12 Dec: R12a, R12b, R12c and the R11a title fix were done by Claude (Antigravity was out of quota);
see docs/handoff/2026-12-12_payments-and-plans.report.md. Still open for Antigravity: the R11a side-elevation screenshot on a real corner
design, the R11a report, and the R12 screenshots (r12/table_dark.png, table_light.png, billing states).
Backend changed on 12 Dec (store/payments.py, store/plans.py). No new npm packages. Keep CRLF in apiService.ts.
Do not touch generation/, data/, output/. Do not commit.

0. Finish R11a first (Antigravity stopped on quota before the report). The four R6b screenshots are fine.
   r11/side_elevation_toggle.png is not valid: it was taken on a fake demo project ("corner_40x68_demo") whose
   image does not exist (broken image, "Project not found", title "40xundefined Residence"). Retake it on a REAL
   corner design generated on the temporary server (brief: "corner plot 40x68, link road on the right, 2 storey,
   5 bedrooms"), and fix the title so a missing plot length never shows "undefined". Then write
   docs/handoff/R11a.report.md.

### R12a: Table rows (one colour per row, no zebra)
- features/admin/components/DataTable.tsx line ~272 alternates `bg-[#FAF8F5]/50` and `bg-white`: in the dark
  theme every second row turns white/grey (see the Cost Configuration screenshot). Use ONE row background from the
  theme tokens for every row (dark: the card surface; light: white), a 1 px divider between rows, and a subtle
  hover / selected state only. Check every other table and list (admin, contractor BOQ / materials / labour,
  budget planner, invoices) for the same alternating pattern and remove it.
- Screenshots: r12/table_dark.png, r12/table_light.png (Cost Configuration, Users).

### R12b: Billing page wired to the real backend
API (all need a signed-in user):
- GET /api/billing/invoices -> {configured, missing_settings[], environment, plan{plan_code,name,status,
  current_period_end}, entitlements{plan_code, plan_name, daily_limit, features{dxf, clean_pdf, pro_badge}},
  products[{id, name, billing, amount_pkr, description, plan_code}], items[invoices]}.
- POST /api/payments/checkout {product_id} -> {checkout_url, order_ref}; 503 {not_configured:true} when the
  Safepay keys are not set; 502 {error} when Safepay refuses. Redirect with window.location.assign(checkout_url).
- Safepay returns to /app/<role>/billing?checkout=returned&ref=<order_ref> (or checkout=cancelled). On
  "returned": POST /api/payments/verify {ref, sig?} (pass `sig` / `signature` from the query string if Safepay
  adds one). If {paid:false} poll again every 3 s, at most 5 times, with "Confirming your payment with
  Safepay..."; then show "Not confirmed yet - we'll keep checking; you can refresh" (never claim success).
  {paid:true} -> success state with the plan name and end date, refresh the profile.
Page:
- Current plan card: plan name, end date, today's design count / daily limit (from /api/profile or me),
  what it unlocks (DXF, clean PDF, Pro badge) as ticks.
- Plan cards from `products` only (no hard-coded features or prices); mark the current plan; group monthly /
  yearly with a toggle; homeowners see plot_pass + homeowner_pro_*, architects/contractors see professional_*
  + studio_monthly.
- Not configured: a calm notice "Payments are not set up on this server yet" and, for admins only, the names
  in `missing_settings` (never values). Buy buttons disabled with that reason.
- Sandbox label: "Safepay sandbox - test cards only, no real money" near the buy buttons.
- Invoice table: date, plan, amount (Rs, thousands separators), method, status chip.
- Add the Billing route + sidebar item for architect and contractor layouts too (/app/architect/billing,
  /app/contractor/billing) using the same page.
### R12c: Upgrade prompts where a plan matters
- DXF export: the API now answers 402 {upgrade_required:true, feature:"dxf", error}. Show an upgrade dialog with
  the message and a "See plans" button (to billing), not an error toast. Same for any 402.
- PDF export on the free plan has a "FREE PLAN PREVIEW" band: label the export menu item "PDF (free plan
  preview)" when entitlements.features.clean_pdf is false.
- New Design: when the daily limit is reached (429 quota_exceeded) show the limit, when it resets, and
  "Get more designs with Plot Pass".
- Marketplace cards and profile dialog: a small "Pro" badge when listing.pro is true (listing order already
  comes from the backend).
Vitest: billing page states (not configured, plans, returned-paid, returned-pending, cancelled), 402 dialog.
Report: docs/handoff/2026-12-12_payments-and-plans.report.md, screenshots in docs/handoff/r12/.
