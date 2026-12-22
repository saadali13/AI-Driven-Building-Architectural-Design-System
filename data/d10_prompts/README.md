# D10 — Synthetic User Prompts

300 synthetic user queries about Pakistani residential construction, for training and evaluation of the RAG system.

## Files

| File | Description |
|---|---|
| `schema.json` | JSON Schema (draft-07) for one prompt record |
| `prompts.jsonl` | 300 prompts, one per line |
| `validate_d10.py` | Runs jsonschema validation, prints distribution |

## Distribution

| Language | Count |
|---|---|
| English (`en`) | 100 |
| Roman Urdu (`roman_ur`) | 100 |
| Urdu script (`ur`) | 100 |
| **Total** | **300** |

| Intent category | Count |
|---|---|
| plot_regulations | 67 |
| room_sizing | 66 |
| material_selection | 47 |
| general_construction | 41 |
| seismic_safety | 30 |
| climate_design | 30 |
| construction_cost | 10 |
| plan_comparison | 9 |

| Difficulty | Count |
|---|---|
| easy | 132 |
| medium | 148 |
| hard | 20 |

## `expected_dataset_refs`

Each prompt lists the dataset IDs whose records should ideally appear in the retrieval results. These are used to compute recall@k during evaluation. An empty list means the answer should come from general knowledge rather than any specific dataset.

| Ref | Meaning |
|---|---|
| d2 | Regulations |
| d3 | Structural/safety standards |
| d4 | Construction costs |
| d5 | Climate data |
| d7 | Building materials |
| d8 | Room norms |

## Notes

- Prompts with `expected_dataset_refs: []` test that the system does NOT hallucinate dataset records for general knowledge questions.
- `construction_cost` prompts intentionally have refs `["d4"]` even though d4 is currently empty; they will return "no data available" — this is a correct system response, not a retrieval failure.
- Urdu script prompts (`language: "ur"`) require a tokenizer that handles Arabic script correctly (e.g. bge-m3 or a multilingual model).
