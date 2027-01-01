# R12 report (done by Claude, 12 Dec 2026)

## Backend
- store/payments.py: real Safepay sandbox checkout (components?beacon=tracker), no fake tracker on errors (502),
  return / cancel links only on our own site, POST /api/payments/verify (server asks Safepay's reporter API or checks
  the redirect signature; never trusts the browser), missing_settings, Postgres dict-row fix in reconciliation,
  honest plan descriptions.
- store/plans.py (new): plan -> daily design limit (5x, at least 100), DXF, clean PDF, Pro badge.
- Wired: design quota, /api/auth/me and profile (plan + plan-aware daily_limit), DXF export 402 on the free plan,
  free-plan PDF band, side elevation in the PDF, marketplace "pro" flag and Pro-first order.
- Tests: tests/test_plans.py (6), tests/test_payments.py (3, updated: no network) -> 9 passed;
  test_security_web1 42, community/reviews/messaging/admin/design_export 26 passed.

## Frontend
- R12a: DataTable rows: one surface colour for every row, theme tokens instead of fixed light colours
  (#FAF8F5 / #E6F4F1 / white), hover and focus states only.
- R12b: BillingPlansPage rewritten: plans from the server filtered by role, monthly / yearly toggle, current plan with
  designs used / limit and what it unlocks, "not set up" notice (admins see the missing setting names), sandbox label,
  return flow (verify, poll 5 x 3 s, never claims success), cancelled notice. Billing route + sidebar item for
  architect and contractor.
- R12c: services/upgrade.ts + components/UpgradePrompt.tsx: one app-wide dialog on HTTP 402 with "See plans";
  export handlers (workspace, vault, architect documents) do not show it as an error; export menu labels the
  free-plan PDF and DXF; daily-limit message says how to get more; Pro badge in marketplace cards and the profile.
- R11a: title no longer shows "undefined" when the plot length is missing.
- Checks (Linux copy of frontend-v2): tsc -b OK, vite build OK, oxlint 0 errors (105 warnings, as before),
  vitest 17 files / 58 tests passed (new: src/__tests__/billing_plans.test.tsx, 6 tests).

## Not done here
- Screenshots (no browser on this machine): R11a side elevation on a real corner design, R12 tables and billing states.
