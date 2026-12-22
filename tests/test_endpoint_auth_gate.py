"""Endpoints that spend AI credits, run the engine, write files or render a project refuse anonymous calls
(real server on a spare port, local SQLite, AI off). Also checks the security headers."""
import json, os, socket, subprocess, sys, tempfile, time, urllib.request, urllib.error
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@pytest.fixture(scope="module")
def base():
    tmp = tempfile.mkdtemp(); port = _free_port()
    env = dict(os.environ, ARCHAI_REQUIRE_AUTH="1", ARCHAI_USE_SQLITE="1", DATABASE_URL="",
               ARCHAI_INSTANCE_DIR=os.path.join(tmp, "instance"), ARCHAI_LLM_OFF="1",
               GEMINI_API_KEY="", ANTHROPIC_API_KEY="")
    p = subprocess.Popen([sys.executable, "-c", f"import api_server; api_server.start_server({port})"], cwd=REPO,
                         env=env, stdout=open(os.path.join(tmp, "server.log"), "a"), stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    for _ in range(240):
        try:
            urllib.request.urlopen(url + "/api/status", timeout=1); break
        except Exception:
            time.sleep(0.5)
    else:
        p.kill(); pytest.skip("server did not start")
    yield url
    p.kill()


def _call(url, method, path, body=None):
    req = urllib.request.Request(url + path, method=method, data=json.dumps(body or {}).encode() if method == "POST" else None,
                                 headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=30); return r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers)


@pytest.mark.parametrize("path", ["/api/brief/read", "/api/brief/interview", "/api/gemini/market-rates", "/api/script/run",
                                  "/api/cost-estimation", "/api/cost/estimate", "/api/export/dxf", "/api/export/pdf",
                                  "/api/design/style", "/api/generate"])
def test_anonymous_post_refused(base, path):
    assert _call(base, "POST", path, {"prompt": "5 marla house", "project_id": "x"})[0] == 401


@pytest.mark.parametrize("path", ["/api/elevation?project_id=x&style=modern", "/api/export/status?plan_id=../../x",
                                  "/api/fronts?project_id=x"])
def test_anonymous_get_refused(base, path):
    assert _call(base, "GET", path)[0] == 401


def test_security_headers(base):
    st, h = _call(base, "GET", "/api/status")
    assert st == 200
    assert h.get("X-Content-Type-Options") == "nosniff" and h.get("X-Frame-Options") == "DENY"
    assert "frame-ancestors 'none'" in h.get("Content-Security-Policy", "")
    assert "Python" not in h.get("Server", "")
