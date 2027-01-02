# ADR-studio-012: fronts of two styles, and plain answers to prompts that cannot be followed

Date: 2 January 2027. Status: in use.

**Context.** A 75 x 120 ft, 3-storey Pakistani classic house came out without columns; Minimal white was always plain; wrong or
impossible prompts gave an ordinary house without a word, and any message in the Refine box was saved as a new version.

**Decision.**
- `generation/facade_detail.py` reads balconies from the plan (`decks_of`), so the top floor of a 3-storey house gets its portico. Columns
  run through the floors whose balconies stand above each other. Minimal white has five forms of its own, white planes only.
- `generation/brief_sense.py` reads words only: `refusal` (not a house), `notes` (a wish that is not followed, with what is done instead),
  `plain_change` (many ways of saying one change), `change_refusal`. It holds no by-law values; limits stay in the rule table.
- A style asked for later replaces the first one inside the brief (`brief_with_style`), because the front is composed from the brief.
- A Refine message that changes nothing the engine knows is answered with examples and is not saved.

**Consequence.** Limits for "too small" (15 ft a side) are the existing engineering default. New ways of saying a change are added to
`plain_change` with a test in `tests/test_refine_messages.py`.
