"""Bot check on public forms (sign-up, password reset): Cloudflare Turnstile + a hidden honeypot field.

Turnstile is on only when both keys are set (free at dash.cloudflare.com -> Turnstile):
    ARCHAI_TURNSTILE_SITE_KEY  (public, sent to the browser through /api/config/public)
    ARCHAI_TURNSTILE_SECRET    (server only)
Without the keys the forms still refuse bots that fill the hidden "company_website" field.
No extra package: the check is one HTTPS POST with the standard library.
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional, Tuple

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
HONEYPOT_FIELD = "company_website"


def site_key() -> str:
    return (os.environ.get("ARCHAI_TURNSTILE_SITE_KEY") or "").strip()


def _secret() -> str:
    return (os.environ.get("ARCHAI_TURNSTILE_SECRET") or "").strip()


def enabled() -> bool:
    return bool(site_key() and _secret())


def honeypot_filled(payload: Dict[str, Any]) -> bool:
    return bool(str((payload or {}).get(HONEYPOT_FIELD) or "").strip())


def _siteverify(token: str, ip: str, timeout: float = 6.0) -> Dict[str, Any]:
    data = urllib.parse.urlencode({"secret": _secret(), "response": token, "remoteip": ip or ""}).encode()
    req = urllib.request.Request(VERIFY_URL, data=data, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=timeout) as r:   # nosec - fixed Cloudflare URL
        return json.loads(r.read().decode("utf-8") or "{}")


def check(payload: Dict[str, Any], ip: str = "") -> Tuple[bool, Optional[str]]:
    """(ok, message for the user). Honeypot first (always on), then Turnstile when its keys are set."""
    if honeypot_filled(payload):
        return False, "We could not confirm you are a person. Please try again."
    if not enabled():
        return True, None
    token = str((payload or {}).get("captcha_token") or (payload or {}).get("cf-turnstile-response") or "").strip()
    if not token or len(token) > 2048:
        return False, "Please complete the 'I am human' check."
    try:
        res = _siteverify(token, ip)
    except Exception as e:      # Cloudflare unreachable: fail closed, the user can retry
        print(f"[captcha] verify failed: {type(e).__name__}")
        return False, "The 'I am human' check could not be confirmed. Please try again in a moment."
    if not res.get("success"):
        return False, "The 'I am human' check failed. Please try again."
    return True, None
