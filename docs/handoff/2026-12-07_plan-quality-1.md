# Task: Plan quality 1 - room sizes and use of the plot like a real architect
(Queued after drawing-1. Solver/geometry task: generation/program_solver.py and helpers.)

Owner: coding agent. Reviewer: Claude. Approver: Saad.
Report: docs/handoff/2026-12-07_plan-quality-1.report.md

## Problem (Saad's test, 5 Dec)
Brief: "A 1 kanal (50x90 ft) house, 2 storeys, 5 bedrooms, attached baths, kitchen, drawing room, dining room,
3-car porch, servant quarter, double, Spanish Villa., in CDA Islamabad, north facing"
Result PASSED but does not look like a real 1 kanal house:
- Ground floor bedrooms are 10'8" x 13' and baths 6' x 6' / dressings 6' x 6': 5-7 marla sizes, not 1 kanal.
- Rear lawn is 50' x 21' and the first floor covers only about 40% of the ground floor (2 bedrooms + lounge),
  with a 50' x 20' front terrace and large OPEN areas: most of the buildable area is unused.
- A 50' x 4' corridor runs behind all bedrooms.
- Dining room 10'4" x 20' is long and narrow.
- "North facing" is not visibly used (entrance/porch side, windows, qibla direction).
- Generation took 4 min 11 s on the website.

## Steps
1. Measure first: python scripts/profile_generation.py --prompt "<the brief above>" -> how many times solve()
   runs (servant / stair / car fallbacks), evals, seconds. Put numbers in the report.
2. Rules check: read the CDA rules in our rule table for a 1 kanal plot (setbacks, max ground coverage,
   FAR/covered area, max storeys/height). Report the allowed numbers with rule ids and quotes.
   Rear setback must be what CDA requires, not 21 ft, unless the rule says so.
3. Room size targets by plot size (engineering defaults; mark them as such; make them a table in one file):
   - 1 kanal: master bed 16x18 (+ bath 9x8, dressing 8x7), other beds 14x16 (bath 8x7), drawing 16x20,
     dining 14x16, TV lounge 20x22, kitchen 12x16 (+ dirty kitchen if space), servant 10x12 + bath.
   - 10 marla: beds 12x14 to 13x15, bath 7x6/8x6, drawing 13x16, lounge 16x18, kitchen 10x12.
   - 5 marla: beds 11x12 to 12x13, bath 5x7 / 6x7, lounge 12x14, kitchen 8x10.
   The solver should prefer layouts that reach these sizes and use the allowed coverage; a quality score term
   for "covered area used / covered area allowed" and "rooms below target".
4. First floor: by default the first floor covers the same footprint as the ground floor (minus porch roof
   terrace / OTS), unless the brief asks for terraces. 5 bedrooms on 1 kanal -> e.g. 2 GF + 3 FF, or 3 + 2 with
   a family lounge upstairs; no huge unused terraces.
5. Corridors: max one short corridor; prefer lounge-centred circulation (Pakistani practice).
6. Facing: brief "north facing" -> road/front on the north side; porch and main entrance on that side;
   drawing room near the entrance; prayer direction for any prayer room.
7. Speed: if fallbacks run solve() more than once, check the cheap condition first (e.g. servant at rear vs
   roof) so the search runs once; keep identical results for the 3 speed-1 briefs (hash compare as in speed-2).
8. BEFORE/AFTER plans for: the brief above, speed-1 briefs a, b, c -> docs/handoff/plan-quality-1/.
9. Tests: all solver tests + new tests: 1 kanal bedroom >= 14x15, first floor coverage >= 70% of GF by default,
   rear setback equals the CDA rule.
## Rules
Same as before: backups, CRLF where present, no new deps, no commit, never open .env.
Do NOT start while drawing-1 is still changing generation/ files.
