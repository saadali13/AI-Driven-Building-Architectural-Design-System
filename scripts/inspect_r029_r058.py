import json

print("=== R0029 and R0058 in rules_table ===")
with open('data/rules/rules_table.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        d = json.loads(line)
        if d.get('rule_id') in ['R0029', 'R0058']:
            print(json.dumps(d, indent=2))

print("\n=== Page 11 of lda_bzr2019.jsonl ===")
with open('data/source_docs/_text/lda_bzr2019.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        d = json.loads(line)
        if d.get('pdf_page') == 11:
            print(d.get('text'))

print("\n=== Page 13 of lda_bzr2019.jsonl ===")
with open('data/source_docs/_text/lda_bzr2019.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        d = json.loads(line)
        if d.get('pdf_page') == 13:
            print(d.get('text'))
