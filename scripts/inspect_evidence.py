import sqlite3

con = sqlite3.connect('data/db/archicraft.sqlite')
cur = con.cursor()

for t in ['rules', 'room_norms', 'costs', 'quantity_factors', 'seismic_zones', 'standards']:
    cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall()]
    print(f"Columns in {t}: {cols}")

print("\n--- Distinct marla_sqft by authority ---")
cols = [c[1] for c in cur.execute("PRAGMA table_info(rules)").fetchall()]
doc_col = "source_file" if "source_file" in cols else ("document" if "document" in cols else "doc")
query = f"SELECT authority, {doc_col}, marla_sqft, count(*) FROM rules GROUP BY authority, {doc_col}, marla_sqft"
rows = cur.execute(query).fetchall()
for r in rows:
    print(f"  Authority: {r[0]}, Doc: {r[1]}, Marla Sqft: {r[2]} (count: {r[3]})")
