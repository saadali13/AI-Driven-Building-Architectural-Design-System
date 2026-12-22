import json

with open('data/source_docs/_text/lda_bzr2019.jsonl', 'r', encoding='utf-8') as f:
    for idx, line in enumerate(f):
        if '5.2.2' in line or '5.2 ' in line:
            d = json.loads(line)
            print(f"Index: {idx}, pdf_page field: {d.get('pdf_page')}, page field: {d.get('page')}")
            text = d.get('text', '')
            for l in text.split('\n'):
                if any(k in l.lower() for k in ['5.2.2', '5.2.1', '5.2.3', 'habitable', 'bedroom', 'drawing', 'kitchen', 'bath', 'dining', 'lounge']):
                    print("   ", l[:120])
