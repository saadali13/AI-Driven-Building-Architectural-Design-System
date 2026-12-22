import json

with open('data/source_docs/_text/lda_bzr2019.jsonl', 'r', encoding='utf-8') as f:
    for idx, line in enumerate(f):
        if idx == 33:
            d = json.loads(line)
            print("=== Index 33 ===")
            print("Keys:", d.keys())
            print("pdf_page:", d.get('pdf_page'))
            print("text:\n", d.get('text'))
