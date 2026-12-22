"""Website 1, Phase 2: browser-session security for real user data.

One place for the rules the HTTP server applies to every request:

* Sessions live in an HttpOnly cookie (``archai_session``); the browser never sees the token.
* CSRF: double-submit token. The server sets a readable ``archai_csrf`` cookie; every state-changing request that
  is authenticated by the session cookie must echo it in the ``X-CSRF-Token`` header.
* Origin check: a browser POST whose Origin is not ours is refused before anything runs.
* CORS: only the configured origin(s) get ``Access-Control-Allow-Origin``, with credentials; never ``*``.
* Security headers and a Content-Security-Policy for every response.
* TOTP (RFC 6238) two-factor codes, stdlib only.
* Optional breached-password check (k-anonymity range API), fail-open with a log line.
* Request schemas (pydantic, unknown fields rejected) and generic JSON limits.
* Audit helper that never stores passwords, tokens, codes or full prompts.

Settings (environment):
  ARCHAI_ALLOWED_ORIGIN   comma list of browser origins allowed to call the API
                          (default: the Vite dev server, http://localhost:5174 and http://127.0.0.1:5174)
  ARCHAI_COOKIE_SECURE    "1" (default) marks cookies Secure; browsers accept Secure cookies on http://localhost.
                          Set "0" only for non-browser test clients over plain http.
  ARCHAI_CSP_EXTRA        extra CSP sources for the payment gateway (Phase 5), e.g. "https://sandbox.gateway.pk"
  ARCHAI_HIBP             "1" turns on the breached-password check (network call; off by default)
  ARCHAI_ADMIN_2FA        "1" (default) admins must have signed in with a 2FA code to use the admin API
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
import time
import urllib.request
from http.cookies import SimpleCookie
from typing import Any, Dict, Iterable, List, Optional, Tuple

SESSION_COOKIE = "archai_session"
CSRF_COOKIE = "archai_csrf"
CSRF_HEADER = "X-CSRF-Token"

_DEFAULT_ORIGINS = "http://localhost:5174,http://127.0.0.1:5174"


def _env_on(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


# ------------------------------------------------------------------------------------------------ origins / CORS
def allowed_origins() -> List[str]:
    raw = os.environ.get("ARCHAI_ALLOWED_ORIGIN", "").strip()
    if not raw or raw == "*":          # "*" is never honoured: fall back to the dev origins
        raw = _DEFAULT_ORIGINS
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip() and o.strip() != "*"]


def _own_origins(handler) -> List[str]:
    host = (handler.headers.get("Host") or "").strip()
    if not host:
        return []
    return [f"http://{host}", f"https://{host}"]


def origin_ok(handler) -> bool:
    """True when the request is not a cross-site browser request: no Origin header (same-origin GET, scripts),
    our own host, or an allowed origin."""
    origin = (handler.headers.get("Origin") or "").strip().rstrip("/")
    if not origin:
        # Sec-Fetch-Site is set by every current browser and cannot be forged by page script
        site = (handler.headers.get("Sec-Fetch-Site") or "").strip().lower()
        return site in ("", "same-origin", "same-site", "none")
    if origin == "null":
        return False
    return origin in allowed_origins() or origin in _own_origins(handler)


def cors_headers(handler) -> List[Tuple[str, str]]:
    """CORS headers for this response: the request's Origin echoed only when it is allowed, with credentials."""
    origin = (handler.headers.get("Origin") or "").strip().rstrip("/") if getattr(handler, "headers", None) else ""
    if origin and origin in allowed_origins():
        return [("Access-Control-Allow-Origin", origin), ("Access-Control-Allow-Credentials", "true"),
                ("Vary", "Origin")]
    return [("Vary", "Origin")]


# ------------------------------------------------------------------------------------------------ security headers
def content_security_policy() -> str:
    extra = " ".join(s for s in os.environ.get("ARCHAI_CSP_EXTRA", "").split() if re.match(r"^https://[\w.\-:]+$", s))
    try:
        from . import captcha as _cap
        cf = "https://challenges.cloudflare.com" if _cap.enabled() else ""
    except Exception:
        cf = ""
    if cf:
        extra = (extra + " " + cf).strip()
    parts = [
        "default-src 'self'",
        f"script-src 'self' {cf}".strip(),
        # React and the 3D viewer set inline style attributes; no inline <script> is allowed
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "font-src 'self'",
        f"connect-src 'self' {extra}".strip(),
        "worker-src 'self' blob:",
        f"frame-src {extra}".strip() if extra else "frame-src 'none'",
        f"form-action 'self' {extra}".strip(),
        "frame-ancestors 'none'",
        "object-src 'none'",
        "base-uri 'self'",
    ]
    return "; ".join(parts)


