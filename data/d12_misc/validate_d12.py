"""Validate data/d12_misc/misc.jsonl against schema.json."""
from pathlib import Path
import json, sys

ROOT = Path(__file__).parent
SCHEMA_PATH = ROOT / "schema.json"
DATA_PATH   = ROOT / "misc.jsonl"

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
        print(f"  LINE {lineno} ({rec.get('misc_id','?')}): {exc.message}")
        errors += 1

print(f"\nTotal records : {len(records)}")
print(f"Errors        : {errors}")

by_cat    = {}
by_status = {}
for _, rec in records:
    for d, key in [(by_cat,"category"),(by_status,"status")]:
        v = rec.get(key,"unknown")
        d[v] = d.get(v,0) + 1

print("\nBy category:")
for k, v in sorted(by_cat.items()):
    print(f"  {k:<20} {v}")
print("\nBy status:")
for k, v in sorted(by_status.items()):
    print(f"  {k:<20} {v}")

if errors:
    sys.exit(1)
