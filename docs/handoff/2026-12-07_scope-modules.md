# Scope expansion: complete modules per role (researched 7 Dec 2026)
Read with 2026-12-06_website-1-components.md (UI parts) and -addendum.md (pages per role).
Feature sets are modelled on what real tools ship (construction: Procore / Fieldwire / Buildertrend style -
RFIs, submittals, daily logs, punch lists, change orders, drawing markups; architect practice tools:
Monograph / Plutio / Bonsai style - phased proposals, time tracking, invoicing, client portal). We build our
own simplified, Pakistan-specific versions; no code is copied from proprietary tools. Open-source references
for patterns only: OpenProject (GPL, construction + BIM), Worklenz (AGPL) - DO NOT copy AGPL/GPL code into our
repo; only read for ideas. MIT sources (components file) may be copied with licence notes.

## Release plan (do not build everything at once)
- R1 = Phase 4 (now): shell + homeowner + architect + contractor + admin core pages (already specified).
- R2 = Phase 5: payments + the "Core project workflow" below.
- R3 = after FYP: extra roles and advanced modules (marked R3).

## M1. Auth and identity module
Sign in / sign up (email + Google), role choice, email verification, password reset, password strength,
breached-password check (done in Phase 2), 2FA (TOTP; admins required, pros optional), active sessions list
with "sign out this device / everywhere", login history (time, device, city), account deletion and data
export, professional verification wizard (PCATP / PEC + CNIC, selfie optional R3), invite links (firm adds
staff, R2).

## M2. Security module (target: OWASP ASVS level 2 checklist)
Already: HttpOnly sessions, CSRF, CORS, CSP, headers, rate limits, admin 2FA, upload checks, audit log,
role/ownership checks. Add: security settings page per user (2FA, sessions, login alerts by email), admin
security dashboard (failed logins, locked accounts, 403 spikes, suspicious IPs), data retention jobs,
secrets scan (gitleaks) in pre-commit, dependency audit (pip-audit, npm audit) report in admin, backup
status card, ASVS L2 checklist file docs/security/asvs_l2.md with status per item.

## M3. Homeowner module
Projects (status pipeline: designing -> hiring -> building -> done), new design wizard, plan / elevation /
3D / walkthrough, cost with finishes and ranges, design history + compare, templates, share links,
budget planner (target budget vs estimate, R2), construction tracker view (milestones, site photos, change
orders from the contractor, R2), document vault (approvals, contracts, receipts, R2), approvals inbox
(proposals, milestones, change orders waiting for me), reviews.

## M4. Architect module (practice management)
Job inbox, phased proposals (concept / design development / submission drawings / site supervision) with
fee as lump sum or % of cost, e-sign acceptance (simple typed-name + timestamp, R2), client projects with
editable design after hire, revision rounds with pinned comments on the plan, drawing register (sheet list,
revision letters A/B/C, issue log), authority submission checklist, site visit reports with photos,
time tracking per project/phase (R2), invoices per phase (records; payment via M8, R2), portfolio, reviews,
team seats for firms (Studio plan, R2).

## M5. Contractor module (construction management)
Job inbox and bids, quotation from BOQ + my prices + margin, schedule (Gantt), daily log (weather,
labour count, work done, photos, issues), RFIs to the architect (question -> answer -> closed), submittals
(material samples for approval, R2), change orders with cost difference, punch list with pins on the plan
before handover, materials and purchase log, labour attendance, milestone payment requests, handover
checklist and warranty, subcontractor list (R3).

## M6. Admin module
Overview with alerts, users and roles, admin scopes (done), verification queue, moderation (jobs, bids,
reviews, listings), complaints/disputes with SLA timers, finance (payments, refunds, payouts,
reconciliation), rates and city cost index, rules/datasets/RAG, content (gallery, templates, help articles,
announcements banner), feature flags, email templates, audit log, system status, analytics (sign-ups,
designs/day, conversion to paid, generation time p50/p95).

## M7. Shared modules
Notifications (in-app + email; preferences per type), messages (1:1 per project, attachments), comments
pinned on drawings, files with versions, activity timeline per project, global search (Ctrl+K), help centre
+ support tickets, onboarding checklists, i18n English / Urdu labels (R2), mobile-friendly site diary (PWA
offline, R3).

## M8. Payments module (Phase 5)
Plans (Free / Plot Pass / Homeowner Pro / Professional / Studio), checkout via Safepay hosted page, invoices
and receipts, subscription management, refunds by finance admins, milestone records between users.

## M9. New roles (R3, design only now)
- Structural engineer (PEC): reviews structure of hired projects, uploads structural drawings, signs off.
- Interior designer: furniture/finish layouts on the same plan, mood boards.
- Material supplier: rate list per city, quotes on material plans from contractors.
- Authority reviewer (read-only guest link): sees the submission set and compliance report.
Each new role = new row in the access matrix + verification rules + its own dashboard.
