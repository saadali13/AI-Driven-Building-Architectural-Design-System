"""Same store tests against PostgreSQL (e.g. a local Postgres or a Supabase test database).

Skipped unless ARCHAI_TEST_DATABASE_URL is set. The tables in that database are TRUNCATED before each
test, so never point it at the production database.
"""
import os

import pytest

PG_URL = os.environ.get("ARCHAI_TEST_DATABASE_URL", "").strip()
pytestmark = pytest.mark.skipif(not PG_URL, reason="ARCHAI_TEST_DATABASE_URL not set")

from tests.test_store import *  # noqa: F401,F403  (re-run every store test on Postgres)


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.setenv("DATABASE_URL", PG_URL)
    from store import accounts, db, jobs, projects
    with db.connect() as con:
        con.execute("TRUNCATE " + ", ".join(db.TABLES) + " RESTART IDENTITY")
    return accounts, jobs, projects


def test_backend_is_postgres(store):
    from store import db
    assert db.backend() == "postgres" and db.describe().startswith("postgres:")
    assert "@" not in db.describe()          # never leaks the password


def test_daily_quota_holds_under_concurrency(store, monkeypatch):
    """Read-then-write blocks must not interleave on Postgres (they are serialised like SQLite's BEGIN IMMEDIATE)."""
    import concurrent.futures as cf
    accounts, _, _ = store
    monkeypatch.setenv("ARCHAI_DAILY_DESIGN_LIMIT", "20")
    u = accounts.register("race@example.com", "longpassword", "Race")
    with cf.ThreadPoolExecutor(12) as ex:
        res = list(ex.map(lambda _: accounts.take_design_quota(u), range(40)))
    assert sum(r is None for r in res) == accounts.daily_limit() == accounts.designs_used_today(u["id"])


def test_tables_are_closed_to_api_roles(store):
    """Like Supabase's `anon` role: even with SELECT granted, row-level security returns no rows."""
    accounts, _, _ = store
    from store import db
    accounts.register("rls@example.com", "longpassword", "R")
    with db.connect() as con:
        con.execute("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon_test') "
                    "THEN CREATE ROLE anon_test; END IF; END $$")
        con.execute("GRANT SELECT ON users TO anon_test")
        con.execute("BEGIN")
        con.execute("SET LOCAL ROLE anon_test")
        n = con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        con.execute("ROLLBACK")
        rls = con.execute("SELECT relrowsecurity FROM pg_class WHERE relname='users'").fetchone()["relrowsecurity"]
    assert rls is True and n == 0


@pytest.fixture()
def pg_admin_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    monkeypatch.setenv("DATABASE_URL", PG_URL)
    from store import accounts, admin_api, db, settings
    with db.connect() as con:
        con.execute("TRUNCATE " + ", ".join(db.TABLES) + " RESTART IDENTITY")
    settings.invalidate()
    a1 = accounts.create_admin("boss@example.com", "verylongpassword1")
    a2 = accounts.create_admin("second@example.com", "verylongpassword2")
    u = accounts.register("user@example.com", "longpassword", "User")
    yield accounts, admin_api, settings, a1, a2, u
    settings.invalidate()


def test_admin_api_on_postgres(pg_admin_env):
    """The admin endpoints' SQL (upserts, joins, aggregates, two-person flow) on PostgreSQL."""
    from tests import test_admin_api as t
    for name in ("test_overview_and_users", "test_suspend_blocks_login_and_existing_sessions",
                 "test_two_person_rule_for_super_admin_grant", "test_settings_validate_and_are_enforced",
                 "test_projects_hide_restore_and_view_is_audited", "test_roles_matrix"):
        accounts, api, settings, a1, a2, u = pg_admin_env
        from store import db
        with db.connect() as con:
            con.execute("TRUNCATE " + ", ".join(db.TABLES) + " RESTART IDENTITY")
        settings.invalidate()
        env = (accounts, api, settings, accounts.create_admin("boss@example.com", "verylongpassword1"),
               accounts.create_admin("second@example.com", "verylongpassword2"),
               accounts.register("user@example.com", "longpassword", "User"))
        getattr(t, name)(env)


def test_admin_batch2_on_postgres(tmp_path, monkeypatch):
    """Batch 2 SQL (knowledge versions, templates, reports, two-person publish) on PostgreSQL."""
    import inspect
    from tests import test_admin_api_b2 as t
    monkeypatch.setenv("DATABASE_URL", PG_URL)
    monkeypatch.setenv("ARCHAI_TEST_PG_MODE", "1")
    from store import db
    for name in ("test_templates_validate_gate_publish", "test_regulation_change_needs_quote_and_second_admin",
                 "test_cost_change_rejected_is_not_applied", "test_reports_generate_and_signed_download",
                 "test_analytics_endpoints_answer"):
        with db.connect() as con:
            con.execute("TRUNCATE " + ", ".join(db.TABLES) + " RESTART IDENTITY")
        sub = tmp_path / name
        sub.mkdir()
        gen = t.env.__wrapped__(sub, monkeypatch) if hasattr(t.env, "__wrapped__") else None
        if gen is None:
            pytest.skip("fixture not reusable")
        env = next(gen)
        assert db.backend() == "postgres"
        try:
            getattr(t, name)(env)
        finally:
            try:
                next(gen)
            except StopIteration:
                pass


def test_community_on_postgres(tmp_path, monkeypatch):
    """Verification, marketplace, messaging/moderation and complaints SQL on PostgreSQL."""
    from tests import test_community as t
    monkeypatch.setenv("DATABASE_URL", PG_URL)
    monkeypatch.setenv("ARCHAI_TEST_PG_MODE", "1")
    from store import db
    for name in ("test_verification_journey", "test_marketplace_journey", "test_messaging_and_moderation",
                 "test_complaints_journey", "test_dashboard_queues_and_reports"):
        with db.connect() as con:
            con.execute("TRUNCATE " + ", ".join(db.TABLES) + " RESTART IDENTITY")
        sub = tmp_path / name
        sub.mkdir()
        gen = t.env.__wrapped__(sub, monkeypatch)
        env = next(gen)
        assert db.backend() == "postgres"
        try:
            getattr(t, name)(env)
        finally:
            try:
                next(gen)
            except StopIteration:
                pass
