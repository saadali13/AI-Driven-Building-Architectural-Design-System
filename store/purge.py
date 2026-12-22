"""Find and remove test/demo accounts (and everything they own) from the live database.

Dry run by default: prints who would be removed and who stays. Nothing changes until you pass --apply
and type the confirmation. Admin accounts are never removed. Project files under output/ are not touched.
"""
import os
import re
from typing import Dict, List, Tuple

from .db import connect

TEST_DOMAINS = ("example.com", "example.pk", "example.org", "test.pk", "test.com", "test.local", "mailinator.com")
TEST_LOCAL = re.compile(r"^(e2e|playwright|qa|test|demo|dummy|smoke|tmp|fake)[._+\-]?\w*$|[._+\-](e2e|test|demo)\d*$|\d{10,}")


def hide_test_accounts() -> bool:
    """Dashboards and the marketplace show real users only (ARCHAI_HIDE_TEST_ACCOUNTS=0 shows everyone)."""
    return os.environ.get("ARCHAI_HIDE_TEST_ACCOUNTS", "1").strip().lower() not in ("0", "false", "no", "off")


def is_test_email(email: str, extra: Tuple[str, ...] = ()) -> bool:
    e = (email or "").strip().lower()
    local, _, domain = e.partition("@")
    if domain in TEST_DOMAINS or domain.endswith((".test", ".invalid", ".example", ".localhost")) \
            or any(p and p in e for p in extra):
        return True
    return bool(TEST_LOCAL.search(local))


def plan(extra: Tuple[str, ...] = (), keep: Tuple[str, ...] = ()) -> Dict[str, List[dict]]:
    keep = tuple(k.strip().lower() for k in keep)
    with connect() as con:
        rows = [dict(r) for r in con.execute("SELECT id, email, name, role, created_at FROM users ORDER BY id").fetchall()]
    remove, stay = [], []
    for u in rows:
        if u["role"] == "admin" or u["email"].lower() in keep or not is_test_email(u["email"], extra):
            stay.append(u)
        else:
            remove.append(u)
    return {"remove": remove, "stay": stay}


def _delete_user_rows(con, ids: List[int]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    if not ids:
        return counts
    q = ",".join("?" * len(ids))

    def run(table: str, where: str, args) -> None:
        n = con.execute(f"DELETE FROM {table} WHERE {where}", args).rowcount
        counts[table] = counts.get(table, 0) + max(n or 0, 0)

    convs = [r["id"] for r in con.execute(f"SELECT id FROM conversations WHERE a_id IN ({q}) OR b_id IN ({q})", ids + ids).fetchall()]
    listings = [r["id"] for r in con.execute(f"SELECT id FROM mk_listings WHERE owner_id IN ({q})", ids).fetchall()]
    roots = [r["root_id"] for r in con.execute(f"SELECT root_id FROM projects WHERE owner_id IN ({q})", ids).fetchall()]
    vers = [r["id"] for r in con.execute(f"SELECT id FROM verifications WHERE user_id IN ({q})", ids).fetchall()]
    for col_ids, steps in (
        (convs, [("conversation_reads", "conversation_id"), ("messages", "conversation_id"), ("conversations", "id")]),
        (listings, [("mk_reviews", "listing_id"), ("mk_listings", "id")]),
        (roots, [("project_comments", "root_id"), ("project_shares", "root_id"), ("versions", "root_id"),
                 ("design_ids", "root_id"), ("projects", "root_id")]),
        (vers, [("verification_documents", "verification_id"), ("verifications", "id")]),
    ):
        if col_ids:
            qq = ",".join("?" * len(col_ids))
            for table, col in steps:
                run(table, f"{col} IN ({qq})", col_ids)
    for table, col in (("mk_reviews", "author_id"), ("conversation_reads", "user_id"), ("project_shares", "user_id"),
                       ("project_comments", "author_id"), ("notices", "user_id"), ("sessions", "user_id"),
                       ("usage", "user_id"), ("user_flags", "user_id"), ("user_profiles", "user_id"),
                       ("jobs", "owner_id"), ("abuse_reports", "reporter_id"), ("abuse_reports", "reported_user_id"),
                       ("complaints", "reporter_id")):
        run(table, f"{col} IN ({q})", ids)
    try:     # the user's stored files (drawings, uploads); the table exists once a file was saved
        from . import file_store as _fs
        _fs._table(con)
        run("file_blobs", f"owner_id IN ({q})", ids)
    except Exception as e_fb:
        print(f"[purge] stored files not removed: {type(e_fb).__name__}")
    run("users", f"id IN ({q})", ids)
    return {k: v for k, v in counts.items() if v}


def apply(user_ids: List[int]) -> Dict[str, int]:
    with connect() as con:                      # one transaction: all or nothing
        return _delete_user_rows(con, list(user_ids))
