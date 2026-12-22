"""Every user file in the database (Neon in production), next to the design data.

What is kept, keyed by "<area>/<path>":
  output/web_generated/<design id>/...   every drawing, 3D image, scene file and export of a design
  instance/uploads/vault/<user id>/...         Document Vault uploads
  instance/uploads/verification/<app id>/...   documents sent for professional verification
  instance/message_files/<chat id>/...         chat image attachments
Each row records the owner (users.id) and, for drawings, the project (projects.root_id), so a user's files can be
listed, exported or removed with the account.

The disk copy stays as a fast cache: reads use the disk first and fall back to the database (and re-create the
disk copy), so a fresh server (a new Hostinger machine, a redeploy) still serves every old file.
Writes go to the disk at once and to the database on a background thread, so a design is never slowed down by
the upload. Files larger than ARCHAI_FILE_DB_MAX_MB (default 25 MB) stay on disk only.
Turn the database copy off with ARCHAI_FILES_IN_DB=0 (e.g. on a very small database plan).
"""
from __future__ import annotations

import hashlib
import mimetypes
import os
import queue
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import db as _db
from .db import connect

_SCHEMA = ("CREATE TABLE IF NOT EXISTS file_blobs (path TEXT PRIMARY KEY, owner_id INTEGER, root_id TEXT, "
           "kind TEXT NOT NULL DEFAULT '', mime TEXT NOT NULL DEFAULT '', size INTEGER NOT NULL DEFAULT 0, "
           "sha256 TEXT NOT NULL DEFAULT '', data BLOB, created_at REAL NOT NULL DEFAULT 0, "
           "updated_at REAL NOT NULL DEFAULT 0)")
_INDEX = "CREATE INDEX IF NOT EXISTS file_blobs_owner ON file_blobs (owner_id)"
_READY: set = set()
_SAVED: set = set()             # keys known to be in the database (this process)
_LOCK = threading.Lock()
_Q: "queue.Queue[Tuple[str, bytes, Dict[str, Any]]]" = queue.Queue(maxsize=2000)
_WORKER: Optional[threading.Thread] = None


def enabled() -> bool:
    return os.environ.get("ARCHAI_FILES_IN_DB", "1").strip().lower() not in ("0", "false", "no", "off")


def drawings_enabled() -> bool:
    """Drawings can always be re-made from the design data, so they may be left out of the database
    (ARCHAI_DRAWINGS_IN_DB=0) while uploads stay in it."""
    return enabled() and os.environ.get("ARCHAI_DRAWINGS_IN_DB", "1").strip().lower() not in ("0", "false", "no", "off")


def cap_bytes() -> int:
    """Stored files stop growing past this (default 600 MB): Neon's Free plan holds 1 GB per project and refuses
    every write (sign-ups too) once it is full, so files must never fill it."""
    try:
        return int(float(os.environ.get("ARCHAI_FILE_DB_CAP_MB", "600")) * 1024 * 1024)
    except ValueError:
        return 600 * 1024 * 1024


_USAGE = {"bytes": 0, "at": 0.0}


def _over_cap(extra: int) -> bool:
    now = time.time()
    if now - _USAGE["at"] > 600:              # refresh the total every 10 minutes
        try:
            _USAGE["bytes"] = int(usage()["bytes"])
        except Exception:
            pass
        _USAGE["at"] = now
    return _USAGE["bytes"] + extra > cap_bytes()


def max_bytes() -> int:
    try:
        return int(float(os.environ.get("ARCHAI_FILE_DB_MAX_MB", "25")) * 1024 * 1024)
    except ValueError:
        return 25 * 1024 * 1024


def output_dir() -> Path:
    return Path(os.environ.get("ARCHAI_OUTPUT_DIR") or (_db.ROOT_DIR / "output"))


def _table(c: Any) -> None:
    key = _db.backend() + ":" + (_db.database_url() or str(_db.db_path()))
    if key in _READY:
        return
    sql = _SCHEMA
    if _db.backend() == "postgres":
        sql = sql.replace(" REAL ", " DOUBLE PRECISION ").replace(" BLOB", " BYTEA")
    c.execute(sql)
    c.execute(_INDEX)
    if _db.backend() == "postgres":
        c.execute("ALTER TABLE file_blobs ENABLE ROW LEVEL SECURITY")
    _READY.add(key)


