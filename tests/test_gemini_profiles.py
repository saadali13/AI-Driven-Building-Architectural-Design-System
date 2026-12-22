import os
import pytest
from unittest.mock import MagicMock, patch
from generation.gemini_config import (
    GeminiConfig,
    STANDARD_PROFILE,
    FREE_PROFILE,
    get_active_profile,
)
from generation.gemini_cad_engine import call_gemini_text


def test_standard_profile_matches_historical_constants(monkeypatch):
    monkeypatch.delenv("ARCHAI_GEMINI_PROFILE", raising=False)
    prof = get_active_profile()
    assert prof.name == "standard"
    assert prof.concept_count == 4
    assert prof.ground_candidates == 4
    assert prof.script_candidates_first == 3
    assert prof.script_candidates_repair == 2
    assert prof.stage_rounds == 3
    assert prof.max_script_rounds == 4
    assert prof.fresh_starts == 2
    assert prof.enable_architect_review is True
    assert prof.enable_thinking_fallback is True
    assert prof.script_models == ["gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.1-flash-lite"]
    assert prof.stop_on_429 is False
    assert prof.timeout_seconds == 90


def test_free_profile_values(monkeypatch):
    monkeypatch.setenv("ARCHAI_GEMINI_PROFILE", "free")
    prof = get_active_profile()
    assert prof.name == "free"
    assert prof.concept_count == 1
    assert prof.ground_candidates == 1
    assert prof.script_candidates_first == 1
    assert prof.script_candidates_repair == 1
    assert prof.stage_rounds == 2
    assert prof.max_script_rounds == 2
    assert prof.fresh_starts == 0
    assert prof.enable_architect_review is False
    assert prof.enable_thinking_fallback is False
    assert prof.script_models == ["gemini-3.6-flash", "gemini-3.1-flash-lite"]
    assert prof.stop_on_429 is True
    assert prof.timeout_seconds == 90


def test_free_profile_429_moves_to_lite_and_persists_without_retrying_36(monkeypatch):
    """Task I5: On 429 from 3.6-flash, move to lite for the rest of generation without retrying 3.6."""
    from generation.gemini_cad_engine import reset_exhausted_script_models, get_exhausted_script_models
    reset_exhausted_script_models()
    monkeypatch.setenv("ARCHAI_GEMINI_PROFILE", "free")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyFakeKeyForMockTesting12345")

    called_models = []

    def mock_generate_content(model, contents, config):
        called_models.append(model)
        if model == "gemini-3.6-flash":
            raise RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded for gemini-3.6-flash")
        elif model == "gemini-3.1-flash-lite":
            mock_resp = MagicMock()
            mock_resp.text = "LEVEL 0:\n15 | PORCH | open\n"
            return mock_resp
        raise RuntimeError(f"Unexpected model {model}")

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = mock_generate_content

    with patch("google.genai.Client", return_value=mock_client):
        # Call 1: 3.6-flash hits 429, falls back to lite
        text1, model1 = call_gemini_text("Write LEVEL 0", api_key="AIzaSyFakeKeyForMockTesting12345")
        assert model1 == "gemini-3.1-flash-lite"
        assert "gemini-3.6-flash" in get_exhausted_script_models()

        # Call 2: Next call uses lite directly (no retries of 3.6)
        text2, model2 = call_gemini_text("Write LEVEL 1", api_key="AIzaSyFakeKeyForMockTesting12345")
        assert model2 == "gemini-3.1-flash-lite"

    assert called_models == ["gemini-3.6-flash", "gemini-3.1-flash-lite", "gemini-3.1-flash-lite"]


def test_free_profile_429_stops_when_all_models_exhausted(monkeypatch):
    from generation.gemini_cad_engine import reset_exhausted_script_models
    reset_exhausted_script_models()
    monkeypatch.setenv("ARCHAI_GEMINI_PROFILE", "free")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyFakeKeyForMockTesting12345")

    call_count = 0

    def mock_generate_content(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        raise RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded for quota metric, retry after 23:59:59 UTC")

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = mock_generate_content

    with patch("google.genai.Client", return_value=mock_client):
        with pytest.raises(Exception) as exc_info:
            call_gemini_text("Write LEVEL 0", api_key="AIzaSyFakeKeyForMockTesting12345")

        # In free mode with 2 models (3.6 and lite), when both return 429, exactly 2 calls are made
        assert call_count == 2
        err_msg = str(exc_info.value)
        assert "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg
        assert "retry after" in err_msg.lower()