def security_headers(https: bool) -> List[Tuple[str, str]]:
    h = [
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "DENY"),
        ("Referrer-Policy", "strict-origin-when-cross-origin"),
        ("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(self)"),
        ("Cross-Origin-Opener-Policy", "same-origin"),
        ("Content-Security-Policy", content_security_policy()),
    ]
    if https:
        h.append(("Strict-Transport-Security", "max-age=31536000; includeSubDomains"))
    return h


# ------------------------------------------------------------------------------------------------ cookies / CSRF
def cookie_secure() -> bool:
    return _env_on("ARCHAI_COOKIE_SECURE", "1")


def read_cookies(headers) -> Dict[str, str]:
    raw = headers.get("Cookie") if headers is not None else None
    if not raw:
        return {}
    jar = SimpleCookie()
    try:
        jar.load(raw)
    except Exception:
        return {}
    return {k: m.value for k, m in jar.items()}


def session_from_cookie(headers) -> Optional[str]:
    v = read_cookies(headers).get(SESSION_COOKIE, "")
    return v if re.match(r"^[A-Za-z0-9_\-]{20,200}$", v or "") else None


def _cookie(name: str, value: str, max_age: int, http_only: bool) -> str:
    parts = [f"{name}={value}", "Path=/", f"Max-Age={max_age}", "SameSite=Lax"]
    if http_only:
        parts.append("HttpOnly")
    if cookie_secure():
        parts.append("Secure")
    return "; ".join(parts)


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def session_cookie_headers(token: str, days: int, csrf: Optional[str] = None) -> List[Tuple[str, str]]:
    age = max(60, int(days) * 86400)
    return [("Set-Cookie", _cookie(SESSION_COOKIE, token, age, True)),
            ("Set-Cookie", _cookie(CSRF_COOKIE, csrf or new_csrf_token(), age, False))]


def csrf_cookie_header(csrf: str, days: int = 30) -> Tuple[str, str]:
    return ("Set-Cookie", _cookie(CSRF_COOKIE, csrf, max(60, days * 86400), False))


def clear_cookie_headers() -> List[Tuple[str, str]]:
    return [("Set-Cookie", _cookie(SESSION_COOKIE, "", 0, True)), ("Set-Cookie", _cookie(CSRF_COOKIE, "", 0, False))]


def csrf_ok(headers) -> bool:
    """Double-submit check: the X-CSRF-Token header equals the archai_csrf cookie (constant-time)."""
    sent = (headers.get(CSRF_HEADER) or "").strip()
    have = read_cookies(headers).get(CSRF_COOKIE, "")
    return bool(sent) and bool(have) and len(sent) <= 200 and hmac.compare_digest(sent, have)


def is_browser_request(headers) -> bool:
    """Browsers always send Sec-Fetch-Mode on fetch(); page script cannot remove it."""
    return bool((headers.get("Sec-Fetch-Mode") or "").strip())


# ------------------------------------------------------------------------------------------------ TOTP (RFC 6238)
TOTP_STEP = 30
TOTP_DIGITS = 6


def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _totp_at(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    off = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[off:off + 4])[0] & 0x7FFFFFFF) % (10 ** TOTP_DIGITS)
    return str(code).zfill(TOTP_DIGITS)


