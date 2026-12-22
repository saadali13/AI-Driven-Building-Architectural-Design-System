"""
Verification script for Gemini API key and configured models.
Uses google-genai SDK against the native Gemini endpoint.
Redacts the key in all outputs (showing at most the first 4 characters).
"""

import os
import sys

# Ensure root is in path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from google import genai
from google.genai import types
from generation.gemini_config import GeminiConfig, mask_secret, get_script_models, get_requirement_models


def redact_text(text: str, key: str) -> str:
    """Replaces full occurrences of the key in any error string with masked representation."""
    if not key or not text:
        return text
    masked = mask_secret(key)
    return text.replace(key, masked)


def main():
    key = GeminiConfig.get_api_key()
    masked_key = GeminiConfig.get_masked_api_key()
    print("=" * 60, flush=True)
    print("GEMINI API VERIFICATION", flush=True)
    print(f"API Key: {masked_key} (length: {len(key)})", flush=True)
    print("=" * 60, flush=True)

    if not key:
        print("[ERROR] No GEMINI_API_KEY found in .env or environment.", flush=True)
        sys.exit(1)

    script_models = get_script_models()
    req_models = get_requirement_models()
    all_configured = list(dict.fromkeys(script_models + req_models))
    print(f"Configured script models: {script_models}", flush=True)
    print(f"Configured requirement models: {req_models}", flush=True)
    print(f"Combined configured models to test: {all_configured}", flush=True)
    print("-" * 60, flush=True)

    client = genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=12000))

    # 1. List available models
    print("\n1. Querying client.models.list()...", flush=True)
    available_model_names = []
    try:
        for m in client.models.list():
            name = m.name or ""
            if name.startswith("models/"):
                name = name[len("models/"):]
            available_model_names.append(name)
        print(f"[OK] Successfully listed models. Total available: {len(available_model_names)}")
        print("\nConfigured model availability:", flush=True)
        for cm in all_configured:
            is_avail = cm in available_model_names
            status = "AVAILABLE" if is_avail else "NOT IN LIST"
            print(f"  - {cm}: {status}", flush=True)

        flash_models = [m for m in available_model_names if "flash" in m.lower() and "preview" not in m.lower()]
        print(f"\nAll current Flash models in project: {flash_models}", flush=True)
    except Exception as e:
        err_msg = redact_text(str(e), key)
        print(f"[ERROR] Failed to list models: {err_msg}", flush=True)
        print("  (models.list() may be restricted by policy; proceeding to test generate_content directly...)", flush=True)

    # 2. Test minimal generate_content call per configured model
    print("\n2. Testing minimal generate_content call per configured model...", flush=True)
    results = {}
    test_prompt = "Hello. Respond with: OK"

    for m in all_configured:
        print(f"\nTesting model: {m}...", flush=True)
        try:
            cfg = types.GenerateContentConfig(temperature=0.0, max_output_tokens=10)
            resp = client.models.generate_content(model=m, contents=test_prompt, config=cfg)
            resp_text = (resp.text or "").strip().replace("\n", " ")
            print(f"  [SUCCESS] Response: '{resp_text}'", flush=True)
            results[m] = {"status": "SUCCESS", "response": resp_text}
        except Exception as e:
            err_msg = redact_text(str(e), key)
            print(f"  [FAILED] Error: {err_msg}", flush=True)
            results[m] = {"status": "FAILED", "error": err_msg}

    print("\n" + "=" * 60, flush=True)
    print("SUMMARY", flush=True)
    for m, res in results.items():
        print(f"  {m}: {res['status']}", flush=True)
    print("=" * 60, flush=True)


if __name__ == "__main__":
    main()
