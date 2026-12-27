# ADR-studio-007: what a sweep of real client briefs changed in the planner

Status: accepted, 27 Dec 2026

## Context
61 briefs (3 marla to 4 kanal, one to three storeys, corner, uneven, triangular and L-shaped plots, own setbacks, a small
house on a big plot, Roman Urdu) were run through the engine and the drawings looked at.

## Decisions
1. **No corridor across the house.** Rear suites that cannot all open off the lounge stand at the two ends, with a lobby of
   at most 20 x 5 ft between them (`program_solver._lobby_rear`). Three suites or two suites and a court. Same frame upstairs.
2. **The bedroom gallery stops at the last room it serves**, and is not used for a one-bedroom house.
3. **Open spaces are read without the word "setback"** ("leave 15 ft front, 10 ft both sides"), but not plot sides, room
   sizes, lawns or roads (`site_planner`).
4. **The client's setbacks win over his house size.** The largest ground floor they allow is planned and he is told. Below
   60 % of the asked size he is still asked. A setback below the society minimum is still a question, never a silent change.
5. **Things he did not ask for give way first** (drawing room, car porch by default), each with a sentence in the result.
6. **A kitchen of 19 ft and wider is split** into a kitchen and a dining or breakfast room.
7. **Plot shapes:** triangle from three sides, L-shape from its missing piece, corner road side in ordinary words. The
   interview asks for the side of the second road and carries the outline to the brief as corner points.
8. **Society switch:** easier rules keep the layout; harder rules say what breaks and offer checked choices; if nothing
   fits, the smallest changes that do are offered; "another society" without a name is asked back.

`LOBBY_D` (5 ft) and `NARROW_HUB_W` (9.5 ft) are engineering defaults, unverified; the statutory room minimums from the
rules table still decide whether a layout passes.

## Consequences
Briefs that cannot be built as written still return checked alternatives. The engine covers at most 3 cars under one porch.
