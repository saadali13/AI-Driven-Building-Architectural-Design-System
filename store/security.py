"""Small security helpers for the HTTP server: brute-force throttling and safe file serving.

In-memory (per server process). Good for one backend process; if you run several, put a shared store
(Redis/Postgres) behind the same functions.
"""
from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

_LOCK = threading.Lock()
_EVENTS: Dict[str, Deque[float]] = defaultdict(deque)

# (max events, window seconds)
LIMITS = {
    # failed logins from one address and for one account: 5 tries in 15 minutes each (Website 1, Phase 2)
    "login_ip": (int(os.environ.get("ARCHAI_LOGIN_IP_LIMIT", "5")), 15 * 60),
    "login_email": (5, 15 * 60),
    "register_ip": (int(os.environ.get("ARCHAI_REGISTER_IP_LIMIT", "10")), 60 * 60),   # new accounts per address
    "mfa_ip": (10, 15 * 60),          # wrong 2FA codes from one address
    "email_send": (5, 60 * 60),       # confirmation emails asked for by one account
    "sensitive": (10, 15 * 60),       # wrong password on export / delete / 2FA changes
    "reset_ip": (10, 60 * 60),        # password-reset emails asked for from one address
    "reset_email": (3, 60 * 60),      # password-reset emails for one account
    # every /api/ request from one address (job polling every second fits easily)
    "api_ip": (int(os.environ.get("ARCHAI_API_IP_LIMIT", "600")), 60),
    # heavy calls (design generation, AI, rendering, exports) per account (or per address when signed out)
    "heavy": (int(os.environ.get("ARCHAI_HEAVY_LIMIT", "60")), 10 * 60),
}

# POST endpoints that start a design, call the AI or render/export files
HEAVY_POST_PREFIXES = ("/api/generate", "/api/regenerate", "/api/brief/read", "/api/brief/interview", "/api/interview/turn", "/api/layout_options",
                       "/api/gemini/", "/api/prompt/improve", "/api/script/", "/api/design/photoreal",
                       "/api/design/front", "/api/design/style", "/api/export/", "/api/elevation", "/api/fronts",
                       "/api/templates/use")


def is_heavy(path: str) -> bool:
    return any(path.startswith(p) for p in HEAVY_POST_PREFIXES) and path != "/api/export/status"


def throttle(kind: str, key: str) -> Optional[int]:
    """Counts one event for `key` and returns seconds to wait when it is over the limit (the event is not counted
    then), else None."""
    wait = blocked(kind, key)
    if wait:
        return wait
    hit(kind, key)
    return None


def _prune(q: Deque[float], window: float, now: float) -> None:
    while q and q[0] <= now - window:
        q.popleft()


def blocked(kind: str, key: str) -> Optional[int]:
    """Seconds to wait if `key` is over its limit for `kind`, else None."""
    if not key:
        return None
    limit, window = LIMITS[kind]
    now = time.time()
    with _LOCK:
        q = _EVENTS[f"{kind}:{key}"]
        _prune(q, window, now)
        if len(q) >= limit:
            return max(1, int(q[0] + window - now))
    return None


def hit(kind: str, key: str) -> None:
    if not key:
        return
    with _LOCK:
        _EVENTS[f"{kind}:{key}"].append(time.time())
        if len(_EVENTS) > 50_000:              # keep memory bounded under a flood
            now = time.time()
            for k in list(_EVENTS)[:10_000]:
                _prune(_EVENTS[k], LIMITS[k.split(":", 1)[0]][1], now)
                if not _EVENTS[k]:
                    del _EVENTS[k]


def reset(kind: str, key: str) -> None:
    with _LOCK:
        _EVENTS.pop(f"{kind}:{key}", None)


def client_ip(handler) -> str:
    """The caller's address. X-Forwarded-For is trusted only with ARCHAI_TRUST_PROXY=1 (behind your own proxy)."""
    if os.environ.get("ARCHAI_TRUST_PROXY", "0").strip().lower() in ("1", "true", "yes", "on"):
        xff = handler.headers.get("X-Forwarded-For", "")
        if xff:
            return xff.split(",")[0].strip()
    return handler.client_address[0] if getattr(handler, "client_address", None) else ""


# files under output/ the browser may load (drawings, 3D scenes, exports)
PUBLIC_OUTPUT_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".json", ".glb", ".gltf", ".obj", ".mtl",
                     ".pdf", ".dxf"}
# internal working files that must never be served even though they sit next to the drawings
PRIVATE_OUTPUT_PREFIXES = ("layout_", "pending_", "front_spec")


def safe_output_path(output_dir: str, rel_path: str) -> Optional[str]:
    """Absolute path of a servable file inside output_dir, or None (traversal, hidden, private or wrong type)."""
    if not rel_path or "\x00" in rel_path:
        return None
    base = os.path.realpath(output_dir)
    full = os.path.realpath(os.path.join(base, rel_path.lstrip("/\\")))
    if full != base and not full.startswith(base + os.sep):
        return None
    parts = os.path.relpath(full, base).split(os.sep)
    if any(p.startswith(".") or p in ("", "..") for p in parts):
        return None
    name = parts[-1].lower()
    if os.path.splitext(name)[1] not in PUBLIC_OUTPUT_EXT or name.startswith(PRIVATE_OUTPUT_PREFIXES):
        return None
    return full


SECURITY_HEADERS: Tuple[Tuple[str, str], ...] = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
    ("Cross-Origin-Opener-Policy", "same-origin"),
    # the API returns JSON, images and downloads: nothing may frame it, load plugins or change its base URL
    ("Content-Security-Policy", "frame-ancestors 'none'; object-src 'none'; base-uri 'self'"),
)


def transport_headers() -> Tuple[Tuple[str, str], ...]:
    """HSTS only when the site is served over HTTPS (set ARCHAI_HTTPS=1 behind the TLS proxy)."""
    if os.environ.get("ARCHAI_HTTPS") == "1":
        return (("Strict-Transport-Security", "max-age=31536000; includeSubDomains"),)
    return ()


_KEY_RE = __import__("re").compile(r"^[A-Za-z0-9_\-.]{20,200}$")   # Google "AQ." keys contain a dot


def valid_api_key(key: str) -> bool:
    """API keys are one token of letters, digits, '_' or '-': no spaces or line breaks (nothing can be injected
    into .env through them)."""
    return bool(key) and bool(_KEY_RE.match(key))


def is_loopback(handler) -> bool:
    ip = handler.client_address[0] if getattr(handler, "client_address", None) else ""
    return ip in ("127.0.0.1", "::1", "localhost")
