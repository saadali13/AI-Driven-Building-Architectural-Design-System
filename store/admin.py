"""Operator commands (run on the server, never exposed over HTTP).

    python -m store.admin create-admin you@example.com      (asks for the password)
    python -m store.admin users                             (lists accounts)
    python -m store.admin projects [email]                  (lists saved designs: owner, versions, files on disk)
    python -m store.admin find-user you@example.com         (is this email registered, which role)
    python -m store.admin set-password you@example.com      (asks for a new password; signs out old sessions)
    python -m store.admin ai-keys                           (tests every AI key in .env with one tiny call each)
    python -m store.admin purge-test-users [--keep=email] [--match=text] [--apply]   (dry run unless --apply)
    python -m store.admin db-check                          (which database is used, can we reach it, row counts)
    python -m store.admin migrate-sqlite-to-postgres        (copies instance/archicraft_app.db into DATABASE_URL)
"""
from __future__ import annotations

import getpass
import sqlite3
import sys
import time

from . import accounts, db
from .db import connect, describe


def _users():
    with connect() as con:
        rows = con.execute("SELECT id, email, role, created_at FROM users ORDER BY id").fetchall()
    for r in rows:
        created = time.strftime("%Y-%m-%d %H:%M", time.gmtime(float(r["created_at"])))
        print(f"{r['id']:>4}  {r['role']:<11} {r['email']:<40} {created} UTC")
    return 0


def _projects(args) -> int:
    """Saved designs in the database, with their owner, versions and whether the drawings are on disk."""
    import os
    want = (args[0].strip().lower() if args else "")
    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", "web_generated")
    with connect() as con:
        rows = con.execute(
            "SELECT p.root_id, p.title, p.latest_version, p.deleted, p.created_at, u.email "
            "FROM projects p LEFT JOIN users u ON u.id = p.owner_id ORDER BY p.created_at").fetchall()
        vers = {}
        for v in con.execute("SELECT root_id, version, design_id FROM versions ORDER BY root_id, version").fetchall():
            vers.setdefault(v["root_id"], []).append((v["version"], v["design_id"]))
    print(f"Database: {describe()}")
    shown = 0
    for r in rows:
        email = (r["email"] or "(no owner)")
        if want and email.lower() != want:
            continue
        shown += 1
        created = time.strftime("%Y-%m-%d %H:%M", time.gmtime(float(r["created_at"])))
        vs = vers.get(r["root_id"], [])
        on_disk = sum(1 for _, d in vs if os.path.isdir(os.path.join(out_dir, str(d))))
        flag = "  [deleted]" if r["deleted"] else ""
        print(f"{created}  {email:<36} {r['root_id']:<34} v{r['latest_version']:<3} "
              f"files {on_disk}/{len(vs)}  {str(r['title'])[:40]}{flag}")
    print(f"\n{shown} project(s). 'files n/m' = versions whose drawings are in output/web_generated/.")
    return 0


