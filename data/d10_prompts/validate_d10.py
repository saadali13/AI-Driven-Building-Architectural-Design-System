"""Validate data/d10_prompts/prompts.jsonl against schema.json."""
from pathlib import Path
import json, sys

ROOT = Path(__file__).parent
SCHEMA_PATH = ROOT / "schema.json"
DATA_PATH   = ROOT / "prompts.jsonl"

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
        print(f"  LINE {lineno} ({rec.get('prompt_id','?')}): {exc.message}")
        errors += 1

print(f"\nTotal records : {len(records)}")
print(f"Errors        : {errors}")

by_lang   = {}
by_intent = {}
by_diff   = {}
for _, rec in records:
    for d, key in [(by_lang, "language"), (by_intent, "intent_category"), (by_diff, "difficulty")]:
        v = rec.get(key, "unknown")
        d[v] = d.get(v, 0) + 1

print("\nBy language:")
for k, v in sorted(by_lang.items()):
    print(f"  {k:<15} {v}")

print("\nBy intent:")
for k, v in sorted(by_intent.items()):
    print(f"  {k:<30} {v}")

print("\nBy difficulty:")
for k, v in sorted(by_diff.items()):
    print(f"  {k:<10} {v}")

if errors:
    sys.exit(1)
