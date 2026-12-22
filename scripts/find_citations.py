import sqlite3
import glob
import json
import os

print("--- SQLITE QUERY ---")
db_files = glob.glob('data/**/*.db', recursive=True) + glob.glob('*.db') + glob.glob('data/*.db')
db_files = list(set(db_files))
print("DB files:", db_files)

for db in db_files:
    conn = sqlite3.connect(db)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [t[0] for t in cursor.fetchall()]
    for table in tables:
        cursor.execute(f"PRAGMA table_info({table});")
        cols = [c[1] for c in cursor.fetchall()]
        print(f"\nDB {db}, Table {table}, Cols {cols}:")
        
        # Look for side setback DHA
        q1 = f"SELECT * FROM {table} WHERE authority LIKE '%DHA%' AND (clause LIKE '%2.2%' OR text LIKE '%side%' OR rule_id LIKE '%SETBACK%') LIMIT 10;"
        try:
            cursor.execute(q1)
            for r in cursor.fetchall():
                print("  SETBACK HIT:", r)
        except Exception as e:
            pass

        # Look for kitchen DHA
        q2 = f"SELECT * FROM {table} WHERE (authority LIKE '%DHA%' OR authority LIKE '%LDA%') AND (text LIKE '%kitchen%' OR rule_id LIKE '%KITCHEN%') LIMIT 10;"
        try:
            cursor.execute(q2)
            for r in cursor.fetchall():
                print("  KITCHEN HIT:", r)
        except Exception as e:
            pass

print("\n--- JSONL QUERY ---")
jsonl_files = glob.glob('data/**/*.jsonl', recursive=True) + glob.glob('data/*.jsonl')
for jf in jsonl_files:
    print(f"Scanning {jf}...")
    with open(jf, 'r', encoding='utf-8') as f:
        for line in f:
            if 'DHA' in line and ('side' in line.lower() or 'setback' in line.lower() or 'kitchen' in line.lower() or '2.2.1' in line):
                try:
                    data = json.loads(line)
                    print("  JSONL HIT:", line.strip()[:200])
                except:
                    print("  JSONL RAW:", line.strip()[:200])
