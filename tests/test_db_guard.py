def test_prod_url_ignored(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@prod.example.com:5432/postgres")
    from store import db
    assert db.backend() == "sqlite"


def test_unreachable_database_fails_loudly_no_silent_sqlite(monkeypatch, tmp_path):
    """If Postgres is configured but down, requests must fail - never quietly write to a local SQLite file."""
    import pytest
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "inst"))
    bad = "postgresql://u:p@127.0.0.1:1/none?connect_timeout=1"
    monkeypatch.setenv("ARCHAI_TEST_DATABASE_URL", bad)
    monkeypatch.setenv("DATABASE_URL", bad)
    monkeypatch.delenv("ARCHAI_USE_SQLITE", raising=False)
    from store import db
    db._POOL = None
    with pytest.raises(db.DatabaseUnavailable):
        with db.connect() as con:
            con.execute("SELECT 1")
    assert not (tmp_path / "inst" / "archicraft_app.db").exists()


def test_errors_inside_a_transaction_are_not_swallowed(monkeypatch, tmp_path):
    import pytest
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "inst"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import db
    with pytest.raises(ZeroDivisionError):
        with db.connect() as con:
            con.execute("SELECT 1")
            1 / 0
