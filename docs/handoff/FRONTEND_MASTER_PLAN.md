# ArchiCraft AI — Frontend master plan (for Antigravity, after Claude Pro ends)

Written 7 Dec 2026 by Claude (supervisor). From now on Saad runs this plan with Antigravity alone.
Each task has: the prompt to paste, what "done" means, and the checks Saad runs before saying "approved".

## Ground rules (paste once at the start of every Antigravity chat)

```
Read AGENTS.md, docs/handoff/ANTIGRAVITY_START_HERE.md and docs/handoff/FRONTEND_MASTER_PLAN.md.
Rules: never commit, push, delete or restore files; never open .env or print keys; do not edit generation/,
data/ or output/; keep CRLF files CRLF (list in AGENTS.md); no new npm/pip packages without asking Saad;
Night Studio colours only; test with local SQLite demo accounts, never the live Neon database.
Work on ONE task only. When it is done write the report file named in the task, then STOP and wait.
```

## Order of work

| # | Task file | What | Size |
|---|---|---|---|
| F1 | `2026-12-07_website-2-legal-dashboards.md` | Pricing, Terms/Privacy/Refund/AUP/About, 4 role dashboards, replace 19 placeholder pages | L |
| F1a | `2026-12-07_auth-pages-2.md` | Log in / Sign up / Forgot password: two-column layout, role cards, strength meter, 2FA code boxes | M |
| F1c | `2026-12-07_auth-pages-3.md` | Auth redesign: card with rounded photo panel, pill inputs, app-style mobile, one frame for all 6 auth pages | M |
| F1b | `2026-12-07_website-3-professional-scope.md` | Architect + contractor full work cycle: jobs, bids, quotations, contracts, milestones, site logs, consultations, portfolio (incl. new store/pro_work.py) | L |
| F2 | `2026-12-08_3d-1.md` + section F2 below | Realistic 3D viewer, walkthrough, GLB export | L |
| F3 | section F3 below | "AI visualisation" button (photoreal elevation and 3D) | S |
| F4 | section F4 below | Generation progress screen | S |
| F5 | `2026-12-06_website-1.md` Phase 4c | Admin console: jobs, bids, verification queue | M |
| F6 | `2026-12-06_website-1.md` Phase 5 | Payments: Safepay sandbox (cards, JazzCash, Easypaisa) | L |
| F7 | `2026-12-06_website-1.md` Phase 6 | Full check: security tests, Lighthouse, accessibility, every role end to end | M |
| F8 | section F8 below | Demo hosting for the FYP viva | S |

Do them in this order. F1 and F2 matter most for the demo.

---

## F1 — Pricing, legal pages, dashboards
Prompt:
```
Read docs/handoff/2026-12-07_website-2-legal-dashboards.md and do Part A, then Part B, then Part C.
Report: docs/handoff/2026-12-07_website-2-legal-dashboards.report.md. Stop after the report.
```
If the task is too big for one chat, ask for "Part A and B only" first, then "Part C".

## F2 — 3D viewer (read 2026-12-08_3d-1.md first; these points are added)
Backend changes already made by Claude that the viewer must use:
- `scene3d.json` → `slabs` are now merged per level (about 15 rectangles instead of 40+ slivers). Draw each slab
  once. **Pitched / tiled roofs (Spanish, classical) go only on the top roof outline of the house and on the
  mumty, never on every slab.** The stacked "stepped" roofs in Saad's screenshot came from roofing every slab piece.
- `front` (colours, boxes, trees, gates) is the same street-front spec the elevation uses: use its colours so the
  3D matches the elevation.
- Terraces (`floors` with terrace/balcony use) get paving tiles, not grass. Lawns get grass.
Prompt:
```
Read docs/handoff/2026-12-08_3d-1.md and section F2 of docs/handoff/FRONTEND_MASTER_PLAN.md. Do steps 1-8.
Ask Saad before adding any package (three-stdlib and @react-three/* are already allowed if present in package.json).
Report: docs/handoff/2026-12-08_3d-1.report.md with before/after screenshots from the same 3 cameras. Stop.
```
Done when: no stepped roofs, glass looks like glass, shadows on, 45+ fps on Saad's laptop, GLB downloads and opens
in Blender (Saad checks once).

