"""
Zero-overhead timing instrument for CAD generation pipeline stages.
Enabled only when ARCHAI_TIMING=1 is set in the environment or activate_timing() is called.
Writes one JSON line per stage into output/logs/timing_<project>.jsonl:
{
    "project_id": str,
    "stage": str,
    "wall_ms": float,
    "cpu_ms": float,
    "memory_mb": float,
    "detail": Any
}
"""

import os
import time
import json
from contextlib import contextmanager
from typing import Any, Dict, Optional

_TIMING_ENABLED = os.environ.get("ARCHAI_TIMING", "0") in ("1", "true", "True")
_ACTIVE_PROJECT_ID = "default"

# Metric counters for detailed stage diagnostics
METRICS = {
    "candidate_positions_tested": 0,
    "sqlite_loads_disk": 0,
    "sqlite_loads_memory": 0,
    "bm25_loads_disk": 0,
    "bm25_loads_memory": 0,
    "files_written": 0,
    "bytes_written": 0,
}

_HOOKS_INSTALLED = False
_ORIGINAL_SQLITE_CONNECT = None
_ORIGINAL_PLACER_OK = None
_ORIGINAL_BM25_LOAD = None


def is_timing_enabled() -> bool:
    return _TIMING_ENABLED


def activate_timing(enabled: bool = True, project_id: str = "default"):
    global _TIMING_ENABLED, _ACTIVE_PROJECT_ID
    _TIMING_ENABLED = enabled
    _ACTIVE_PROJECT_ID = project_id
    if enabled:
        install_hooks()
    else:
        uninstall_hooks()


def reset_metrics():
    for k in METRICS:
        METRICS[k] = 0


def get_metrics() -> Dict[str, Any]:
    return dict(METRICS)


def install_hooks():
    global _HOOKS_INSTALLED, _ORIGINAL_SQLITE_CONNECT, _ORIGINAL_PLACER_OK, _ORIGINAL_BM25_LOAD
    if _HOOKS_INSTALLED:
        return

    # 1. Hook sqlite3.connect
    try:
        import sqlite3
        _ORIGINAL_SQLITE_CONNECT = sqlite3.connect

        def hooked_sqlite_connect(*args, **kwargs):
            db_name = str(args[0]) if args else str(kwargs.get("database", ""))
            if db_name == ":memory:":
                METRICS["sqlite_loads_memory"] += 1
            else:
                METRICS["sqlite_loads_disk"] += 1
            return _ORIGINAL_SQLITE_CONNECT(*args, **kwargs)

        sqlite3.connect = hooked_sqlite_connect
    except Exception:
        pass

    # 2. Hook _Placer._ok in plan_geometry_engine
    try:
        import generation.plan_geometry_engine as pge
        _ORIGINAL_PLACER_OK = pge._Placer._ok

        def hooked_placer_ok(self, bb, tall=False, extra=None):
            METRICS["candidate_positions_tested"] += 1
            return _ORIGINAL_PLACER_OK(self, bb, tall=tall, extra=extra)

        pge._Placer._ok = hooked_placer_ok
    except Exception:
        pass

    # 3. Hook BM25 loader
    try:
        import generation.rag.bm25_retriever as bmr
        _ORIGINAL_BM25_LOAD = bmr._load_rag_database

        def hooked_bm25_load():
            if bmr._DOCS_CACHE is not None and bmr._BM25_POSTINGS is not None:
                METRICS["bm25_loads_memory"] += 1
            else:
                METRICS["bm25_loads_disk"] += 1
            return _ORIGINAL_BM25_LOAD()

        bmr._load_rag_database = hooked_bm25_load
    except Exception:
        pass

    _HOOKS_INSTALLED = True


def uninstall_hooks():
    global _HOOKS_INSTALLED, _ORIGINAL_SQLITE_CONNECT, _ORIGINAL_PLACER_OK, _ORIGINAL_BM25_LOAD
    if not _HOOKS_INSTALLED:
        return

    if _ORIGINAL_SQLITE_CONNECT is not None:
        import sqlite3
        sqlite3.connect = _ORIGINAL_SQLITE_CONNECT
        _ORIGINAL_SQLITE_CONNECT = None

    if _ORIGINAL_PLACER_OK is not None:
        import generation.plan_geometry_engine as pge
        pge._Placer._ok = _ORIGINAL_PLACER_OK
        _ORIGINAL_PLACER_OK = None

    if _ORIGINAL_BM25_LOAD is not None:
        import generation.rag.bm25_retriever as bmr
        bmr._load_rag_database = _ORIGINAL_BM25_LOAD
        _ORIGINAL_BM25_LOAD = None

    _HOOKS_INSTALLED = False


def record_timing(project_id: str, stage: str, wall_ms: float, cpu_ms: float, memory_mb: float, detail: Any = None):
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", "logs")
    os.makedirs(log_dir, exist_ok=True)
    safe_pid = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in project_id)
    log_file = os.path.join(log_dir, f"timing_{safe_pid}.jsonl")
    record = {
        "project_id": project_id,
        "stage": stage,
        "wall_ms": round(wall_ms, 2),
        "cpu_ms": round(cpu_ms, 2),
        "memory_mb": round(memory_mb, 2),
        "detail": detail
    }
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


@contextmanager
def time_stage(stage: str, project_id: Optional[str] = None, detail: Any = None):
    """
    Context manager for timing pipeline stages.
    When timing is disabled, overhead is a single boolean check.
    """
    if not _TIMING_ENABLED:
        yield
        return

    pid = project_id or _ACTIVE_PROJECT_ID
    start_wall = time.perf_counter()
    start_cpu = time.process_time()
    try:
        yield
    finally:
        end_wall = time.perf_counter()
        end_cpu = time.process_time()
        wall_ms = (end_wall - start_wall) * 1000.0
        cpu_ms = (end_cpu - start_cpu) * 1000.0
        try:
            import psutil
            mem_mb = psutil.Process().memory_info().rss / (1024.0 * 1024.0)
        except Exception:
            mem_mb = 0.0
        record_timing(pid, stage, wall_ms, cpu_ms, mem_mb, detail)


if _TIMING_ENABLED:
    install_hooks()
