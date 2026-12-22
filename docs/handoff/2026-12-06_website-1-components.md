# Website 1 - Component catalog: best free component for every role and page
(For Phase 4 and the Phase 1 fixes. Read with 2026-12-06_website-1.md and -addendum.md.)

## 0. Base decision (ask Saad to approve the packages in section 0.2 before Phase 4)
0.1 Pattern: shadcn/ui conventions (copy the source into our repo, restyle with Night Studio tokens).
    Copied code lives in frontend-v2/src/design-system/ (or components/ui/). Keep a licence note per source in
    docs/third_party.md. Never ship two visual styles: every copied piece is restyled to our tokens.
0.2 Packages these components need (all MIT/ISC/Apache, widely used). Ask Saad once, as one list:
    @radix-ui/react-* primitives (dialog, dropdown-menu, popover, tabs, tooltip, select, checkbox, switch,
    avatar, scroll-area, collapsible), cmdk (command palette), sonner (toasts), @tanstack/react-table
    (data tables), recharts (charts, used by shadcn charts), react-day-picker + date-fns (dates),
    @dnd-kit/core + @dnd-kit/sortable (kanban, reorder), react-hook-form + zod (forms),
    react-zoom-pan-pinch (plan viewer zoom/pan), react-compare-slider (version compare),
    react-leaflet + leaflet (maps, OpenStreetMap tiles; later).
0.3 Sources (all free; check each LICENSE file when copying):
    S1 shadcn/ui components + blocks (ui.shadcn.com; blocks dashboard-01, sidebar-07, sidebar-03, login-03,
       login-04) - MIT
    S2 shadcn-admin (github.com/satnaing/shadcn-admin) - MIT; Vite + TS + shadcn; admin shell, global search,
       settings, users, auth/error pages (copy patterns; we keep react-router, not TanStack Router)
    S3 Tremor + Tremor Blocks (tremor.so, blocks.tremor.so) - now free and open source; KPI cards, charts,
       billing/usage pages
    S4 Kibo UI (kibo-ui.com) - MIT; Gantt, Kanban, Dropzone, Calendar, Rating, Avatar stack, Image zoom
    S5 ReUI (reui.io) - Data grid, Event calendar, File upload, Filters, Timeline, Stepper, Gantt
    S6 Origin UI / coss ui (originui.com, coss.com/ui) - MIT; steppers, inputs, password strength, uploads
    S7 21st.dev (via the 21st MCP in Claude Code) - community components; only MIT ones
    S8 React Bits (already used) - text/background motion, landing only
    S9 Magic UI - landing sections only (marquee, number ticker), never inside dashboards

## 1. Shared shell (every signed-in role)
| Part | Use | Source |
|---|---|---|
| App shell: sidebar collapsing to icons + top bar | sidebar-07 block | S1 |
| Sidebar with sub-menus (admin, contractor) | sidebar-03 block | S1 |
| Global search / command palette (Ctrl+K): projects, pages, actions | Command (cmdk) + shadcn-admin search | S1, S2 |
| Notifications bell + centre (read/unread, filters) | Popover + list; inbox page from shadcn-admin patterns | S1, S2 |
| Profile menu (avatar, role, switch theme, sign out) | Dropdown menu + Avatar | S1 |
| Breadcrumbs, page header with primary action | Breadcrumb + our PageHeader | S1 |
| Toasts | Sonner | S1 |
| Empty states (one action each) | Empty patterns | S5 |
| Skeleton loading | Skeleton | S1 |
| Onboarding checklist per role | Stepper (vertical with titles) | S6 |
| Settings (profile, account, security/2FA, notifications, billing, appearance) | Settings layout | S2 |
| Help and support (FAQ accordion, guides, ticket form, status) | Accordion + form | S1 |
| Error pages 401/403/404/500/maintenance | Error pages | S2 |
| Billing / plan / invoices | Billing and usage blocks | S3 |

## 2. Auth pages
| Page | Use | Source |
|---|---|---|
| Sign in | login-04 (form + image) with our render; Google button | S1 |
| Sign up + role choice (homeowner / architect / contractor cards) | Radio-card group + login-04 layout | S1, S6 |
| Password field with strength meter, show/hide | Password strength input | S6 |
| Professional verification (PCATP/PEC + CNIC upload) | Stepper + Dropzone/File upload | S6, S4/S5 |
| Email verification, forgot/reset password, 2FA code (OTP input) | Input OTP | S1 |

