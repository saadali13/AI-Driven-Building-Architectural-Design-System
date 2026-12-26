# ADR studio-004: bedroom wings, wishes that give way, layouts on request

Date: 27 December 2026. Status: accepted.

## Context
Every plan opened its rooms off one central lounge, so houses looked alike and several ordinary briefs (parents downstairs with
three bedrooms above, three bedrooms on one floor) had no valid plan. Of 15 sample interviews, 10 ended in a brief the engine
could not build. Layout options appeared before the client had seen anything.

## Decision
1. `generation/wing_planner.py` is a second family of plans: bedrooms in a wing along a gallery, living rooms open to the back
   garden. It produces rectangles only; the same validator judges them.
2. Small wishes (motorbike bay, round stair, second kitchen) may be dropped when nothing fits with them, and the client is told.
   Bedrooms, storeys, cars and named rooms are never dropped by the engine: tried alternatives are offered.
3. The interview designs the brief once before writing it down and asks again when it does not fit.
4. Layout options appear only when the client asks for a new layout; the one picked becomes the next version.
5. Mirrored plans count as the same plan and are offered last, with that said.
6. Builders' published rates live in `data/costs/builder_rates.csv` with page address and dates. Cities without a source stay
   blank (`needs_source`).

## Consequences
- All 15 sample interviews now end in a valid house.
- Walls are still horizontal or vertical. Diagonal rooms, as in some of the reference plans, are not possible with this engine.
