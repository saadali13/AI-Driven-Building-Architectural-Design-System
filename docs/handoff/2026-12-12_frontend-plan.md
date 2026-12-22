# Frontend: what is left (12 Dec 2026, updated 13 Dec)

This file lives in `docs/handoff/` next to `2026-12-07_frontend-remaining.md`.
Ground rules stay the same: frontend only, never touch `generation/`, `data/`, `output/`, never commit,
keep CRLF files CRLF, no new packages, run `npm --prefix frontend-v2 run build` BEFORE every screenshot.

Order: **R11e → R13 → R17 → R18 → R19 → R20 → R14 → R15**. R11d is done (approved 13 Dec). R16 (hero) was built by Claude on 13 Dec.

---

## Already done by Claude on 12 Dec (do NOT redo, do not change the logic)

- `features/homeowner/TemplatesPage.tsx`: templates show their built design (pictures, cost, size),
  "View design" opens a viewer, "Use this design" copies the design into the workspace.
- `components/architectural/House3DViewer.tsx`:
  - each mumty / roof room has its own small tiled roof (it was one huge roof over the whole terrace);
  - the Spanish eave band follows only the outer edges of the roof (it no longer floats across the open terrace);
  - the front bands and frames now hide together with their floor in "show up to floor N" and the cut-away
    views (they used to float in the air);
  - irregular plots: nothing is drawn outside the plot (the street wall, paving, hedges and trees);
    a duplicated lawn was removed.
- Tests: `__tests__/templates_built.test.tsx`, `__tests__/house3d_roofs.test.ts`.
- 13 Dec (evening): the paid admin "design verification" was REMOVED (ArchiCraft is not an approving body).
  Replaced by architect design reviews: architects set their own price (`ReviewRequestsPanel` on
  /app/architect/reviews), homeowners send a design from the Cost tab (`ArchitectReviewCard.tsx`), marketplace cards
  show "Design review & stamp: PKR X". The architect stamps the drawings outside ArchiCraft. Files:
  `features/reviews/reviewApi.ts`. Commercial briefs (plaza / school / restaurant) show a "Building type" chip
  (`liveBriefChips.ts`). Hero: no wireframe box; colours from the theme. New theme tokens in `index.css`:
  `--accent-2` (teal), `--accent-3` (apricot), `--info`, `--surface-3`, `--brand-gradient` + Tailwind colours
  `accent-2`, `accent-3`, `info`, `surface-3` and helpers `.text-gradient-brand`, `.bg-brand-gradient`, `.ring-brand`.
- 13 Dec (later): new landing hero (`LandingPage.tsx`, `HeroHouse.tsx`, `index.css` hero classes); cost panel
  rewritten with theme colours + "Estimated cost from construction websites" table + basement card
  (`DesignCostPanel.tsx`); design verification (`DesignVerificationCard.tsx` in the Cost tab, admin page
  `/admin/design-reviews`, public page `/verify/:ref`); bot check on sign-up / reset (`components/security/HumanCheck.tsx`);
  `finance` admin scope added in `features/admin/scopeUtils.ts`. Do not redo these; do not change their logic.
- 13 Dec: 3D viewer draws the swimming pool (blue water + coping) and, on irregular plots, the plot first and the
  lawns / paving cut to the plot outline; the plan sheet API serves the basement as floor -1.

---

## R11e (already in `2026-12-07_frontend-remaining.md`)

Do it as written there. Step 0 first, from the R11d review: on the 390 px mobile screenshot the dashboard counters
show a blurred "9" while the real value is 0 (the rolling-digit Counter caught mid-animation, or resting on the
wrong digit). Make the Counter land on the true value, show the final value at once under prefers-reduced-motion,
and take `r11/r11d_mobile_390_fixed.png` after 2 seconds.

---

## R13: colour shades and dead ends on New Design (from Saad's screenshots)  [size M]

1. **"Improve with AI" panel**: its background is a grey-green see-through wash, and the text on it is hard to
   read. Use the normal card surface (`bg-[var(--surface-1)]` + `border-line`), the same as the other cards.
   Keep the warning rows amber, but use the solid amber tint token (`--tint-warning` background,
   `--edge-warning` border) with body-colour text, not text on top of the grey wash.
2. **The "Improve with AI" panel goes stale**: after the brief changes (for example, the 5 marla example is
   replaced with a 10 marla brief), the panel still shows the old "Understood: Plot 25 x 45 (5 marla)" chips and
   the old warnings. Clear it or re-run it whenever the brief text changes, and show
   "Brief changed - press Improve again" until the user does.
3. **Right column "Defaults & assumptions" and the clause-by-clause cards**: light green fills with white or
   light-green text are almost unreadable in the dark theme. Use the surface colour, with a 1 px green left
   border for "Understood", amber for "Partly" and red for "Not understood". Body text uses `text-ink-700` /
   `text-ink-900`. Check the light theme too.
