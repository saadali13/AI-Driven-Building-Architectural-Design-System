# Antigravity: all remaining frontend work (written 13 Dec 2026, Claude hand-off)

Claude is no longer reviewing. Saad runs one task per Antigravity chat, checks it with the list at the end,
commits, then starts the next task. Order (one at a time):

R11e -> R13 -> R17 -> R18 -> R19 (theme colours) -> R20 (commercial in UI) -> R14 -> R15

Every task's full text is in `docs/handoff/2026-12-12_frontend-plan.md` (R11e points to
`docs/handoff/2026-12-07_frontend-remaining.md`). Ground rules are in `docs/handoff/frontend-master-plan.md`.

## Rules (always)
- Work only in `frontend-v2/`. Never touch `generation/`, `data/`, `output/`, `store/`, `api_server.py`, `.env`.
- Never commit, push, delete or restore files. Move unused files to `_backup_8dec/antigravity/` and list them.
- Keep Windows line endings (CRLF) in `NewDesignPage.tsx`, `apiService.ts`, reactbits `Counter.tsx`, `GlassSurface.tsx`.
- No new npm packages. No fake / demo data: show only what the API returns; show an empty state when there is none.
- Use the theme tokens from `frontend-v2/src/index.css` (`accent`, `accent-2`, `accent-3`, `info`, `surface-3`,
  `.text-gradient-brand`, `.bg-brand-gradient`, `.ring-brand`); no hard-coded hex colours in components.
- Do not change the landing hero (`LandingPage.tsx` hero block, `HeroHouse.tsx`).
- If an API endpoint is missing or returns an error, do NOT invent one: write it under "Backend needed" in the report.
- Both themes (dark and light), desktop 1440 px and phone 390 px must look right.

## Before writing the report, run and paste the results
```
cd frontend-v2
npx tsc -b
npx vitest run
npm run build
npx oxlint src
```
All must pass (oxlint: no new errors). Then write `docs/handoff/<Task>.report.md` and the screenshots the task names.

## Prompt to paste (change only the task name)
```
Read docs/handoff/remaining-frontend-work.md, docs/handoff/frontend-master-plan.md (Ground rules) and
docs/handoff/2026-12-12_frontend-plan.md. Do task R11e only (start with its step 0 if it has one).
Run the four checks in remaining-frontend-work.md, write the report and the screenshots named in the task, then STOP.
Do not commit.
```

## Fix prompt (when Saad finds a problem in a report)
```
Read docs/handoff/<Task>.report.md. Problems found by Saad:
1. <what is wrong, which page, screenshot name>
2. ...
Fix only these, run the four checks again, add a "Fixes" section to the same report, then STOP. Do not commit.
```

## Saad's quick check for each report (no Claude needed)
1. The four checks passed (numbers in the report).
2. Open the pages from the screenshots on http://localhost:5174 in dark and light theme and on a phone size.
3. No fake names, prices or numbers; no raw code words (like `grey_structure`) or ids on screen.
4. Buttons that cannot work are disabled with a short reason.
5. Then commit: `git add -A -- . ":!data/rag_index/vector_prev"` and `git commit -m "<Task>: <one line>"`.

## After R15 (later, optional)
- Rename the brand everywhere if Saad picks a new name (Naqsha / Bunyaad / Planora ...): logo text, page titles,
  meta tags, e-mail templates in the UI. Backend PDF/DXF title blocks need a backend change (not Antigravity).
- Support e-mail: when Saad gives the real address, replace `support@archicraft.pk` in
  `features/homeowner/HelpSupportPage.tsx`, `features/landing/LegalPages.tsx`, `features/landing/PublicInfoPages.tsx`
  (one shared constant in `features/landing/siteFacts.ts`, e.g. `SUPPORT_EMAIL`).
- Landing "What you get for one plot" was fixed by Claude on 13 Dec (all cards now show the same 10 Marla DHA
  Islamabad house). Do not change it back.
- Billing is switched OFF (13 Dec): `src/config/billing.ts` (`BILLING_ENABLED`, build flag VITE_BILLING_ENABLED=1)
  hides pricing, Billing & Plans nav, the billing tab and the upgrade dialog. Do not delete the billing/pricing code
  and do not add new upgrade prompts; any new plan-related UI must check BILLING_ENABLED.
