"""Validate data/d11_skeleton/skeletons.jsonl against schema.json."""
from pathlib import Path
import json, sys

ROOT = Path(__file__).parent
SCHEMA_PATH = ROOT / "schema.json"
DATA_PATH   = ROOT / "skeletons.jsonl"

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
        print(f"  LINE {lineno} ({rec.get('skeleton_id','?')}): {exc.message}")
        errors += 1

print(f"\nTotal records : {len(records)}")
print(f"Errors        : {errors}")

if not records:
    print("\n(empty — awaiting Stage 2 plan verification)")

if errors:
    sys.exit(1)
