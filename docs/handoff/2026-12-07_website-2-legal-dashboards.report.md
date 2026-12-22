# Website 2 (`2026-12-07_website-2-legal-dashboards.md`) — Part A + Part B Report

Date: 7 Dec 2026 · Branch: `feature/dec-2026-speed-design-history` · No commit made (handoff rule).
Status: **Part A + Part B report ready** (waiting for approval or fix list before starting Part C).

## Part A — Pricing (`/pricing` & Landing `PricingSection`)
- Updated `PricingSection` in `frontend-v2/src/features/landing/LandingSections.tsx`:
  - **5 PKR plans** from `docs/handoff/legal/website_copy.md` Section 1 (`Free` Rs 0, `Plot Pass` Rs 2,999 one-time, `Homeowner Pro` Rs 1,499/mo or Rs 14,999/yr, `Professional` Rs 2,499/mo or Rs 24,999/yr, `Studio` Rs 7,999/mo).
  - **Monthly / Yearly toggle**: Pro and Professional switch to yearly PKR prices with `"2 months free"` badge; Free and Plot Pass remain unchanged.
  - **Plot Pass** highlighted as `"Most popular"` in Night Studio lime; buttons route Free -> `/signup` and paid plans -> `/signup?plan=<id>`.
  - **Comparison table** (horizontal scroll on phones with sticky first column), exact **footnote**, and **6-question FAQ accordion** (`@radix-ui/react-collapsible`) linking to `/terms#important-concept-designs-only` and `/refund`.
  - **Landing page**: displays the 3-card summary (`Free`, `Plot Pass`, `Professional`) + `"See all plans"` link to `/pricing`.

## Part B — Legal pages, About, Footer & Sign-up checkbox
- **New `frontend-v2/src/features/landing/LegalPages.tsx`**:
  - Shared `LegalLayout` with yellow-outlined `"Demo draft — not yet reviewed by a lawyer."` banner, `"Last updated: 7 December 2026"`, `"Print"` button, sticky left `"On this page"` TOC on desktop (collapsible on phones), and `max-w-[72ch]` 16px+ body with `#` anchor links.
  - Routes wired in `frontend-v2/src/App.tsx`: `/terms`, `/privacy`, `/refund`, `/acceptable-use` using exact text from `docs/handoff/legal/website_copy.md` Sections 2–5 with demo values filled.
- **`AboutPage` (`frontend-v2/src/features/landing/PublicInfoPages.tsx`)**: Rebuilt from Section 6 (headline, body, 4-step `"How it works"` with icons, 3 `"What we believe"` cards, CUST Islamabad team block).
- **Footer (`frontend-v2/src/layouts/PublicLayout.tsx`)**: `"Legal"` column updated with `Terms`, `Privacy`, `Refund`, `Acceptable use`.
- **Sign-up (`frontend-v2/src/features/auth/AuthPages.tsx`)**: Required checkbox `"I agree to the Terms and Privacy Policy."` with both links opening in a new tab (`target="_blank" rel="noopener noreferrer"`).

## Checks & Visual Evidence
- `npm --prefix frontend-v2 run build` → **passed** (`3534` modules, 0 errors).
- `npm --prefix frontend-v2 run lint` → **passed** (`oxlint`, 0 errors).
- `npm --prefix frontend-v2 test -- --pool=threads` → **10/10 files, 38/38 tests passed**.
- **Playwright screenshots** (`docs/handoff/website-2/`): `pricing`, `terms`, `privacy`, `refund`, `acceptable_use`, `about`, `signup` captured at `1440x900` and `390x844` (`14` screenshots, **0 horizontal overflows**, **0 page errors**).

## Backend gaps found
- Resolved: `authService.ts` / `AuthPages.tsx` now send `"terms_accepted": true` in `POST /api/auth/register` when the checkbox is ticked.

## Part A + B Small Fixes Applied
1. **Pricing card alignment (`LandingSections.tsx`)**: Added `min-h-[2rem]` to plan audience subtitles and shortened `"Choose Homeowner Pro"` -> `"Choose Pro"` with `whitespace-nowrap` so all 5 prices and buttons align on one line.
2. **Sign-up `terms_accepted` (`authService.ts`, `AuthPages.tsx`)**: Sent `"terms_accepted": true` in `/api/auth/register` JSON when ticked.
3. **GitHub sign-up icon (`SocialSignIn.tsx`)**: Changed GitHub SVG `fill="#181717"` to `fill="currentColor"` so the icon is visible on Night Studio dark buttons.

