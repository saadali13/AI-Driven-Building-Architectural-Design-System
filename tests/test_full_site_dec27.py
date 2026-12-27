"""Faults found when every page and button was tried in every role on 27 Dec 2026."""
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("ARCHAI_LLM_OFF", "1")


def test_admin_connection_test_answers_without_a_key(monkeypatch):
    """The "Test connection" button crashed: a name was used that was never imported."""
    from store import admin_api_b2 as b2
    monkeypatch.setattr(b2, "TEST_CALL", None)
    monkeypatch.setattr(b2, "_test_call", lambda *a: {"ok": False, "error": "No key configured"})
    monkeypatch.setattr(b2.A, "_need", lambda *a: "super_admin")
    monkeypatch.setattr(b2.A, "audit", lambda *a, **k: None)
    status, res, _ = b2.ai_test({"id": 1}, {}, {}, "127.0.0.1")
    assert status == 200 and res["ok"] is False


@pytest.mark.parametrize("ctx", [{"citations": []}, SimpleNamespace(citations=[]), None])
def test_a_drawing_never_says_it_is_verified(ctx):
    from generation.rules_applied import sources_line
    line = sources_line(ctx, "SBCA")
    assert "NOT AN APPROVAL" in line and "VERIFIED" not in line


def test_a_drawing_names_the_clauses_that_were_used():
    from generation.rag.hybrid_rag import get_bylaw_context
    from generation.rules_applied import sources_line
    line = sources_line(get_bylaw_context("35x65 house DHA Multan", plot_w=35, plot_l=65, floors=2, authority="DHA_MULTAN"), "DHA_MULTAN")
    assert "DHA Multan" in line and "Table 2" in line and "LDA" not in line


def test_no_code_uses_a_name_that_does_not_exist():
    """What broke the button above, for the whole server."""
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "ruff", "check", "--select", "F821", "api_server.py", "store", "generation"], capture_output=True, text=True)
    if "No module named ruff" in r.stderr:
        pytest.skip("ruff is not installed")
    assert r.returncode == 0, r.stdout[-600:]
