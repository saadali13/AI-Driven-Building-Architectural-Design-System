"""
Gemini Call Telemetry Logger.
Records one JSON line per HTTP attempt to output/logs/gemini_calls_<project>.jsonl.
Strictly sanitized: Contains NO prompt text and NO API keys.
"""

import os
import re
import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

_ACTIVE_PROJECT_ID = "default"
_CALLS_MADE = 0
_CURRENT_CONTEXT: Dict[str, Any] = {}


def set_active_project(project_id: str):
    global _ACTIVE_PROJECT_ID, _CALLS_MADE
    _ACTIVE_PROJECT_ID = project_id
    _CALLS_MADE = 0


def set_call_context(purpose: str = "script", floor: Optional[int] = None, round_idx: Optional[int] = None, candidate_idx: Optional[int] = None, project_id: Optional[str] = None):
    global _CURRENT_CONTEXT
    _CURRENT_CONTEXT = {
        "purpose": purpose,
        "floor": floor,
        "round": round_idx,
        "candidate": candidate_idx,
        "project_id": project_id,
    }


def clear_call_context():
    global _CURRENT_CONTEXT
    _CURRENT_CONTEXT = {}


def get_call_context() -> Dict[str, Any]:
    return dict(_CURRENT_CONTEXT)


def get_calls_made() -> int:
    return _CALLS_MADE


def record_gemini_call(
    project_id: Optional[str] = None,
    purpose: str = "script",
    floor: Optional[int] = None,
    round_idx: Optional[int] = None,
    candidate_idx: Optional[int] = 0,
    model: str = "unknown",
    thinking_level: Optional[str] = None,
    start_time_iso: Optional[str] = None,
    latency_ms: float = 0.0,
    outcome: str = "ok",
    http_status: Optional[int] = 200,
    retry_after: Optional[str] = None,
    token_counts: Optional[Dict[str, int]] = None,
):
    global _CALLS_MADE
    _CALLS_MADE += 1

    pid = project_id or _ACTIVE_PROJECT_ID or "default"
    safe_pid = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in pid)
    log_dir = os.environ.get("ARCHAI_LOGS_DIR")
    if not log_dir:
        import sys
        if "PYTEST_CURRENT_TEST" in os.environ or "pytest" in sys.modules:
            raise RuntimeError("ARCHAI_LOGS_DIR must be set under pytest to prevent test pollution of output/logs/")
        log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"gemini_calls_{safe_pid}.jsonl")

    record = {
        "project_id": pid,
        "purpose": purpose,
        "floor": floor,
        "round": round_idx,
        "candidate": candidate_idx,
        "model": model,
        "thinking_level": thinking_level,
        "start_time": start_time_iso or datetime.now(timezone.utc).isoformat(),
        "latency_ms": round(latency_ms, 2),
        "outcome": outcome,
        "http_status": http_status,
        "retry_after": retry_after,
        "token_counts": token_counts,
    }

    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=str) + "\n")


def parse_token_counts(resp: Any) -> Optional[Dict[str, int]]:
    """Extracts token counts from Google GenAI response usage_metadata if present."""
    if not resp:
        return None
    meta = getattr(resp, "usage_metadata", None)
    if not meta or type(meta).__name__ == "MagicMock":
        return None
    try:
        p_tok = getattr(meta, "prompt_token_count", None)
        c_tok = getattr(meta, "candidates_token_count", None)
        t_tok = getattr(meta, "total_token_count", None)
        if isinstance(p_tok, (int, float)) or isinstance(c_tok, (int, float)):
            p_val = int(p_tok) if isinstance(p_tok, (int, float)) else 0
            c_val = int(c_tok) if isinstance(c_tok, (int, float)) else 0
            t_val = int(t_tok) if isinstance(t_tok, (int, float)) else (p_val + c_val)
            return {
                "prompt_tokens": p_val,
                "candidates_tokens": c_val,
                "total_tokens": t_val,
            }
    except Exception:
        pass
    return None


def classify_outcome_and_status(err: Exception) -> tuple[str, Optional[int], Optional[str]]:
    """Classifies an exception into outcome, http_status, and retry_after string."""
    err_s = str(err)
    raw = repr(err) + " " + err_s

    status = None
    m_stat = re.search(r"\b(400|401|403|404|429|500|502|503|504)\b", raw)
    if m_stat:
        status = int(m_stat.group(1))

    retry_after = None
    m_retry = re.search(r"retry after\s*([0-9a-zA-Z\s\.:]+)", err_s, re.I)
    if m_retry:
        retry_after = m_retry.group(1).strip()

    if status == 429 or "429" in err_s or "RESOURCE_EXHAUSTED" in err_s:
        return "429", 429, retry_after or "midnight UTC"
    if status == 403 or "403" in err_s or "PERMISSION_DENIED" in err_s:
        return "403", 403, None
    if "timeout" in err_s.lower() or "deadline" in err_s.lower():
        return "timeout", 408, None
    if "parse" in err_s.lower() or "syntax" in err_s.lower() or "without an archiscript" in err_s.lower():
        return "parse_error", 200, None

    return "other", status or 500, None
