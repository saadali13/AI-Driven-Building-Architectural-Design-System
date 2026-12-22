"""
Unit tests for Gemini fallback cascade and error reporting with mocked client.
"""

import pytest
from unittest.mock import MagicMock, patch
from generation.gemini_config import GeminiConfig, mask_secret
from generation.gemini_cad_engine import (
    call_gemini_text,
    call_gemini_json,
    format_model_failure,
)


def test_mask_secret():
    """Verify that mask_secret shows at most the first 4 characters and masks the rest."""
    assert mask_secret("") == "[NOT SET]"
    assert mask_secret(None) == "[NOT SET]"
    assert mask_secret("AQ") == "****"
    assert mask_secret("FAKE") == "****"
    key = "FAKE_KEY_FOR_UNIT_TEST_0001"
    masked = mask_secret(key)
    assert masked.startswith("FAKE...")
    assert key not in masked
    assert len(masked) < len(key)


def test_format_model_failure_redacts_key():
    """Verify format_model_failure redacts API key and captures HTTP status code."""
    fake_key = "FAKE_KEY_FOR_UNIT_TEST_0002"
    raw_error = Exception(f"403 Forbidden. Key {fake_key} not allowed by policy")
    formatted = format_model_failure("gemini-3.6-flash", raw_error, fake_key)
    assert "403" in formatted
    assert fake_key not in formatted
    assert "gemini-3.6-flash" in formatted


@patch("generation.gemini_cad_engine.genai.Client")
@patch("generation.gemini_cad_engine.get_script_models", return_value=["model-fail-404", "model-fail-429", "model-success"])
def test_call_gemini_text_fallback_success(mock_get_models, mock_client_cls):
    """Verify that call_gemini_text cascades through failing models and returns the first success."""
    fake_client = MagicMock()
    mock_client_cls.return_value = fake_client

    def side_effect(model, contents, config):
        if model == "model-fail-404":
            raise Exception("404 Not Found: model is no longer available")
        elif model == "model-fail-429":
            raise Exception("429 Resource Exhausted: Quota exceeded")
        elif model == "model-success":
            mock_resp = MagicMock()
            mock_resp.text = "LEVEL ground:\n15 | PORCH | open\n"
            return mock_resp
        raise Exception("Unknown model")

    fake_client.models.generate_content.side_effect = side_effect

    text, model_used = call_gemini_text("design prompt", api_key="test_api_key_12345")
    assert model_used == "model-success"
    assert "LEVEL ground:" in text


@patch("generation.gemini_cad_engine.genai.Client")
@patch("generation.gemini_cad_engine.get_script_models", return_value=["model-fail-403", "model-fail-500"])
def test_call_gemini_text_all_fail_lists_reasons(mock_get_models, mock_client_cls):
    """Verify that when all models fail, RuntimeError contains the exact breakdown of model errors."""
    fake_client = MagicMock()
    mock_client_cls.return_value = fake_client
    test_key = "FAKE_KEY_FOR_UNIT_TEST_0003"

    def side_effect(model, contents, config):
        if model == "model-fail-403":
            raise Exception(f"403 Forbidden with {test_key}: not allowed by policy")
        elif model == "model-fail-500":
            raise Exception("500 Internal Server Error: backend failure")
        raise Exception("Unknown")

    fake_client.models.generate_content.side_effect = side_effect

    with pytest.raises(RuntimeError) as exc_info:
        call_gemini_text("design prompt", api_key=test_key)

    err_msg = str(exc_info.value)
    assert test_key not in err_msg
    assert "model-fail-403" in err_msg
    assert "403" in err_msg
    assert "model-fail-500" in err_msg
    assert "500" in err_msg
