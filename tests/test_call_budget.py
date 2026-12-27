"""
Unit tests verifying static call budgets under standard and free profiles.
Fake Gemini client, zero network.
"""

import json
from collections import Counter
from unittest.mock import MagicMock, patch
import pytest

from generation.gemini_cad_engine import synthesize_design
from generation.gemini_config import get_active_profile


def _run_single_storey_failing_generation(profile_name: str, monkeypatch):
    monkeypatch.setenv("ARCHAI_GEMINI_PROFILE", profile_name)
    monkeypatch.setenv("ARCHAI_DESIGN_ENGINE", "gemini")
    prof = get_active_profile()
    assert prof.name == profile_name

    calls_by_purpose = Counter()
    call_seq = 0

    def mock_generate_content(model, contents, config):
        nonlocal call_seq
        call_seq += 1
        from generation.gemini_telemetry import get_call_context
        ctx_meta = get_call_context()
        purpose = ctx_meta.get("purpose") or "script"
        calls_by_purpose[purpose] += 1

        mock_resp = MagicMock()
        if purpose in ("extract", "concept"):
            mock_resp.text = json.dumps({
                "concepts": [
                    {"name": f"Unique Concept {call_seq}_{i}", "stair": "stair", "lounge": "lounge", "circulation": "circ", "bedrooms": "bed", "open_space": "ots"}
                    for i in range(1, 6)
                ]
            })
        elif purpose == "review":
            mock_resp.text = json.dumps({"score": 9, "concerns": [], "suggestions": []})
        else:
            # Script with LEVEL and | so call_gemini_text succeeds, but invalid geometry so evaluation has errors
            mock_resp.text = "PLOT 25 x 45\nSETBACKS front 5 rear 5\nLEVEL 0\n15 | UNKNOWN_SPACE | unknown\n"
        return mock_resp

    with patch("google.genai.Client") as mock_client_cls, \
         patch("generation.gemini_cad_engine.CONCEPT_HISTORY_FILE", "/nonexistent/test_concepts.json"):
        fake_client = MagicMock()
        mock_client_cls.return_value = fake_client
        fake_client.models.generate_content.side_effect = mock_generate_content

        try:
            synthesize_design(
                prompt="Single storey 5 Marla house 25x45 with 2 bedrooms and 2 bathrooms",
                plot_width=25.0,
                plot_length=45.0,
                floors=1,
                bedrooms=2,
                bathrooms=2,
                style="Modern Contemporary",
                api_key="mock_api_key_12345",
            )
        except Exception:
            pass

    return calls_by_purpose


def test_free_profile_1_storey_call_budget(monkeypatch):
    calls = _run_single_storey_failing_generation("free", monkeypatch)
    total_calls = sum(calls.values())

    print("\n[FREE PROFILE COUNTED CALLS]")
    for p, c in sorted(calls.items()):
        print(f"  {p}: {c}")
    print(f"  TOTAL: {total_calls}")

    # Free profile 1-storey formula: 1 extract + 1 concept + 1 round1 script + 1 round2 repair = 4 calls max
    assert total_calls <= 4
    assert calls.get("review", 0) == 0  # review is disabled in free profile
    assert calls["extract"] >= 1
    assert calls["concept"] == 1
    assert calls["script"] == 1
    assert calls["repair"] == 1


def test_standard_profile_1_storey_call_budget(monkeypatch):
    calls = _run_single_storey_failing_generation("standard", monkeypatch)
    total_calls = sum(calls.values())

    print("\n[STANDARD PROFILE COUNTED CALLS]")
    for p, c in sorted(calls.items()):
        print(f"  {p}: {c}")
    print(f"  TOTAL: {total_calls}")

    # In standard mode:
    # concept proposal runs, round 1 has 3 candidates, repair round runs with 2 candidates,
    # and exits early on non-improvement (Task A5)
    assert calls["concept"] >= 1
    assert calls["script"] >= 3
    assert calls["repair"] >= 2
    assert calls["review"] <= 1          # a design that never passes is not sent for review
    assert total_calls >= 7


def test_telemetry_logs_real_project_id(monkeypatch):
    """Task 0.6: Telemetry rows use real project IDs, never falling back to 'default'."""
    import os
    from pathlib import Path
    calls = _run_single_storey_failing_generation("free", monkeypatch)
    log_dir = Path(os.environ["ARCHAI_LOGS_DIR"])
    log_files = list(log_dir.glob("gemini_calls_*.jsonl"))
    assert len(log_files) > 0, "Telemetry log file must be written"

    # Must NOT be default
    for lf in log_files:
        assert "default" not in lf.name, f"Log file should not be named 'default': {lf.name}"
        with open(lf, "r", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                pid = rec.get("project_id")
                assert pid is not None and pid != "default", f"Row logged with project_id 'default': {rec}"
                assert pid.startswith("archi_"), f"Row logged without proper prefix: {pid}"

