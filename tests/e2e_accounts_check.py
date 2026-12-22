"""End-to-end check of accounts, persistent jobs and versions against a real server (temporary data folder).
Run from the project folder:  python tests/e2e_accounts_check.py
Uses no LLM calls and never touches instance/ (it uses a temp folder)."""
import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error
from pathlib import Path

REPO = str(Path(__file__).resolve().parent.parent)
TMP = tempfile.mkdtemp(prefix="archicraft_e2e_")

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8766   # a free port, not your running 8000
BASE = f"http://127.0.0.1:{PORT}"
ENV = dict(os.environ, ARCHAI_REQUIRE_AUTH="1", ARCHAI_INSTANCE_DIR=os.path.join(TMP, "instance"), ARCHAI_LLM_OFF="1",
           ARCHAI_DAILY_DESIGN_LIMIT="5")


def start():
    p = subprocess.Popen([sys.executable, "-c", f"import api_server; api_server.start_server({PORT})"],
                         cwd=REPO, env=ENV, stdout=open(os.path.join(TMP, "server.log"), "a"), stderr=subprocess.STDOUT)
    for _ in range(120):
        try:
            urllib.request.urlopen(BASE + "/api/status", timeout=1)
            return p
        except Exception:
            time.sleep(0.5)
    raise SystemExit("server did not start")


def call(method, path, body=None, token=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}


def wait_job(job_id, token):
    while True:
        st, j = call("GET", f"/api/generate_status?job_id={job_id}", token=token)
        if st != 200 or j.get("status") in ("completed", "failed"):
            return st, j
        time.sleep(1)


def check(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + (f"  [{extra}]" if extra else ""))
    return bool(cond)


srv = start()
ok = True
try:
    st, a = call("POST", "/api/auth/register", {"email": "owner@example.com", "password": "longpassword", "name": "A"})
    ok &= check("register -> 201 + token", st == 201 and a.get("token"), st)
    st, b = call("POST", "/api/auth/register", {"email": "other@example.com", "password": "longpassword"})
    ta, tb = a["token"], b["token"]
    st, _ = call("POST", "/api/generate_job", {"prompt": "x", "prompt_only": True})
    ok &= check("generate without login -> 401", st == 401, st)
    st, _ = call("GET", "/api/projects")
    ok &= check("project list without login -> 401", st == 401, st)
    st, _ = call("POST", "/api/config/api-key", {"api_key": "x" * 30}, token=ta)
    ok &= check("non-admin cannot change the server key -> 403", st == 403, st)
    import socket
    sk = socket.create_connection(("127.0.0.1", PORT))
    sk.sendall(b"POST /api/brief/read HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\n"
               b"Content-Length: 3145728\r\n\r\n")
    st = int(sk.recv(200).split()[1]); sk.close()
    ok &= check("3 MB body -> 413", st == 413, st)

    t0 = time.time()
    st, j = call("POST", "/api/generate_job", {"prompt": "5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, lounge, car porch",
                                               "prompt_only": True}, token=ta)
    ok &= check("generate_job -> 202 queued", st == 202 and j.get("status") == "queued", st)
    st, j = wait_job(j["job_id"], ta)
    res = j.get("result") or {}
    root = res.get("root_project_id")
    ok &= check("job completed with a saved v1", j.get("status") == "completed" and res.get("version") == 1 and root,
                f"{time.time() - t0:.0f}s {j.get('status')} {j.get('error')}")
    st, lst = call("GET", "/api/projects", token=ta)
    ok &= check("owner's list has the project with its 3D scene", st == 200 and len(lst) == 1
                and lst[0]["project_id"] == root and lst[0].get("scene3d_url"), len(lst) if isinstance(lst, list) else lst)
    st, lstb = call("GET", "/api/projects", token=tb)
    ok &= check("other account's list is empty", st == 200 and lstb == [], lstb)
    st, _ = call("GET", f"/api/project?project_id={root}", token=tb)
    ok &= check("other account cannot open it -> 404", st == 404, st)
    st, _ = call("POST", "/api/regenerate", {"plan_id": root, "prompt": res.get("brief"), "base_version": 1,
                                              "mode": "REGENERATE_COMPLETE", "improvement_text": ""}, token=tb)
    ok &= check("other account cannot edit it -> 404", st == 404, st)

    st, v2 = call("POST", "/api/regenerate", {"plan_id": root, "prompt": res.get("brief"), "base_version": 1,
                                               "mode": "REGENERATE_COMPLETE", "improvement_text": "",
                                               "plot_width": 25, "plot_length": 45, "floors": 2}, token=ta)
    ok &= check("regenerate -> v2 of the same project", st == 200 and v2.get("version") == 2
                and v2.get("root_project_id") == root and v2.get("project_id") != root,
                f"{st} v={v2.get('version')} status={v2.get('status')} err={v2.get('error')}")
    st, p1 = call("GET", f"/api/project?project_id={root}&version=1", token=ta)
    st2, p2 = call("GET", f"/api/project?project_id={root}", token=ta)
    ok &= check("v1 and v2 both reopen from the server",
                st == 200 and st2 == 200 and p1["design"]["project_id"] == root and p2["version"] == 2
                and p2["design"]["project_id"] == v2.get("project_id") and len(p2["versions"]) == 2
                and p1["design"].get("scene3d_url") and p2["design"].get("scene3d_url"))
    st, me = call("GET", "/api/auth/me", token=ta)
    ok &= check("quota counted", st == 200 and me.get("designs_today") == 1, me.get("designs_today"))

    # restart during a running job: the job must report the interruption, not vanish
    st, j = call("POST", "/api/generate_job", {"prompt": "10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, 2 car porch",
                                               "prompt_only": True}, token=ta)
    jid = j["job_id"]
    time.sleep(3)
    srv.kill(); srv.wait()
    srv = start()
    st, j = call("GET", f"/api/generate_status?job_id={jid}", token=ta)
    ok &= check("after a restart the job reports the interruption", st == 200 and j.get("status") == "failed"
                and "restarted" in (j.get("error") or ""), f"{st} {j.get('status')} {j.get('error')}")
    st, lst = call("GET", "/api/projects", token=ta)
    ok &= check("projects survive the restart", st == 200 and len(lst) == 1 and lst[0]["version"] == 2)
    st, j = call("POST", "/api/auth/login", {"email": "owner@example.com", "password": "wrong-password"})
    ok &= check("wrong password -> 401", st == 401, st)
finally:
    srv.kill()
print("ALL PASS" if ok else f"SOME FAILED (server log: {TMP})")
