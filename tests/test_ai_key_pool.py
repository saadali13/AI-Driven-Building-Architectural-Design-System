"""Several AI keys: a rejected / exhausted key is rested and the same call moves to the next key (no real calls)."""
import pytest
from generation import ai_provider as P


class _Err(Exception):
    def __init__(self, code, msg):
        super().__init__(msg); self.code = code


def _fake_real(behaviour, calls):
    class Models:
        def __init__(self, key): self.key = key
        def generate_content(self, **kw):
            calls.append(self.key)
            b = behaviour.get(self.key, "ok")
            if b == "ok":
                return type("R", (), {"text": "OK from " + self.key[:6]})()
            raise b
    class Client:
        def __init__(self, api_key=None, **kw): self.models = Models(api_key)
    return Client


@pytest.fixture()
def keys(monkeypatch):
    for v in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "ARCHAI_AI_KEYS", "ARCHAI_AI_PROVIDER"):
        monkeypatch.delenv(v, raising=False)
    for i in range(1, 10):
        monkeypatch.delenv(f"GEMINI_API_KEY_{i}", raising=False); monkeypatch.delenv(f"ANTHROPIC_API_KEY_{i}", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY_1", "FAKE_KEY_FOR_UNIT_TEST_0004")
    monkeypatch.setenv("GEMINI_API_KEY_2", "FAKE_KEY_FOR_UNIT_TEST_0005")
    monkeypatch.setenv("GEMINI_API_KEY_3", "FAKE_KEY_FOR_UNIT_TEST_0006")
    P._REST.clear()
    return P.all_keys()


def test_numbered_keys_are_collected_in_order(keys):
    assert len(keys) == 3 and keys[0].startswith("FAKE_KEY_FOR_UNIT_TEST_0004") and P.active_key() == keys[0]


def test_invalid_then_quota_key_falls_through(keys, monkeypatch):
    calls = []
    beh = {keys[0]: _Err(400, "API key not valid. Please pass a valid API key. [API_KEY_INVALID]"),
           keys[1]: _Err(429, "RESOURCE_EXHAUSTED: quota exceeded")}
    monkeypatch.setitem(P._REAL, "client", _fake_real(beh, calls))
    r = P.PoolClient().models.generate_content(model="m", contents="x")
    assert r.text.startswith("OK from FAKE_K") and calls == keys
    assert P._resting(keys[0]) and P._resting(keys[1]) and not P._resting(keys[2])
    calls.clear()
    P.PoolClient().models.generate_content(model="m", contents="x")      # rested keys are skipped next time
    assert calls == [keys[2]]


def test_request_error_is_not_a_key_problem(keys, monkeypatch):
    calls = []
    monkeypatch.setitem(P._REAL, "client", _fake_real({keys[0]: _Err(404, "model not found")}, calls))
    with pytest.raises(_Err):
        P.PoolClient().models.generate_content(model="nope", contents="x")
    assert calls == [keys[0]] and not P._resting(keys[0])


def test_all_keys_failing_reports_masked(keys, monkeypatch):
    beh = {k: _Err(403, "PERMISSION_DENIED for " + k) for k in keys}
    monkeypatch.setitem(P._REAL, "client", _fake_real(beh, []))
    with pytest.raises(RuntimeError) as e:
        P.PoolClient().models.generate_content(model="m", contents="x")
    assert "all AI keys failed (3 tried)" in str(e.value) and "key-three-ccc" not in str(e.value)


def test_dotted_google_keys_pass_validation():
    from store.security import valid_api_key
    assert valid_api_key("AQ." + "A" * 50) and not valid_api_key("AQ.abc def" + "x" * 30)
