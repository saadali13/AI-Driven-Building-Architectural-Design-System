"""AI provider switch: Google Gemini or Anthropic Claude, chosen in the admin console (or ARCHAI_AI_PROVIDER).

The design code talks to `google.genai.Client(api_key=...).models.generate_content(...)`. `install()` puts a small
router in place of `genai.Client`: a Claude key (sk-ant-...) gets a Claude client with the same call shape, any
other key gets the real Gemini client. `active_key()` decides which key the server uses:
    provider "gemini" -> GEMINI_API_KEY / GOOGLE_API_KEY
    provider "claude" -> ANTHROPIC_API_KEY
    provider "auto"   -> Gemini if a Gemini key is set, otherwise Claude
No extra package: the Claude Messages API is called with urllib. Keys are never logged or returned.
"""
from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

PROVIDERS = ("auto", "gemini", "claude")
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_STRONG = "claude-sonnet-5-5"     # design scripts, layout reasoning
DEFAULT_FAST = "claude-haiku-5-5"        # brief reading, prompt help, image reading, connection test
_KEY_MASK = re.compile(r"(sk-ant-[A-Za-z0-9_\-]{4}|AIza[A-Za-z0-9_\-]{2}|AQ\.[A-Za-z0-9_\-]{2})[A-Za-z0-9_\-.]+")


def mask(text: str) -> str:
    return _KEY_MASK.sub(r"\1…", str(text or ""))


def provider() -> str:
    p = (os.environ.get("ARCHAI_AI_PROVIDER") or "auto").strip().lower()
    return p if p in PROVIDERS else "auto"


def _numbered(base: str) -> List[str]:
    out = []
    for name in [base] + [f"{base}_{i}" for i in range(1, 10)]:
        v = (os.environ.get(name) or "").strip().strip("'\"")
        if v and v not in out:
            out.append(v)
    return out


def gemini_keys() -> List[str]:
    """GEMINI_API_KEY, GEMINI_API_KEY_1 ... _9, GOOGLE_API_KEY, and any non-Claude key in ARCHAI_AI_KEYS."""
    keys = _numbered("GEMINI_API_KEY") + _numbered("GOOGLE_API_KEY")
    keys += [k.strip() for k in (os.environ.get("ARCHAI_AI_KEYS") or "").split(",") if k.strip() and not is_claude_key(k.strip())]
    return list(dict.fromkeys(keys))


def claude_keys() -> List[str]:
    keys = _numbered("ANTHROPIC_API_KEY")
    keys += [k.strip() for k in (os.environ.get("ARCHAI_AI_KEYS") or "").split(",") if is_claude_key(k.strip())]
    return list(dict.fromkeys(keys))


def gemini_key() -> str:
    return (gemini_keys() or [""])[0]


def claude_key() -> str:
    return (claude_keys() or [""])[0]


def all_keys() -> List[str]:
    """Every configured key in the order they are tried for the chosen provider."""
    p = provider()
    if p == "gemini":
        return gemini_keys()
    if p == "claude":
        return claude_keys()
    return gemini_keys() + claude_keys()


def is_claude_key(key: Optional[str]) -> bool:
    return str(key or "").startswith("sk-ant-")


def active_key() -> str:
    p = provider()
    if p == "gemini":
        return gemini_key()
    if p == "claude":
        return claude_key()
    return gemini_key() or claude_key()


def active_name() -> str:
    k = active_key()
    return "claude" if is_claude_key(k) else ("gemini" if k else "none")


def status() -> Dict[str, Any]:
    return {"provider_setting": provider(), "active": active_name(),
            "gemini_configured": bool(gemini_key()), "claude_configured": bool(claude_key()),
            "keys": {"gemini": len(gemini_keys()), "claude": len(claude_keys()),
                     "resting": sum(1 for k in all_keys() if _resting(k))},
            "claude_models": {"strong": strong_model(), "fast": fast_model()}}


def strong_model() -> str:
    return (os.environ.get("ANTHROPIC_STRONG_MODEL") or DEFAULT_STRONG).strip()


def fast_model() -> str:
    return (os.environ.get("ANTHROPIC_FAST_MODEL") or DEFAULT_FAST).strip()


def _claude_model_for(requested: Optional[str]) -> str:
    """Map the Gemini model the design code asks for onto a Claude model of the same tier:
    "...-lite" (quick reads, image reading) -> fast model; other Gemini models (flash / pro) -> strong model."""
    m = str(requested or "").lower()
    if m.startswith("claude-"):
        return str(requested)
    if "lite" in m or not m:
        return fast_model()
    return strong_model()


def _cfg(config: Any, name: str, default: Any = None) -> Any:
    if config is None:
        return default
    if isinstance(config, dict):
        return config.get(name, default)
    return getattr(config, name, default)


