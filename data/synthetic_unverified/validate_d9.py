"""Validate data/d9_qa_pairs/qa_pairs.jsonl against schema.json."""
from pathlib import Path
import json, sys

ROOT = Path(__file__).parent
SCHEMA_PATH = ROOT / "schema.json"
DATA_PATH   = ROOT / "qa_pairs.jsonl"

try:
    import jsonschema
except ImportError:
    sys.exit("jsonschema not installed — run: pip install jsonschema --break-system-packages")

schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

records = []
with DATA_PATH.open(encoding="utf-8") as fh:
    for lineno, line in enumerate(fh, 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            print(f"  LINE {lineno}: JSON parse error — {exc}")
            continue
        records.append((lineno, rec))

errors = 0
for lineno, rec in records:
    try:
        jsonschema.validate(rec, schema)
    except jsonschema.ValidationError as exc:
        print(f"  LINE {lineno} ({rec.get('qa_id','?')}): {exc.message}")
        errors += 1

print(f"\nTotal records : {len(records)}")
print(f"Errors        : {errors}")

by_lang   = {}
by_type   = {}
by_status = {}
for _, rec in records:
    for d, key in [(by_lang,"language"),(by_type,"answer_type"),(by_status,"status")]:
        v = rec.get(key,"unknown")
        d[v] = d.get(v,0) + 1

print("\nBy language:")
for k, v in sorted(by_lang.items()):
    print(f"  {k:<15} {v}")
print("\nBy answer_type:")
for k, v in sorted(by_type.items()):
    print(f"  {k:<20} {v}")
print("\nBy status:")
for k, v in sorted(by_status.items()):
    print(f"  {k:<20} {v}")

if errors:
    sys.exit(1)
