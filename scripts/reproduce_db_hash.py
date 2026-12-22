import sqlite3
import hashlib
import subprocess
import sys

def get_db_content_hash():
    con = sqlite3.connect('data/db/archicraft.sqlite')
    cur = con.cursor()
    tables = [row[0] for row in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")]
    hasher = hashlib.sha256()
    for t in tables:
        rows = cur.execute(f"SELECT * FROM [{t}] ORDER BY 1;").fetchall()
        for r in rows:
            hasher.update(str(r).encode('utf-8'))
    con.close()
    return hasher.hexdigest()

subprocess.run([sys.executable, 'scripts/build_data_db.py'], check=True, capture_output=True)
hash1 = get_db_content_hash()

subprocess.run([sys.executable, 'scripts/build_data_db.py'], check=True, capture_output=True)
hash2 = get_db_content_hash()

print(f"Build 1 Content Hash: {hash1}")
print(f"Build 2 Content Hash: {hash2}")
print(f"Deterministic Match: {hash1 == hash2}")
