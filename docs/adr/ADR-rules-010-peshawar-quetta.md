# ADR-rules-010: Peshawar, DHA Peshawar and Quetta rules

27 December 2026. Status: accepted.

**Decision.** The owner supplied three official PDFs. Their residential numbers are rows of `data/rules/rules_table.csv` with page and quote, and
these cities left the general-figures fallback. Karachi stays on it until its PDF is supplied.

- PDA has two schedules. Schedule-1 (approved schemes) is the default; a brief that says "outside approved scheme" gets Schedule-2.
- Bands are "above X up to Y": the shared size belongs to the smaller band.
- For PDA and Quetta the floor area ratio can be tighter than the coverage, so the ground floor is capped at FAR divided by storeys.
- A height limit can allow fewer storeys than the storey count does; the lower of the two is used and said in a warning.
- DHA Peshawar counts the car porch in covered area, so the band planner counts it too.
- Where a rule asks for no space at the back, 5 ft is still kept (engineering default) because windows cannot open on a neighbour's wall.

**Not done.** DHA Peshawar's first floor limit is stored but not enforced, as for DHA Lahore. QDA's own rules were not supplied.
The interpretations are listed in `data/rules/README.md`.