def _db_check():
    print(f"Database: {describe()}")
    try:
        t0 = time.time()
        with connect() as con:
            counts = {t: int(con.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"]) for t in db.TABLES}
        ms = (time.time() - t0) * 1000
    except Exception as e:
        print(f"NOT reachable: {type(e).__name__}: {str(e).splitlines()[0][:300]}")
        return 1
    print(f"Connected OK ({ms:.0f} ms, schema ready)")
    for t, n in counts.items():
        print(f"  {t:<11} {n}")
    return 0


def _migrate():
    if db.backend() != "postgres":
        print("DATABASE_URL is not set. Put it in .env first, then run this again.")
        return 1
    src = db.db_path()
    if not src.exists():
        print(f"No SQLite database at {src}; nothing to copy.")
        return 0
    s = sqlite3.connect(str(src))
    s.row_factory = sqlite3.Row
    print(f"Copying {src}  ->  {describe()}")
    with connect() as con:
        existing = int(con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"])
        if existing:
            print(f"The target already has {existing} users. Refusing to merge; migrate into an empty database.")
            return 1
        con.execute("BEGIN")
        try:
            for t in db.TABLES:
                rows = s.execute(f"SELECT * FROM {t}").fetchall()
                if not rows:
                    print(f"  {t:<11} 0")
                    continue
                cols = rows[0].keys()
                sql = f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})"
                for r in rows:
                    con.execute(sql, tuple(r[c] for c in cols))
                print(f"  {t:<11} {len(rows)}")
            # keep new user ids after the copied ones
            con.execute("SELECT setval(pg_get_serial_sequence('users','id'), "
                        "COALESCE((SELECT MAX(id) FROM users), 0) + 1, false)")
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
    print("Done. The SQLite file was left unchanged.")
    return 0


def _load_env_file():
    """Same rule as api_server.py: values from the project .env, never overriding the real environment."""
    import os
    path = db.ROOT_DIR / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip("'\"")
            if k and v and k not in os.environ:
                os.environ[k] = v


def _purge(args) -> int:
    from . import purge
    extra = tuple(a.split("=", 1)[1].lower() for a in args if a.startswith("--match="))
    keep = tuple(a.split("=", 1)[1] for a in args if a.startswith("--keep="))
    p = purge.plan(extra, keep)
    print(f"Database: {describe()}")
    print(f"\nWould REMOVE {len(p['remove'])} test/demo accounts:")
    for u in p["remove"]:
        print(f"  - id {u['id']:>5}  {u['role']:<11} {u['email']}")
    print(f"\nKEEPS {len(p['stay'])} accounts:")
    for u in p["stay"]:
        print(f"  + id {u['id']:>5}  {u['role']:<11} {u['email']}")
    if "--apply" not in args:
        print("\nDry run: nothing was changed. Check the KEEPS list holds every real account, then re-run with --apply."
              "\nTo protect an account add --keep=email ; to catch more add --match=text")
        return 0
    if not p["remove"]:
        print("Nothing to remove.")
        return 0
    word = f"DELETE {len(p['remove'])}"
    if input(f"\nType '{word}' to remove these accounts and their data: ").strip() != word:
        print("Cancelled; nothing was changed.")
        return 1
    counts = purge.apply([u["id"] for u in p["remove"]])
    print("Removed rows:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print("Project files in output/ were not touched.")
    return 0


def main(argv):
    _load_env_file()
    if len(argv) >= 2 and argv[0] == "create-admin":
        pw = getpass.getpass("Admin password (min 12 characters): ")
        if pw != getpass.getpass("Repeat the password: "):
            print("The passwords do not match.")
            return 1
        try:
            u = accounts.create_admin(argv[1], pw)
        except accounts.AuthError as e:
            print(e)
            return 1
        print(f"Admin ready: {u['email']} (db: {describe()})")
        return 0
    if argv and argv[0] == "users":
        return _users()
    if argv and argv[0] == "projects":
        return _projects(argv[1:])
    if len(argv) >= 2 and argv[0] == "find-user":
        with connect() as con:
            r = con.execute("SELECT id, email, role, created_at FROM users WHERE email=?", (argv[1].strip().lower(),)).fetchone()
        print(f"Database: {describe()}")
        print(f"Found: id {r['id']}, role {r['role']}" if r else "No account uses this email in this database.")
        return 0 if r else 1
    if len(argv) >= 2 and argv[0] == "set-password":
        pw = getpass.getpass("New password: ")
        if pw != getpass.getpass("Repeat the new password: "):
            print("The passwords do not match.")
            return 1
        try:
            u = accounts.operator_set_password(argv[1], pw)
        except accounts.AuthError as e:
            print(e)
            return 1
        print(f"Password changed for {u['email']} ({u['role']}); old sessions signed out. (db: {describe()})")
        return 0
    if argv and argv[0] == "ai-keys":
        from generation import ai_provider
        keys = ai_provider.all_keys()
        print(f"AI provider setting: {ai_provider.provider()}; {len(keys)} key(s), tried in this order:")
        for i, k in enumerate(keys, 1):
            r = ai_provider.test_key(k)
            print(f"  {i}. {r['key']:<22} " + (f"OK ({r['model']}, {r['latency_ms']} ms)" if r["ok"]
                                                else f"NOT WORKING [{r['problem']}]: {r['error']}"))
        return 0 if keys else 1
    if argv and argv[0] == "purge-test-users":
        return _purge(argv[1:])
    if argv and argv[0] == "db-check":
        return _db_check()
    if argv and argv[0] == "migrate-sqlite-to-postgres":
        return _migrate()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
