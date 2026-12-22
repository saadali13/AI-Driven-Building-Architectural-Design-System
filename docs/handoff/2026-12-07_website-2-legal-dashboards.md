# Task: website-2 — Pricing, legal pages and real role dashboards (for the demo)

Owner: Antigravity. Supervisor: Claude. Read `docs/handoff/ANTIGRAVITY_START_HERE.md` and `AGENTS.md` first.
Rules: no commits, pushes or deletes; do not touch `generation/`, `data/`, `output/`; keep CRLF files CRLF;
no new npm packages without asking Saad; Night Studio colours only (#0E1113 bg, #ECE7DD text, #C6F35E lime, #7A8B91 steel);
test only against local SQLite demo accounts, never the live Neon DB.

The text for every page is in `docs/handoff/legal/website_copy.md`. Use it word for word. Do not invent legal text.

## Part A — Pricing page (`/pricing`, `PricingSection` in `features/landing/LandingSections.tsx`)
1. Replace the current plans with the 5 plans in section 1 of the copy (Free, Plot Pass, Homeowner Pro, Professional, Studio), exact PKR prices.
2. Monthly / Yearly toggle (Pro and Professional show yearly price and "2 months free"). Plot Pass and Free do not change.
3. Plot Pass card highlighted "Most popular". Each card: name, price, who it is for, 4–6 ticked features, one button.
   Buttons: Free → `/signup`; others → `/signup?plan=<id>` (payments are Phase 5; for now the button just carries the plan).
4. Under the cards: a comparison table (rows = features, columns = plans; horizontal scroll on phones with sticky first column), then the footnote, then the 6-question FAQ as an accordion.
5. Landing page keeps a short 3-card version (Free, Plot Pass, Professional) with "See all plans".

## Part B — Legal pages
1. New file `features/landing/LegalPages.tsx` with one shared `LegalLayout`: page title, "Last updated", a left table of contents (sticky on desktop, a collapsible "On this page" on phones), readable body (max 72ch, 16px+), numbered sections with anchor links, "Print" button.
2. Yellow-outlined notice at the top of every legal page: "Demo draft — not yet reviewed by a lawyer."
3. Routes: `/terms` (section 2), `/privacy` (section 3), `/refund` (section 4), `/acceptable-use` (section 5). Replace the one-paragraph `/terms` stub and the current `/privacy` page.
4. `/about`: rebuild from section 6 (headline, body, "How it works" as 4 steps with icons, "What we believe" as 3 cards, team block).
5. Footer: a "Legal" column with Terms, Privacy, Refund, Acceptable use. Sign-up form: a required checkbox "I agree to the Terms and Privacy Policy" with both links (opens in new tab). Store `terms_accepted_at` only if the backend already has a field for it; if not, list that in your report as a backend gap — do not edit `api_server.py` for this.

## Part C — Role dashboards (the main work)
Saad says the dashboards and role pages look weak. Rebuild them so each role's home page is useful in the demo.
Files: `features/dashboards/RoleDashboards.tsx`, `features/homeowner/HomeownerDashboardPage.tsx`, `features/contractor/*`, `features/architect/*`, `features/admin/pages/*`, `App.tsx`.
Use components already listed in `docs/handoff/2026-12-06_website-1-components.md` and the design-system folder. Use real API data where an endpoint exists; where none exists, use a clearly labelled demo dataset in one file `src/demo/demoData.ts` with a small "Demo data" chip on the card. Never fake data silently.

Every dashboard has the same skeleton:
- Greeting + role chip + one primary button.
- KPI row (4 tiles, number + small trend or sparkline).
- Main column: the role's work list (table or cards) with empty state that has a button.
- Side column: activity feed + "next steps" checklist.
- Works at 360 px, 768 px, 1280 px+ (reuse the responsive-1 shell).

Per role:
1. **Homeowner** — KPIs: designs made, saved, shared, estimated budget (PKR). Primary: "New design". Main: recent projects as cards with the plan thumbnail, plot size, storeys, cost, status; quick actions (open 2D / 3D / elevation / cost). Side: quota left today, "Find an architect" card, activity.
2. **Architect** — KPIs: review requests, active clients, average rating, earnings this month. Primary: "Open review queue". Main: review queue table (client, plot, submitted, status, action). Side: verification status, profile completeness bar, upcoming consultations.
3. **Contractor** — KPIs: open jobs near me, bids sent, bids won, active sites. Primary: "Browse jobs". Main: job list (plot size, city, budget range, deadline, "Bid"). Side: material price list link, milestone payments due.
4. **Admin** — KPIs: users by role, designs today, failed generations today, pending verifications. Primary: "Verify professionals". Main: verification queue + recent generations with status (link to logs). Side: system health (API up, DB up, average generation time), audit log tail.

Replace all 19 `PlannedPage` routes in `App.tsx` with real pages built from the same pieces. Minimum for each: title, short description, a working list/table with demo data chip, an empty state, and the action buttons. Group them:
- Homeowner: Budget Planner (target budget vs latest estimate, bar per category), Construction Tracker (milestone timeline), Document Vault (upload list UI only), Billing & Plans (current plan card + the 5 plans + invoice table, "Pay" disabled with "Payments open in Phase 5").
- Architect: My Clients, Consultations (week calendar list), Workspace (redirect to project picker), Validation Reports, Building Regulations (searchable list of authorities with setbacks from `/api` if available), Technical Documents, Saved Designs, Project History.
- Contractor: Construction Progress, Budget Tracking, Quotations, Saved Designs, Project Documents, Reports.

## Done when
- `npm --prefix frontend-v2 run build`, `run lint`, `test` all pass.
- Playwright screenshots of every changed page at 390×844 and 1440×900 in `docs/handoff/website-2/`.
- No route in `App.tsx` uses `PlannedPage`.
- Report `docs/handoff/2026-12-07_website-2-legal-dashboards.report.md`: what changed, screenshot list, backend gaps found. Then stop and wait for "approved" or a fix list.
