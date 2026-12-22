import json

print("=== R0196 and R0197 in rules_table ===")
with open('data/rules/rules_table.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        d = json.loads(line)
        if d.get('rule_id') in ['R0196', 'R0197']:
            print(d.get('rule_id'), d.get('parameter'), d.get('value'), d.get('clause'), d.get('pdf_page'), d.get('quote'))

print("\n=== Page 46 of dhair_2022_2023.jsonl ===")
with open('data/source_docs/_text/dhair_2022_2023.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        d = json.loads(line)
        if d.get('page') == 46 or d.get('pdf_page') == 46:
            text = d.get('text', '')
            print(text[:2000])