def key_for(path: Path) -> Optional[str]:
    """'output/...' or 'instance/...' for a file under those folders, else None."""
    p = Path(path).resolve()
    for area, base in (("output", output_dir()), ("instance", _db.instance_dir())):
        try:
            rel = p.relative_to(Path(base).resolve())
        except ValueError:
            continue
        rel_s = rel.as_posix()
        if rel_s and ".." not in rel_s.split("/"):
            return f"{area}/{rel_s}"
    return None


def path_for(key: str) -> Optional[Path]:
    area, _, rel = key.partition("/")
    if not rel or ".." in rel.split("/"):
        return None
    base = output_dir() if area == "output" else _db.instance_dir() if area == "instance" else None
    return (Path(base) / rel) if base else None


# ------------------------------------------------------------------------------------------------- database
def save(key: str, data: bytes, owner_id: Optional[int] = None, root_id: Optional[str] = None, kind: str = "",
         mime: str = "") -> bool:
    """Insert or replace one file. False when it is too big or storing is off."""
    if not enabled() or data is None or len(data) > max_bytes():
        return False
    if kind in ("drawing", "work") and not drawings_enabled():
        return False
    if _over_cap(len(data)):
        print(f"[file store] database file cap reached ({cap_bytes() // (1024 * 1024)} MB): {key} stays on disk")
        return False
    now = time.time()
    mime = mime or (mimetypes.guess_type(key)[0] or "application/octet-stream")
    digest = hashlib.sha256(data).hexdigest()
    with connect() as c:
        _table(c)
        c.execute("INSERT INTO file_blobs (path, owner_id, root_id, kind, mime, size, sha256, data, created_at, "
                  "updated_at) VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET "
                  "owner_id=COALESCE(excluded.owner_id, file_blobs.owner_id), "
                  "root_id=COALESCE(excluded.root_id, file_blobs.root_id), "
                  "kind=CASE WHEN excluded.kind <> '' THEN excluded.kind ELSE file_blobs.kind END, mime=excluded.mime, "
                  "size=excluded.size, sha256=excluded.sha256, data=excluded.data, updated_at=excluded.updated_at",
                  (key, owner_id, root_id, kind, mime, len(data), digest, data, now, now))
    with _LOCK:
        _SAVED.add(key)
    _USAGE["bytes"] += len(data)
    return True


def load(key: str) -> Optional[Tuple[bytes, str]]:
    if not enabled():
        return None
    with connect() as c:
        _table(c)
        row = c.execute("SELECT data, mime FROM file_blobs WHERE path=?", (key,)).fetchone()
    if not row or row["data"] is None:
        return None
    return bytes(row["data"]), row["mime"] or "application/octet-stream"


def exists(key: str) -> bool:
    with _LOCK:
        if key in _SAVED:
            return True
    with connect() as c:
        _table(c)
        hit = c.execute("SELECT 1 AS x FROM file_blobs WHERE path=?", (key,)).fetchone() is not None
    if hit:
        with _LOCK:
            _SAVED.add(key)
    return hit


def list_for_owner(owner_id: int) -> List[Dict[str, Any]]:
    with connect() as c:
        _table(c)
        rows = c.execute("SELECT path, root_id, kind, mime, size, updated_at FROM file_blobs WHERE owner_id=? "
                         "ORDER BY path", (int(owner_id),)).fetchall()
    return [dict(r) for r in rows]


def usage() -> Dict[str, Any]:
    """Files and bytes kept, by kind (admin system status)."""
    with connect() as c:
        _table(c)
        rows = c.execute("SELECT kind, COUNT(*) AS n, COALESCE(SUM(size), 0) AS bytes FROM file_blobs GROUP BY kind")\
            .fetchall()
    kinds = {r["kind"] or "other": {"files": int(r["n"]), "bytes": int(r["bytes"])} for r in rows}
    return {"kinds": kinds, "files": sum(k["files"] for k in kinds.values()),
            "bytes": sum(k["bytes"] for k in kinds.values())}


# ------------------------------------------------------------------------------------------ write / read through
def _worker() -> None:
    while True:
        key, data, meta = _Q.get()
        try:
            save(key, data, **meta)
        except Exception as e:          # the disk copy is still there; the next serve or sync tries again
            print(f"[file store] {key} not saved to the database: {type(e).__name__}: {str(e)[:120]}")
        finally:
            _Q.task_done()


