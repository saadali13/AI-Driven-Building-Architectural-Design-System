import importlib
import os
import pytest
from unittest.mock import patch, MagicMock


def test_import_all_generation_and_api_server():
    """Recursively import every module under generation/ and api_server, asserting no ImportError/AttributeError."""
    # 1. api_server
    try:
        importlib.import_module("api_server")
    except Exception as e:
        pytest.fail(f"Failed to import api_server: {e}")

    # 2. generation modules recursively
    gen_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "generation")
    for root, dirs, files in os.walk(gen_dir):
        for f in files:
            if f.endswith(".py") and not f.startswith("__"):
                rel_path = os.path.relpath(os.path.join(root, f), os.path.dirname(gen_dir))
                mod_name = os.path.splitext(rel_path)[0].replace(os.sep, ".")
                try:
                    importlib.import_module(mod_name)
                except Exception as e:
                    pytest.fail(f"Failed to import {mod_name}: {e}")


@pytest.mark.parametrize("profile_name", ["standard", "free"])
def test_read_brief_prompt_reading_smoke(profile_name, monkeypatch):
    """
    Call the real prompt-reading code path used by the 'Read prompt' step:
    Function: read_brief in generation/gemini_cad_engine.py:328
    Endpoint: POST /api/brief/read in api_server.py:1767-1780
    Assert it returns without an import error under both standard and free profiles.
    """
    monkeypatch.setenv("ARCHAI_GEMINI_PROFILE", profile_name)

    # Stub google genai Client to avoid live Gemini calls
    with patch("google.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_resp = MagicMock()
        mock_resp.text = '{"bedrooms": 3, "bathrooms": 3, "style": "Modern"}'
        mock_client.models.generate_content.return_value = mock_resp

        # Import and invoke read_brief
        from generation.gemini_cad_engine import read_brief
        res = read_brief("5 Marla Modern house 25x45 with 3 bedrooms and 3 bathrooms", api_key="dummy_test_key_12345")
        assert isinstance(res, dict)
