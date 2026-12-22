# Task: New Design page - clearer, faster, more helpful (frontend only)
Owner: Antigravity. Reviewer: Claude. File: frontend-v2/src/features/homeowner/NewDesignPage.tsx (CRLF - keep it)
and its method components (GuidedFormMethod.tsx, InterviewMethod.tsx). Do NOT change the API contract.

## Problems seen (Saad's screenshot, 7 Dec)
- The page reads top-to-bottom like a form: a big "plot image" dropzone first, a large empty prompt box, and a
  right panel that is only instructions until the user clicks Analyse.
- The step badge "1. Requirements" is the only sign of the 3-step flow.
- "Analyse", "Improve with AI" and "Prepare Design Brief" compete; the user does not know which to press.

## Target
1. Stepper across the top: 1 Describe -> 2 Review brief -> 3 Generate (Origin UI stepper pattern), with the
   current step highlighted; quota "0/20 today" moves next to the stepper.
2. Two columns on desktop (stack on mobile):
   LEFT: method tabs (Prompt / Guided form / AI interview) -> prompt box (about 6 lines tall, grows), helper line
   "English or Roman Urdu. Mention plot size, city/society, storeys, bedrooms, cars, style.",
   Ctrl+Enter = Prepare brief, character count, Clear. Under it: "Add plot image (optional)" as a small
   secondary button that opens the dropzone (not a big panel).
   Example prompts as small cards (title + one line), clicking fills the box.
   RIGHT: "What we understood" live panel: auto-runs the existing brief-read call 800 ms after typing stops
   (debounced, cancel stale requests; only when >= 20 chars) and shows chips: Plot (size + marla/kanal),
   City / authority, Facing, Storeys, Bedrooms, Baths, Cars, Rooms (drawing, dining, servant, prayer...),
   Style. Each chip: green = found, amber = missing ("add it" opens a small inline input that appends a
   phrase to the prompt), red = conflict with the reason. Show "Bylaws: CDA Islamabad - setbacks will be
   checked" when an authority is found.
3. One primary action only: "Prepare design brief" (lime). "Improve with AI" becomes a secondary button in
   the prompt box; "Analyse" is removed (the panel is live). Disabled-state is replaced by a clear message
   in the panel saying what is missing.
4. Under the primary button: "Takes about a minute. The floor plan appears first." (text only).
5. Loading/empty/error states for the live panel; keyboard and screen-reader friendly (aria-live polite).
6. Screenshots before/after (desktop + mobile) in docs/handoff/website-1/new-design/.
Report: docs/handoff/2026-12-07_new-design-ux.report.md, then stop.
