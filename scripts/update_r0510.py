import json

for path in ['data/rules/rules_table.jsonl', 'data/rag_db/docs.jsonl']:
    rows = []
    updated = False
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get('rule_id') == 'R0510' or r.get('id') == 'R0510':
                r['value'] = 9.0
                r['quote'] = 'Habitable Rooms min width 9\'-0" (8\'-0" with penalty)'
                r['condition'] = '9.0 ft statutory minimum; 8.0 ft allowed with penalty (warn, do not pass silently)'
                updated = True
            rows.append(r)
    if updated:
        with open(path, 'w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r) + '\n')
        print(f'Updated R0510 in {path}')
