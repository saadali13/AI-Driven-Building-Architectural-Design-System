# Task: Building types 1 - restaurants, gyms, clinics, offices and public buildings (plan + furniture + 3D)
(Design/plan task first. Code only after Saad and Claude approve the design doc.)

Owner: coding agent. Reviewer: Claude. Approver: Saad.
Step 1 output: docs/handoff/2026-12-09_building-types-1.design.md (no code changes).

## Today
The engine is residential only: brief_parser marks "shop / commercial" as "not supported yet"; program_solver
and typology_solver build Pakistani house bands (porch, lounge, bedrooms); the RAG rules are residential bylaws.
A restaurant or hospital cannot come out of this solver by adding a few rooms.

## Target design (to write up and agree before coding)
1. Building-type programmes as data (generation/typologies/<type>.json): spaces, min/target areas and
   proportions, counts from capacity (e.g. restaurant covers -> dining area at 1.2-1.5 m2/cover, kitchen
   30-40% of dining, washrooms per occupancy), adjacency (must touch / near / far), public vs back-of-house,
   daylight needs, furniture sets per space. Mark every number "engineering default" with a source when known.
   Phase 1 types: restaurant/cafe, gym, small clinic (OPD, no wards), office floor, retail shop.
   Phase 2: school, community hall, mosque, hotel. Phase 3 (needs expert review): hospital with wards/OT.
2. A general zoning solver for these programmes: grid-based rectangle packing with adjacency scoring and
   corridor/stair/lift cores, multiple storeys, fire exits (two exits above an occupancy threshold, max travel
   distance), accessibility (ramp, accessible WC, lift above N storeys), parking per area/seats.
   The house solver stays as it is for houses.
3. Rules: commercial/institutional rules per authority (CDA, LDA, KMC/SBCA...) and the Building Code of
   Pakistan fire safety provisions: collect sources into the rule table first (ids, quotes, pages);
   no invented numbers. Where a rule is missing, the output says "rule not in our database - check with
   the authority".
4. Furniture libraries per type: restaurant (2/4/6-seat tables, booths, counter, kitchen line, cold room),
   gym (treadmills, racks, benches, lockers), clinic (consult desk, exam couch, waiting chairs, reception),
   office (workstations, meeting tables), shop (shelves, counter).
5. 3D and elevation from the same geometry (commercial facades: glazing, signage band, canopy).
6. Cost: separate rate items for commercial finishes and MEP allowances (kitchen exhaust, HVAC, fire system).
7. Safety note in every non-residential output: "Concept design only. A licensed architect and the
   authority must approve; hospitals also need health-department and specialist review."
## Rules
Design doc first; no code until approved. No new deps without asking. No commit, never open .env.
