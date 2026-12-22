# Antigravity prompt — ArchiCraft AI: marketplace messaging, contractor dashboard & prices, remove Provider, AI prompt help, guided form, AI interview, admin fixes

## ROLE
You are a senior full-stack engineer and product designer working on **ArchiCraft AI** (FYP, CUST): a Pakistani residential
architecture platform. Backend: Python `api_server.py` (ThreadingHTTPServer, port 8000) + `store/*.py`, database **Neon
PostgreSQL** via `DATABASE_URL` (SQLite in tests). Frontend: `frontend-v2` (React 19 + TypeScript + Vite + Tailwind + `motion`,
port 5174, own design-system in `src/design-system`). RAG rules in `generation/rag/` and `data/d2_regulations/`.

## HARD RULES (never break)
1. Never open, print, log or commit `.env`, keys, tokens or connection strings. Mask any secret you must mention.
2. Never delete files or database rows; never run `git push --force`, `git reset --hard`, `git clean`, `DROP`, `TRUNCATE`.
   Back up every file before you change it (copy to `_backup_<date>/`). Never delete anything under `output/` or `data/`.
3. Keep line endings exactly. These files are CRLF and must stay CRLF: `api_server.py`, `start_all.ps1`,
   `generation/gemini_cad_engine.py`, `generation/brief_parser.py`, `generation/feasibility_engine.py`,
   `generation/plan_geometry_engine.py`, `frontend-v2/src/features/homeowner/NewDesignPage.tsx`,
   `frontend-v2/src/services/apiService.ts`, `frontend-v2/src/components/reactbits/**`. Do not run formatters on them.
4. **Ask me before adding any npm or pip dependency.** Use the existing design-system, `lucide-react` and `motion`.
5. If an API key stops working: STOP and ask me for a new key. Do not work around it.
6. Do not invent building rules, prices or credentials. Every by-law shown must come from the RAG data.
7. Work in small steps. After each section: run the tests, then show me a short summary before the next section.

## USE THE INSTALLED SKILLS
Before any UI work read and follow: `taste-skill` (design-taste-frontend v2: dashboards → DESIGN_VARIANCE low, MOTION low,
VISUAL_DENSITY high), `ui-ux-pro-max` (run its `--design-system` and `--domain ux` searches for "marketplace", "messaging",
"admin dashboard", "form"), `emil-ui-skills` (polish, motion review), `frontend-design`. Keep the current colour scheme
(ink-900 navy, teal primary, terracotta accent, paper background). WCAG AA contrast, visible focus rings, keyboard access,
`prefers-reduced-motion`, 44px touch targets on mobile, no layout shift. Every dialog: focus moves in, Escape closes,
focus returns to the opener (see `design-system/Modal.tsx` — keep `onClose` in a ref, do NOT refocus on every render).

---

## 1. Marketplace: one place to find, compare, message and send designs (homeowner)
Files: `features/community/MarketplacePage.tsx`, `ProfessionalProfileDialog.tsx`, `CompareDialog.tsx`, `proUi.tsx`,
`MessagesPage.tsx`, `layouts/HomeownerLayout.tsx`, `App.tsx`, backend `store/community.py` (messages, shares).

1.1 **Role-aware suggestions (bug).** In `ProfessionalProfileDialog.tsx`, `MESSAGE_STARTERS` and `REVIEW_NOTES` are written for
architects and also show for contractors. Make them depend on the listing's category/role:
- Architect: design fees, availability, "Can you check my design is valid and follows the bylaws?", revisions.
- Contractor: grey-structure / turnkey rate per sq ft, timeline, "Can you estimate the construction cost of this design?",
  "Which materials do you use (cement, steel grade, bricks)?", site visit.
Also the step labels ("They review it" / "They check it") and the help text.

1.2 **Conversation inside the profile.** The Message tab must show the full message history with this professional
(oldest → newest, my messages right, theirs left, date separators, "seen" state) and a reply box at the bottom; new messages
appear without reload (poll every 15 s while open, stop when hidden). Use `GET /api/messages/thread`.

1.3 **Attachments.** In the message box add: (a) **Attach image** (JPG/PNG/WEBP, max 5 MB, max 4 per message, preview +
remove before sending) and (b) **Attach a design** (pick one of my projects → sends a design card with plan thumbnail, title,
version and "Open design"; this also grants the professional read-only access exactly like "Send for review").
Backend: new table `message_attachments (id, message_id, kind 'image'|'design', file_path|root_id, mime, size, created_at)`
(add to `store/db.py` SCHEMA + TABLES so `tools/copy_db.py` copies it). Store images under `instance/message_files/`,
validate type by **magic bytes** (not the file name), strip EXIF, serve only through short-lived signed URLs (reuse the
`_sign` pattern used for verification documents) and only to the two people in the conversation. Moderation keeps working.

