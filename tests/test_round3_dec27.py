"""Round 3 (27 Dec 2026): bedroom-wing plans, wishes that give way, interview, society switch, builders' rates, emails."""
import re

import pytest

from generation.program_solver import solve


def _ok(brief, w, l_, st, auth, **kw):
    r = solve(brief, w, l_, storeys=st, authority=auth, style="Modern", explore_alternatives=False, **kw)
    assert r.get("success"), r.get("message")
    assert r["validation"]["status"] == "PASS"
    return r


def test_bedroom_wing_is_a_different_plan():
    b = "10 marla house 35x65 double storey 4 bedrooms drawing room lounge kitchen 1 car porch"
    a = _ok(b, 35, 65, 2, "DHA_ISB_RWP", prefer={"concept": "classic"})
    c = _ok(b, 35, 65, 2, "DHA_ISB_RWP", prefer={"concept": "wing"})
    from generation.variety import likeness
    assert c["concept"]["id"] == "wing" and any(r["name"] == "GALLERY" for r in c["floors"][0]["rooms"])
    assert likeness(a, c) < 0.45


def test_parents_downstairs_three_bedrooms_above_fits_ten_marla():
    r = _ok("10 marla house 35x65 in Lahore (LDA), 2 storey, 4 bedrooms with 1 bedroom on ground floor and 3 bedrooms on first floor, "
            "1 car porch, drawing room, TV lounge, kitchen", 35, 65, 2, "LDA")
    beds = [sum(x["category"] == "bedroom" for x in f["rooms"]) for f in r["floors"][:2]]
    assert beds == [1, 3]


def test_small_wishes_give_way_and_are_said():
    r = _ok("10 marla house 35x65 in Lahore (LDA), 2 storey, 5 bedrooms, 2 car porch, 2 motorbikes parking, no separate drawing room, "
            "TV lounge, open kitchen", 35, 65, 2, "LDA")
    assert any("motorbike" in a for a in r["assumptions"])
    assert not any("DRAWING" in x["name"] for x in r["floors"][0]["rooms"])


def test_car_and_motorbike_are_both_read():
    from generation.program_solver import build_programme
    p = build_programme("10 marla 35x65, 2 storey, 1 car porch, 1 motorbike parking", 35, 65, 2)
    assert (p.cars, p.bikes) == (1, 1)
    p = build_programme("5 marla 25x45, 2 storey, motorbike parking", 25, 45, 2)
    assert (p.cars, p.bikes) == (0, 1)


def test_three_options_have_three_shapes():
    from generation.variety import options
    r = options("10 marla house 35x65 double storey 4 bedrooms drawing room lounge kitchen 1 car porch DHA Islamabad", 35, 65, 2, "DHA_ISB_RWP",
                "Modern", owner="test-round3", want=3)
    ids = [o["concept"]["id"] for o in r["options"]]
    # the corridor plan is no longer offered on its own (ADR studio-010), so two shapes and three different plans
    assert len(ids) == 3 and len(set(ids)) >= 2 and "wing" not in ids
    assert len({o["key"] for o in r["options"]}) == 3


# ------------------------------------------------------------------------------------------------------------ interview
def _talk(brief, answers, check=None):
    from generation.architect_interview import turn
    turns, asked = [], []
    for _ in range(26):
        r = turn(brief, turns, check=check)
        if r["done"]:
            return r, asked
        q = r["question"]
        asked.append(q["id"])
        turns.append({"id": q["id"], "q": q["question"], "a": answers.get(q["id"]) or (q["options"][0]["value"] if q["options"] else "yes")})
    raise AssertionError("the interview does not end")


def test_interview_collects_shape_setbacks_bikes_and_stairs():
    r, asked = _talk("", {"plot": "2 kanal", "place": "Lahore LDA", "storeys": "Two floors", "open_space": "setback front 25 ft, smaller house with lawns",
                          "house_size": "10 marla", "bikes": "2 motorbikes", "stairs": "round stair"})
    assert {"plot", "place", "family", "storeys", "bedrooms", "bikes", "open_space", "house_size", "stairs", "style"} <= set(asked)
    b = r["brief"]
    assert "setback front 25 ft" in b and "10 marla house on it" in b and "2 motorbikes" in b and "round stair" in b
    assert all(s["state"] == "done" for s in r["stages"])


def test_interview_reads_an_uneven_plot():
    r, asked = _talk("I have 10 marla plot in Lahore, sides are not equal", {"plot_sides": "front 35 back 42 left 65 right 68", "open_space": "setback front 15 ft"})
    assert "plot_sides" in asked
    from generation.plot_context import four_sides
    s = four_sides(r["brief"])
    assert s and (s["front"], s["rear"], s["left"], s["right"]) == (35, 42, 65, 68)


def test_interview_asks_again_when_the_plan_does_not_fit():
    calls = []

    def check(brief):
        calls.append(brief)
        return {"ok": False, "options": ["3 bedrooms instead of 4"]} if "4 bedrooms" in brief else {"ok": True, "notes": []}
    r, asked = _talk("10 marla 35x65 Lahore LDA, couple with two children, 2 storey, 4 bedrooms, one car", {}, check=check)
    assert "fit" in asked and "3 bedrooms" in r["brief"] and len(calls) == 2


def test_interview_counts_a_daughter():
    from generation.architect_interview import read_facts
    assert read_facts("My mother will live with us and we have two sons and a daughter.", [])["kids"] == 3


