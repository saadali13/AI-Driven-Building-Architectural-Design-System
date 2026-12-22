import json

for fname in ['data/source_docs/_text/cda_bcr2020_amend2023.jsonl', 'data/source_docs/_text/cda_bcr2020.jsonl']:
    print(f"=== SEARCHING {fname} ===")
    with open(fname, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip(): continue
            d = json.loads(line)
            t = d.get('text', '')
            if 'schedule-2' in t.lower() or 'schedule 2' in t.lower() or 'habitable' in t.lower():
                print(f"--- Document {d.get('doc_id')} (PDF Page {d.get('pdf_page')}) ---")
                lines = [l for l in t.split('\n') if any(w in l.lower() for w in ['habitable', 'schedule', 'bedroom', 'width', 'relax'])]
                for l in lines[:10]:
                    print("  ", l)