1.4 **Merge Messages into Marketplace (homeowner).** Remove "Messages" from the homeowner sidebar. Marketplace gets two tabs:
**Find professionals** | **Conversations (unread badge)**. Conversations = list (avatar, name, role, verified badge, last
message, unread count) + thread with the same attachments. `/app/homeowner/messages` redirects to
`/app/homeowner/marketplace?tab=conversations` (keep `?conversation=<id>` working). Notification links must still open the
right thread (`services/communityApi.ts → normalizeNoticeLink`).

1.5 **Review status everywhere.** Each design sent for review shows Waiting / Reviewed (n comments) / Replied, and the
professional's reply/feedback ("OK", "improve this") appears both as comments on the plan and as a message in the thread.

Acceptance: as a homeowner I can find a contractor, see contractor-specific suggestions, send a message with an image and a
design, see the whole history in the profile and in Conversations; the contractor receives it in his dashboard (section 2).

## 2. Contractor dashboard (and architect) — professional workspace
Files: `features/dashboards/RoleDashboards.tsx`, `features/contractor/ContractorPages.tsx`, `features/community/SharedProjectsPage.tsx`,
`features/architect/ArchitectReviewsPage.tsx`, `layouts/ContractorLayout.tsx`, `layouts/WorkspaceLayout.tsx`,
`features/workspace/DesignWorkspacePage.tsx`.

2.1 **Bug: no message dialog for the professional.** When a contractor/architect opens a client design
(`/app/homeowner/workspace/:id`, read-only), add a **"Message <homeowner>" side panel** next to the plan with the full thread
and reply box (same component as 1.2/1.3), plus the homeowner's note that came with the design. Replying also notifies the
homeowner. The Overview and Client Designs pages show unread conversations and "Awaiting your review" designs first.

2.2 **Professional dashboard redesign** (taste-skill, low motion, high density): KPI row (new client designs, awaiting
reply, unread messages, listing status, verification status), "Next actions" list, recent conversations, client designs table
(homeowner, design, sent, status, comments), and the price list summary (2.3). Real data only — no fake numbers; empty states
that tell the user the next step.

2.3 **Material & labour price list (new).** Contractor sidebar → **"My Prices"**: a table the contractor maintains:
category (Material / Labour), item (pick from the cost configuration list: cement bag, steel per ton by grade, bricks per
1000, sand, crush, tiles, mason/day, labour per sq ft grey structure, finishing per sq ft …), unit, rate (PKR), city,
effective date, source/notes (e.g. dealer name, receipt). Add / edit / submit. Each submission is **pending** until reviewed.
Backend: table `price_submissions (id, user_id, category, item_key, unit, rate_pkr, city, effective_from, notes, status
pending|approved|rejected|superseded, admin_note, reviewed_by, reviewed_at, created_at)`; only verified contractors may submit;
rate must be > 0 and within sane bounds; one pending row per item/city per contractor.

2.4 **Admin cross-check.** Admin → Cost Configuration gets a **"Price submissions"** queue: each row shows the submitted rate,
the current configured rate and the **% difference** (flag > ±20% in warning colour), the contractor (verified badge), city,
date, notes. Actions: Approve / Reject (reason required, audit log, contractor notified). Approving does **not** silently change
estimates: a separate **"Apply approved rates"** button shows a diff of what will change in the cost configuration and needs a
reason (audit). Homeowner cost estimates may show "Rates checked against N contractor submissions in <city>, <month>".

## 3. Remove the Provider role
First report how many users have role `provider` and how many provider listings/verifications exist (counts only). Do not
delete them. Then remove the role from the product:
- Backend: `store/accounts.py SELF_SERVICE_ROLES`, `store/settings.py signup_roles` default/allowed values, `store/community.py`
  `FIELDS`/`CHECKLIST`/`PRO_ROLES` (provider), `store/oauth.py` role list, admin role options. Existing provider accounts can
  still log in but see a notice "This account type has been retired — contact support" (no crash).