---

## Part C — Role Dashboards & Replaced `PlannedPage` Routes

Status: **Part C report ready** (waiting for approval before starting F2).

### What changed
1. **Demo dataset (`frontend-v2/src/demo/demoData.ts`)**: Added clearly labelled demo datasets (`DEMO_BUDGET_CATEGORIES`, `DEMO_CONSTRUCTION_MILESTONES`, `DEMO_DOCUMENTS`, `DEMO_INVOICES`, `DEMO_ARCHITECT_CLIENTS`, `DEMO_CONSULTATIONS`, `DEMO_VALIDATION_REPORTS`, `DEMO_REGULATIONS`, `DEMO_CONTRACTOR_JOBS`, `DEMO_QUOTATIONS`, `DEMO_SITE_REPORTS`). Every surface rendering demo data displays a visible `Demo data` chip.
2. **Role Dashboards**:
   - **Homeowner (`HomeownerDashboardPage.tsx`)**: Greeting + `Homeowner` badge + `New design` CTA; 4-tile KPI row (`Designs made`, `Saved`, `Shared`, `Estimated budget (PKR)`); main recent projects with `2D / 3D / Elev / Cost` quick links; side column with `Quota left today`, `Find an architect` card, and `Recent activity`.
   - **Architect & Contractor (`RoleDashboards.tsx`)**: Kept real APIs (`getReviewsSummary`, `getSharesWithMe`, `getMyVerification`, `getMyListings`, `getConversations`, `getNotices`, `getContractorPrices`) and added `Demo data` side cards for `Upcoming consultations` (Architect) and `Open jobs near me` / `Submitted quotations` (Contractor).
   - **Admin (`AdminDashboardPage.tsx`)**: Existing real `adminApi` overview, KPIs, charts, system health, and audit tail verified.
3. **Replaced all 18 `PlannedPage` routes in `App.tsx`** (zero routes in `App.tsx` use `PlannedPage`):
   - **Homeowner (`HomeownerModulePages.tsx`)**: `BudgetPlannerPage`, `ConstructionTrackerPage`, `DocumentVaultPage`, `BillingPlansPage` (`Pay` disabled with `"Payments open in Phase 5"`).
   - **Architect (`ArchitectLayout.tsx`, `ArchitectModulePages.tsx`)**: Sidebar order & page names aligned with `2026-12-07_website-3-professional-scope.md` (`Overview`, `Find work`, `My bids`, `Clients & contracts`, `Design reviews`, `Proposals & quotations`, `Consultations`, `Portfolio`, `Bylaw tools`, `Earnings`, plus `Validation Reports`, `Technical Documents`, `Saved Designs`, `Project History`, `/app/architect/workspace` -> `../cad-2d`), backed by demo data + `Demo data` chips until the `website-3` backend task.
   - **Contractor (`ContractorLayout.tsx`, `ContractorModulePages.tsx`)**: Sidebar order & page names aligned with `2026-12-07_website-3-professional-scope.md` (`Overview`, `Find work`, `My bids`, `Quotations / BOQ`, `Sites (contracts)`, `Material prices`, `Team & equipment` Coming soon, `Portfolio`, `Earnings`, plus `Approved Drawings`, `BOQ`, `Materials`, `Labour`, `Saved Designs`, `Documents`, `Site Reports`), backed by demo data + `Demo data` chips.

### Part C Checks & Visual Evidence
- `npm --prefix frontend-v2 run build` → **passed** (`3537` modules, 0 errors).
- `npm --prefix frontend-v2 run lint` → **passed** (`oxlint`, 0 errors).
- `npm --prefix frontend-v2 test -- --pool=threads` → **10/10 files, 38/38 tests passed**.
- **Playwright screenshots** (`docs/handoff/website-2/`): `14` Part A+B screenshots + `50` Part C screenshots at `1440x900` and `390x844` across all 4 dashboards and all replaced/aligned routes on isolated local SQLite (`:8011` + `:5175`), **0 horizontal overflows**, **0 page errors**.

### Additional Backend Gaps Found (Part C)
- No backend endpoints exist yet for Homeowner `budget-planner` / `construction-tracker` / `documents` / `billing` invoices, Architect `consultations` / `clients` / `validation` history, or Contractor `jobs` / `quotations` / `site-reports` (these use `demoData.ts` with `Demo data` chips until Phase 5 / Release 2).

