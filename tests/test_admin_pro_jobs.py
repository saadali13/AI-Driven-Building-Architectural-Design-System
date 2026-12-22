"""GET /api/admin/pro_jobs: every professional job with owner and bids, admin only, Postgres-safe cursors."""
from __future__ import annotations

import time
from contextlib import contextmanager

import pytest

from store import admin_api, db, pro_work


class _PgLikeCursor:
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


@pytest.fixture()
def seeded(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    pro_work.init_pro_tables()
    now = time.time()
    with db.connect() as c:
        for uid, role, name in ((1, "homeowner", "Ayesha Khan"), (2, "architect", "Tariq"), (3, "contractor", "Bilal"),
                                (9, "admin", "Admin")):
            c.execute("INSERT INTO users(id, email, name, role, pw_hash, created_at) VALUES(?,?,?,?, 'x', ?)",
                      (uid, f"u{uid}@test.pk", name, role, now))
        for jid, status in ((1, "open"), (2, "awarded"), (3, "closed")):
            c.execute("INSERT INTO pro_jobs(id, owner_id, title, city, status, created_at, updated_at) "
                      "VALUES(?, 1, ?, 'Lahore', ?, ?, ?)", (jid, f"Job {jid}", status, now + jid, now + jid))
        c.execute("INSERT INTO pro_bids(job_id, pro_id, amount, days, status, created_at, updated_at) "
                  "VALUES(2, 2, 500000, 20, 'accepted', ?, ?)", (now, now))
        c.execute("INSERT INTO pro_bids(job_id, pro_id, amount, days, status, created_at, updated_at) "
                  "VALUES(2, 3, 450000, 30, 'rejected', ?, ?)", (now, now))
    real = db.connect

    @contextmanager
    def fake():
        with real() as con:
            yield _PgLikeConnection(con)
    monkeypatch.setattr(admin_api, "connect", fake)
    return {"admin": {"id": 9, "role": "admin", "scopes": ["super_admin"]},
            "home": {"id": 1, "role": "homeowner"}}


def test_admin_sees_all_jobs_with_bids(seeded):
    st, body, _ = admin_api.handle("GET", "/api/admin/pro_jobs", {}, {}, seeded["admin"])
    assert st == 200 and body["success"] and body["total"] == 3
    j2 = next(i for i in body["items"] if i["id"] == 2)
    assert j2["status"] == "awarded" and j2["bids_count"] == 2 and j2["lowest_bid"] == 450000
    assert j2["owner_name"] == "Ayesha Khan" and "***@" in j2["owner_email_masked"]
    assert {b["pro_name"] for b in j2["bids"]} == {"Tariq", "Bilal"}
    assert body["status_counts"] == {"open": 1, "awarded": 1, "closed": 1}


def test_filters_and_access(seeded):
    st, body, _ = admin_api.handle("GET", "/api/admin/pro_jobs", {"status": "closed"}, {}, seeded["admin"])
    assert [i["id"] for i in body["items"]] == [3]
    st, body, _ = admin_api.handle("GET", "/api/admin/pro_jobs", {"q": "job 1"}, {}, seeded["admin"])
    assert [i["id"] for i in body["items"]] == [1]
    assert admin_api.handle("GET", "/api/admin/pro_jobs", {}, {}, seeded["home"])[0] == 403
    assert admin_api.handle("GET", "/api/admin/pro_jobs", {}, {}, None)[0] == 401
