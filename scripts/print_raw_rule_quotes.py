import json
import os

sampled_ids = ['R0099', 'R0374', 'R0181', 'R0166', 'R0014', 'R0253', 'R0571', 'R0423', 'R0495', 'R0427']

# Load raw rules from rules_table.jsonl
rules_by_id = {}
with open('data/rules/rules_table.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        if r['rule_id'] in sampled_ids:
            rules_by_id[r['rule_id']] = r

# Load pages
pages = {}
for fname in os.listdir('data/source_docs/_text'):
    if fname.endswith('.jsonl'):
        with open(os.path.join('data/source_docs/_text', fname), 'r', encoding='utf-8') as f:
            for l in f:
                d = json.loads(l)
                pages[(d['doc_id'], d['pdf_page'])] = d.get('text', '')

for rid in sampled_ids:
    r = rules_by_id.get(rid)
    print(f'=== RAW RULE LINE: {rid} ===')
    print(json.dumps(r, indent=2))
    doc_id = r.get('doc_id')
    page_num = r.get('pdf_page')
    p_text = pages.get((doc_id, page_num))
    print(f'--- RAW PAGE TEXT FOR {doc_id} p.{page_num} ---')
    if p_text:
        # find quote location if present
        idx = p_text.lower().find(r['quote'].lower()[:20]) if r.get('quote') else -1
        if idx != -1:
            start = max(0, idx - 150)
            end = min(len(p_text), idx + len(r['quote']) + 150)
            print('... ' + p_text[start:end].replace('\n', ' ') + ' ...')
        else:
            print(p_text[:400].replace('\n', ' ') + ' ...')
    else:
        print('[NO PAGE TEXT FOUND ON DISK FOR THIS DOC/PAGE]')
    print('=' * 80 + '\n')
