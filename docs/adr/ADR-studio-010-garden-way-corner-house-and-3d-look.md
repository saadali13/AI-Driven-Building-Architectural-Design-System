# ADR studio-010: way to the rear lawn, corridors only when needed, corner houses, 3D like the gallery

Date: 28 December 2026. Status: accepted.

## Context
Many plans had a 25 to 50 ft corridor (the bedroom-wing family of ADR studio-004). Nobody could reach the garden behind the
house from inside. A house on a corner plot was a row house with a road beside it. The live 3D model looked grey next to the
gallery pictures of the same house.

## Decision
1. The bedroom wing is planned only when the client asks for it, or when no plan round the lounge fits; the client is told.
2. `generation/garden_access.py` gives every house a door to the rear lawn: lounge or lobby, then kitchen, directly or through the
   side passage or air-well; a bedroom only when nothing else touches an open strip. On plots with party walls on both sides
   the solver first tries a 3.75 ft open strip beside the back bedrooms. The full validator judges each door.
3. When two doors clash and one can move along its own wall, it is moved. This had blocked good plans (40 x 68 ft).
4. Corner plots: a room, not the porch, stands at the road junction, the wall on the link road is composed like a street front
   (`_link_road_face`), its boundary wall is a street wall, and the first 3D view looks from the junction.
5. The live 3D model takes the look of the still pictures: open land instead of grey neighbour boxes, neutral tone curve, light
   walls and parapets, piers on the boundary wall, planted verge, leafy hedges, pots, tiles over the parapet.

## Consequences
- 3 marla houses reach the garden through the ground-floor bedroom: no other room touches the back.
- 3.75 ft is a design choice, not a bylaw number.