def _blocks(contents: Any) -> List[Dict[str, Any]]:
    """google.genai contents (str, Part, or a list of them) -> Claude content blocks."""
    items = contents if isinstance(contents, (list, tuple)) else [contents]
    out: List[Dict[str, Any]] = []
    for it in items:
        if it is None:
            continue
        if isinstance(it, str):
            out.append({"type": "text", "text": it})
            continue
        inline = getattr(it, "inline_data", None)
        if inline is not None and getattr(inline, "data", None):
            data = inline.data if isinstance(inline.data, (bytes, bytearray)) else base64.b64decode(inline.data)
            mime = str(getattr(inline, "mime_type", "") or "image/png")
            b64 = base64.b64encode(data).decode("ascii")
            if mime == "application/pdf":
                out.append({"type": "document", "source": {"type": "base64", "media_type": mime, "data": b64}})
            else:
                out.append({"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}})
            continue
        text = getattr(it, "text", None)
        if text:
            out.append({"type": "text", "text": str(text)})
            continue
        parts = getattr(it, "parts", None)          # a Content object
        if parts:
            out.extend(_blocks(list(parts)))
    return out or [{"type": "text", "text": ""}]


def _strip_fences(text: str) -> str:
    t = text.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.S)
    return m.group(1).strip() if m else t


class ClaudeResponse:
    def __init__(self, text: str, raw: Dict[str, Any]):
        self.text = text
        self.raw = raw
        u = raw.get("usage") or {}
        self.usage_metadata = {"prompt_token_count": u.get("input_tokens"), "candidates_token_count": u.get("output_tokens")}


class _ClaudeModels:
    def __init__(self, key: str, timeout_s: float):
        self._key = key
        self._timeout = timeout_s

    def generate_content(self, model: Optional[str] = None, contents: Any = None, config: Any = None, **_: Any):
        want_json = str(_cfg(config, "response_mime_type", "") or "").lower() == "application/json"
        system = _cfg(config, "system_instruction")
        system = str(system) if system else ""
        if want_json:
            system = (system + "\n\n" if system else "") + (
                "Respond with only one valid JSON value. No markdown, no code fences, no text before or after it.")
        temp = _cfg(config, "temperature")
        body: Dict[str, Any] = {"model": _claude_model_for(model),
                                "max_tokens": int(_cfg(config, "max_output_tokens") or 8192),
                                "messages": [{"role": "user", "content": _blocks(contents)}]}
        if system:
            body["system"] = system
        if temp is not None:
            body["temperature"] = max(0.0, min(1.0, float(temp)))
        req = urllib.request.Request(ANTHROPIC_URL, data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"x-api-key": self._key, "anthropic-version": ANTHROPIC_VERSION,
                                              "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as r:
                raw = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
            except Exception:
                detail = ""
            detail = _KEY_MASK.sub(r"\1…", detail)[:200]
            raise RuntimeError(f"Claude API {e.code}: {detail}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"Claude API unreachable: {e.reason}") from None
        text = "".join(b.get("text", "") for b in raw.get("content") or [] if b.get("type") == "text")
        if raw.get("stop_reason") == "max_tokens" and want_json:
            raise RuntimeError("Claude API: the answer was cut off (max_tokens)")
        return ClaudeResponse(_strip_fences(text) if want_json else text, raw)


class ClaudeClient:
    """Same call shape as google.genai.Client for what the design code uses: client.models.generate_content(...)."""
    def __init__(self, api_key: str, http_options: Any = None, **_: Any):
        ms = _cfg(http_options, "timeout") or 90000
        self.models = _ClaudeModels(api_key, max(5.0, float(ms) / 1000.0))


_REAL: Dict[str, Any] = {}

# ---- key pool: a rejected or exhausted key is rested and the same call moves on to the next key ----------------
import time as _time
import threading as _threading

_REST: Dict[str, float] = {}           # key -> time it may be tried again
_REST_LOCK = _threading.Lock()
REST_INVALID_S = 6 * 3600              # wrong / revoked key, no permission
REST_QUOTA_S = 10 * 60                 # quota or rate limit


def _resting(key: str) -> bool:
    with _REST_LOCK:
        return _REST.get(key, 0.0) > _time.time()


def _rest(key: str, seconds: float) -> None:
    with _REST_LOCK:
        _REST[key] = _time.time() + seconds


def key_problem(err: BaseException) -> Optional[str]:
    """'invalid' / 'quota' when the error is about the key itself (try the next key), else None."""
    code = getattr(err, "code", None) or getattr(err, "status_code", None)
    msg = str(err)
    m = re.search(r"\b(?:Claude API|API)\s+(\d{3})\b", msg)
    if code is None and m:
        code = int(m.group(1))
    low = msg.lower()
    if code == 429 or "resource_exhausted" in low or "quota" in low or "rate limit" in low or "credit balance" in low:
        return "quota"
    if code in (401, 403) or "api_key_invalid" in low or "api key not valid" in low or "permission_denied" in low \
            or "invalid x-api-key" in low or "authentication" in low:
        return "invalid"
    if code == 400 and ("api key" in low or "api_key" in low):
        return "invalid"
    return None


class _PoolModels:
    def __init__(self, pool: "PoolClient"):
        self._pool = pool

    def generate_content(self, *args: Any, **kwargs: Any):
        last: Optional[BaseException] = None
        keys = self._pool.keys()
        if not keys:
            raise RuntimeError("no_key: no AI key is configured")
        for key in keys:
            try:
                return self._pool.client_for(key).models.generate_content(*args, **kwargs)
            except Exception as e:      # noqa: BLE001 - classified below
                why = key_problem(e)
                if why is None:
                    raise                # a problem with the request, not the key: the caller handles it
                _rest(key, REST_QUOTA_S if why == "quota" else REST_INVALID_S)
                print(f"[ai keys] a {('Claude' if is_claude_key(key) else 'Gemini')} key was {why}; trying the next one")
                last = e
        raise RuntimeError(f"all AI keys failed ({len(keys)} tried): {mask(str(last))[:200]}")


class PoolClient:
    """Stands in for genai.Client(api_key=<the server's key>): the same call goes to the next key when one fails."""
    def __init__(self, http_options: Any = None, **kwargs: Any):
        self._opts = http_options
        self._kw = kwargs
        self._clients: Dict[str, Any] = {}
        self.models = _PoolModels(self)

    def keys(self) -> List[str]:
        ks = all_keys()
        fresh = [k for k in ks if not _resting(k)]
        return fresh or ks               # all resting: try them anyway rather than fail without a call

    def client_for(self, key: str):
        if key not in self._clients:
            if is_claude_key(key):
                self._clients[key] = ClaudeClient(key, self._opts)
            else:
                self._clients[key] = _REAL["client"](api_key=key, **({"http_options": self._opts} if self._opts else {}),
                                                    **self._kw)
        return self._clients[key]


def install() -> bool:
    """Route genai.Client by key type. Safe to call more than once; the admin offline switch still wraps it."""
    try:
        from google import genai
    except Exception:
        return False
    if getattr(genai.Client, "_archicraft_router", False):
        return True
    real = genai.Client
    if getattr(real, "_archicraft_offline", False):     # offline stand-in is active: route behind it later
        return False
    _REAL["client"] = real

    def routed(*args: Any, **kwargs: Any):
        key = kwargs.get("api_key") if "api_key" in kwargs else (args[0] if args else None)
        pool = all_keys()
        if key and key in pool and len(pool) > 1:
            # the server's own keys: one key failing (wrong, exhausted) moves the call on to the next
            kw = {k: v for k, v in kwargs.items() if k != "api_key"}
            return PoolClient(**kw)
        if is_claude_key(key):
            return ClaudeClient(key, kwargs.get("http_options"))
        return real(*args, **kwargs)

    routed._archicraft_router = True  # type: ignore[attr-defined]
    genai.Client = routed
    return True


def key_label(key: str) -> str:
    """Masked name for a key: provider + first characters, never the key."""
    k = str(key or "")
    return ("Claude " if is_claude_key(k) else "Gemini ") + (k[:6] + "…" + k[-4:] if len(k) > 14 else "…")


def test_key(key: str, timeout_ms: int = 20000) -> Dict[str, Any]:
    """One tiny call with exactly this key (no pool), for the key check. Returns ok / error with the key masked."""
    import time as _t
    t0 = _t.time()
    try:
        if is_claude_key(key):
            ClaudeClient(key, {"timeout": timeout_ms}).models.generate_content(model=fast_model(), contents="Reply with OK.")
            model = fast_model()
        else:
            from google import genai
            from google.genai import types
            real = _REAL.get("client") or genai.Client
            model = (os.environ.get("GEMINI_REQUIREMENT_MODELS") or "gemini-3.1-flash-lite").split(",")[0].strip()
            real(api_key=key, http_options=types.HttpOptions(timeout=timeout_ms)).models.generate_content(
                model=model, contents="Reply with OK.")
        return {"key": key_label(key), "ok": True, "model": model, "latency_ms": round((_t.time() - t0) * 1000)}
    except Exception as e:      # noqa: BLE001
        return {"key": key_label(key), "ok": False, "problem": key_problem(e) or "error",
                "error": mask(str(e).splitlines()[0] if str(e) else type(e).__name__)[:200],
                "latency_ms": round((_t.time() - t0) * 1000)}
