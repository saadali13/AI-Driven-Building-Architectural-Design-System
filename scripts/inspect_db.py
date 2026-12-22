import sqlite3
import json

db_path = 'data/db/archicraft.sqlite'
conn = sqlite3.connect(db_path)
c = conn.cursor()
c.execute("PRAGMA table_info(rules);")
cols = [col[1] for col in c.fetchall()]

c.execute("SELECT * FROM rules WHERE parameter LIKE '%kitchen%' OR category LIKE '%kitchen%';")
rows = c.fetchall()
print(f"Total kitchen rules: {len(rows)}")
for r in rows:
    d = dict(zip(cols, r))
    print(f"RULE {d['rule_id']}: auth={d['authority']}, param={d['parameter']}, val={d['value']}, clause={d['clause']}, pg={d['pdf_page']}, status={d['status']}")
    print(f"  raw_json: {d['raw_json']}")

print("\n--- CHECK ROOM_NORMS TABLE FOR KITCHEN ---")
c.execute("PRAGMA table_info(room_norms);")
ncols = [col[1] for col in c.fetchall()]
c.execute("SELECT * FROM room_norms WHERE room_type LIKE '%kitchen%' OR room_name LIKE '%kitchen%';")
for r in c.fetchall():
    print("ROOM NORM:", dict(zip(ncols, r)))
