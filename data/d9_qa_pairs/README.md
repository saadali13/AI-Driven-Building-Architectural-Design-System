# D9 — QA Pairs

Grounded question-answer pairs for RAG system evaluation and optional fine-tuning. Each answer is sourced from a specific record in another dataset (D2–D8) and tagged with the grounding IDs so retrieval recall can be measured exactly.

## Files

| File | Description |
|---|---|
| `schema.json` | JSON Schema (draft-07) for one QA pair |
| `qa_pairs.jsonl` | 20 QA pairs, one per line |
| `validate_d9.py` | Runs jsonschema validation, prints distribution |

## Record counts

| Language | Count |
|---|---|
| English (`en`) | 14 |
| Roman Urdu (`roman_ur`) | 4 |
| Urdu script (`ur`) | 2 |
| **Total** | **20** |

| Answer type | Count |
|---|---|
| numerical | 11 |
| factual | 5 |
| comparative | 2 |
| boolean | 1 |
| unavailable | 1 |

## `grounding_ids`

Each QA pair lists the exact record IDs (e.g. `rule_id`, `std_id`, `norm_id`) from the grounding datasets that contain the answer. The RAG evaluation pipeline should check whether these records appear in the top-k retrieved chunks.

The `answer_type: "unavailable"` pair (qa_011) is intentional — it tests that the system correctly responds "no data available" when D4 (costs) has no records.

## Relationship to D10

D9 pairs have known correct answers grounded in specific records — use them for **precision** evaluation (is the retrieved chunk actually the right one?).  
D10 prompts are broader and open-ended — use them for **recall** evaluation (do the right datasets appear at all?).

## To extend

Add QA pairs as datasets grow. Priority:
- Room sizing questions grounded in D8 (more room types)
- Plan-comparison pairs once D11 skeletons are populated
- Cost pairs once D4 is populated
- More Urdu-script pairs for bilingual model evaluation
