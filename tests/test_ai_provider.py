"""AI provider switch (Gemini / Claude). No live API calls: urlopen is replaced and the request is inspected."""
import base64
import io
import json

import pytest

from generation import ai_provider as AP


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    bases = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY")
    keys = list(bases) + [f"{b}_{i}" for b in bases for i in range(1, 10)] + [
        "ARCHAI_AI_PROVIDER", "ARCHAI_AI_KEYS", "ANTHROPIC_STRONG_MODEL", "ANTHROPIC_FAST_MODEL"
    ]
    for k in keys:
        monkeypatch.delenv(k, raising=False)


G = "AIza" + "x" * 35
C = "sk-ant-api03-" + "y" * 40


def test_active_key_by_provider(monkeypatch):
    assert AP.active_key() == "" and AP.active_name() == "none"
    monkeypatch.setenv("ANTHROPIC_API_KEY", C)
    assert AP.active_key() == C and AP.active_name() == "claude"            # auto: only Claude set
    monkeypatch.setenv("GEMINI_API_KEY", G)
    assert AP.active_key() == G                                              # auto prefers Gemini
    monkeypatch.setenv("ARCHAI_AI_PROVIDER", "claude")
    assert AP.active_key() == C
    monkeypatch.setenv("ARCHAI_AI_PROVIDER", "gemini")
    assert AP.active_key() == G
    monkeypatch.setenv("ARCHAI_AI_PROVIDER", "nonsense")
    assert AP.provider() == "auto"


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _capture(monkeypatch, reply_text, stop="end_turn"):
    seen = {}

    def fake_urlopen(req, timeout=None):
        seen["url"] = req.full_url
        seen["headers"] = {k.lower(): v for k, v in req.header_items()}
        seen["body"] = json.loads(req.data.decode())
        seen["timeout"] = timeout
        return _Resp(json.dumps({"content": [{"type": "text", "text": reply_text}], "stop_reason": stop,
                                 "usage": {"input_tokens": 10, "output_tokens": 5}}).encode())
    monkeypatch.setattr(AP.urllib.request, "urlopen", fake_urlopen)
    return seen


def test_claude_request_shape_json_and_model_mapping(monkeypatch):
    seen = _capture(monkeypatch, '```json\n{"ok": true}\n```')
    from google.genai import types
    client = AP.ClaudeClient(C, types.HttpOptions(api_version="v1beta", timeout=60000))
    cfg = types.GenerateContentConfig(response_mime_type="application/json", temperature=1.7, max_output_tokens=2048)
    r = client.models.generate_content(model="gemini-3.1-flash-lite", contents="Read this brief", config=cfg)
    assert json.loads(r.text) == {"ok": True}                                 # code fences removed
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["headers"]["x-api-key"] == C and seen["headers"]["anthropic-version"] == "2023-06-01"
    b = seen["body"]
    assert b["model"] == AP.DEFAULT_FAST and b["max_tokens"] == 2048 and b["temperature"] == 1.0   # clamped
    assert "valid JSON" in b["system"] and b["messages"][0]["content"][0] == {"type": "text", "text": "Read this brief"}
    assert seen["timeout"] == 60.0
    client.models.generate_content(model="gemini-3.6-flash", contents="design", config=None)
    assert seen["body"]["model"] == AP.DEFAULT_STRONG and "system" not in seen["body"]


def test_image_and_pdf_parts(monkeypatch):
    seen = _capture(monkeypatch, "{}")
    from google.genai import types
    png = b"\x89PNG\r\n\x1a\nxx"
    client = AP.ClaudeClient(C)
    client.models.generate_content(model="m", contents=[types.Part.from_bytes(data=png, mime_type="image/png"),
                                                        types.Part.from_bytes(data=b"%PDF-1.4", mime_type="application/pdf"),
                                                        "What is the plot size?"])
    c = seen["body"]["messages"][0]["content"]
    assert c[0] == {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                "data": base64.b64encode(png).decode()}}
    assert c[1]["type"] == "document" and c[2]["text"] == "What is the plot size?"


def test_errors_do_not_leak_the_key(monkeypatch):
    def boom(req, timeout=None):
        raise AP.urllib.error.HTTPError(req.full_url, 401, "x", {}, io.BytesIO(json.dumps(
            {"error": {"message": f"invalid x-api-key {C}"}}).encode()))
    monkeypatch.setattr(AP.urllib.request, "urlopen", boom)
    with pytest.raises(RuntimeError) as e:
        AP.ClaudeClient(C).models.generate_content(model="m", contents="hi")
    assert "401" in str(e.value) and C not in str(e.value)


def test_cut_off_json_is_an_error(monkeypatch):
    _capture(monkeypatch, '{"rooms": [', stop="max_tokens")
    from google.genai import types
    with pytest.raises(RuntimeError):
        AP.ClaudeClient(C).models.generate_content(model="m", contents="x",
                                                   config=types.GenerateContentConfig(response_mime_type="application/json"))


def test_router_sends_claude_keys_to_claude(monkeypatch):
    from google import genai
    real = genai.Client
    try:
        assert AP.install()
        assert isinstance(genai.Client(api_key=C), AP.ClaudeClient)
        assert not isinstance(genai.Client(api_key=G), AP.ClaudeClient)
        assert AP.install()                                                   # idempotent
    finally:
        genai.Client = real


def test_gemini_config_uses_the_active_key(monkeypatch):
    from generation import gemini_config
    monkeypatch.setattr(gemini_config, "_load_env_file", lambda force=False: None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", C)
    monkeypatch.setenv("ARCHAI_AI_PROVIDER", "claude")
    assert gemini_config.GeminiConfig.get_api_key() == C


def test_admin_switch_and_key(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts, admin_api_b2 as B
    admin = accounts.create_admin("root@example.pk", "Passw0rd!long", "Root") if hasattr(accounts, "create_admin") else None
    if admin is None:
        pytest.skip("create_admin not available")
    admin = accounts.user_for_token(accounts.login("root@example.pk", "Passw0rd!long")["token"])
    written = {}
    monkeypatch.setattr(B, "_persist_key", lambda key, var="GEMINI_API_KEY": written.update({var: key}))
    monkeypatch.setattr(B, "TEST_CALL", lambda: {"ok": True})
    R = {"reason": "switching the AI provider for testing"}
    with pytest.raises(Exception):                                           # no Claude key yet -> refused
        B.ai_settings(admin, {}, dict(R, ai_provider="claude"), "127.0.0.1")
    st, body, _ = B.ai_key(admin, {}, dict(R, key=C), "127.0.0.1")
    assert st == 200 and written == {"ANTHROPIC_API_KEY": C}
    st, body, _ = B.ai_settings(admin, {}, dict(R, ai_provider="claude"), "127.0.0.1")
    assert st == 200 and body["applied"]["ai_provider"] == "claude"
    st, info, _ = B.ai_get(admin, {}, {}, "127.0.0.1")
    assert info["ai"]["active"] == "claude" and info["provider"] == "Anthropic Claude" and C not in json.dumps(info)
    with pytest.raises(Exception):
        B.ai_key(admin, {}, dict(R, key="not-a-key"), "127.0.0.1")
