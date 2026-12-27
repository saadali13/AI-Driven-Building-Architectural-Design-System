# ADR studio-006: slanted and round corners

Date: 27 December 2026. Status: accepted.

## Context
The client's reference plans have 45 degree walls: angled entrances, half-octagon front rooms, lounges with cut corners. The engine
knew rectangles only.

## Decision
1. Rooms keep their rectangle (`x_ft, y_ft, w_ft, l_ft`). A corner can be handed to the neighbour along a 45 degree line or a
   quarter circle: `room["cuts"]`. `generation/angled.py` works out both outlines (`room["poly"]`). All drawings, the validator, the
   furniture, the DXF, the 3D scene, the OBJ and the cost read the same outline.
2. The solver still finds a straight plan. `generation/angle_planner.py` then tries corners in a fixed order (entrance, front,
   back, lounge) and runs the full engine after each one. A corner that breaks any check is undone. No language model is used.
3. A door or window in such a wall has `orient: "d"` with two end points and a normal into its room.
4. When the brief says nothing, every second new design of a kind of house gets slanted corners, starting with the first. "Straight walls
   only" switches it off. The interview asks. Layout options show both kinds.
5. An edit that cannot work with the corners is done with straight ones, and the client is told.
6. On tiled roofs (Spanish, tropical) the top floor's outside corners stay square, because the eave is built from straight runs.

## Not covered
Whole wings or rooms turned 45 degrees, and angles other than 45 degrees.
