# ADR studio-003: Different designs each time, and an interview that follows the answers

Date: 27 Dec 2026. Status: accepted

## Context
The solver is deterministic, so the same brief gave the same house. The interview asked a fixed list.

## Decisions
1. Variety comes from the solver's own pool of checked plans, never from random coordinates. `generation/variety.py` remembers
   what a user has been shown and prefers plans that differ.
2. A chosen layout is stored under an option id and built as it is. It is not solved again.
3. `generation/architect_interview.py` picks the next question by rule from what is known and what is still open. The language
   model may only word the question. Any figure that is not in the facts is rejected.
4. The front elevation picture is a straight-on view of the 3D model, so the two cannot disagree.

## Consequences
An unusual brief may have few valid plans, so later designs for it can look alike. The page then shows fewer options.
