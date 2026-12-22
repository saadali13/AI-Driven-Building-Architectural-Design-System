# Task: Responsive 1 - every page works and feels good on phone, tablet and laptop (frontend only)
Owner: Antigravity. Reviewer: Claude. Do after the current task (new-design-ux / Phase 4b), not in parallel.
Do NOT touch generation/, data/, output/. Keep CRLF files as CRLF.

## Breakpoints to test (Playwright, local SQLite demo account with 3 projects - never the live DB)
- Phone 360x780 and 390x844 (portrait), phone landscape 844x390
- Tablet 768x1024 (portrait) and 1024x768 (landscape)
- Laptop 1366x768 and 1440x900, large 1920x1080
Pages: landing, pricing, login/sign-up, every homeowner page, workspace (2D plan, elevation, 3D,
walkthrough, cost), architect/contractor/admin pages that exist.

## Rules
1. App shell: sidebar = full on >= 1280 px, icon rail on 768-1279 px, off-canvas drawer (hamburger, swipe to
   close, focus trapped, Esc closes) below 768 px. Top bar keeps search (icon only on phone), bell, profile.
   A bottom tab bar on phones for the 4 main homeowner actions (Overview, New design, My projects, Profile).
2. Touch: every tap target >= 44x44 px with 8 px spacing; no hover-only actions (show them on long-press or
   as a visible "..." menu); inputs >= 16 px font on phones (no iOS zoom); correct input types
   (email, tel, number) and inputmode.
3. Layout: no horizontal scroll at any breakpoint (except inside tables, which scroll in their own container
   with a sticky first column); cards reflow 1 / 2 / 3-4 columns; modals become full-screen sheets on phones;
   sticky primary action button at the bottom of long forms on phones.
4. Plan and elevation viewers: pinch-zoom and pan with two fingers (react-zoom-pan-pinch), double-tap to zoom,
   "Fit" button; floor tabs scroll horizontally on phones.
5. 3D viewer and walkthrough: touch orbit (one finger rotate, two fingers zoom/pan); in walk mode on touch
   devices show an on-screen joystick (left) + drag-to-look (right) instead of keyboard/pointer-lock;
   lower quality preset by default on phones (smaller shadow map, no post-processing), toggle to "High".
   Respect prefers-reduced-motion.
6. Landing: hero 3D only on desktop/tablet landscape; phones get the still image; scroll story stacks without
   pinning on phones; no layout shift (CLS < 0.1).
7. Interactions: visible focus rings, smooth but short transitions (150-200 ms), skeletons while loading,
   toasts for results, optimistic UI for simple toggles (mark read, save), pull-to-refresh not required.
8. Performance targets on a mid phone profile (Lighthouse mobile): Performance >= 70 on landing,
   >= 60 on workspace; Accessibility >= 95 everywhere. Code-split the 3D viewer and the cost page chunk
   (both > 400 kB today) with dynamic import().

## Evidence and report
Screenshots per page per breakpoint in docs/handoff/website-1/responsive/ (name: <page>_<w>x<h>.png),
a table page x breakpoint -> OK / issue fixed / known gap, Lighthouse mobile scores, and a short screen
recording or GIF of the 3D walkthrough on a touch emulation if possible.
Report: docs/handoff/2026-12-07_responsive-1.report.md, then stop.
