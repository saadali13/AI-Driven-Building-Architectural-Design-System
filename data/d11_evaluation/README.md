# D11 Evaluation set

- `eval_prompts.jsonl` - 30 test requests (English, Roman Urdu, Urdu): 18 design requests, 4 that must be refused (break a rule), 2 vague ones that must trigger a question, 1 CDA case that must warn "rules unavailable", 2 cost questions, 3 regulation questions. Design requests carry `auto_checks` taken from data/rules (setbacks, coverage, storeys, height, room minimums, reachability, overlaps), so the backend can be graded automatically.
- `architect_ratings_template.csv` - give each generated design to 3-5 architects/engineers; scores 1-5.
- `real_costs_template.csv` - 5-10 real houses with known final cost, to test the cost estimate.

Pass criteria (suggested): auto_checks 100% on design prompts; correct refusal/ask behaviour; mean "looks real" >= 3.5; cost estimate within +-20% of real costs.
