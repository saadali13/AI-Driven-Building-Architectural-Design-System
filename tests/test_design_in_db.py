"""Designs are stored in the database (Supabase in production): every version keeps its full design JSON and the
user's own request, and versions saved earlier as files are copied in once by tools/backfill_designs.py."""
import json
import sqlite3

import pytest


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import projects, db
    return projects, db


def _design(did):
    return {"project_id": did, "status": "PASS", "success": True, "brief": "10 marla 2 storey 4 bedrooms",
            "project_title": "35' x 65' house", "images": {"ground": f"/output/{did}/g.png"},
            "floors_detail": [{"level": 0, "rooms": [{"name": "KITCHEN"}]}]}


def test_version_design_and_request_are_in_the_database(store):
    projects, db = store
    r1 = projects.record_design(_design("p1"), owner_id=7, source="generate")
    r2 = projects.record_design(_design("p2"), owner_id=7, root_hint="p1", source="refine",
                                summary="kitchen made 1 ft longer", request="make the kitchen 1 ft longer")
    assert (r1["version"], r2["version"]) == (1, 2)
    with db.connect() as con:
        row = con.execute("SELECT design_json, request_text FROM versions WHERE root_id='p1' AND version=2").fetchone()
    assert json.loads(row["design_json"])["project_id"] == "p2"
    assert row["request_text"] == "make the kitchen 1 ft longer"
    # the database copy is what is read back, even when the backup file is gone
    (db.instance_dir() / "designs" / "p1" / "v2.json").unlink()
    assert projects.load_version_design("p1", 2)["project_id"] == "p2"
    hist = projects.list_versions("p1")
    assert [h["request_text"] for h in hist] == ["", "make the kitchen 1 ft longer"]


def test_file_only_versions_are_moved_into_the_database(store):
    projects, db = store
    projects.record_design(_design("old1"), owner_id=3)
    with db.connect() as con:
        con.execute("UPDATE versions SET design_json=NULL WHERE root_id='old1'")
    assert projects.load_version_design("old1", 1)["project_id"] == "old1"      # served from the file
    with db.connect() as con:                                                     # reading never writes
        assert con.execute("SELECT design_json FROM versions WHERE root_id='old1'").fetchone()["design_json"] is None
    assert projects.backfill_design_json() == {"checked": 1, "copied": 1, "no_local_file": 0}
    with db.connect() as con:
        assert con.execute("SELECT design_json FROM versions WHERE root_id='old1'").fetchone()["design_json"]
    assert projects.backfill_design_json()["checked"] == 0                       # nothing left to copy


def test_project_list_reads_files_not_database_blobs(store):
    projects, db = store
    for i in range(3):
        projects.record_design(_design(f"lst{i}"), owner_id=9)
    (db.instance_dir() / "designs" / "lst1" / "v1.json").unlink()                # one only in the database
    cards = projects.list_projects(owner_id=9)
    assert sorted(c["project_id"] for c in cards) == ["lst0", "lst1", "lst2"]
    assert all(c["design_id"] for c in cards)
    assert projects.roots_for(["lst0", "nope", "../bad"]) == {"lst0": "lst0"}


def test_existing_database_gets_the_new_columns(tmp_path, monkeypatch):
    inst = tmp_path / "instance"
    inst.mkdir()
    con = sqlite3.connect(str(inst / "archicraft_app.db"))
    con.execute("CREATE TABLE versions (root_id TEXT NOT NULL, version INTEGER NOT NULL, design_id TEXT NOT NULL, "
                "status TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '', "
                "created_at REAL NOT NULL, PRIMARY KEY (root_id, version))")
    con.commit()
    con.close()
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(inst))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import db
    db._INITIALISED.discard(str(inst / "archicraft_app.db"))
    with db.connect() as c:
        cols = {r[1] for r in c.execute("PRAGMA table_info(versions)").fetchall()}
    assert {"request_text", "design_json"} <= cols