## 3. Homeowner
| Page | Key components | Source |
|---|---|---|
| Overview | KPI cards (projects, latest cost, saved designs), recent projects table, activity timeline, "continue where you left" card | S3, S1 (dashboard-01), S5 timeline |
| My projects | Card grid with thumbnail/plot/cost/status + table view toggle, filters, sort | S1 data-table, S5 filters |
| New design | Stepper (brief -> review -> generate), chat-style brief input, plot/city combobox, progress with stages | S6 stepper, S1 combobox |
| 2D floor plans | Paper-card viewer with zoom/pan (react-zoom-pan-pinch), floor tabs, layer toggles (furniture, dimensions), room hotspots | S1 tabs + custom |
| Front elevation | Style gallery (thumbnails + variations), image zoom, compare | S4 image zoom |
| 3D model / walkthrough | Our Three.js viewer + toolbar (orbit/walk/time of day/storey), mini-map | custom |
| Cost estimation | KPI cards (total, per sqft, range), bar/donut by category, BOQ data table with search and export, finish toggle (grey / standard / luxury) | S3 charts, S1 data-table |
| Design history | Version timeline + side-by-side compare slider with cost diff | S5 timeline, react-compare-slider |
| Saved templates | Card grid with tags | S1 |
| Shared projects | Share dialog (link + expiry + role), table of shares | S1 dialog/table |
| Marketplace (find architect/contractor) | Filter sidebar, profile cards with rating, verified badge, map (later) | S4 rating, S5 filters |
| Jobs and bids | Job post form (stepper), bids compare table, hire dialog | S6, S1 |
| Messages | Two-pane chat (list + thread), attachments | S2 chats pattern |
| Payments / milestones | Milestone timeline with status badges | S5 timeline |

## 4. Architect
| Page | Key components | Source |
|---|---|---|
| Overview | KPI (earnings this month, active jobs, revisions due), earnings chart, tasks list | S3, S1 |
| Job inbox | Data table with filters + job detail drawer | S1 data-table + sheet |
| Proposals | Proposal builder (stepper: scope, fee, stages, timeline) + PDF preview | S6, S1 |
| Client projects (after hire) | Editable workspace + revision kanban (to do / in review / approved) | S4 kanban |
| Drawing sets | File list with versions, approval status | S5 file upload/list |
| Authority checklist | Checklist with rule ids and pass/fail | S1 checkbox + table |
| Site visits | Calendar + visit log with photos | S5 event calendar, S4 dropzone |
| Portfolio + reviews | Gallery grid, rating summary | S4 rating |
| Messages, notifications, profile, settings, billing, help | Shared shell | section 1 |

## 5. Contractor
| Page | Key components | Source |
|---|---|---|
| Overview | KPI (active sites, payments due, bids won), progress per site | S3 |
| Job inbox and bids | Data table + bid form | S1 |
| Quotations (from BOQ) | Editable data grid (qty x my rate + margin), totals, PDF export | S5 data grid |
| My prices | Editable table with city and date per rate, import CSV | S5 data grid |
| Schedule | Gantt (excavation -> handover) with drag | S4 Gantt (or S5 Gantt) |
| Site diary | Daily entries timeline + photo dropzone + % complete slider | S5 timeline, S4 dropzone |
| Materials / labour | Tables + attendance calendar | S1, S5 calendar |
| Milestones and change orders | Timeline + approval dialogs | S5, S1 |
| Portfolio, reviews, messages, settings, billing, help | Shared | section 1 |

## 6. Admin
| Page | Key components | Source |
|---|---|---|
| Overview | Alert cards (verifications, disputes, flagged prices, failed payments), system health tracker, charts | S3 tracker + KPI |
| Users | Data table with role/status filters, bulk actions, user detail sheet | S2 users |
| Verification queue | Split view: document viewer (image zoom) + approve/reject with reason | S4 image zoom, S1 |
| Projects, jobs/bids moderation | Data tables + detail drawers | S1 |
| Complaints / disputes | Kanban by status + thread | S4 kanban |
| Payments / refunds (finance scope) | Transactions table, refund dialog, reconciliation chart | S3 billing blocks |
| Rates and city index | Editable data grid with "as of" date | S5 data grid |
| Rules and datasets / RAG | Table + rebuild job progress | S1 progress |
| Audit log | Filterable log table (who/what/when/IP) | S1 data-table |
| System status | Status tracker per service | S3 tracker |

## 7. Landing (Phase 1 fixes)
Scroll story frames from our own model, room-hotspot plan explorer, storey selector in the 3D hero
(see addendum A), pricing table with monthly/yearly toggle (S3 pricing patterns restyled), logo/stat marquee
(S9) at most once, FAQ accordion (S1).

## Rules
- Copy, then restyle: no default shadcn/Tremor colours left; lime only for the main action.
- One table component, one chart style, one card style across all roles.
- Check every copied file's licence and record it. Never copy from paid/"Pro" blocks.
- Dashboards: low motion, dense, keyboard accessible, Lighthouse accessibility >= 95.
