import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _fingerprint(lay: dict) -> str:
    gf = next((f for f in lay.get("floors", []) if int(f.get("level", 0)) == 0), {})
    return " -> ".join(str(r.get("name", "")) for r in gf.get("rooms", []))


def test_solver_variants_distinct_and_deterministic(monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_LLM_OFF", "1")
    from generation.program_solver import solve, layout_options

    brief = "10 marla house 35x65, CDA Islamabad, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch"
    fps = []
    concepts = []
    for v in (0, 1, 2):
        r = solve(brief, 35.0, 65.0, storeys=2, authority="CDA", variant_index=v)
        assert r.get("success") is True
        fps.append(_fingerprint(r))
        concepts.append((r.get("concept") or {}).get("id"))
        assert r.get("corridor_fallback") is False

    assert len(set(fps)) == 3
    assert concepts[0] in ("classic", "wing") and concepts[1:] == ["front_court", "rear_court"]

    # Deterministic: same variant twice gives identical fingerprint & concept
    r1_again = solve(brief, 35.0, 65.0, storeys=2, authority="CDA", variant_index=1)
    assert _fingerprint(r1_again) == fps[1]
    assert (r1_again.get("concept") or {}).get("id") == concepts[1]

    # layout_options helper returns 3 distinct valid options offline
    opts = layout_options(brief, 35.0, 65.0, storeys=2, authority="CDA")
    assert opts["success"] is True
    assert len(opts["options"]) == 3
    assert len({o["rooms_fingerprint"] for o in opts["options"]}) == 3


def test_courtyard_brief_puts_courtyard_first(monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_LLM_OFF", "1")
    from generation.program_solver import solve

    brief = "10 marla house 35x65, front courtyard, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch"
    r0 = solve(brief, 35.0, 65.0, storeys=2, authority="CDA", variant_index=0)
    assert r0.get("success") is True
    assert (r0.get("concept") or {}).get("id") == "front_court"


def test_layout_intent_skips_llm_for_variants(monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("ARCHAI_LLM_OFF", raising=False)
    from generation import layout_intent

    called = {"n": 0}

    def fake_call_llm(prompt, api_key):
        called["n"] += 1
        return None

    monkeypatch.setattr(layout_intent, "_call_llm", fake_call_llm)
    it = layout_intent.plan_layout(
        "10 marla house 35x65, 2 storey, 4 bedrooms, kitchen, car porch",
        {},
        35.0,
        65.0,
        "LDA",
        2,
        4,
        variant_index=1,
    )
    assert called["n"] == 0
    assert it["source"].startswith("reference layouts")


def test_api_generate_variants_and_400_validation():
    root = Path(__file__).resolve().parents[1]
    tmp_dir = Path(tempfile.mkdtemp(prefix="r21b_api_"))
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["ARCHAI_USE_SQLITE"] = "1"
    env["ARCHAI_LLM_OFF"] = "1"
    env["ARCHAI_INSTANCE_DIR"] = str(tmp_dir)
    env["ARCHAI_ALLOWED_ORIGIN"] = base
    env["ARCHAI_ADMIN_2FA"] = "0"

    sys.path.insert(0, str(root))
    os.environ["ARCHAI_USE_SQLITE"] = "1"
    os.environ["ARCHAI_INSTANCE_DIR"] = str(tmp_dir)
    from store import accounts
    accounts.register("r21b@example.com", "StrongPass99!", name="R21b User", role="homeowner")

    proc = subprocess.Popen(
        [sys.executable, str(root / "api_server.py"), "--port", str(port)],
        cwd=str(root),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=1.0)
                c.request("GET", "/api/config/public")
                c.getresponse().read()
                c.close()
                break
            except Exception:
                time.sleep(0.25)

        def req(method, path, body=None, cookies=None, csrf=""):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=90)
            hdrs = {"Origin": base}
            if body is not None:
                hdrs["Content-Type"] = "application/json"
            if cookies:
                hdrs["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
            if csrf:
                hdrs["X-CSRF-Token"] = csrf
            c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=hdrs)
            resp = c.getresponse()
            raw = resp.read()
            c.close()
            nc = dict(cookies or {})
            for h, v in resp.getheaders():
                if h.lower() == "set-cookie":
                    kv = v.split(";", 1)[0]
                    if "=" in kv:
                        ck, cv = kv.split("=", 1)
                        nc[ck.strip()] = cv.strip()
            return resp.status, json.loads(raw or "{}"), nc

        cookies = {}
        _, c1, cookies = req("GET", "/api/auth/csrf", cookies=cookies)
        st, _, cookies = req("POST", "/api/auth/login", {"email": "r21b@example.com", "password": "StrongPass99!"}, cookies=cookies, csrf=c1["csrf_token"])
        assert st == 200
        _, c2, cookies = req("GET", "/api/auth/csrf", cookies=cookies)
        csrf = c2["csrf_token"]

        # 1. Invalid variant_index rejected with 400
        for bad in (-1, 3, "abc", True):
            st_bad, err_bad, cookies = req(
                "POST",
                "/api/generate",
                {"prompt": "10 marla house 35x65, 2 storey, 4 bedrooms, kitchen, car porch", "prompt_only": True, "variant_index": bad},
                cookies=cookies,
                csrf=csrf,
            )
            assert st_bad == 400
            assert err_bad["success"] is False

        st_job_bad, _, cookies = req(
            "POST",
            "/api/generate_job",
            {"prompt": "10 marla house 35x65, 2 storey, 4 bedrooms, kitchen, car porch", "prompt_only": True, "variant_index": 9},
            cookies=cookies,
            csrf=csrf,
        )
        assert st_job_bad == 400

        # 2. /api/layout_options returns 3 distinct valid options
        st_opt, opts_res, cookies = req(
            "POST",
            "/api/layout_options",
            {"prompt": "10 marla house 35x65, CDA Islamabad, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch"},
            cookies=cookies,
            csrf=csrf,
        )
        assert st_opt == 200
        assert opts_res["success"] is True
        assert len(opts_res["options"]) == 3

        # 3. Old call without variant_index still works (defaults to 0)
        st_def, res_def, cookies = req(
            "POST",
            "/api/generate",
            {"prompt": "5 marla house 25x45, 2 storey, 1 ground bedroom, 2 first floor bedrooms, kitchen, car porch", "prompt_only": True},
            cookies=cookies,
            csrf=csrf,
        )
        assert st_def == 200
        assert res_def["variant_index"] == 0
        assert res_def["concept"]["id"] == "classic"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(tmp_dir, ignore_errors=True)