# ------------------------------------------------------------------------------------------------------------- builders
def test_builder_rates_have_a_source_and_blank_cities_stay_blank():
    from generation import builder_quotes as bq
    rows = bq._rows()
    for r in rows:
        if r["status"] == "published":
            assert r["builder"] and r["url"].startswith("https://") and r["read_on"] and r["source_date"]
            assert 0 < float(r["low_pkr_sqft"]) <= float(r["high_pkr_sqft"])
        else:
            assert r["status"] == "needs_source" and not r["low_pkr_sqft"]
    lhr = bq.published("Lahore", 2000, 10, "standard")
    assert lhr["items"] and all(i["total_low"] == round(i["low"] * 2000) for i in lhr["items"])
    assert bq.published("Quetta", 2000)["status"] == "needs_source"


@pytest.mark.parametrize("text,low,high", [("Rs 3,200 per sq ft", 3200, 3200), ("PKR 2,800 - 3,400/sqft", 2800, 3400), ("Rs. 450/- per square foot", 450, 450)])
def test_rate_written_in_a_listing(text, low, high):
    from generation.builder_quotes import rate_in
    assert rate_in(text) == {"low": low, "high": high}


def test_lump_sum_is_not_a_rate():
    from generation.builder_quotes import rate_in
    assert rate_in("50,000 per drawing") is None and rate_in("ask me") is None


# --------------------------------------------------------------------------------------------------------------- emails
def test_every_email_has_text_html_and_only_our_links(monkeypatch):
    monkeypatch.setenv("ARCHAI_PUBLIC_URL", "https://archicraft.site")
    from store import emails
    for key, (subject, text, html) in emails.samples().items():
        assert subject and "\n" not in subject and len(text) > 80, key
        for u in re.findall(r'href="([^"]+)"', html):
            assert u.startswith("https://archicraft.site"), (key, u)


def test_email_escapes_what_people_write(monkeypatch):
    monkeypatch.setenv("ARCHAI_PUBLIC_URL", "https://archicraft.site")
    from store import emails
    _, _, html = emails.notice("<b>x</b>", "message", "New message from <script>", "<img src=x onerror=1>", "https://evil.example/x")
    assert "<script" not in html and html.count("<img") == 1 and "onerror=1>" not in html and "<b>x" not in html and "evil.example" not in html


def test_notice_email_respects_the_switch(monkeypatch, tmp_path):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    from store import accounts, db, emails, web_auth
    monkeypatch.setattr(db, "_READY", False, raising=False)
    sent = []
    monkeypatch.setattr(web_auth, "_smtp_ready", lambda: True)
    monkeypatch.setattr(web_auth, "_send_email", lambda to, s, t, html=None: sent.append((to, s)) or True)
    monkeypatch.setattr(emails, "queue", lambda job: job())
    accounts.register("round3@example.com", "StrongPass99!", name="R", role="homeowner")
    with db.connect() as con:
        uid = con.execute("SELECT id FROM users WHERE email=?", ("round3@example.com",)).fetchone()["id"]
    emails._last.clear()
    emails.for_notice(uid, "share", "A shared a design with you", "x", "/shared")
    assert len(sent) == 1
    emails.save_prefs(uid, people=False)
    emails.for_notice(uid, "share", "A shared a design with you", "x", "/shared")
    assert len(sent) == 1
    emails.for_notice(uid, "billing", "Payment receipt: Plot Pass", "x", "/app")
    assert len(sent) == 2
    emails.save_prefs(uid, people=True)
    for _ in range(3):
        emails.for_notice(uid, "message", "New message from A", "x", "/requests")
    assert len(sent) == 3


def test_setup_script_keeps_the_other_lines_and_never_prints_the_password(tmp_path, monkeypatch, capsys):
    import importlib.util
    import os
    spec = importlib.util.spec_from_file_location("setup_email", os.path.join(os.path.dirname(__file__), "..", "scripts", "setup_email.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "ROOT", str(tmp_path))
    monkeypatch.setattr(m, "ENV", str(tmp_path / ".env"))
    monkeypatch.setattr(m, "send_test", lambda to: True)
    (tmp_path / ".env").write_bytes(b"A=1\r\nARCHAI_SMTP_PORT=1\r\nKEY=zz\r\n")
    (tmp_path / "smtp app password.txt").write_text("my gmail app password: abcd efgh ijkl mnop")
    monkeypatch.setattr("sys.argv", ["x", "--user", "a@b.com"])
    assert m.main() == 0
    raw = (tmp_path / ".env").read_bytes()
    assert raw.startswith(b"A=1\r\nARCHAI_SMTP_PORT=587\r\nKEY=zz\r\n") and b"ARCHAI_SMTP_PASSWORD=abcdefghijklmnop\r\n" in raw
    assert "abcd" not in capsys.readouterr().out


def test_not_sure_is_not_written_down_as_an_answer():
    from generation.architect_interview import architect_notes, read_facts
    turns = [{"id": k, "q": "", "a": "Not sure, you decide"} for k in ("trouble", "priority", "budget")]
    f = read_facts("10 marla 35x65, LDA Lahore, 2 storey, 4 bedrooms", turns)
    assert not f["trouble"] and not f["priority"] and not f["budget"]
    assert not any("you decide" in n for n in architect_notes(f))
