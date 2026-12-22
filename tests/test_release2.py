"""store/release2.py: budget, vault, tracker, validation, team & equipment - owner checks on every endpoint."""
from __future__ import annotations

import base64
import json
import time

import pytest

from store import db, pro_work, release2

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
DXF = b"  0\nSECTION\n  2\nHEADER\n  0\nENDSEC\n  0\nEOF\n"


class _PgLikeCursor:
    """Like store.db's Postgres cursor: NOT iterable, only fetchone/fetchall/lastrowid (catches SQLite-only code)."""
    def __init__(self, cur):
        self._cur, self.lastrowid, self.rowcount = cur, cur.lastrowid, cur.rowcount

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()


class _PgLikeConnection:
    def __init__(self, con):
        self._con = con

    def execute(self, sql, params=()):
        return _PgLikeCursor(self._con.execute(sql, params))


@pytest.fixture(autouse=True)
def postgres_like_cursors(monkeypatch):
    from contextlib import contextmanager
    real = db.connect

    @contextmanager
    def fake():
        with real() as con:
            yield _PgLikeConnection(con)
    monkeypatch.setattr(release2, "connect", fake)


def call(method, path, user, payload=None, query=None):
    return release2.handle_release2(method, path, query or {}, payload or {}, user)


@pytest.fixture()
def users(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    web = tmp_path / "web_generated"
    monkeypatch.setattr(release2, "_WEB", web)
    pro_work.init_pro_tables()
    release2.init_release2_tables()
    now = time.time()
    with db.connect() as c:
        for uid, role in ((1, "homeowner"), (2, "homeowner"), (3, "architect"), (4, "contractor"), (5, "contractor")):
            c.execute("INSERT INTO users(id, email, name, role, pw_hash, created_at) VALUES(?,?,?,?, 'x', ?)",
                      (uid, f"u{uid}@test.pk", f"User {uid}", role, now))
        for uid, kind in ((3, "architect"), (4, "contractor"), (5, "contractor")):
            c.execute("INSERT INTO verifications(id, user_id, kind, status, submitted_at, decided_at, created_at, "
                      "updated_at) VALUES(?,?,?, 'approved', ?,?,?,?)", (f"v{uid}", uid, kind, now, now, now, now))
        design = {"project_id": "d_one", "covered_area_sqft": 3600, "floors": 2, "images": {"plan": "x"}}
        c.execute("INSERT INTO projects(root_id, owner_id, title, brief, latest_version, deleted, created_at, "
                  "updated_at) VALUES('p_one', 1, 'House one', '', 1, 0, ?, ?)", (now, now))
        c.execute("INSERT INTO versions(root_id, version, design_id, created_at, design_json) "
                  "VALUES('p_one', 1, 'd_one', ?, ?)", (now, json.dumps(design)))
        c.execute("INSERT INTO design_ids(design_id, root_id) VALUES('d_one', 'p_one')")
        c.execute("INSERT INTO project_shares(id, root_id, owner_id, user_id, message, created_at) "
                  "VALUES('s1', 'p_one', 1, 3, '', ?)", (now,))
        c.execute("INSERT INTO pro_contracts(client_id, pro_id, title, total, status, created_at, updated_at) "
                  "VALUES(1, 4, 'Build house one', 9000000, 'active', ?, ?)", (now, now))
        c.execute("INSERT INTO pro_milestones(contract_id, title, amount, status, created_at, updated_at) "
                  "VALUES(1, 'Foundation', 2000000, 'approved', ?, ?)", (now, now))
        c.execute("INSERT INTO pro_milestones(contract_id, title, amount, status, created_at, updated_at) "
                  "VALUES(1, 'Structure', 3000000, 'submitted', ?, ?)", (now, now))
        c.execute("INSERT INTO pro_site_logs(contract_id, author_id, date, stage, percent, note, created_at, "
                  "updated_at) VALUES(1, 4, '2026-12-08', 'foundation', 30, 'Footings poured', ?, ?)", (now, now))
    lay = web / "d_one"
    lay.mkdir(parents=True)
    (lay / "layout_geometry.json").write_text(json.dumps({
        "covered_area_sqft": 3600, "bylaw_context": {"city": "Islamabad / Rawalpindi"},
        "floors": [{"rooms": [{"type": "bedroom"}, {"type": "bathroom"}]}, {"rooms": [{"type": "bedroom"}]}],
        "rules_applied": {"authority": "DHA_ISB_RWP", "city": "Islamabad", "source_quality": "primary", "items": [
            {"label": "Front setback", "met": True, "verified": True},
            {"label": "Rear setback", "met": False, "verified": True},
            {"label": "Storeys", "met": True, "verified": False}]},
    }))
    u = lambda i, r: {"id": i, "email": f"u{i}@test.pk", "name": f"User {i}", "role": r}
    return {"h1": u(1, "homeowner"), "h2": u(2, "homeowner"), "arch": u(3, "architect"),
            "con": u(4, "contractor"), "con2": u(5, "contractor")}


def test_signed_out_is_401_and_unknown_path_404(users):
    assert call("GET", "/api/r2/budget", None)[0] == 401
    assert call("GET", "/api/r2/nothing", users["h1"])[0] == 404


def test_designs_owner_and_shared(users):
    st, body, _ = call("GET", "/api/r2/designs", users["h1"])
    assert st == 200 and [d["project_id"] for d in body["designs"]] == ["p_one"]
    assert body["designs"][0]["relation"] == "owner"
    assert body["designs"][0]["has_drawings"] is True
    st, body, _ = call("GET", "/api/r2/designs", users["arch"])
    assert body["designs"][0]["relation"] == "shared"
    st, body, _ = call("GET", "/api/r2/designs", users["h2"])
    assert body["count"] == 0


def test_budget_crud_and_ownership(users):
    st, body, _ = call("POST", "/api/r2/budget", users["h1"],
                       {"project_id": "p_one", "category": "finishing", "title": "Tiles", "planned_pkr": "1,200,000",
                        "spent_pkr": 300000, "paid_on": "2026-12-01"})
    assert st == 200 and body["item"]["planned_pkr"] == 1200000
    rid = body["item"]["id"]
    st, body, _ = call("GET", "/api/r2/budget", users["h1"], query={"project_id": "p_one"})
    assert body["summary"]["remaining_pkr"] == 900000
    # someone else cannot read the design's budget, edit or delete the line
    assert call("GET", "/api/r2/budget", users["h2"], query={"project_id": "p_one"})[0] == 403
    assert call("POST", "/api/r2/budget", users["h2"], {"id": rid, "title": "x"})[0] == 403
    assert call("POST", "/api/r2/budget/delete", users["h2"], {"id": rid})[0] == 403
    # bad values
    assert call("POST", "/api/r2/budget", users["h1"], {"title": "x", "planned_pkr": -5})[0] == 422
    assert call("POST", "/api/r2/budget", users["h1"], {"title": ""})[0] == 422
    assert call("POST", "/api/r2/budget", users["h1"], {"title": "x", "paid_on": "1/2/26"})[0] == 422
    assert call("POST", "/api/r2/budget/delete", users["h1"], {"id": rid})[0] == 200


def test_budget_import_from_cost_engine_keeps_user_lines(users):
    call("POST", "/api/r2/budget", users["h1"], {"project_id": "p_one", "title": "Architect fee", "planned_pkr": 500000,
                                                 "category": "design_fees"})
    st, body, _ = call("POST", "/api/r2/budget/import", users["h1"], {"project_id": "p_one"})
    assert st == 200, body
    cats = {i["category"] for i in body["items"]}
    assert {"grey_structure", "labour", "finishing", "design_fees"} <= cats
    assert body["estimate"]["city"] == "Islamabad"
    n = len(body["items"])
    st, body, _ = call("POST", "/api/r2/budget/import", users["h1"], {"project_id": "p_one"})
    assert len(body["items"]) == n                      # re-import replaces, does not duplicate
    assert call("POST", "/api/r2/budget/import", users["h2"], {"project_id": "p_one"})[0] == 403


def test_vault_upload_types_access_and_delete(users):
    b64 = lambda b: base64.b64encode(b).decode()
    st, body, _ = call("POST", "/api/r2/vault/upload", users["h1"],
                       {"project_id": "p_one", "title": "Allotment letter", "kind": "plot", "file_name": "a.pdf",
                        "data_base64": b64(PDF)})
    assert st == 200 and body["file"]["mime"] == "application/pdf"
    fid = body["file"]["id"]
    assert "stored_name" not in body["file"]
    assert call("POST", "/api/r2/vault/upload", users["h1"], {"title": "x", "file_name": "a.exe",
                                                               "data_base64": b64(b"MZ" + b"0" * 50)})[0] == 422
    assert call("POST", "/api/r2/vault/upload", users["h1"], {"title": "d", "file_name": "p.dxf",
                                                               "data_base64": b64(DXF)})[0] == 200
    # the shared architect can read the design's file and add one; another homeowner cannot
    st, data, ctype = call("GET", "/api/r2/vault/file", users["arch"], query={"id": str(fid)})
    assert st == 200 and data == PDF and ctype == "application/pdf"
    assert call("GET", "/api/r2/vault/file", users["h2"], query={"id": str(fid)})[0] == 404
    assert call("POST", "/api/r2/vault/upload", users["arch"], {"project_id": "p_one", "title": "Plan", "kind": "drawing",
                                                                 "file_name": "p.png", "data_base64": b64(PNG)})[0] == 200
    assert call("POST", "/api/r2/vault/upload", users["h2"], {"project_id": "p_one", "title": "x", "file_name": "p.png",
                                                               "data_base64": b64(PNG)})[0] == 403
    st, body, _ = call("GET", "/api/r2/vault", users["h1"], query={"project_id": "p_one"})
    assert body["count"] == 2 and {f["mine"] for f in body["files"]} == {True, False}
    assert call("POST", "/api/r2/vault/delete", users["arch"], {"id": fid})[0] == 403
    assert call("POST", "/api/r2/vault/delete", users["h1"], {"id": fid})[0] == 200
    assert call("GET", "/api/r2/vault/file", users["h1"], query={"id": str(fid)})[0] == 404


def test_tracker_both_sides_and_strangers(users):
    st, body, _ = call("GET", "/api/r2/tracker", users["h1"])
    c = body["contracts"][0]
    assert c["my_side"] == "client" and c["progress"]["milestones_approved"] == 1
    assert c["progress"]["percent_milestones"] == 50.0 and c["progress"]["latest_stage"] == "foundation"
    st, body, _ = call("GET", "/api/r2/tracker", users["con"])
    assert body["contracts"][0]["my_side"] == "professional"
    assert call("GET", "/api/r2/tracker", users["h2"])[1]["count"] == 0


def test_validation_report(users):
    st, body, _ = call("GET", "/api/r2/validation", users["arch"])
    r = body["reports"][0]
    assert r["available"] and r["met_count"] == 2 and r["failed"] == ["Rear setback"] and r["verified_count"] == 2
    assert call("GET", "/api/r2/validation", users["h1"], query={"filter": "failed"})[1]["count"] == 1
    assert call("GET", "/api/r2/validation", users["h2"])[1]["count"] == 0


def test_team_and_equipment_contractor_only(users):
    assert call("GET", "/api/r2/team", users["h1"])[0] == 403
    st, body, _ = call("POST", "/api/r2/team", users["con"], {"name": "Akram", "trade": "mason", "phone": "+92 300 1234567",
                                                              "daily_rate_pkr": 2500, "contract_id": 1})
    assert st == 200 and body["member"]["contract_id"] == 1
    mid = body["member"]["id"]
    assert call("POST", "/api/r2/team", users["con2"], {"name": "x", "contract_id": 1})[0] == 403   # not their contract
    assert call("POST", "/api/r2/team", users["con2"], {"id": mid, "name": "x"})[0] == 403
    assert call("POST", "/api/r2/team/delete", users["con2"], {"id": mid})[0] == 403
    assert call("GET", "/api/r2/team", users["con2"])[1]["count"] == 0
    assert call("POST", "/api/r2/team", users["con"], {"name": "x", "phone": "call me"})[0] == 422
    assert call("GET", "/api/r2/team", users["con"])[1]["summary"]["daily_cost_pkr"] == 2500

    st, body, _ = call("POST", "/api/r2/equipment", users["con"], {"name": "Mixer", "status": "on_site", "contract_id": 1})
    assert st == 200 and body["item"]["contract_id"] == 1
    st, body, _ = call("POST", "/api/r2/equipment", users["con"], {"id": body["item"]["id"], "name": "Mixer",
                                                                   "status": "maintenance", "contract_id": 1})
    assert body["item"]["contract_id"] is None              # only on_site items stay tied to a contract
    assert call("POST", "/api/r2/equipment", users["con"], {"name": "x", "status": "lost"})[0] == 422
    assert call("POST", "/api/r2/equipment/delete", users["con2"], {"id": body["item"]["id"]})[0] == 403
    assert call("GET", "/api/r2/equipment", users["con"])[1]["summary"]["maintenance"] == 1
