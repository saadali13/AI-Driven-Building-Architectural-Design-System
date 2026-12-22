"""Pytest fixtures for test isolation and output protection.

Ensures that tests NEVER write to output/ or output/logs/, strictly using pytest tmp_path.
Implements session-level snapshot and verification (Task 0.2b).
"""
import os
import sys
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# the suites use example.com accounts as stand-ins for real users; hiding of test accounts has its own test
os.environ.setdefault("ARCHAI_HIDE_TEST_ACCOUNTS", "0")
# older suites sign admins in with a password only; tests/test_security_web1.py turns admin 2FA on for its server
os.environ.setdefault("ARCHAI_ADMIN_2FA", "0")
# the plan / payment suites test the paid plans; the live site runs with billing off (tests/test_billing_off.py)
os.environ.setdefault("ARCHAI_BILLING_ENABLED", "1")
OUTPUT_WEB = PROJECT_ROOT / "output" / "web_generated"
OUTPUT_LOGS = PROJECT_ROOT / "output" / "logs"

_INITIAL_WEB_FILES = set()
_INITIAL_LOGS_STATE = {}


def _snapshot_output_state():
    web_files = set(os.listdir(OUTPUT_WEB)) if OUTPUT_WEB.exists() else set()
    logs_state = {}
    if OUTPUT_LOGS.exists():
        for p in OUTPUT_LOGS.glob("*.jsonl"):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    logs_state[p.name] = sum(1 for _ in f)
            except Exception:
                pass
    return web_files, logs_state


def pytest_sessionstart(session):
    global _INITIAL_WEB_FILES, _INITIAL_LOGS_STATE
    session_tmp = session.config._tmp_path_factory.mktemp("session_sandbox")
    os.environ.setdefault("ARCHAI_OUTPUT_DIR", str(session_tmp / "web_generated"))
    os.environ.setdefault("ARCHAI_LOGS_DIR", str(session_tmp / "logs"))
    os.environ.setdefault("ARCHAI_CONCEPT_HISTORY_FILE", str(session_tmp / "concepts.json"))
    _INITIAL_WEB_FILES, _INITIAL_LOGS_STATE = _snapshot_output_state()


def pytest_sessionfinish(session, exitstatus):
    current_web_files, current_logs_state = _snapshot_output_state()
    leaked_web = current_web_files - _INITIAL_WEB_FILES
    log_leaks = {}
    for fname, count in current_logs_state.items():
        init_count = _INITIAL_LOGS_STATE.get(fname, 0)
        if count > init_count:
            log_leaks[fname] = count - init_count
    for fname in set(current_logs_state.keys()) - set(_INITIAL_LOGS_STATE.keys()):
        log_leaks[fname] = current_logs_state[fname]

    if leaked_web or log_leaks:
        msg = "TEST ISOLATION VIOLATION: Real output/ directory was modified during test run!\n"
        if leaked_web:
            msg += f"  New web_generated folders: {leaked_web}\n"
        if log_leaks:
            msg += f"  Appended log lines: {log_leaks}\n"
        pytest.fail(msg, pytrace=False)


@pytest.fixture(autouse=True)
def isolate_test_outputs(tmp_path, monkeypatch):
    """Redirects all output and log directories to a temporary test directory."""
    test_out = str(tmp_path / "web_generated")
    test_logs = str(tmp_path / "logs")
    os.makedirs(test_out, exist_ok=True)
    os.makedirs(test_logs, exist_ok=True)

    monkeypatch.setenv("ARCHAI_OUTPUT_DIR", test_out)
    monkeypatch.setenv("ARCHAI_LOGS_DIR", test_logs)
    monkeypatch.setenv("ARCHAI_CONCEPT_HISTORY_FILE", str(tmp_path / "test_concepts.json"))
