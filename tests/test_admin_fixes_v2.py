import os
import time
import pytest
from store import admin_api, settings
from store.db import connect


def _make_admin():
    return {
        "id": 1,
        "email": "admin@test.local",
        "role": "admin",
        "scopes": ["super_admin", "moderator", "analyst", "support"],
    }


def test_admin_projects_list_batched_and_quality_watch_paginated(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    settings.invalidate()

    admin = _make_admin()
    with connect() as con:
        con.execute(
            "INSERT INTO users (id, email, name, role, pw_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (1, "admin@test.local", "Admin", "admin", "hash", time.time()),
        )
        con.execute(
            "INSERT INTO projects (root_id, owner_id, title, brief, latest_version, created_at, updated_at, deleted) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("proj_1", 1, "Test House", "5 marla", 2, time.time(), time.time(), 0),
        )
        con.execute(
            "INSERT INTO versions (root_id, version, design_id, status, created_at) VALUES (?, ?, ?, ?, ?)",
            ("proj_1", 1, "proj_1_v1", "PASS", time.time() - 10),
        )
        con.execute(
            "INSERT INTO versions (root_id, version, design_id, status, created_at) VALUES (?, ?, ?, ?, ?)",
            ("proj_1", 2, "proj_1_v2", "NO_VALID_DESIGN", time.time()),
        )
        con.execute(
            "INSERT INTO jobs (job_id, owner_id, status, stage, progress, error, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("job_fail_1", 1, "failed", "layout", 50, "timeout error", time.time() - 5, time.time()),
        )

    code, res, _ = admin_api.projects_list(admin, {"page": "1", "page_size": "25"}, {}, "127.0.0.1")
    assert code == 200
    assert res["total"] == 1
    assert res["items"][0]["versions"] == 2
    assert res["items"][0]["status"] == "NO_VALID_DESIGN"

    q_code, q_res, _ = admin_api.quality_watch(admin, {"page": "1", "page_size": "1"}, {}, "127.0.0.1")
    assert q_code == 200
    assert q_res["page"] == 1
    assert q_res["total"] == 2
    assert len(q_res["items"]) == 1
    assert "pattern" in q_res["items"][0]
    assert len(q_res["failed_job_reasons"]) == 1
    assert len(q_res["non_pass_versions"]) == 1

    s_code, s_res, _ = admin_api.settings_get(admin, {}, {}, "127.0.0.1")
    assert s_code == 200
    assert "database" in s_res["server_info"]
    assert "rag" in s_res["server_info"]
    assert "rag_ready" in s_res["server_info"]["rag"]


def test_quality_watch_includes_root_id_and_version(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    settings.invalidate()

    admin = _make_admin()
    with connect() as con:
        con.execute(
            "INSERT INTO users (id, email, name, role, pw_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (1, "admin@test.local", "Admin", "admin", "hash", time.time()),
        )
        con.execute(
            "INSERT INTO projects (root_id, owner_id, title, brief, latest_version, created_at, updated_at, deleted) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("proj_qw", 1, "Watch House", "10 marla", 1, time.time(), time.time(), 0),
        )
        con.execute(
            "INSERT INTO versions (root_id, version, design_id, status, created_at) VALUES (?, ?, ?, ?, ?)",
            ("proj_qw", 1, "proj_qw_v1", "FAILED", time.time()),
        )
        con.execute(
            "INSERT INTO jobs (job_id, owner_id, status, stage, progress, error, result, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "job_fail_qw",
                1,
                "failed",
                "layout",
                40,
                "solver crashed",
                '{"root_id": "proj_qw"}',
                time.time(),
                time.time(),
            ),
        )

    code, res, _ = admin_api.quality_watch(admin, {"page": "1", "page_size": "25"}, {}, "127.0.0.1")
    assert code == 200
    by_kind = {item["kind"]: item for item in res["items"]}
    assert by_kind["non_pass_version"]["root_id"] == "proj_qw"
    assert by_kind["non_pass_version"]["version"] == 1
    assert by_kind["failed_job"]["root_id"] == "proj_qw"


def test_system_status_and_rebuild(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    settings.invalidate()
    admin_api._SYSTEM_COUNTS_CACHE["at"] = 0.0

    # Verify Neon provider/region parsing without exposing connection string or credentials
    parsed = admin_api._parse_db_provider_region(
        "postgresql://dbuser:" + "fake_pass" + "@ep-cool-sun-1234.ap-southeast-1.aws.neon.tech/neondb?sslmode=require"
    )
    assert parsed["provider"] == "Neon PostgreSQL"
    assert parsed["region"] == "ap-southeast-1"

    with connect() as con:
        con.execute(
            "INSERT INTO users (id, email, name, role, pw_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (1, "admin@test.local", "Admin", "admin", "hash", time.time()),
        )
        con.execute(
            "INSERT INTO projects (root_id, owner_id, title, brief, latest_version, created_at, updated_at, deleted) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("proj_db", 1, "DB House", "5 marla", 2, time.time(), time.time(), 0),
        )
        con.execute(
            "INSERT INTO versions (root_id, version, design_id, status, design_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("proj_db", 1, "proj_db_v1", "PASS", '{"rooms": []}', time.time()),
        )
        con.execute(
            "INSERT INTO versions (root_id, version, design_id, status, design_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("proj_db", 2, "proj_db_v2", "NO_VALID_DESIGN", None, time.time()),
        )

    steward = {**_make_admin(), "scopes": ["analyst", "data_steward"]}
    code, res, _ = admin_api.system_status(steward, {}, {}, "127.0.0.1")
    assert code == 200
    assert res["database"]["ok"] is True
    assert res["database"]["designs_stored"] == 1
    assert res["database"]["total_versions"] == 2
    assert res["database"]["table_counts"]["users"] == 1
    assert res["database"]["table_counts"]["projects"] == 1
    assert "supersecretpass" not in str(res)
    assert "data/rag_db" in res["rag"]["index_used"]
    assert res["rag"]["regulations_by_authority"].get("CDA") == 569

    from store import admin_api_b2

    assert ("POST", "system-status/rebuild") not in admin_api.ROUTES
    assert ("POST", "datasets/index/rebuild") in admin_api.ROUTES

    # Missing data_steward scope -> 403
    no_steward = {**_make_admin(), "scopes": ["analyst"]}
    with pytest.raises(admin_api.ApiError) as exc403:
        admin_api_b2.datasets_rebuild(
            no_steward, {}, {"reason": "Rebuild after regulation update"}, "127.0.0.1"
        )
    assert exc403.value.status == 403

    # Short reason -> 422
    with pytest.raises(admin_api.ApiError) as exc422:
        admin_api_b2.datasets_rebuild(
            steward, {}, {"reason": "too short"}, "127.0.0.1"
        )
    assert exc422.value.status == 422

    # Already running -> 409
    with admin_api_b2._REBUILD_LOCK:
        admin_api_b2._REBUILD_STATE["running"] = True
    try:
        with pytest.raises(admin_api.ApiError) as exc409:
            admin_api_b2.datasets_rebuild(
                steward, {}, {"reason": "Rebuild after regulation update"}, "127.0.0.1"
            )
        assert exc409.value.status == 409
    finally:
        with admin_api_b2._REBUILD_LOCK:
            admin_api_b2._REBUILD_STATE["running"] = False

    # Authorized rebuild returns 202 and writes audit row (no fake rebuild_fn)
    monkeypatch.setattr(
        admin_api_b2,
        "_run_vector_rebuild_job",
        lambda live_dir=None, backend="auto": admin_api_b2._REBUILD_STATE.update({"running": False}),
    )
    c202, r202, _ = admin_api_b2.datasets_rebuild(
        steward, {}, {"reason": "Rebuild after regulation update"}, "127.0.0.1"
    )
    assert c202 == 202
    assert r202["success"] is True
    with connect() as con:
        audit_row = con.execute(
            "SELECT action, reason FROM audit_log WHERE action = ? ORDER BY id DESC LIMIT 1",
            ("rag.rebuild",),
        ).fetchone()
    assert audit_row is not None
    assert audit_row[0] == "rag.rebuild"
    with admin_api_b2._REBUILD_LOCK:
        admin_api_b2._REBUILD_STATE["running"] = False


def test_real_vector_rebuild_atomic_swap_and_failure_isolation(tmp_path, monkeypatch):
    import json
    from generation.rag import hybrid_rag, vector_store
    from store import admin_api_b2

    # Tiny real corpus
    docs_file = tmp_path / "docs.jsonl"
    tiny_docs = [
        {"collection": "LDA", "citation": {"document": "LDA 2024", "section": "4.1"}, "text": "10 marla front setback 10 feet"},
        {"collection": "CDA", "citation": {"document": "CDA 2024", "section": "2.3"}, "text": "1 kanal rear setback 10 feet and open to sky"},
        {"collection": "DHA_LAHORE", "citation": {"document": "DHA 2024", "section": "5.2"}, "text": "car porch height and stair mumty allowance"},
    ]
    docs_file.write_text("\n".join(json.dumps(d) for d in tiny_docs) + "\n", encoding="utf-8")
    monkeypatch.setattr(vector_store, "DOCS_PATH", str(docs_file))

    live_dir = tmp_path / "vector"
    # Build initial live index
    init_info = vector_store.build(backend="lsa", out_dir=str(live_dir))
    assert init_info["count"] == 3
    (live_dir / "marker.txt").write_text("old-live", encoding="utf-8")

    # Populate caches before rebuild
    vs_old = vector_store.VectorStore.get(str(live_dir))
    assert str(live_dir) in vector_store.VectorStore._cache
    hybrid_rag._PLAN_CARDS_CACHE = [{"dummy": 1}]

    # Spy on vector_store.build to verify live_dir is untouched WHILE building
    real_build = vector_store.build
    observed_during_build = {}

    def spy_build(backend="auto", out_dir=None):
        observed_during_build["marker_exists"] = (live_dir / "marker.txt").exists()
        observed_during_build["out_dir"] = out_dir
        return real_build(backend=backend, out_dir=out_dir)

    monkeypatch.setattr(vector_store, "build", spy_build)

    with admin_api_b2._REBUILD_LOCK:
        admin_api_b2._REBUILD_STATE["running"] = True
    admin_api_b2._run_vector_rebuild_job(live_dir=str(live_dir), backend="lsa")

    assert observed_during_build["marker_exists"] is True
    assert observed_during_build["out_dir"] != str(live_dir)
    assert admin_api_b2._REBUILD_STATE["running"] is False
    assert admin_api_b2._REBUILD_STATE["last_error"] is None
    assert "completed" in (admin_api_b2._REBUILD_STATE["last_result"] or "")
    # Swap happened only after verification; old moved to _prev; caches cleared
    assert not (live_dir / "marker.txt").exists()
    assert (tmp_path / "vector_prev" / "marker.txt").exists()
    assert str(live_dir) not in vector_store.VectorStore._cache
    assert hybrid_rag._PLAN_CARDS_CACHE is None
    vs_new = vector_store.VectorStore.get(str(live_dir))
    assert vs_new is not vs_old
    assert len(vs_new.vector_search("setback", k=2)) > 0

    # Failing build leaves live_dir untouched and cleans up temp dir
    (live_dir / "marker_after.txt").write_text("keep-me", encoding="utf-8")
    monkeypatch.setattr(vector_store, "build", lambda backend="auto", out_dir=None: (_ for _ in ()).throw(RuntimeError("boom")))

    with admin_api_b2._REBUILD_LOCK:
        admin_api_b2._REBUILD_STATE["running"] = True
    admin_api_b2._run_vector_rebuild_job(live_dir=str(live_dir), backend="lsa")

    assert admin_api_b2._REBUILD_STATE["running"] is False
    assert admin_api_b2._REBUILD_STATE["last_result"] == "failed"
    assert "RuntimeError: boom" in (admin_api_b2._REBUILD_STATE["last_error"] or "")
    assert (live_dir / "marker_after.txt").exists()
    assert not list(tmp_path.glob("vector_tmp_*"))
