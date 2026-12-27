"""Accounts, persistent jobs and project versions (instance db in tmp_path; nothing under output/ or data/)."""
import time

import pytest


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    from store import accounts, jobs, projects
    return accounts, jobs, projects


def _design(did, status="PASS"):
    return {"project_id": did, "status": status, "success": True, "brief": "5 marla 2 storey",
            "project_title": "25' x 45' house", "plot": {"width_ft": 25, "length_ft": 45},
            "images": {"ground": f"/output/web_generated/{did}/g.png"},
            "scene3d_url": f"/output/web_generated/{did}/{did}_scene3d.json", "design_cost": {"total_pkr": 1}}


def test_register_login_logout(store):
    accounts, _, _ = store
    u = accounts.register("Saad@Example.com", "longpassword", "Saad")
    assert u["email"] == "saad@example.com" and u["role"] == "homeowner"
    with pytest.raises(accounts.AuthError):
        accounts.register("saad@example.com", "anotherpass1")
    with pytest.raises(accounts.AuthError):
        accounts.register("x@example.com", "short")
    with pytest.raises(accounts.AuthError):
        accounts.register("y@example.com", "longpassword", role="admin")   # never self-registered
    with pytest.raises(accounts.AuthError):
        accounts.login("saad@example.com", "wrongpassword")
    sess = accounts.login("saad@example.com", "longpassword")
    assert accounts.user_for_token(sess["token"])["id"] == u["id"]
    assert accounts.user_for_token("not-a-token") is None
    accounts.logout(sess["token"])
    assert accounts.user_for_token(sess["token"]) is None


def test_daily_quota(store, monkeypatch):
    accounts, _, _ = store
    monkeypatch.setenv("ARCHAI_DAILY_DESIGN_LIMIT", "2")
    from store import payments
    monkeypatch.setattr(payments, "_TABLES_READY", False)   # another test file may have made them in its own database
    payments.init_payment_tables()                                # the server makes these tables when it starts
    u = accounts.register("q@example.com", "longpassword")
    assert accounts.take_design_quota(u) is None
    assert accounts.take_design_quota(u) is None
    msg = accounts.take_design_quota(u)
    assert msg and "2 designs" in msg
    assert accounts.designs_used_today(u["id"]) == 2


def test_versions_chain_and_ownership(store):
    accounts, _, projects = store
    a = accounts.register("a@example.com", "longpassword")
    b = accounts.register("b@example.com", "longpassword")
    d1 = _design("archi_25x45_a_111111")
    r1 = projects.record_design(d1, owner_id=a["id"])
    assert r1 == {"root_id": "archi_25x45_a_111111", "version": 1} and d1["version"] == 1
    d2 = _design("archi_25x45_a_222222")            # an edit made from v1: new folder, same project
    r2 = projects.record_design(d2, owner_id=a["id"], root_hint="archi_25x45_a_111111", source="edit_in_place")
    assert r2 == {"root_id": "archi_25x45_a_111111", "version": 2}
    d3 = _design("archi_25x45_a_333333")            # an edit made from v2's own id resolves to the same root
    assert projects.record_design(d3, owner_id=a["id"], root_hint="archi_25x45_a_222222")["version"] == 3
    vs = projects.list_versions("archi_25x45_a_111111")
    assert [v["version"] for v in vs] == [1, 2, 3] and vs[1]["source"] == "edit_in_place"
    assert projects.design_id_for("archi_25x45_a_111111", 2) == "archi_25x45_a_222222"
    assert projects.load_version_design("archi_25x45_a_111111", 1)["project_id"] == "archi_25x45_a_111111"
    s = projects.summary("archi_25x45_a_111111")
    assert s["version"] == 3 and s["scene3d_url"].endswith("333333_scene3d.json") and s["design_id"].endswith("333333")
    # another account can neither see nor extend it
    assert not projects.can_access(b, "archi_25x45_a_111111", require_auth=True)
    assert projects.can_access(a, "archi_25x45_a_111111", require_auth=True)
    with pytest.raises(projects.AccessDenied):
        projects.record_design(_design("archi_25x45_b_444444"), owner_id=b["id"], root_hint="archi_25x45_a_111111")
    assert [p["project_id"] for p in projects.list_projects(owner_id=a["id"])] == ["archi_25x45_a_111111"]
    assert projects.list_projects(owner_id=b["id"]) == []
    projects.soft_delete("archi_25x45_a_111111")
    assert projects.list_projects(owner_id=a["id"]) == []
    assert projects.load_version_design("archi_25x45_a_111111", 1) is not None   # files are kept


def test_questions_and_refusals_are_not_versions(store):
    _, _, projects = store
    assert projects.record_design(_design("archi_x_1", status="NEEDS_USER_CHOICE")) is None
    assert projects.record_design(_design("archi_x_2", status="NO_VALID_DESIGN")) is None
    with pytest.raises(ValueError):
        projects.record_design(_design("../../etc/passwd"))


def test_anonymous_projects_closed_when_auth_required(store):
    _, _, projects = store
    projects.record_design(_design("archi_anon_1"))
    assert projects.can_access(None, "archi_anon_1", require_auth=False)
    assert not projects.can_access(None, "archi_anon_1", require_auth=True)


def _wait(jobs, job_id, timeout=10):
    t = time.time()
    while time.time() - t < timeout:
        j = jobs.get(job_id)
        if j["status"] in ("completed", "failed"):
            return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_job_runs_and_result_survives(store):
    _, jobs, projects = store
    jobs.create("job_t1", owner_id=None, request={"prompt": "x"})

    def work(cb):
        cb("solve", 40, "Solving the plan")
        d = _design("archi_job_1")
        projects.record_design(d)
        return d

    jobs.submit("job_t1", work)
    j = _wait(jobs, "job_t1")
    assert j["status"] == "completed" and j["progress"] == 100
    assert j["result"]["project_id"] == "archi_job_1" and j["result"]["version"] == 1   # loaded from the version file
    assert any(e.get("stage") == "solve" for e in j["events"])


def test_job_failure_and_restart_recovery(store):
    _, jobs, _ = store
    jobs.create("job_bad", request={})

    def bad(cb):
        raise ValueError("This does not look like a house brief.")

    jobs.submit("job_bad", bad)
    j = _wait(jobs, "job_bad")
    assert j["status"] == "failed" and "house brief" in j["error"]
    jobs.create("job_lost", request={})            # never submitted = still queued when the server "stopped"
    jobs.update("job_lost", status="running", progress=30)
    assert jobs.recover_interrupted() == 1
    j = jobs.get("job_lost")
    assert j["status"] == "failed" and "restarted" in j["error"]
