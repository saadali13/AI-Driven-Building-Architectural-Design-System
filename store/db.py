"""Database connection + schema for the instance store.

Two backends, same SQL from the callers:
  * SQLite (default): instance/archicraft_app.db - zero setup, fine for one server.
  * PostgreSQL (e.g. Supabase): set DATABASE_URL in the environment / .env. Used server-side only; the
    browser never talks to the database. Requires `pip install "psycopg[binary]"`.

Callers write SQLite-style SQL ("?" placeholders, "BEGIN IMMEDIATE"); the Postgres adapter translates it.
"""
from __future__ import annotations

import logging
import os
import queue
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)


class DatabaseUnavailable(RuntimeError):
    """The configured database (DATABASE_URL) cannot be reached. Callers turn this into HTTP 503."""

ROOT_DIR = Path(__file__).resolve().parent.parent
_INIT_LOCK = threading.Lock()
_INITIALISED: set = set()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT 'homeowner',
    pw_hash TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    owner_id INTEGER,
    status TEXT NOT NULL,
    progress INTEGER NOT NULL DEFAULT 0,
    stage TEXT NOT NULL DEFAULT '',
    round INTEGER NOT NULL DEFAULT 0,
    gemini_call INTEGER NOT NULL DEFAULT 0,
    events TEXT NOT NULL DEFAULT '[]',
    result TEXT,
    error TEXT,
    request TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
    root_id TEXT PRIMARY KEY,
    owner_id INTEGER,
    title TEXT NOT NULL DEFAULT '',
    brief TEXT NOT NULL DEFAULT '',
    latest_version INTEGER NOT NULL DEFAULT 0,
    deleted INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS versions (
    root_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    design_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    request_text TEXT NOT NULL DEFAULT '',
    design_json TEXT,
    PRIMARY KEY (root_id, version)
);
CREATE TABLE IF NOT EXISTS design_ids (
    design_id TEXT PRIMARY KEY,
    root_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usage (
    user_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    designs INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day)
);
CREATE TABLE IF NOT EXISTS user_flags (
    user_id INTEGER PRIMARY KEY,
    scopes TEXT,
    suspended INTEGER NOT NULL DEFAULT 0,
    suspended_until REAL,
    suspended_reason TEXT,
    last_seen_at REAL
);
CREATE TABLE IF NOT EXISTS email_prefs (
    user_id INTEGER PRIMARY KEY,
    designs INTEGER NOT NULL DEFAULT 1,
    people INTEGER NOT NULL DEFAULT 1,
    updated_at REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL NOT NULL,
    actor_id INTEGER,
    actor_email TEXT NOT NULL DEFAULT '',
    scope TEXT NOT NULL DEFAULT '',
    action TEXT NOT NULL,
    target_type TEXT NOT NULL DEFAULT '',
    target_id TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    result TEXT NOT NULL DEFAULT 'success',
    details TEXT NOT NULL DEFAULT '{}',
    ip TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS pending_changes (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}',
    required_scope TEXT NOT NULL DEFAULT 'super_admin',
    created_by INTEGER,
    created_by_email TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    created_at REAL NOT NULL,
    decided_by INTEGER,
    decided_at REAL,
    decision_reason TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at REAL NOT NULL,
    updated_by INTEGER
);
CREATE TABLE IF NOT EXISTS knowledge_versions (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    item_key TEXT NOT NULL,
    patch TEXT NOT NULL,
    status TEXT NOT NULL,
    created_by INTEGER,
    created_at REAL NOT NULL,
    published_at REAL,
    pending_change_id TEXT,
    reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS admin_templates (
    id TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    ever_published INTEGER NOT NULL DEFAULT 0,
    validation TEXT,
    validation_job_id TEXT,
    validated_at REAL,
    history TEXT NOT NULL DEFAULT '[]',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    params TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL,
    rows INTEGER,
    size_bytes INTEGER,
    file_name TEXT,
    created_by INTEGER,
    created_by_email TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    error TEXT
);
CREATE TABLE IF NOT EXISTS verifications (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    fields TEXT NOT NULL DEFAULT '{}',
    checklist TEXT NOT NULL DEFAULT '{}',
    notes TEXT NOT NULL DEFAULT '[]',
    timeline TEXT NOT NULL DEFAULT '[]',
    assignee_id INTEGER,
    valid_until REAL,
    submitted_at REAL,
    decided_at REAL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS verification_documents (
    id TEXT PRIMARY KEY,
    verification_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    mime TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS mk_categories (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    ord INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS mk_listings (
    id TEXT PRIMARY KEY,
    owner_id INTEGER NOT NULL,
    category_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    price_text TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    admin_message TEXT,
    featured INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS mk_reviews (
    id TEXT PRIMARY KEY,
    listing_id TEXT NOT NULL,
    author_id INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    text TEXT NOT NULL DEFAULT '',
    hidden INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    a_id INTEGER NOT NULL,
    b_id INTEGER NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    sender_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    hidden INTEGER NOT NULL DEFAULT 0,
    flags TEXT NOT NULL DEFAULT '[]',
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS abuse_reports (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    target_id TEXT NOT NULL,
    reporter_id INTEGER,
    reported_user_id INTEGER,
    reason TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    auto_flags TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'open',
    decision TEXT,
    decided_by INTEGER,
    decided_at REAL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS complaints (
    id TEXT PRIMARY KEY,
    reporter_id INTEGER NOT NULL,
    against_user_id INTEGER,
    subject TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'normal',
    status TEXT NOT NULL DEFAULT 'new',
    assignee_id INTEGER,
    project_id TEXT,
    listing_id TEXT,
    timeline TEXT NOT NULL DEFAULT '[]',
    resolution TEXT,
    rating INTEGER,
    first_response_at REAL,
    resolved_at REAL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS notices (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    link TEXT,
    read_at REAL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS oauth_identities (
    provider TEXT NOT NULL,
    subject TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    PRIMARY KEY (provider, subject)
);
CREATE TABLE IF NOT EXISTS project_shares (
    id TEXT PRIMARY KEY,
    root_id TEXT NOT NULL,
    owner_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    message TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    revoked_at REAL
);
CREATE TABLE IF NOT EXISTS project_comments (
    id TEXT PRIMARY KEY,
    root_id TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 0,
    author_id INTEGER NOT NULL,
    parent_id TEXT,
    floor INTEGER,
    x_ft REAL NOT NULL DEFAULT 0,
    y_ft REAL NOT NULL DEFAULT 0,
    pinned INTEGER NOT NULL DEFAULT 0,
    room_id TEXT,
    text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at REAL NOT NULL DEFAULT 0,
    resolved_at REAL NOT NULL DEFAULT 0,
    resolved_by INTEGER
);
CREATE INDEX IF NOT EXISTS idx_comments_root ON project_comments(root_id, created_at);
CREATE TABLE IF NOT EXISTS conversation_reads (
    conversation_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    last_read_at REAL NOT NULL DEFAULT 0,
    last_notified_at REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (conversation_id, user_id)
);
CREATE TABLE IF NOT EXISTS user_profiles (
    user_id INTEGER PRIMARY KEY,
    phone TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    bio TEXT NOT NULL DEFAULT '',
    updated_at REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS message_attachments (
    id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    file_path TEXT,
    root_id TEXT,
    mime TEXT NOT NULL DEFAULT '',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS price_submissions (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    category TEXT NOT NULL,
    item_key TEXT NOT NULL,
    item_label TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT '',
    rate_pkr REAL NOT NULL,
    city TEXT NOT NULL DEFAULT '',
    effective_from TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    admin_note TEXT NOT NULL DEFAULT '',
    reviewed_by INTEGER,
    reviewed_at REAL,
    applied_at REAL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS user_totp (
    user_id INTEGER PRIMARY KEY,
    secret TEXT NOT NULL,
    enabled_at REAL DEFAULT NULL,
    last_step INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS auth_tokens (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    purpose TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    used_at REAL DEFAULT NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_auth_tokens_user ON auth_tokens(user_id, purpose);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_price_sub_user ON price_submissions(user_id, status);
CREATE INDEX IF NOT EXISTS idx_price_sub_status ON price_submissions(status, created_at);
CREATE INDEX IF NOT EXISTS idx_msg_att_msg ON message_attachments(message_id);
CREATE INDEX IF NOT EXISTS idx_shares_user ON project_shares(user_id, revoked_at);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at);
CREATE INDEX IF NOT EXISTS idx_notices_user ON notices(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_projects_owner ON projects(owner_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_audit_at ON audit_log(at);
CREATE INDEX IF NOT EXISTS idx_versions_created ON versions(created_at);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
"""

TABLES = ("users", "sessions", "jobs", "projects", "versions", "design_ids", "usage",
          "user_flags", "audit_log", "pending_changes", "settings",
          "knowledge_versions", "admin_templates", "reports", "verifications", "verification_documents",
          "mk_categories", "mk_listings", "mk_reviews", "conversations", "messages", "abuse_reports", "complaints",
          "notices", "project_shares", "user_profiles", "project_comments", "conversation_reads",
          "message_attachments", "price_submissions", "oauth_identities", "user_totp", "auth_tokens")


# columns added after the first release: (table, column, SQL type) - applied to existing databases at start-up
_ADDED_COLUMNS = (
    ("users", "terms_accepted_at", "DOUBLE PRECISION"),          # sign-up "I agree to the Terms" (website-2)
    ("users", "terms_version", "TEXT"),                          # which Terms text was accepted
    ("versions", "request_text", "TEXT NOT NULL DEFAULT ''"),   # the user's own refine / variation request
    ("versions", "design_json", "TEXT"),                        # the full design of the version (Supabase copy)
    ("sessions", "mfa", "INTEGER NOT NULL DEFAULT 0"),          # 1 when this session passed a 2FA code (Website 1, P2)
    ("users", "email_verified_at", "DOUBLE PRECISION"),                   # set by the email link or a verified OAuth email
    ("users", "welcome_sent_at", "DOUBLE PRECISION"),                     # set once after first welcome email succeeds
    ("project_shares", "access_role", "TEXT NOT NULL DEFAULT 'viewer'"), # viewer | hired_architect (Website 1, P3)
    ("project_shares", "closed_at", "DOUBLE PRECISION"),                 # set when hired job closes (edit rights revoked)
)


def _pg_schema() -> str:
    s = SCHEMA.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY")
    s = s.replace(" REAL ", " DOUBLE PRECISION ")          # epoch seconds need float8, not float4
    s = re.sub(r"\b(user_id|owner_id|actor_id|created_by|decided_by|updated_by|assignee_id|author_id|a_id|b_id|sender_id|reporter_id|reported_user_id|against_user_id) INTEGER", r"\1 BIGINT", s)
    return s


def instance_dir() -> Path:
    p = Path(os.environ.get("ARCHAI_INSTANCE_DIR") or (ROOT_DIR / "instance"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return instance_dir() / "archicraft_app.db"


def database_url() -> str:
    if os.environ.get("ARCHAI_USE_SQLITE") == "1":
        return ""
    url = (os.environ.get("DATABASE_URL") or "").strip()
    # Safety: while pytest runs, only the dedicated test database may be used. Some modules load .env during tests,
    # which would otherwise point the tests at the production database.
    if url and "PYTEST_CURRENT_TEST" in os.environ and url != (os.environ.get("ARCHAI_TEST_DATABASE_URL") or "").strip():
        return ""
    return url


def backend() -> str:
    return "postgres" if database_url() else "sqlite"


def describe() -> str:
    """Where data is stored, without credentials (safe to log)."""
    url = database_url()
    if not url:
        return f"sqlite:{db_path()}"
    try:
        from urllib.parse import urlsplit
        u = urlsplit(url)
        host = u.hostname or "local-socket"
        port = f":{u.port}" if u.port else ""
        return f"postgres:{host}{port}{u.path or ''}"
    except Exception:
        return "postgres"


# ----------------------------------------------------------------------------------------- SQLite
@contextmanager
def _connect_sqlite():
    path = db_path()
    con = sqlite3.connect(str(path), timeout=30, isolation_level=None)   # autocommit; explicit BEGIN where needed
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA busy_timeout=30000")
        key = str(path)
        if key not in _INITIALISED:
            with _INIT_LOCK:
                if key not in _INITIALISED:
                    try:
                        con.execute("PRAGMA journal_mode=WAL")
                    except sqlite3.DatabaseError:
                        pass   # some network/synced folders refuse WAL; the default journal still works
                    con.executescript(SCHEMA)
                    for t, c, typ in _ADDED_COLUMNS:
                        cols = {r[1] for r in con.execute(f"PRAGMA table_info({t})").fetchall()}
                        if c not in cols:
                            con.execute(f"ALTER TABLE {t} ADD COLUMN {c} {typ}")
                    _INITIALISED.add(key)
        yield con
    finally:
        con.close()


# --------------------------------------------------------------------------------------- Postgres
_STORE_LOCK_KEY = 0x41524348   # "ARCH": advisory lock id for store write transactions


class _PgCursor:
    def __init__(self, cur, lastrowid=None):
        self._cur = cur
        self.lastrowid = lastrowid
        self.rowcount = cur.rowcount

    def fetchone(self):
        return self._cur.fetchone() if self._cur.description else None

    def fetchall(self):
        return self._cur.fetchall() if self._cur.description else []


class _PgConnection:
    """Accepts the SQLite-style SQL the store modules use."""

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql: str, params=()):
        s = sql.strip()
        up = s.upper()
        if up.startswith("BEGIN"):
            cur = self.raw.cursor()
            cur.execute("BEGIN")
            if "IMMEDIATE" in up:
                # SQLite's BEGIN IMMEDIATE takes the write lock up front, so read-then-write blocks (daily quota,
                # version numbers, job events) cannot interleave. Same guarantee here: one store write
                # transaction at a time, released automatically at COMMIT/ROLLBACK.
                cur.execute("SELECT pg_advisory_xact_lock(%s)", (_STORE_LOCK_KEY,))
            return _PgCursor(cur)
        # callers read cursor.lastrowid after these inserts (users; pro_* tables of store/pro_work.py; r2_* of
        # release2.py; pay_* of payments.py - without it a Safepay checkout failed on Postgres / Neon)
        want_id = (up.startswith("INSERT INTO USERS") or up.startswith("INSERT INTO PRO_")
                   or up.startswith("INSERT INTO R2_") or up.startswith("INSERT INTO PAY_")) and "RETURNING" not in up
        if want_id:
            s += " RETURNING id"
        s = s.replace("%", "%%").replace("?", "%s")
        cur = self.raw.cursor()
        cur.execute(s, tuple(params) if params else None)
        lastrowid = None
        if want_id:
            row = cur.fetchone()
            lastrowid = row["id"] if row else None
        return _PgCursor(cur, lastrowid)


_POOL: "queue.LifoQueue | None" = None
_POOL_URL = ""
_POOL_LOCK = threading.Lock()
_POOL_MAX = int(os.environ.get("ARCHAI_DB_POOL", "10"))
# Neon (and most hosted Postgres) closes idle connections and suspends the database after a few minutes. A pooled
# connection that has rested longer than this is tested before it is used; one that died is replaced.
_POOL_TEST_AFTER = float(os.environ.get("ARCHAI_DB_POOL_TEST_AFTER", "20"))


def is_connection_error(e: BaseException) -> bool:
    """True when the error means 'the database connection is gone', not a mistake in a query."""
    try:
        import psycopg
    except ImportError:
        return False
    return isinstance(e, (psycopg.OperationalError, psycopg.InterfaceError))


def _pooled_alive(raw) -> bool:
    import time
    if raw.closed or raw.broken:
        return False
    if time.monotonic() - getattr(raw, "_archi_last_used", 0.0) < _POOL_TEST_AFTER:
        return True
    try:
        raw.execute("SELECT 1")
        return True
    except Exception:
        try:
            raw.close()
        except Exception:
            pass
        return False


def _pg_new_connection(url: str):
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as e:   # pragma: no cover - depends on the install
        raise RuntimeError('DATABASE_URL is set but psycopg is not installed. Run: pip install "psycopg[binary]"') from e
    # autocommit: the store issues its own BEGIN/COMMIT. prepare_threshold=None: required by the Supabase
    # transaction-mode pooler (port 6543), which cannot keep prepared statements between transactions.
    return psycopg.connect(secure_url(url), autocommit=True, row_factory=dict_row, prepare_threshold=None,
                           connect_timeout=15)


def secure_url(url: str) -> str:
    """Remote Postgres (Neon, Supabase) always over TLS: adds sslmode=require when the URL names no sslmode.
    localhost is left alone."""
    try:
        from urllib.parse import urlparse
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return url
    if not host or host in ("localhost", "127.0.0.1", "::1") or "sslmode=" in url:
        return url
    return url + ("&" if "?" in url else "?") + "sslmode=require"


def secure_all_tables(cur) -> int:
    """Row-level security with no policies on every table in the public schema. The app connects as the table
    owner (not affected); any other role, or Neon's / Supabase's data API, sees nothing. Returns tables touched."""
    res = cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' AND NOT rowsecurity")
    # a raw psycopg cursor returns itself; the store's connection wrapper returns a cursor object
    rows = (res.fetchall() if res is not None and hasattr(res, "fetchall") else cur.fetchall()) or []
    n = 0
    for r in rows:
        t = r["tablename"] if isinstance(r, dict) else r[0]
        if re.match(r"^[a-z_][a-z0-9_]*$", str(t)):
            cur.execute(f'ALTER TABLE "{t}" ENABLE ROW LEVEL SECURITY')
            n += 1
    return n


def _pg_init(raw, url: str):
    if url in _INITIALISED:
        return
    with _INIT_LOCK:
        if url in _INITIALISED:
            return
        cur = raw.cursor()
        for stmt in _pg_schema().split(";"):
            if stmt.strip():
                cur.execute(stmt)
        for t, c, typ in _ADDED_COLUMNS:
            cur.execute(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS {c} {typ}")
        # Supabase publishes tables in "public" through its REST API to anyone holding the publishable key.
        # Row-level security with NO policies blocks that API completely; this server connects as the table
        # owner and is unaffected. Harmless on a plain PostgreSQL server.
        for t in TABLES:
            cur.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        try:     # tables made by payments / plans / pro_work / release2 (on a previous start) as well
            secure_all_tables(cur)
        except Exception as e_rls:
            print(f"[db] row-level security check skipped: {type(e_rls).__name__}")
        _INITIALISED.add(url)


@contextmanager
def _connect_pg():
    global _POOL, _POOL_URL
    url = database_url()
    with _POOL_LOCK:
        if _POOL is None or _POOL_URL != url:
            _POOL, _POOL_URL = queue.LifoQueue(), url
    pool = _POOL
    raw = None
    try:
        while raw is None:
            try:
                cand = pool.get_nowait()
            except queue.Empty:
                cand = _pg_new_connection(url)
                raw = cand
                break
            if not _pooled_alive(cand):
                continue
            raw = cand
        _pg_init(raw, url)
    except Exception:
        if raw is not None:
            raw.close()
        raise
    ok = False
    try:
        yield _PgConnection(raw)
        ok = True
    finally:
        reusable = False
        try:
            from psycopg.pq import TransactionStatus
            if not raw.closed and not raw.broken:
                if raw.info.transaction_status != TransactionStatus.IDLE:
                    raw.rollback()   # a caller left a transaction open (error path)
                reusable = ok or raw.info.transaction_status == TransactionStatus.IDLE
        except Exception:
            reusable = False
        if reusable and pool.qsize() < _POOL_MAX:
            try:
                import time
                raw._archi_last_used = time.monotonic()
            except AttributeError:        # a connection class without a __dict__: it is tested every time
                pass
            pool.put(raw)
        else:
            try:
                raw.close()
            except Exception:
                pass


def warm_pool(n: int = 4) -> None:
    """Open a few database connections in the background at server start. Opening one to a hosted database
    (TLS + login) takes about a second; doing it up front means the first page loads don't pay for it."""
    if not database_url():
        return

    def _open():
        try:
            with connect() as con:
                con.execute("SELECT 1").fetchone()
        except Exception as e:   # the first real request reports a down database properly
            logger.warning("Database warm-up failed: %s", type(e).__name__)

    threads = [threading.Thread(target=_open, daemon=True) for _ in range(max(1, min(n, _POOL_MAX)))]
    for t in threads:
        t.start()


@contextmanager
def connect():
    # No silent fallback to SQLite: if the configured database cannot be reached, the request fails with a clear
    # error. Writing to a different database during an outage would split accounts and projects in two.
    # (For local development without Postgres set ARCHAI_USE_SQLITE=1 explicitly.)
    if database_url():
        try:
            pg = _connect_pg()
            con = pg.__enter__()
        except Exception as e:
            logger.error("Database %s is not reachable: %s", describe(), type(e).__name__)
            raise DatabaseUnavailable("The database is not reachable right now.") from e
        try:
            yield con
        except BaseException:
            if not pg.__exit__(*__import__("sys").exc_info()):
                raise
        else:
            pg.__exit__(None, None, None)
    else:
        with _connect_sqlite() as con:
            yield con
