"""Generation jobs that survive a server restart, run on a bounded worker pool and report their queue position."""
from __future__ import annotations

import datetime
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, Optional

from .db import connect

INTERRUPTED_MESSAGE = ("The design server restarted and this design was interrupted. "
                       "Please press Retry: your brief is kept.")
_FIELDS = ("status", "progress", "stage", "round", "gemini_call", "error")
_POOL_LOCK = threading.Lock()
_POOL: Optional[ThreadPoolExecutor] = None


def worker_count() -> int:
    try:
        return max(1, min(8, int(os.environ.get("ARCHAI_DESIGN_WORKERS", "2"))))
    except ValueError:
        return 2


def _pool() -> ThreadPoolExecutor:
    global _POOL
    with _POOL_LOCK:
        if _POOL is None:
            _POOL = ThreadPoolExecutor(max_workers=worker_count(), thread_name_prefix="design-worker")
        return _POOL


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _encode_result(result: Any) -> Optional[str]:
    if result is None:
        return None
    if isinstance(result, dict) and result.get("root_project_id") and result.get("version") and result.get("version_saved"):
        # a complete design is already kept as a version file: the job keeps only a reference
        return json.dumps({"_ref": {"root_id": result["root_project_id"], "version": int(result["version"])}})
    return json.dumps(result, default=lambda o: o.to_dict() if hasattr(o, "to_dict") else str(o))


def _decode_result(text: Optional[str]) -> Any:
    if not text:
        return None
    try:
        val = json.loads(text)
    except Exception:
        return None
    if isinstance(val, dict) and isinstance(val.get("_ref"), dict):
        from . import projects
        ref = val["_ref"]
        return projects.load_version_design(ref.get("root_id"), ref.get("version"))
    return val


def create(job_id: str, owner_id: Optional[int] = None, request: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    now = time.time()
    events = [{"timestamp": _now_iso(), "stage": "queued", "message": "Waiting for a free design worker"}]
    with connect() as con:
        con.execute("INSERT INTO jobs (job_id, owner_id, status, progress, stage, events, request, created_at, updated_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?)",
                    (job_id, owner_id, "queued", 2, "Waiting for a free design worker", json.dumps(events),
                     json.dumps(request or {}, default=str)[:20000], now, now))
    return get(job_id)


def update(job_id: str, event: Optional[Dict[str, Any]] = None, result: Any = None, **fields) -> None:
    sets, vals = [], []
    for k in _FIELDS:
        if k in fields:
            sets.append(f"{k}=?")
            vals.append(fields[k])
    if result is not None:
        sets.append("result=?")
        vals.append(_encode_result(result))
    sets.append("updated_at=?")
    vals.append(time.time())
    with connect() as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            if event is not None:
                row = con.execute("SELECT events FROM jobs WHERE job_id=?", (job_id,)).fetchone()
                evs = json.loads(row["events"]) if row else []
                ev = dict(event)
                ev.setdefault("timestamp", _now_iso())
                evs.append(ev)
                sets.append("events=?")
                vals.append(json.dumps(evs[-200:], default=str))
            con.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE job_id=?", (*vals, job_id))
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise


def queue_position(job_id: str) -> int:
    """How many queued jobs were submitted before this one (they start first)."""
    with connect() as con:
        row = con.execute("SELECT created_at, status FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        if not row or row["status"] != "queued":
            return 0
        return int(con.execute("SELECT COUNT(*) AS n FROM jobs WHERE status='queued' AND created_at < ?",
                               (row["created_at"],)).fetchone()["n"])


def get(job_id: str) -> Optional[Dict[str, Any]]:
    with connect() as con:
        row = con.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
    if not row:
        return None
    job = {k: row[k] for k in ("job_id", "owner_id", "status", "progress", "stage", "round", "gemini_call", "error",
                                "created_at", "updated_at")}
    job["events"] = json.loads(row["events"] or "[]")
    job["result"] = _decode_result(row["result"])
    if job["status"] == "queued":
        pos = queue_position(job_id)
        job["queue_position"] = pos
        job["stage"] = (f"Waiting in the design queue ({pos} ahead of you)" if pos
                        else "Waiting for a free design worker")
    return job


def recover_interrupted() -> int:
    """At server start: jobs that were queued or running when the server stopped are marked failed (retryable)."""
    with connect() as con:
        cur = con.execute("UPDATE jobs SET status='failed', error=?, stage='Interrupted by a server restart', "
                          "updated_at=? WHERE status IN ('queued','running')", (INTERRUPTED_MESSAGE, time.time()))
        return cur.rowcount or 0


def submit(job_id: str, work: Callable[[Callable[..., None]], Any]) -> None:
    """Runs work(progress_cb) on the worker pool. work returns the result dict or raises."""

    def _run():
        update(job_id, status="running", progress=5, stage="Starting the design",
               event={"stage": "init", "message": "Design worker started"})

        def _cb(stage_name, pct, msg, rnd=0, call_n=0):
            try:
                update(job_id, progress=int(pct), stage=str(msg), round=int(rnd or 0), gemini_call=int(call_n or 0),
                       event={"stage": stage_name, "message": msg, "round": rnd, "gemini_call": call_n})
            except Exception as e_cb:   # progress must never kill a design
                print(f"[jobs] progress not saved: {e_cb}")

        try:
            result = work(_cb)
            update(job_id, status="completed", progress=100, stage="Generation complete", result=result,
                   event={"stage": "done", "message": "Generation complete"})
        except Exception as e_job:
            import traceback
            traceback.print_exc()
            msg = str(e_job) or e_job.__class__.__name__
            update(job_id, status="failed", error=msg, stage="Generation failed",
                   event={"stage": "failed", "message": msg})

    _pool().submit(_run)
