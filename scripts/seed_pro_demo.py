"""Seed local SQLite database with professional-scope demo data.

Strictly refuses to run against a live PostgreSQL DATABASE_URL.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _ensure_user(conn, email: str, name: str, role: str, pw_hash: str, now: float) -> int:
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        return int(row["id"] if hasattr(row, "keys") else row[0])
    cur = conn.execute(
        "INSERT INTO users(email, name, role, pw_hash, created_at) VALUES(?, ?, ?, ?, ?)",
        (email, name, role, pw_hash, now),
    )
    return int(cur.lastrowid)


def seed(instance_dir: str | None = None) -> dict:
    if os.environ.get("DATABASE_URL"):
        raise SystemExit("Refusing to seed: DATABASE_URL is set. Local SQLite only.")
    os.environ["ARCHAI_USE_SQLITE"] = "1"
    if instance_dir:
        os.environ["ARCHAI_INSTANCE_DIR"] = instance_dir

    from store import accounts, db, pro_work

    pro_work.init_pro_tables()

    now = time.time()
    pw_hash = accounts._hash_password("DemoPass123!")

    with db.connect() as conn:
        h_id = _ensure_user(conn, "demo-homeowner@archicraft.local", "Ayesha Khan", "customer", pw_hash, now)
        a_id = _ensure_user(conn, "demo-architect@archicraft.local", "Studio Raza Architects", "architect", pw_hash, now)
        c_id = _ensure_user(conn, "demo-contractor@archicraft.local", "Bilal Builders Pvt Ltd", "contractor", pw_hash, now)

    homeowner = {"id": h_id, "email": "demo-homeowner@archicraft.local", "name": "Ayesha Khan", "role": "homeowner"}
    architect = {"id": a_id, "email": "demo-architect@archicraft.local", "name": "Studio Raza Architects", "role": "architect"}
    contractor = {"id": c_id, "email": "demo-contractor@archicraft.local", "name": "Bilal Builders Pvt Ltd", "role": "contractor"}

    # Seed open design job (still open for bidding in Find Work)
    _, j1, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/jobs",
        {},
        {
            "kind": "full_design",
            "title": "10 Marla Modern Villa Architectural Package",
            "city": "Islamabad",
            "plot_size": "10 Marla (35x65)",
            "budget_min": 180000,
            "budget_max": 260000,
            "deadline": "2026-12-30",
            "description": "CDA Sector F-11 double-unit 4-bed layout with OTS courtyard and front elevation.",
        },
        homeowner,
    )
    job_design_id = j1["job"]["id"]

    # Seed open construction job
    _, j2, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/jobs",
        {},
        {
            "kind": "construction",
            "title": "5 Marla Grey Structure Turnkey Construction",
            "city": "Lahore",
            "plot_size": "5 Marla (25x45)",
            "budget_min": 4200000,
            "budget_max": 5100000,
            "deadline": "2027-06-15",
            "description": "LDA Phase 2 approved drawings ready; A+ brick, Amreli steel, Maple Leaf cement.",
        },
        homeowner,
    )
    job_build_id = j2["job"]["id"]

    # Architect bids on design job
    _, b_arch, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/bids",
        {},
        {
            "job_id": job_design_id,
            "amount": 215000,
            "days": 14,
            "message": "Includes 2D working drawings, 3D elevation, and CDA submission set.",
        },
        architect,
    )

    # Contractor bids on build job -> homeowner accepts -> creates active contract
    _, b_con, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/bids",
        {},
        {
            "job_id": job_build_id,
            "amount": 4650000,
            "days": 150,
            "message": "Full grey structure with weekly photo logs and milestone billing.",
        },
        contractor,
    )
    _, acc, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/bids/decide",
        {},
        {"bid_id": b_con["bid"]["id"], "decision": "accept"},
        homeowner,
    )
    contract_id = acc["contract"]["id"]

    # Milestone on contract (submit + approve) + pending second milestone
    _, ms1, _ = pro_work.handle_pro(
        "POST",
        "/api/pro/milestones",
        {},
        {"action": "create", "contract_id": contract_id, "title": "Foundation & Plinth Beam", "amount": 950000, "due_date": "2026-12-20"},
        homeowner,
    )
    pro_work.handle_pro(
        "POST",
        "/api/pro/milestones",
        {},
        {"action": "submit", "milestone_id": ms1["milestone"]["id"], "evidence": "Plinth curing complete, compaction test passed."},
        contractor,
    )
    pro_work.handle_pro(
        "POST",
        "/api/pro/milestones",
        {},
        {"action": "approve", "milestone_id": ms1["milestone"]["id"]},
        homeowner,
    )

    # Site log with photo
    pro_work.handle_pro(
        "POST",
        "/api/pro/site_logs",
        {},
        {
            "contract_id": contract_id,
            "stage": "plinth",
            "percent": 22,
            "note": "DPC bitumen coat applied; brick masonry starting tomorrow with 10 masons.",
            "photos": [
                "data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='320' height='200'%3E%3Crect width='320' height='200' fill='%231e2420'/%3E%3Crect x='24' y='110' width='272' height='60' fill='%232c3530' stroke='%239eff3a' stroke-width='2'/%3E%3Ctext x='160' y='88' fill='%23e8ece9' font-family='sans-serif' font-size='14' text-anchor='middle'%3EPlinth Beam %26 DPC Inspection%3C/text%3E%3Ctext x='160' y='145' fill='%239eff3a' font-family='monospace' font-size='12' text-anchor='middle'%3E22%25 Complete - Site Photo%3C/text%3E%3C/svg%3E"
            ],
        },
        contractor,
    )

    # Quotation from contractor
    pro_work.handle_pro(
        "POST",
        "/api/pro/quotations",
        {},
        {
            "client_id": h_id,
            "job_id": job_build_id,
            "title": "5 Marla Grey Structure BOQ",
            "valid_until": "2026-12-31",
            "send": True,
            "items": [
                {"description": "Excavation & Termite Proofing", "qty": 1, "unit": "job", "rate": 180000},
                {"description": "RCC & Brick Masonry", "qty": 1850, "unit": "sqft", "rate": 2400},
            ],
        },
        contractor,
    )

    # Consultation & availability for architect
    pro_work.handle_pro(
        "POST",
        "/api/pro/availability",
        {},
        {"slots": [{"weekday": 0, "start_hhmm": "10:00", "end_hhmm": "13:00"}, {"weekday": 3, "start_hhmm": "15:00", "end_hhmm": "18:00"}]},
        architect,
    )
    pro_work.handle_pro(
        "POST",
        "/api/pro/consultations",
        {},
        {"action": "request", "pro_id": a_id, "start_at": "2026-12-18 11:00", "minutes": 30, "mode": "video", "notes": "10 Marla F-11 OTS review"},
        homeowner,
    )

    # Portfolio item for architect
    pro_work.handle_pro(
        "POST",
        "/api/pro/portfolio",
        {},
        {
            "action": "create",
            "title": "F-11 Courtyard Residence",
            "city": "Islamabad",
            "year": 2026,
            "plot_size": "10 Marla (35x65)",
            "images": [
                "data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='320' height='200'%3E%3Crect width='320' height='200' fill='%23181c1a'/%3E%3Crect x='36' y='44' width='248' height='112' fill='%23232926' stroke='%239eff3a' stroke-width='2'/%3E%3Ctext x='160' y='96' fill='%23e8ece9' font-family='sans-serif' font-size='15' text-anchor='middle'%3EF-11 Courtyard Residence%3C/text%3E%3Ctext x='160' y='118' fill='%239eff3a' font-family='monospace' font-size='12' text-anchor='middle'%3E10 Marla · Islamabad%3C/text%3E%3C/svg%3E"
            ],
            "description": "Double-height lounge with central OTS lightwell and cantilevered terrace.",
        },
        architect,
    )

    return {
        "homeowner": homeowner["email"],
        "architect": architect["email"],
        "contractor": contractor["email"],
        "job_design_id": job_design_id,
        "job_build_id": job_build_id,
        "contract_id": contract_id,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--instance-dir", default=None)
    args = parser.parse_args()
    res = seed(args.instance_dir)
    print("Seeded local SQLite pro demo:", res)
