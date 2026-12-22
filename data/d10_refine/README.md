# D10 — Refine Corpus

Instruction-to-operations pairs for the FYP residential design engine.
Each record maps a natural-language instruction to a gold sequence of
engine operations.

## Op vocabulary

Strictly limited to the 14 engine ops defined in master prompt **C5.3**:

| Op | Description |
|---|---|
| `set_plot` | Set plot size / marla category |
| `set_road_side` | Set which side of the plot faces the road |
| `add_room` | Add a named room to a floor |
| `remove_room` | Remove a named room from the design |
| `swap_slot` | Swap the positions of two rooms |
| `resize_room` | Resize a room (relative % or absolute sq ft, within min/max) |
| `move_room_zone` | Move a room to a different zone (front / back / etc.) |
| `mirror` | Mirror the layout horizontally |
| `set_floors` | Set the number of floors |
| `add_attached_bath` | Add an attached bathroom to a bedroom |
| `set_car_count` | Set the number of parking spaces |
| `set_style` | Set the facade / architectural style preset |
| `lock_room` | Lock a room so it is excluded from automatic resizing |
| `unlock_room` | Unlock a previously locked room |

No coordinates, walls, furniture, or `flag_review` are present.

## Record schema

```json
{
  "id":                   "d10_NNNN",
  "plan_context_summary": "<brief description of design context>",
  "instruction":          "<natural-language instruction (English, Urdu, or Roman Urdu)>",
  "ops":                  ["<op1>", "<op2>"],
  "expected_behaviour":   "apply | ask | refuse_with_reason",
  "reason":               "<required when expected_behaviour is ask or refuse_with_reason>",
  "category":             "<informal category>",
  "difficulty":           "easy | medium | hard",
  "synthetic":            true
}
```

`ops` is an empty array `[]` for `ask` and `refuse_with_reason` records.

## Corpus statistics (v2)

| Metric | Count |
|---|---|
| Total records | 300 |
| apply | 169 |
| ask (ambiguous) | 48 |
| refuse_with_reason (impossible) | 83 |
| Urdu / Roman Urdu instructions | ~200 |
| All 14 engine ops covered | ✓ |

Minimum requirements met:
- ≥ 60 impossible requests → **83**
- ≥ 40 ambiguous requests → **48**
- Urdu / Roman Urdu variants spread throughout

## Files

| File | Purpose |
|---|---|
| `refine_corpus.jsonl` | 300 JSONL records |
| `schema.json` | JSON Schema Draft-07 |
| `gen_corpus.py` | Generates the corpus |
| `validate_d10.py` | Validates corpus against schema; run with `python validate_d10.py` |

## Validation

```
python data/d10_refine/validate_d10.py
# → RESULT: PASS
```

## Notes

- All records are **synthetic** (`synthetic: true`). This corpus is not
  derived from any real user sessions.
- This corpus is for **engine alignment and evaluation** — mapping
  natural-language instructions to engine op sequences.
- Instructions include English, Urdu script, and Roman Urdu to reflect
  the user base of Pakistani residential design clients.
- Plan contexts are representative of 5-marla, 7-marla, 10-marla, and
  1-kanal Lahore residential plots.
