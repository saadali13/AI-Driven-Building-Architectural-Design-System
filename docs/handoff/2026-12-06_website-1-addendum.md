# Website 1 - ADDENDUM (Saad, 5 Dec evening). Read together with 2026-12-06_website-1.md.

## A. Landing ideas from 11 reference videos (apply in Phase 1 fixes / before Phase 2)
Patterns seen (real-estate sites built with Claude + Higgsfield, Awwwards-style):
1. "Built from the blueprint" scroll sequence: blueprint -> foundation -> framing -> finished house -> interior.
   OURS: scroll scrubs through OUR OWN generated house: 2D plan on paper -> walls extrude -> elevation materials
   appear -> finished 3D -> cost counts up. Use frames rendered from our 3D (no fake photos).
2. Top-down plan with numbered hotspots; click a room -> card with room name, size and a 3D view of that room.
   OURS: hero/bento "Explore a real design": plan on a paper card, hotspots per room, camera flies to the room.
3. Tower/house with a floor selector: hover a storey -> it highlights (lime) -> its floor plan opens.
   OURS: in the 3D hero, storey buttons (Ground / First / Roof) highlight the storey and show its plan.
4. Map of properties: OURS (later): gallery map of generated houses by city/society (Lahore, Islamabad...).
5. Cinematic photoreal stills/video: only as marketing visuals made FROM our 3D (label "AI-visualised from
   the ArchiCraft model"); never present AI images as our engine's output.
Keep Night Studio colours; performance budget stays (Lighthouse >= 85, 3D after interaction on desktop).

## B. Pricing (Saad approved section; amounts in PKR, show "+ tax where applicable")
- Free: Rs 0 - 2 designs/month, 5 marla to 1 kanal, plans + elevation + 3D viewer, watermarked PDF, no DXF.
- Plot Pass (one-time, per plot): Rs 2,999 - unlimited variations and refines for ONE plot for 60 days,
  clean PDF drawing set, BOQ/cost PDF, DXF + GLB export.
- Homeowner Pro (monthly): Rs 1,499/month (Rs 14,999/year) - unlimited plots, all exports, design history,
  priority generation.
- Professional (architect or contractor): Rs 2,499/month (Rs 24,999/year) - verified badge, job inbox and
  bids, proposal/quotation PDFs with own logo, client sharing, 5 active client projects.
- Studio (firms): Rs 7,999/month - 5 seats, unlimited client projects, white-label title block.
Pricing page: monthly/yearly toggle (yearly = 2 months free), compare table, FAQ, "Pay with card, JazzCash or
Easypaisa", note "Prices in PKR. You can cancel any time." Store prices in a config, not in JSX.

## C. Legal and info pages
Use the texts in Claude's doc "ArchiCraft AI - Website Copy: Pricing, Terms, Privacy, About" (Saad will paste
or export it to docs/legal/). Pages: /terms, /privacy, /about, /refund-policy, /acceptable-use, /contact,
/help (FAQ + guides), /status. Footer links to all. Show "Last updated" dates.

## D. Phase 4 dashboards - pages per role and component sources
Free, MIT-licensed sources to learn from and adapt to our design system (do NOT add a second UI library;
copy patterns into design-system/, restyle to Night Studio, keep licence notes in docs/third_party.md):
- shadcn/ui "blocks" (dashboard, sidebar, login, charts) - shadcn-ui/ui
- shadcn-admin (satnaing/shadcn-admin) - admin layout, tables, settings, auth pages
- next-shadcn-dashboard-starter (Kiranism) - overview cards, data tables, profile
- Tremor (tremorlabs/tremor) - KPI cards, charts (copy styles; do not add the package without asking)
- TailAdmin (free React version) - admin patterns
- Origin UI / Magic UI / React Bits / 21st.dev (MCP) - small components (inputs, steppers, empty states)
Every role gets the SAME shell (sidebar + top bar + command palette Ctrl+K + notifications bell + profile menu):
- Homeowner: Overview, My projects, New design, 2D floor plans, Front elevation, 3D model, Cost estimation,
  Design history (versions + cost per version), Saved templates, Shared projects, Marketplace (find architect /
  contractor), Jobs and bids, Messages, Notifications, Profile, Settings, Billing, Help and support.
- Architect: Overview (earnings, active jobs, revisions due), Job inbox, Proposals, Client projects (editable
  workspace after hire), Drawing sets, Authority checklist, Site visits, Portfolio, Reviews, Messages,
  Notifications, Profile, Settings, Billing, Help.
- Contractor: Overview (active sites, payments due), Job inbox, Quotations (from BOQ), My prices, Schedule
  (Gantt), Site diary, Materials, Labour, Milestones, Change orders, Portfolio, Reviews, Messages,
  Notifications, Profile, Settings, Billing, Help.
- Admin: Overview with alerts, Users, Verification queue, Projects, Jobs/bids moderation, Complaints/disputes,
  Payments/refunds (finance scope), Rates and city index, Rules and datasets, Audit log, System status,
  Settings.
Extra features to add: onboarding checklist per role, empty states with one action, global search,
notification centre with read/unread, activity timeline per project, share link with expiry, design compare
(two versions side by side with cost diff), Urdu/English toggle for key labels, keyboard shortcuts, skeleton
loading, offline-safe autosave of briefs.

## E. Auth pages
Sign in / sign up: split layout (form left, real ArchiCraft render right), Google sign-in, role choice cards
(homeowner / architect / contractor) with one line each, password strength meter, show/hide password, clear
errors, email verification screen, "professional verification" step for architects/contractors (upload PCATP/
PEC + CNIC) shown after sign-up, rate-limit message, 2FA screen for admins.
