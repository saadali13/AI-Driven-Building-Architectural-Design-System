# ADR-studio-009: the 3D tour walks the checked plan

Date: 27 December 2026. Status: accepted.

**Problem.** The tour flew in a straight line from room centre to room centre, through walls, on the ground floor only,
with a narrow lens. Changing the quality rebuilt the house and forgot which floor and mode were chosen.

**Decisions**
1. `houseTour.ts` plans the route on a half-foot grid made from the same walls, doors, windows, furniture and stairs as
   the drawings: through doors, up the stairs, round the sofa. It has no three.js in it and is tested without a browser.
2. In each room the camera stands where most of the room can be seen (rays on that grid), not in the doorway.
3. Outside to inside is a short fade, never a flight through a wall. Previous, next, pause, speed, full screen.
4. Walking alone: drag to look, click the floor to walk there, keys or a stick. No pointer lock.
5. `houseFitout.ts` adds ceilings with lights, skirting, door frames, curtains and prints. Decoration only: nothing in the
   plan, the areas or the cost comes from it.
6. The finished-design page opens on the floor plans; the 3D house is built only when asked for. The address carries the
   design, so a refresh shows it again.