def totp_code(secret: str, at: Optional[float] = None) -> str:
    return _totp_at(secret, int((at if at is not None else time.time()) // TOTP_STEP))


def totp_verify(secret: str, code: str, last_step: int = 0, at: Optional[float] = None) -> Optional[int]:
    """The matching time step (one step of clock drift either way), or None. A step at or before `last_step` is
    refused so a code cannot be replayed."""
    code = re.sub(r"\s", "", str(code or ""))
    if not re.match(r"^\d{6}$", code) or not secret:
        return None
    now_step = int((at if at is not None else time.time()) // TOTP_STEP)
    for step in (now_step - 1, now_step, now_step + 1):
        if step > int(last_step or 0) and hmac.compare_digest(_totp_at(secret, step), code):
            return step
    return None


def otpauth_uri(secret: str, email: str, issuer: str = "ArchiCraft") -> str:
    from urllib.parse import quote
    return (f"otpauth://totp/{quote(issuer)}:{quote(email)}?secret={secret}&issuer={quote(issuer)}"
            f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_STEP}")


# ------------------------------------------------------------------------------------------------ breached passwords
def password_breached(password: str, timeout: float = 3.0) -> bool:
    """True when the password appears in the Have I Been Pwned range list (only the first 5 SHA-1 hex characters
    leave this server). Off unless ARCHAI_HIBP=1; any network error fails open (False) with a log line."""
    if not _env_on("ARCHAI_HIBP") or not password:
        return False
    sha = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = sha[:5], sha[5:]
    try:
        req = urllib.request.Request(f"https://api.pwnedpasswords.com/range/{prefix}",
                                     headers={"Add-Padding": "true", "User-Agent": "archicraft-password-check"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace")
    except Exception as e:
        print(f"[security] breached-password check skipped: {type(e).__name__}")
        return False
    for line in body.splitlines():
        h, _, n = line.partition(":")
        if h.strip() == suffix and n.strip() not in ("", "0"):
            return True
    return False


# ------------------------------------------------------------------------------------------------ request limits
MAX_JSON_DEPTH = 12
MAX_JSON_KEYS = 2000
MAX_STRING = 20_000                         # any one string value
BIG_STRING_FIELDS = {"data_base64", "image_base64", "design_json", "design", "layout", "svg", "brief"}


def json_shape_error(value: Any) -> Optional[str]:
    """A short reason when a JSON body is too deep, too wide or carries an over-long string (base64 upload fields
    are exempt from the string limit; the request size limit still applies)."""
    count = 0

    def walk(v, depth, key=""):
        nonlocal count
        if depth > MAX_JSON_DEPTH:
            return "too deeply nested"
        if isinstance(v, dict):
            count += len(v)
            if count > MAX_JSON_KEYS:
                return "too many fields"
            for k, x in v.items():
                if not isinstance(k, str) or len(k) > 100:
                    return "bad field name"
                r = walk(x, depth + 1, k)
                if r:
                    return r
        elif isinstance(v, list):
            count += len(v)
            if count > MAX_JSON_KEYS * 5:
                return "too many items"
            for x in v:
                r = walk(x, depth + 1, key)
                if r:
                    return r
        elif isinstance(v, str) and len(v) > MAX_STRING and key not in BIG_STRING_FIELDS:
            return f"'{key or 'value'}' is too long"
        return None

    return walk(value, 0)


# ------------------------------------------------------------------------------------------------ schemas
try:
    from pydantic import BaseModel, ConfigDict, Field, ValidationError

    class _Strict(BaseModel):
        model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    class LoginBody(_Strict):
        email: str = Field(max_length=254)
        password: str = Field(max_length=256)

    class RegisterBody(_Strict):
        email: str = Field(max_length=254)
        password: str = Field(max_length=256)
        name: str = Field(default="", max_length=120)
        role: str = Field(default="homeowner", max_length=20)
        terms_accepted: bool = False

    class EmptyBody(_Strict):
        pass

    class TwoFactorVerifyBody(_Strict):
        challenge: str = Field(min_length=20, max_length=200)
        code: str = Field(min_length=6, max_length=10)

    class TwoFactorCodeBody(_Strict):
        code: str = Field(min_length=6, max_length=10)

    class TwoFactorDisableBody(_Strict):
        code: str = Field(min_length=6, max_length=10)
        password: str = Field(default="", max_length=256)

    class PasswordBody(_Strict):
        password: str = Field(default="", max_length=256)

    class AccountDeleteBody(_Strict):
        password: str = Field(default="", max_length=256)
        confirm: str = Field(max_length=40)

    class EmailTokenBody(_Strict):
        token: str = Field(min_length=20, max_length=200)

    class PasswordChangeBody(_Strict):
        current_password: str = Field(default="", max_length=256)
        new_password: str = Field(max_length=256)

    class VerificationDocumentBody(_Strict):
        verification_id: Optional[str] = Field(default=None, max_length=40)
        id: Optional[str] = Field(default=None, max_length=40)
        name: str = Field(default="document", max_length=200)
        mime: str = Field(default="", max_length=60)
        data_base64: str = Field(max_length=7_200_000)        # 5 MB file as base64

    class RoleChangeBody(_Strict):
        user_id: int
        role: str = Field(max_length=20)
        reason: str = Field(default="", max_length=500)

    SCHEMAS: Dict[str, Any] = {
        "/api/auth/login": LoginBody,
        "/api/auth/register": RegisterBody,
        "/api/auth/logout": EmptyBody,
        "/api/auth/logout-all": EmptyBody,
        "/api/auth/2fa/verify": TwoFactorVerifyBody,
        "/api/auth/2fa/setup": EmptyBody,
        "/api/auth/2fa/enable": TwoFactorCodeBody,
        "/api/auth/2fa/disable": TwoFactorDisableBody,
        "/api/auth/email/request": EmptyBody,
        "/api/auth/email/confirm": EmailTokenBody,
        "/api/account/export": PasswordBody,
        "/api/account/delete": AccountDeleteBody,
        "/api/me/password": PasswordChangeBody,
        "/api/verification/document": VerificationDocumentBody,
        "/api/admin/user/role": RoleChangeBody,
    }

    def validate_body(path: str, payload: Any) -> Optional[Dict[str, Any]]:
        """None when the body fits the path's schema (or the path has none); else {error, field_errors}."""
        model = SCHEMAS.get(path)
        if model is None:
            return None
        try:
            model.model_validate(payload if isinstance(payload, dict) else {})
            return None
        except ValidationError as e:
            fields = {}
            for err in e.errors()[:20]:
                loc = ".".join(str(x) for x in err.get("loc", ())) or "body"
                fields[loc] = "not allowed" if err.get("type") == "extra_forbidden" else err.get("msg", "invalid")[:120]
            return {"error": "Some fields are not valid.", "field_errors": fields}
except ImportError:            # pragma: no cover - pydantic is in requirements.txt
    SCHEMAS = {}

    def validate_body(path: str, payload: Any) -> Optional[Dict[str, Any]]:
        return None


# ------------------------------------------------------------------------------------------------ uploads
IMAGE_MAGIC = {"jpg": (b"\xff\xd8\xff",), "png": (b"\x89PNG\r\n\x1a\n",), "webp": (b"RIFF",)}


def sniff_kind(data: bytes) -> Optional[str]:
    if data[:4] == b"%PDF":
        return "pdf"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def reencode_image(data: bytes, kind: str, max_side: int = 4000) -> bytes:
    """Decode and re-encode an image (drops metadata and anything hidden after the pixels). Raises ValueError."""
    import io
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = 40_000_000
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        im = ImageOps.exif_transpose(im)
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side))
        fmt = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP"}[kind]
        if fmt == "JPEG" and im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        buf = io.BytesIO()
        im.save(buf, format=fmt, quality=90) if fmt != "PNG" else im.save(buf, format=fmt, optimize=True)
        out = buf.getvalue()
    if not out:
        raise ValueError("empty image")
    return out


# ------------------------------------------------------------------------------------------------ audit
_SECRET_KEYS = re.compile(r"pass|token|secret|code|otp|key|prompt|brief|cookie|authorization|csrf|challenge", re.I)


def redact(details: Any, depth: int = 0) -> Any:
    """Copy of `details` without passwords, tokens, codes, keys or prompts (values replaced by '[redacted]')."""
    if depth > 5:
        return "[nested]"
    if isinstance(details, dict):
        return {k: ("[redacted]" if _SECRET_KEYS.search(str(k)) else redact(v, depth + 1)) for k, v in details.items()}
    if isinstance(details, list):
        return [redact(v, depth + 1) for v in details[:50]]
    if isinstance(details, str) and len(details) > 300:
        return details[:300] + "…"
    return details


def audit_event(actor: Optional[Dict[str, Any]], action: str, ip: str = "", target_type: str = "",
                target_id: Any = "", result: str = "success", before: Any = None, after: Any = None,
                details: Optional[Dict[str, Any]] = None) -> None:
    """Security event in the audit log (who, what, when, IP, before/after). Never raises."""
    try:
        from .admin_api import audit
        d = dict(redact(details or {}))
        if before is not None:
            d["before"] = redact(before)
        if after is not None:
            d["after"] = redact(after)
        audit(actor, action, target_type, target_id, "", "security", result, d, ip)
    except Exception as e:      # an audit failure must never block a login
        print(f"[audit] {action}: {type(e).__name__}")


def mask_email(email: str) -> str:
    email = str(email or "")
    if "@" not in email:
        return ""
    name, dom = email.split("@", 1)
    return (name[:1] + "***@" + dom)[:120]


def headers_list(pairs: Iterable[Tuple[str, str]]) -> List[Tuple[str, str]]:
    return list(pairs)


def now() -> float:
    return time.time()


def json_dumps(v: Any) -> str:
    return json.dumps(v, default=str)
