import json
import sqlite3

qf_path = "data/d5_boq/quantity_factors.jsonl"
with open(qf_path, "r", encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

print(f"Total rows in {qf_path}: {len(rows)}")
for r in rows:
    fid = int(r["factor_id"].split("_")[1])
    if fid >= 41:
        # Mark as synthetic as instructed
        r["status"] = "synthetic"

with open(qf_path, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")

print("Updated qf_041 through qf_064 status to 'synthetic'.")

# Re-build database quantity_factors table excluding synthetic records
con = sqlite3.connect("data/db/archicraft.sqlite")
cur = con.cursor()
cur.execute("DELETE FROM quantity_factors;")
for r in rows:
    # Exclude synthetic rows from active database table
    if r["status"] == "synthetic":
        continue
    cur.execute("""
        INSERT INTO quantity_factors (factor_id, category, item_en, formula, coefficient, unit, status, source, raw_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        r["factor_id"], r.get("trade", ""), r.get("element", ""), r.get("formula", ""),
        r.get("coefficient", 0.0), r.get("unit_out", ""), r.get("status", ""),
        json.dumps(r.get("source", {})), json.dumps(r)
    ))
con.commit()
active_count = cur.execute("SELECT count(*) FROM quantity_factors;").fetchone()[0]
print(f"Active non-synthetic rows in database quantity_factors: {active_count}")
con.close()
