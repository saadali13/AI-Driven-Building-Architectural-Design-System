import sqlite3

con = sqlite3.connect('data/db/archicraft.sqlite')
cur = con.cursor()
tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
print(f"Total tables: {len(tables)}\n")
total_rows = 0
for t in sorted(tables):
    cnt = cur.execute(f"SELECT count(*) FROM {t};").fetchone()[0]
    total_rows += cnt
    print(f"{t:<35}: {cnt:>6} rows")
print("-" * 45)
print(f"{'TOTAL ROWS':<35}: {total_rows:>6} rows")
con.close()
