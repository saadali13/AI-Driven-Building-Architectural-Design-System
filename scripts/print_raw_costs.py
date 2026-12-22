import json

sampled_cost_ids = ['cost_058', 'cost_016', 'cost_050', 'cost_053', 'cost_033', 'cost_013', 'cost_054', 'cost_009', 'cost_064', 'cost_031']
with open('data/d4_costs/costs.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        c = json.loads(line)
        if c.get('cost_id') in sampled_cost_ids:
            print(f"=== RAW COST LINE: {c.get('cost_id')} ===")
            print(json.dumps(c, indent=2))
            print()