## F3 — "AI visualisation" button (backend ready)
Backend: `POST /api/design/photoreal` with JSON `{"project_id": "<id>", "kind": "elevation" | "3d", "regenerate": false}`.
Reply: `{"success": true, "url": "/output/web_generated/<id>/photoreal_....png", "label": "...", "cached": bool}`,
or an error with status 429 (daily limit, default 10 per user), 502 (model gave no picture), 503 (`key_problem`).
Uses Gemini image model (Nano Banana). Takes 10–40 s the first time, instant after (cached).
Prompt:
```
Add an "AI visualisation" button on the Front elevation tab and the 3D tab of the design workspace.
It calls POST /api/design/photoreal (see section F3 of docs/handoff/FRONTEND_MASTER_PLAN.md) with the CSRF header
like the other POST calls. While waiting show a skeleton with "Creating a realistic picture, 10-40 seconds".
Call it AUTOMATICALLY the first time a user opens the 3D tab or the Elevation tab of a design (once per design; the server caches it), and also on the button. Show the result next to the drawing with a before/after slider, a permanent chip "AI visualisation - for ideas only;
the drawings are the design", Download and "Try again" (regenerate:true). Show the error text from the server.
If key_problem is true, show "AI pictures are not available right now" to users (admins see the real message).
Tests: one vitest for the button states. Report: docs/handoff/F3_ai_visualisation.report.md. Stop.
```

## F4 — Progress screen + Flip plan
Backend: `GET /api/generate_status?job_id=...` already returns the job stage. Generation now takes about 30–60 s.
Prompt:
```
1. New design page: while a design generates show the stages in order (Reading brief, Checking bylaws, Planning
   layouts, Drawing plans, Elevation and 3D, Cost) from /api/generate_status, with elapsed time, instead of one spinner.
2. Do NOT build a "Flip plan" button yet: the backend endpoint does not exist. (A CSS mirror of the image is not
   acceptable: the text would be mirrored too.) If docs/handoff/CLAUDE_BACKEND_QUEUE.md later lists
   POST /api/design/flip as done, add the button then.
Report: docs/handoff/F4_progress.report.md. Stop.
```

## F5, F6, F7
Use the phase text in `2026-12-06_website-1.md`. Prompt:
```
Read docs/handoff/2026-12-06_website-1.md, do Phase <4c | 5 | 6> only. Report:
docs/handoff/2026-12-06_website-1.phase<..>.report.md. Stop.
```
Payments (F6): Safepay sandbox only; never real keys in code; keys from environment variables that Saad sets with
`setx`. Webhook signature must be verified server-side. Prices from docs/handoff/legal/website_copy.md.

## F8 — Demo hosting for the viva
Use the Cloudflare quick tunnel steps already in this project (vite preview on 4173 + `ARCHAI_ALLOWED_ORIGIN`
with the tunnel URL, localhost:5174 and localhost:4173). Antigravity writes `docs/DEMO_RUNBOOK.md`: start order,
demo accounts, 5 demo prompts with expected time, what to do if Gemini quota runs out.

---

## How Saad approves a report (no Claude needed)
Run these in the project folder. All must pass:
```powershell
npm --prefix frontend-v2 run build
npm --prefix frontend-v2 run lint
npm --prefix frontend-v2 test -- --pool=threads
python -m pytest tests -q -x -k "not live"        # with the server STOPPED
git status                                        # only the files the report lists are changed
```
Then open the screenshots the report lists and check:
1. Phone (390 px) and laptop (1440 px) both look right, nothing cut off, nothing overlapping.
2. Colours are Night Studio only. No lorem ipsum, no fake numbers without a "Demo data" chip.
3. Every button does something or is clearly disabled with a reason.
4. Log in as each demo role and click every menu item once.
If all fine: reply "approved" and commit:
```powershell
git add -A -- . ":!data/rag_index/vector_prev"
git commit -m "<task id>: <one line>"
```
If not: reply with a numbered fix list, e.g. "Fix: 1. pricing toggle does not change prices on phone. 2. ..."

## If Antigravity gets stuck
- Same error twice: tell it "Stop. Explain the error in 3 lines and propose 2 options." Pick one.
- It wants to change generation/ or data/: say no; write the need in `docs/handoff/BACKEND_REQUESTS.md` instead.
- Gemini key errors: stop, paste a new key with `setx GEMINI_API_KEY "<key>"` in a new terminal, restart server.
