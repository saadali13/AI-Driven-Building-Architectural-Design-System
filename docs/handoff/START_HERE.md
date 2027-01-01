# Antigravity: START HERE (onboarding, written by Claude, 5 Dec 2026)

You are joining a project that was built until now by another agent (Claude Code CLI). You have no memory of
that work, so read this file fully, then the files it points to. From now on YOU build the website; Claude
(the supervisor, in a separate chat) writes task files, reviews your reports and owns the design engine.

## 1. The project
ArchiCraft AI (Saad Ali Qureshi, CUST BSE223018, final-year project turning into a real product): Pakistani
homeowners describe a plot (English or Roman Urdu) and get floor plans, a front elevation, a 3D model with a
walkthrough and a PKR cost estimate, checked against the bylaws of their authority (LDA, CDA, DHA, Bahria...).
Architects and contractors are verified, bid on jobs and work with homeowners. Admins verify and moderate.

## 2. Stack and where things are
- Backend: api_server.py (Python ThreadingHTTPServer, port 8000; CRLF line endings, keep them).
  store/ = accounts, sessions, security, web_auth, websec, projects, jobs, community, admin*, oauth, db
  (Neon Postgres via DATABASE_URL in .env; local SQLite for tests).
- Frontend: frontend-v2/ (React 19, Vite 8, Tailwind 4, react-router 7, three, @react-three/fiber, gsap, lenis,
  vitest, oxlint). Port 5174. Pages in src/features/<area>/, layouts in src/layouts/, design system in
  src/design-system/, tokens in src/index.css + theme.ts.
- Design engine: generation/ (layout solver, drawings, elevation, 3D data, cost) + data/ (rules, RAG, rates)
  + output/ (generated designs). OWNED BY CLAUDE. Do not edit these three folders.
- Run locally: start_all.ps1 (starts api_server and `npm run dev`), or run_local.ps1.
- Tests: `python -m pytest tests -q` (backend), in frontend-v2: `npm run build`, `npm run lint`, `npm test`.
  17 engine tests currently fail in generation/ (Claude is fixing them): ignore them.
- Rules for agents: AGENTS.md (read it; the "Handoff loop" section at the end is how we work).

## 3. How we work (handoff loop)
1. Claude writes docs/handoff/<date>_<task>.md. Saad pastes one line to you.
2. You do exactly that task (one phase at a time), write the report docs/handoff/<task>.report.md
   (or .phaseN.report.md) and STOP. Saad tells Claude "report ready"; Claude reviews and answers
   "approved" or a fix list. Saad commits. Never commit, push, delete files, open .env or print keys.
3. Save tokens: read only what the task names. Use Planning mode for big tasks; ask before new dependencies
   unless the task file pre-approves them.

## 4. What is already done (read the reports, do not redo)
- Website 1, Phase 1 (design system + public site): DONE and approved.
  Night Studio theme (dark: #0E1113 bg, #ECE7DD text, #C6F35E lime accent only for main action/key numbers,
  #7A8B91 steel; drawings on #ECE7DD paper cards), Inter + Instrument Serif self-hosted, new landing with a
  3D house hero, scroll story, bento of real data, new public/auth pages, /pricing, /professionals.
  Report: docs/handoff/2026-12-06_website-1.phase1.report.md, ADR: docs/adr/ADR-web1-001-night-studio-theme.md.
  Two follow-ups from Claude's review still open: (a) remove the large empty gap after the scroll story
  (pin spacer) on desktop; (b) fix the 2 small tap targets. (Hallmark/unslop skills are Claude Code tools;
  you may skip them and list pages for Claude to audit.)
- Website 1, Phase 2 (security): DONE and APPROVED by Claude on 5 Dec after review (40/40 security tests pass;
  HttpOnly session cookie, CSRF double-submit, CORS limited to ALLOWED_ORIGIN, security headers, admin 2FA,
  upload checks, audit log). Report: docs/handoff/2026-12-06_website-1.phase2.report.md,
  ADR: docs/adr/ADR-web1-002-browser-sessions-and-security.md. One open item: the CSP is minimal (see 5b).

## 5. Your task now: PHASE 3 (roles and access) of docs/handoff/2026-12-06_website-1.md
Read, in this order: docs/handoff/2026-12-06_website-1.md (whole spec; Phase 3 section),
docs/handoff/2026-12-06_website-1-addendum.md (pricing, legal pages, pages per role, auth pages),
docs/handoff/2026-12-06_website-1-components.md (which free component to use for each page; used in Phase 4).
a) Phase 3 as written: one server-side `require(roles, verified, admin_scope)` check on every route +
   object-level ownership checks; admin scopes support / verifier / finance / super; unverified professionals
   cannot bid, message clients or open client designs; hire unlocks the architect's edit rights.
   Deliver the route-by-route access table and one 403 test per row.
b) Replace the minimal CSP with a full policy: default-src 'self'; script-src 'self'; style-src 'self'
   'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self' (+ the payment gateway
   later); frame-ancestors 'none'; object-src 'none'; base-uri 'self'. Check every page loads with no CSP
   console errors (the 3D hero, fonts, images, API calls).
c) Also do the two Phase 1 follow-ups in section 4.
Then write docs/handoff/2026-12-06_website-1.phase3.report.md and STOP.

## 6. Later phases (do not start until told)
Phase 4 dashboards for every role (use the components file), Phase 5 payments (Safepay sandbox), Phase 6 full
check. The frontend part of the 3D viewer upgrade (docs/handoff/2026-12-08_3d-1.md) will also come to you.

## 7. Hard rules (summary)
No edits in generation/, data/, output/. Keep CRLF in api_server.py, frontend-v2/src/services/apiService.ts,
frontend-v2/src/features/homeowner/NewDesignPage.tsx, start_all.ps1, reactbits Counter.tsx and GlassSurface.tsx.
Back up before overwriting (_backup_web1/phase3/). No destructive tests on the live Neon DB. If a key or the
database fails, stop and report.