4. **"What we understood" Storeys row**: the long red message ("Ground Floor Coverage Deficit: Ground floor room
   program requires 124...") is cut off. Show a short label ("Too much on the ground floor") and put the full
   sentence in a details line under it (or a tooltip), so no truncated text is left.
5. **Corner plot chip**: DONE by Claude on 13 Dec (`liveBriefChips.ts` shows "Facing / corner: Corner plot"; test
   `__tests__/live_chips_corner.test.ts`). The red Storeys "Ground Floor Coverage Deficit" chip was a wrong
   server pre-check, fixed on the server - nothing to do here.
6. **"Decision needed" card**: it can still say "No option fits automatically. Please adjust your brief below."
   The backend now almost always sends options (for example "Use the CDA minimum setbacks, and 3 bedrooms
   instead of 4"). Render every `questions[].options[]` as a button that posts the choice. Only when
   `options` is really empty, show the honest message plus an "Edit brief" button that scrolls to the
   brief and selects the plot size.
7. **Billing "Not available yet" buttons**: the disabled primary buttons show as a solid olive block. Disabled
   buttons must look disabled: use the `secondary` variant with `disabled` (neutral surface, muted text) and keep
   the reason line above them.
8. Screenshots in `docs/handoff/r13/`, all taken after a fresh build:
   `improve_panel_dark.png`, `improve_panel_light.png`, `understood_panel_dark.png`, `decision_options.png`
   (use the brief `5 marla corner plot house, CDA Islamabad, 2 storey, 5 bedrooms, front lawn 15 ft, rear lawn 15 ft`),
   `billing_disabled.png`.

## R13 additions (13 Dec, from Saad's new screenshots) - do these inside R13

9. DONE by Claude (13 Dec) - skip. Was: **Cost page (`components/architectural/DesignCostPanel.tsx`) is unreadable in the dark theme.** It hard-codes light
   colours: `bg-white`, `bg-[#F7F7F2]`, `border-[#E2E7E1]`, `text-[#68736C]`, `text-[#202923]`. Result: white KPI cards
   on a dark page, white group-header rows, item names and the "Construction cost of this design", "Cross-check with
   the market rate", "Sourced construction total" and "Grand total" lines almost invisible, and the 8 bottom stat
   cards with invisible values. Replace every hard-coded colour with the theme tokens the rest of the app uses
   (`bg-[var(--surface-1)]` / `bg-surface`, `border-line`, `text-ink-900` / `text-ink-700` / `text-slate-500`,
   accent for totals). One surface colour for all table rows (no zebra), group headers as a slightly raised surface
   with bold text, totals rows bold with the accent colour, the "Front works (allowance)" block as a muted warning
   tint, "no verified unit price" in muted amber (not red). Check dark and light.
10. **Billing "Not available yet" buttons** are still solid olive blocks: use the `secondary` variant + `disabled`
    (neutral surface, muted text) in `BillingPlansPage.tsx`.
11. Screenshots add: `r13/cost_dark.png`, `r13/cost_light.png` (scroll to show the BOQ table and the front works).

## R16: New landing hero - DONE by Claude on 13 Dec (screenshots in `docs/handoff/r16/`). Skip.

## R17: Cost page data that is new on the server (13 Dec)  [size M]

The backend now returns more in `design_cost`:
1. DONE by Claude (13 Dec, `MarketSourcesTable` in `DesignCostPanel.tsx`) - skip. Was: `cross_check.sources`: one row per website we collected a turnkey rate from (`source`, `url`, `city`, `tier`,
   `rate_date`, `rate_pkr_per_sqft`, `total_pkr`, `formula`, `exact_match`), plus `range_pkr`, `median_pkr` and
   `sources_note`. Show a "Market comparison" table under the cross-check: website name (link, opens in a new tab),
   city / tier, date, rate per sq ft, this design's figure, and the formula in small text; mark `exact_match` rows
   ("same city and finish"). Show the range and median as one line above the table and the `sources_note` under it.
2. DONE by Claude (13 Dec) - skip. Was: `summary.basement_pkr` / `summary.basement_sqft`: when > 0 add a "Basement" KPI card (area + amount) and make sure
   the BOQ group "Basement" renders like the other groups. The grand total already includes it.
3. Billing / exports: `plan.features.dxf_free_left` (0 or 1) and `plan.features.other_exports` (false on the free
   plan). Billing page: the free plan's DXF line becomes "1 free AutoCAD (DXF) export - 1 left" (or "used"); add
   "PNG, SVG and 3D exports" as a paid feature. Export menu: on the free plan show a small lock on PNG / SVG / OBJ /
   Blender (they return 402 and open the upgrade dialog, which already works) and "1 free" next to DXF while it is
   unused.
4. Screenshots (still wanted, of Claude's work): `r17/market_sources.png`, `r17/basement_cost.png` (generate "1 kanal house 50x90, 2 storey,
   5 bedrooms, basement with home theatre"), `r17/billing_free_dxf.png`, `r17/export_menu_free.png`.

## R18: Workspace - layout concept, basement tab  [size S]

1. Every design now has `concept` = `{id, label}` (classic / front_court / rear_court / twin_court). Show the label
   as a small badge under the design title, and give "New variation" the tooltip "Tries a different house shape
   (L-shape, courtyard) when the plot allows it".
2. Plan viewer: designs with a basement return a floor `{index: -1, label: "BASEMENT"}` first in `floors`. The tab
   already appears, but the room side panel uses `planModel.floors[floorIdx]` and falls back to the ground floor for
   -1 (`PlanViewer.tsx` ~line 579). For `floorIdx < 0` build the panel from `sheet.rooms` instead.
3. Screenshots: `r18/concept_badge.png` (the 2nd variation of "10 marla house 35x65, 2 storey, 4 bedrooms, drawing
   room, kitchen, car porch" is an L-shaped house), `r18/basement_tab.png`.

## R19: Roll out the extended colour palette (more professional look)  [size M]

Saad wants more colour in the site, in the theme's own family (lime brand + teal + warm apricot, already defined in
`index.css`, dark and light). Apply it with taste, no new packages:
1. Dashboards (homeowner, architect, contractor, admin): KPI card icons in round tinted tiles that rotate through
   `accent` / `accent-2` / `accent-3` / `info` (`bg-accent-2-soft text-accent-2` etc.); keep numbers `text-ink-900`.
2. Status badges: success = accent, in progress = info, waiting = accent-3, error = danger (one shared Badge tone map).
3. Charts (Recharts / SVG): series colours accent, accent-2, accent-3, info, in that order.
4. Page headers: a small eyebrow label in `text-accent-2` above each H1; section dividers `border-line`.
5. Landing sections below the hero: alternate the icon tiles between accent and accent-2; the pricing "most
   popular" card gets `.ring-brand`.
6. Links in body text: `text-accent-2` with underline on hover (dark); light theme uses its own tokens automatically.
Do not change the hero (`LandingPage.tsx` hero block, `HeroHouse.tsx`). Check contrast 4.5:1 in both themes.
Screenshots: `r19/dashboard_dark.png`, `r19/dashboard_light.png`, `r19/admin_dark.png`, `r19/landing_sections.png`.

## R20: Commercial buildings in the UI  [size S]

The engine now designs a shops + offices plaza, a school and a restaurant from the normal brief box
("commercial plaza G+3 on 1 kanal 50x90 Lahore", "school 2 storey on 2 kanal 90x100", "restaurant on 10 marla 35x65").
1. New Design page: add these three as example prompts under the brief box (a "Commercial" group).
2. Workspace: the design's `concept.label` ("Shops + offices plaza" / "School" / "Restaurant") as a badge (R18
   already adds the badge: check it shows for these). Hide house-only controls for them (bedroom edit chips, "add
   a bedroom" quick actions) when `design.typology` is set.
3. The cost tab and the architect review card work as for houses: nothing to change.
Screenshots: `r20/new_design_examples.png`, `r20/plaza_workspace.png`, `r20/school_plan.png`.

## R14: workspace and 3D checks after Claude's 3D fixes  [size S]

1. Open a Spanish design, a corner design and a tapered design (brief:
   `tapered plot 30 ft on the road, 40 ft at the back, 60 ft deep, 2 storey, 3 bedrooms, kitchen, lounge, car porch`)
   in the 3D viewer. Screenshot: full house, "show up to ground floor", "show up to first floor".
   Report anything that still floats or sits outside the plot. Do not change the House3DViewer logic: list the
   problems in the report for Claude to fix.
2. The 3D toolbar: the floor buttons must say "Ground", "First", "Roof" (not 0 / 1 / 2) and show the current
   choice clearly in both themes.
3. Screenshots in `docs/handoff/r14/`.

## R15: Templates page screenshots (after Saad builds the templates)  [size S]

Only after Saad has run `python tools/build_templates.py`:
`docs/handoff/r15/templates_grid.png`, `templates_viewer.png`, `templates_use_opens_workspace.png`.
If a card shows "Design being prepared", say which one in the report. Do not fake it.

---

## Backend items that stay with Claude (not for Antigravity)

- Done 13 Dec (evening): commercial generator (`generation/commercial.py`: plaza, school, restaurant), architect
  design reviews (`store/design_review.py`), tester accounts for architect / contractor.
- Done 13 Dec: layout concepts (L-shape / rear courtyard / courtyard house) for "new variation", basement bedrooms,
  lift in the service air-well, ground-floor powder room on small plots, free plan = 1 DXF + PDF, basement cost,
  market sources, corner-plot pre-check. Next: split-level / stepped-terrace concepts.
- A 3 marla corner plot (20 ft wide with a 5 ft open strip on the road side) leaves 15 ft for the house. The
  engine says honestly that no design fits; maybe offer "use 3 ft on the corner side" if the society allows it.
- The 0'-6" sliver strip ("REAR COURT 0'-6"") beside the 3 marla bedroom should be merged into the room.
