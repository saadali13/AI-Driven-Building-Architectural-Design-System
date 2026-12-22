"""Drawings and uploads are kept in the database as well as on disk (SQLite here, Neon in production)."""
import os

import pytest


@pytest.fixture()
def fs(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.setenv("ARCHAI_OUTPUT_DIR", str(tmp_path / "output"))
    monkeypatch.setenv("ARCHAI_FILE_STORE_SYNC", "1")
    from store import db, file_store
    monkeypatch.setattr(db, "db_path", lambda: tmp_path / "t.db")
    file_store._READY.clear()
    file_store._SAVED.clear()
    return file_store


def test_write_through_and_read_back_after_disk_loss(fs, tmp_path):
    p = tmp_path / "instance" / "uploads" / "vault" / "7" / "abc.pdf"
    fs.write_through(p, b"%PDF-1.4 hello", owner_id=7, kind="vault", mime="application/pdf")
    assert p.read_bytes() == b"%PDF-1.4 hello"
    assert fs.key_for(p) == "instance/uploads/vault/7/abc.pdf"
    p.unlink()                                   # a new server without the old disk
    assert fs.read_through(p) == b"%PDF-1.4 hello"
    assert p.exists()                             # the disk cache is back
    files = fs.list_for_owner(7)
    assert files and files[0]["kind"] == "vault" and files[0]["size"] == 14


def test_design_folder_sync_keeps_owner_and_project(fs, tmp_path):
    d = tmp_path / "output" / "web_generated" / "archi_x_1"
    d.mkdir(parents=True)
    (d / "plan.png").write_bytes(b"\x89PNG....")
    (d / "layout_geometry.json").write_bytes(b"{}")
    assert fs.sync_design_folder("archi_x_1", owner_id=3, root_id="archi_x_1") == 2
    rows = {r["path"]: r for r in fs.list_for_owner(3)}
    assert rows["output/web_generated/archi_x_1/plan.png"]["kind"] == "drawing"
    assert rows["output/web_generated/archi_x_1/layout_geometry.json"]["kind"] == "work"
    assert rows["output/web_generated/archi_x_1/plan.png"]["root_id"] == "archi_x_1"
    assert fs.usage()["files"] == 2


def test_paths_outside_the_folders_are_not_stored(fs, tmp_path):
    assert fs.key_for(tmp_path / "elsewhere" / "x.png") is None
    assert fs.path_for("output/../secret") is None
    assert fs.read_through(tmp_path / "elsewhere" / "x.png") is None


def test_too_big_or_switched_off(fs, monkeypatch):
    monkeypatch.setenv("ARCHAI_FILE_DB_MAX_MB", "0.00001")
    assert fs.save("output/web_generated/a/b.png", b"x" * 100) is False
    monkeypatch.setenv("ARCHAI_FILE_DB_MAX_MB", "25")
    monkeypatch.setenv("ARCHAI_FILES_IN_DB", "0")
    assert fs.save("output/web_generated/a/b.png", b"x") is False


def test_remember_served_stores_once(fs, tmp_path):
    p = tmp_path / "output" / "web_generated" / "d1" / "sheet.png"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"img")
    fs.remember_served(p, b"img", 5, "d1")
    assert fs.exists("output/web_generated/d1/sheet.png")
    assert fs.load("output/web_generated/d1/sheet.png") == (b"img", "image/png")


def test_backfill_skips_stored_files(fs, tmp_path):
    d = tmp_path / "output" / "web_generated" / "d2"
    d.mkdir(parents=True)
    (d / "a.png").write_bytes(b"1")
    v = tmp_path / "instance" / "uploads" / "vault" / "9"
    v.mkdir(parents=True)
    (v / "f.pdf").write_bytes(b"2")
    first = fs.backfill(lambda did: (11, did))
    assert first["saved"] == 2
    assert fs.backfill(lambda did: (11, did))["saved"] == 0
    owners = {r["path"]: r for r in fs.list_for_owner(11)}
    assert "output/web_generated/d2/a.png" in owners
    assert fs.list_for_owner(9)[0]["kind"] == "vault"


def test_drawings_switch_and_cap(fs, monkeypatch):
    monkeypatch.setenv("ARCHAI_DRAWINGS_IN_DB", "0")
    assert fs.save("output/web_generated/a/p.png", b"x", kind="drawing") is False
    assert fs.save("instance/uploads/vault/1/f.pdf", b"x", owner_id=1, kind="vault") is True
    monkeypatch.setenv("ARCHAI_DRAWINGS_IN_DB", "1")
    monkeypatch.setenv("ARCHAI_FILE_DB_CAP_MB", "0.00001")       # about 10 bytes
    fs._USAGE.update(bytes=0, at=0.0)
    assert fs.save("instance/uploads/vault/1/big.pdf", b"y" * 500, owner_id=1, kind="vault") is False