- Frontend: `layouts/ProviderLayout.tsx` routes in `App.tsx` (redirect `/app/provider/*` → notice page), signup cards,
  landing page "Built for every role" tab + the **"Coming soon … Register as Provider"** banner
  (`features/landing/LandingPage.tsx`, `PublicInfoPages.tsx`), `features/shared/PlannedPage.tsx`, admin sidebar
  **Provider Verification** (`layouts/AdminLayout.tsx`) and the Provider tab in `AdminVerificationPage.tsx`, marketplace
  categories that are provider-only (hide, don't delete), `types/index.ts` UserRole (keep type compatibility where needed).
- Search the whole repo for `provider` (case-insensitive) and list every remaining hit with a reason it stays (e.g. "AI provider").

## 4. "Improve with AI" for prompts (New Design, Refine design, New variation)
Server already has `POST /api/prompt/improve` (`generation/prompt_assist.py → improve_prompt`, with `_adds_facts` guarding
against invented facts). Extend it to accept `{prompt, mode: 'new'|'refine'|'variation', brief?: current design brief}` and
return `{understood: [...], options: [{label, text}] (2–3), warnings: [...]}`.
- Add an **"Improve with AI" (sparkle) button** inside the text box of: the New Design prompt (Method 1), the Refine dialog
  and the New variation tab (`features/workspace/RefineDesignDrawer.tsx`).
- Clicking it shows what the AI understood (chips: "kitchen +1 ft length", "ground floor") and 2–3 rewritten options as
  selectable cards; choosing one fills the box — it never auto-submits. The user can edit before Apply.
- Options must keep every number/room the user wrote and must not add rooms, floors or sizes the user did not mention
  (unit test with the `_adds_facts` check). Works without an LLM key (rule-based fallback) and with one.

## 5. Guided form (Method 2)
File: `features/homeowner/GuidedFormMethod.tsx` (+ `brief_parser.py` / feasibility if needed).
5.1 **Authority / Society**: show each authority that has rules in `data/d2_regulations/regulation_clauses.jsonl` as its own
option — today the data has: **CDA Islamabad, DHA Islamabad/Rawalpindi, LDA Lahore, DHA Lahore, RDA Rawalpindi, Bahria Town
Rawalpindi/Islamabad** (verify by reading the file; list exactly what exists). Suggest the authority from the city, show a
one-line summary of its key rules (setbacks/coverage from RAG) under the select, and add **"Other / not listed"** which uses
general rules with a clear warning. Do not list societies that have no rules in RAG.
5.2 **City**: a searchable combo box (type any city; suggestions for major Pakistani cities) instead of a fixed list.
5.3 **Room sizes**: after the room counts and room checkboxes (Step 3), add an optional **"Set room sizes"** step: for each
selected room (Bedroom 1..n, Drawing, Lounge, Kitchen, Dirty kitchen, …) width × length in feet, pre-filled with the standard
size from `data/d8_room_norms`, with min/max validation and a live "fits in your plot" total area check. The chosen sizes go
into the brief and the generator must respect them (or explain which one it had to change and why).

## 6. AI Interview (Method 3) is not working — fix it
Files: `features/homeowner/InterviewMethod.tsx`, `POST /api/brief/interview` (`generation/gemini_cad_engine.py →
interview_brief`, `generation/brief_interview.py`).
- First reproduce as a logged-in homeowner, capture the exact error (network tab + server log) and tell me the cause.
- It must ask **one question at a time**, with quick-choice buttons plus free text, covering everything a residential brief
  needs: plot size & shape, city & society, facing / corner, floors, bedrooms per floor, attached baths, drawing/dining/lounge,
  main + dirty kitchen, servant room, car porch (cars), stairs position, separate portion, prayer room, store, lawn, style,
  budget, special needs (elderly, accessibility). Skip questions already answered; allow "Skip" and "Go back".
- Show a progress bar and a **summary card to confirm/edit** before generating; then generate with the same pipeline as
  Methods 1 and 2. Must work without an LLM key (deterministic question bank) and with one (smarter follow-ups).

## 7. Admin fixes
7.1 **Quality Watch is broken (shape mismatch).** `store/admin_api.py → quality_watch` returns
`{failed_job_reasons, non_pass_versions}` but `features/admin/pages/AdminProjectsPage.tsx` / `adminApi.getQualityWatch`
expect a paginated `{items, total, page}`. Make them agree (paginated items with type: failed job reason / non-passing
version, count, last seen, project link) and show proper empty/error states.
7.2 **Project Monitoring → Projects stays on skeletons.** Measure `/api/admin/projects`; if slow, batch it like
`store/projects.summaries()` (no per-row database calls). Show an error state with Retry instead of endless skeletons.
7.3 **Complaints: "Write the resolution summary" error even with text.** `store/community.py ad_c_status` needs `resolution`
(≥ 10 chars) but the Resolve dialog only sends the audit reason. Add a separate **"Resolution summary (sent to the user)"**
field to the Resolve dialog (`AdminComplaintsPage.tsx`) and send it as `resolution`.
7.4 **Database & RAG status page.** In Admin → System (or Dataset Management) add **"Database & knowledge base"**: active
database provider/region (Neon, `ap-southeast-1`) without the connection string, latency, row counts per table, designs stored
in DB vs local files; RAG index: collections, clauses per authority, last indexed, and a guarded **Rebuild index** action
(reason + audit). Read-only by default.
7.5 Remove **Provider Verification** from the admin sidebar (section 3).

## 8. Tests & proof (required)
- Backend: `python -m pytest -q tests/` (at least: test_community, test_speed_fixes, test_oauth, test_store, test_security,
  test_admin_api, test_admin_api_b2, test_design_in_db) + new tests for: role-aware starters, message attachments (type check,
  access control, signed URL), price submissions (validation, admin approve/reject, apply-rates diff), provider retired,
  prompt improve options (no invented facts), quality_watch shape, complaint resolution, interview question flow.
- Frontend: `cd frontend-v2 && npm run build` must pass; add vitest tests for new components; check every new screen at
  1440px and 375px wide.
- Report: files changed (grouped), test output, screenshots of each new screen, anything not done and why.