def _queue(key: str, data: bytes, meta: Dict[str, Any]) -> None:
    global _WORKER
    if not enabled() or len(data) > max_bytes():
        return
    if os.environ.get("ARCHAI_FILE_STORE_SYNC") == "1":      # tests: no thread
        save(key, data, **meta)
        return
    with _LOCK:
        if _WORKER is None or not _WORKER.is_alive():
            _WORKER = threading.Thread(target=_worker, name="file-store", daemon=True)
            _WORKER.start()
    try:
        _Q.put_nowait((key, data, meta))
    except queue.Full:
        print(f"[file store] queue full, {key} stays on disk for now")


def write_through(path: Path, data: bytes, owner_id: Optional[int] = None, root_id: Optional[str] = None,
                  kind: str = "", mime: str = "") -> None:
    """Write the disk copy now and the database copy in the background."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    key = key_for(path)
    if key:
        _queue(key, data, {"owner_id": owner_id, "root_id": root_id, "kind": kind, "mime": mime})


def read_through(path: Path) -> Optional[bytes]:
    """The disk copy, else the database copy (written back to disk). None when neither exists."""
    path = Path(path)
    if path.is_file():
        return path.read_bytes()
    key = key_for(path)
    if not key:
        return None
    try:
        got = load(key)
    except Exception as e:
        print(f"[file store] read {key}: {type(e).__name__}")
        return None
    if got is None:
        return None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(got[0])
    except OSError:
        pass
    return got[0]


def remember_served(path: Path, data: bytes, owner_id: Optional[int] = None, root_id: Optional[str] = None,
                    kind: str = "drawing") -> None:
    """A drawing just served from disk: copy it to the database once if it is not there yet (on-demand sheets,
    exports and fronts made after the design was saved)."""
    key = key_for(Path(path))
    if not key or not enabled():
        return
    with _LOCK:
        if key in _SAVED:
            return
        _SAVED.add(key)          # one attempt per process; sync_design_folder repairs misses
    _queue(key, data, {"owner_id": owner_id, "root_id": root_id, "kind": kind, "mime": ""})


def sync_design_folder(design_id: str, owner_id: Optional[int] = None, root_id: Optional[str] = None) -> int:
    """Queue every file of output/web_generated/<design id>/ for the database. Returns files queued."""
    safe = "".join(ch for ch in str(design_id) if ch.isalnum() or ch in "_-")
    folder = output_dir() / "web_generated" / safe
    if not safe or not folder.is_dir():
        return 0
    n = 0
    for f in sorted(folder.rglob("*")):
        if f.is_file() and f.stat().st_size <= max_bytes():
            kind = "work" if f.name.startswith(("layout_", "pending_", "front_spec")) else "drawing"
            _queue(key_for(f) or "", f.read_bytes(), {"owner_id": owner_id, "root_id": root_id, "kind": kind,
                                                     "mime": ""})
            n += 1
    return n


def backfill(owner_for_design=None, limit: int = 0) -> Dict[str, int]:
    """One-time copy of everything already on disk (python tools/backfill_files.py)."""
    done = skipped = 0
    roots: Iterable[Path] = [output_dir() / "web_generated", _db.instance_dir() / "uploads",
                             _db.instance_dir() / "message_files"]
    for base in roots:
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*")):
            if not f.is_file() or f.suffix in (".db", ".sqlite", ".sqlite3", ".lock") or "designs" in f.parts:
                continue
            key = key_for(f)
            if not key or exists(key):
                skipped += 1
                continue
            owner = root = None
            parts = key.split("/")
            if parts[:2] == ["output", "web_generated"] and len(parts) > 2 and owner_for_design:
                owner, root = owner_for_design(parts[2])
            elif parts[:3] == ["instance", "uploads", "vault"] and len(parts) > 3 and parts[3].isdigit():
                owner = int(parts[3])
            kind = ("vault" if "vault" in parts else "verification_doc" if "verification" in parts
                    else "message" if "message_files" in parts else parts[1]) if parts[0] == "instance" else "drawing"
            if save(key, f.read_bytes(), owner, root, kind):
                done += 1
            else:
                skipped += 1
            if limit and done >= limit:
                return {"saved": done, "skipped": skipped}
    return {"saved": done, "skipped": skipped}


def wait_idle(timeout: float = 30.0) -> None:
    """Tests / shutdown: wait for queued uploads."""
    end = time.time() + timeout
    while _Q.unfinished_tasks and time.time() < end:
        time.sleep(0.05)
