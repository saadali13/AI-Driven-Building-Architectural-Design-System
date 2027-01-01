# Antigravity prompt: admin verification, messages UI/UX, ratings (frontend-v2 only)

Use the installed skills: ui-ux-pro-max, taste-skill, emil-ui-skills, react-bits. Only `motion` is approved as a new
dependency (already installed). Do NOT edit backend Python files. Keep CRLF line endings in files that have them.
Do NOT run Playwright/e2e tests against the live Supabase database: start the backend with
`ARCHAI_USE_SQLITE=1 ARCHAI_INSTANCE_DIR=./instance_e2e` and a different port for tests. Never create accounts on the real DB.

## 1. Admin verification review (AdminVerificationPage.tsx) - a 4-step review
The backend now returns `detail.application` (id, kind, status, fields, valid_until, required_fields, applicant_name,
applicant_role) plus `detail.checklist = {items: string[], values: {item: {ok, note}}}`, `detail.register_links`,
`detail.documents`, `detail.timeline`, `detail.notes`.
Build a stepper (Step 1 Applicant & fields -> Step 2 Documents -> Step 3 Checklist -> Step 4 Decision):
- Step 1: field table with label, value, and "required" chips; a button opening `register_links` (PCATP for architects,
  PEC for contractors/providers) in a new tab so the admin can check the number.
- Step 2: document list with preview/download (existing document endpoint).
- Step 3: one checkbox + optional note per `checklist.items` entry. Progress "3 of 4 checked".
- Step 4: Approve (needs a valid-until date picker, YYYY-MM-DD, future), Request info, Reject, Revoke (message >= 5 chars
  for all except approve). Send in ONE call: `POST /api/admin/verification/decide` (singular, as adminApi already calls it)
  `{id, decision, valid_until, message, checklist: {item: {ok: true, note}}}`.
- Show the error from the API under the step it belongs to: 409 `field_errors.checklist` = list of open items -> jump
  to Step 3 and highlight them; 422 `field_errors.valid_until` -> highlight the date. Never fail silently.
- After success: toast "Approved - badge is live", refresh the queue, status pill turns green.
- Queue filters: kind (architect / contractor / provider), status, oldest-first; same page works for all three kinds.

## 2. Messages (MessagesPage.tsx, RequestsMessagesPage.tsx, dashboards)
`GET /api/messages/conversations` now returns per item: `with {id,name,role,verified}`, `last_message`, `last_from_me`,
`last_at`, `unread`, and top-level `unread_total`. `GET /api/messages/thread` returns `with` and marks the thread read.
- Two-pane inbox (list left, thread right; single pane with back button on mobile).
- List row: avatar initials, name, role chip, verified tick, "You: " prefix when last_from_me, relative time, unread badge,
  bold when unread. Sort by last_at. Search box filters by name.
- Thread: bubbles (mine right / theirs left), day separators, "Sending..." then sent state, Enter to send,
  Shift+Enter new line, 2000-char counter, show the API `warning` text as an amber notice when present.
- Sidebar nav "Messages" shows `unread_total` badge on every role shell (homeowner, architect, contractor, provider);
  poll conversations every 20 s while the tab is visible.
- Open `?conversation=<id>` directly. In `normalizeNoticeLink`, map `/requests?conversation=ID` to
  `/app/<role>/messages?conversation=ID`.
- Empty states: homeowner -> "Find a professional" button to /marketplace; pros -> "Your listing is how clients reach you".
- Animations with `motion`: list items fade/slide in, new bubble springs in; respect prefers-reduced-motion.

## 3. Ratings and reviews (MarketplacePage.tsx + listing drawer)
Listing: `rating` (average, 1 decimal), `reviews` (count NUMBER), `review_items` (id, rating, text, author, created_at).
- Card: stars with half-star fill from `rating`, "4.5 (12)"; when count is 0 show "New" not "0.0".
- Drawer: rating summary (big number, stars, 5-to-1 distribution bars computed from review_items), then the list.
  The header count must use `review_items.length` / `reviews`, never mix the two.
- Write-review form: accessible 1-5 star radio group (keyboard arrows, hover preview, labels Poor..Excellent),
  text 10-1000 chars. If the API returns 403 show: "You can review after this professional has replied to your message."
- Owners cannot review their own listing (hide the form).

## 4. Real users only
Remove any hard-coded demo/sample professionals, reviews or conversations from pages. Lists must come from the API;
when empty show an empty state, not fake data.

Report back: files changed, screenshots of each step, and `npm run build` output.
