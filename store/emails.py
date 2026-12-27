"""
store/emails.py - every email ArchiCraft sends, in one look.

* `layout()` draws the message: a plain-text part and an HTML part built from tables, so Gmail, Outlook and phones show it
  the same way. Everything a person wrote is escaped; links are only our own pages.
* `TEMPLATES` holds the wording of each kind of email. `for_notice()` picks one for a site notice, so whatever appears under
  the bell can also reach the person who is not on the site.
* `queue()` sends on a background thread. A failed email never stops the action that caused it.

Which emails a person gets: account, security, payment, verification and complaint emails always; design and people emails
(messages, shares, quotations, milestones) unless they switch them off in Settings. Busy threads are held back: one message
email per half hour, one design email per six hours.

SMTP settings live in .env only (see .env.example); scripts/setup_email.py writes and tests them.
"""
from __future__ import annotations

import html as _h
import os
import re
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote

from .db import connect

INK, LIME, PAPER, TEXT, SOFT, LINE = "#0C1115", "#C2E76B", "#F4F1EA", "#1B2328", "#5E6A71", "#E3DED3"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
Msg = Tuple[str, str, str]            # subject, plain text, html


def base_url() -> str:
    return (os.environ.get("ARCHAI_PUBLIC_URL") or "https://archicraft.site").rstrip("/")


def link_to(path: Optional[str]) -> str:
    """Our own address for a site path; anything else (another site, a script) falls back to the dashboard."""
    p = str(path or "")
    if p.startswith("/") and not p.startswith(("//", "/app", "/open", "/verify-email", "/reset-password", "/forgot-password")) and "\\" not in p:
        # a site notice's own short address ("/shared"): /open sends each person to their own page for it
        return f"{base_url()}/open?to={quote(p[:300], safe='')}"
    if p.startswith("/") and not p.startswith("//") and "\\" not in p and not re.search(r"[\s<>\"]", p):
        return base_url() + p
    return p if p.startswith(base_url() + "/") else base_url() + "/app"


def _one_line(s: Any, n: int = 160) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def layout(name: str, title: str, lines: Sequence[str], button: str = "", url: str = "", facts: Sequence[Tuple[str, Any]] = (),
           quote: str = "", after: Sequence[str] = (), why: str = "", optional: bool = False) -> Tuple[str, str]:
    """(plain text, html) of one message."""
    who = _one_line(name, 80) or "there"
    facts = [(a, _one_line(b, 200)) for a, b in facts if _one_line(b)]
    text = [f"Hello {who},", "", title, ""] + [x for ln in lines for x in (ln, "")]
    if quote:
        text += ["  " + ln for ln in quote.strip().splitlines()[:12]] + [""]
    if facts:
        text += [f"{a}: {b}" for a, b in facts] + [""]
    if button and url:
        text += [f"{button}:", url, ""]
    text += [x for ln in after for x in (ln, "")]
    settings = f"{base_url()}/open?to=%2Fsettings%3Ftab%3Dnotifications"
    foot = why or "You get this email because you have an ArchiCraft account."
    text += ["ArchiCraft", base_url(), "", foot] + ([f"Choose which emails you get: {settings}"] if optional else [])

    e = _h.escape
    p = f'style="margin:0 0 16px;font:400 16px/1.6 {FONT};color:{TEXT};"'
    rows = "".join(f"<p {p}>{e(ln)}</p>" for ln in lines)
    if quote:
        q = "<br>".join(e(x) for x in quote.strip().splitlines()[:12])
        rows += f'<p style="margin:0 0 20px;padding:14px 18px;background:{PAPER};border-radius:8px;font:400 16px/1.6 {FONT};color:{TEXT};">{q}</p>'
    if facts:
        rows += (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 20px;border-top:1px solid {LINE};">' + "".join(
            f'<tr><td style="padding:10px 16px 10px 0;border-bottom:1px solid {LINE};font:400 14px/1.5 {FONT};color:{SOFT};white-space:nowrap;vertical-align:top;">{e(a)}</td>'
            f'<td style="padding:10px 0;border-bottom:1px solid {LINE};font:600 14px/1.5 {FONT};color:{TEXT};width:100%;">{e(b)}</td></tr>' for a, b in facts) + "</table>")
    if button and url:
        u = e(url, quote=True)
        rows += (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:4px 0 22px;"><tr><td style="background:{INK};border-radius:8px;">'
                 f'<a href="{u}" style="display:inline-block;padding:14px 24px;font:600 16px/1.2 {FONT};color:{LIME};text-decoration:none;">{e(button)}</a></td></tr></table>'
                 f'<p style="margin:0 0 20px;font:400 13px/1.6 {FONT};color:{SOFT};">If the button does not open, copy this address into your browser:<br>'
                 f'<a href="{u}" style="color:{SOFT};word-break:break-all;">{e(url)}</a></p>')
    rows += "".join(f"<p {p}>{e(ln)}</p>" for ln in after)
    stop = f' <a href="{e(settings, quote=True)}" style="color:{SOFT};">Choose which emails you get</a>.' if optional else ""
    html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<meta name="color-scheme" content="light"><title>{e(title)}</title></head><body style="margin:0;padding:0;background:{PAPER};">'
        f'<div style="display:none;max-height:0;overflow:hidden;">{e(_one_line(lines[0] if lines else title, 110))}</div>'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{PAPER};"><tr><td align="center" style="padding:28px 14px;">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;">'
        f'<tr><td style="background:{INK};border-radius:12px 12px 0 0;padding:16px 28px;font:700 18px/32px {FONT};color:#FFFFFF;"><img src="{e(base_url(), quote=True)}/icon-192.png" width="32" height="32" alt="" style="vertical-align:middle;border:0;margin-right:10px;">Archi<span style="color:{LIME};">Craft</span></td></tr>'
        f'<tr><td style="background:#FFFFFF;border-radius:0 0 12px 12px;padding:30px 28px 14px;">'
        f'<h1 style="margin:0 0 18px;font:700 23px/1.3 {FONT};color:{INK};">{e(title)}</h1><p {p}>Hello {e(who)},</p>{rows}</td></tr>'
        f'<tr><td style="padding:18px 28px;font:400 13px/1.6 {FONT};color:{SOFT};">{e(foot)}{stop}<br>'
        f'<a href="{e(base_url(), quote=True)}" style="color:{SOFT};">{e(re.sub("^https?://", "", base_url()))}</a></td></tr>'
        "</table></td></tr></table></body></html>")
    return "\n".join(text), html


# ------------------------------------------------------------------------------------------------ account and security
def welcome(name: str, role: str, url: str) -> Msg:
    pro = role in ("architect", "contractor")
    lines = ["Welcome to ArchiCraft. Your account is ready."]
    lines += ["Homeowners look for people they can trust, so start with two things: finish your verification, and publish a listing with your city and your rates."] if pro else [
        "Tell the architect about your plot and your family. You get floor plans that keep to your society's setbacks, a front elevation, a 3D house you can walk through, and a cost estimate."]
    t, h = layout(name, "Your account is ready", lines, "Open your dashboard", url,
                  after=["The drawings are a design to discuss. Have a licensed architect and a structural engineer check and stamp them before you build."])
    return "Welcome to ArchiCraft", t, h


def confirm_email(name: str, url: str) -> Msg:
    t, h = layout(name, "Confirm your email address", ["Open this link to confirm your email address for ArchiCraft. It works for 2 days."], "Confirm my email", url,
                  why="Someone signed up on ArchiCraft with this address. If it was not you, ignore this email.")
    return "Confirm your ArchiCraft email", t, h


def reset_password(name: str, url: str, minutes: int) -> Msg:
    t, h = layout(name, "Choose a new password", [
        "Someone asked to reset the password of your ArchiCraft account.", f"The link works once, for {minutes} minutes."], "Choose a new password", url,
        why="If this was not you, ignore this email; your password stays the same.")
    return "Reset your ArchiCraft password", t, h


def password_changed(name: str) -> Msg:
    t, h = layout(name, "Your password was changed", [
        "The password of your ArchiCraft account was just changed, and every device was signed out.", "If this was you, there is nothing to do.",
        "If it was not, reset your password again now and check who can read your email."], "Reset my password", link_to("/forgot-password"),
        why="ArchiCraft account security. These emails cannot be switched off.")
    return "Your ArchiCraft password was changed", t, h


def account_deleted(name: str) -> Msg:
    t, h = layout(name, "Your account was deleted", ["Your ArchiCraft account and your designs were deleted, as you asked.",
                                                     "Payment records are kept for as long as the law requires."],
                  after=["If you did not ask for this, reply to this email today."], why="This is the last email we send to this address.")
    return "Your ArchiCraft account was deleted", t, h


# ------------------------------------------------------------------------------------------------- site notices as emails
# (kind, words in the notice title) -> button, sentence before the details, optional?
_RULES: List[Tuple[str, str, str, str, bool]] = [
    ("message", "", "Read and reply", "You have a new message on ArchiCraft.", True),
    ("share", "hired you", "Open the project", "Look at the design and the brief, then answer with your fee and your timeline.", True),
    ("share", "", "Open the design", "You can view it and leave comments.", True),
    ("review", "", "See the comment", "There is a new comment on your design.", True),
    ("design_review", "request", "Open the request", "A homeowner asks you to review a design.", True),
    ("design_review", "", "See the review", "There is news on your design review.", True),
    ("design_ready", "", "Open the design", "It is saved in My Projects: plans, front elevation, 3D house and cost.", True),
    ("pro_work", "new bid", "Compare the bids", "A professional answered your job.", True),
    ("pro_work", "bid was accepted", "Open the contract", "The client chose you. A contract was opened with the amount of your bid.", True),
    ("pro_work", "bid was rejected", "Find other jobs", "The client chose someone else this time.", True),
    ("pro_work", "bid was", "See the bid", "There is news on your bid.", True),
    ("pro_work", "new quotation", "Read the quotation", "Read every line before you accept, and ask about anything that is missing.", True),
    ("pro_work", "quotation", "See the quotation", "The client answered your quotation.", True),
    ("pro_work", "milestone submitted", "Check and approve", "Approve it only after you have seen the work on site.", True),
    ("pro_work", "milestone rejected", "See what to change", "The client asks for a change before approving.", True),
    ("pro_work", "milestone", "Open the contract", "There is news on your contract.", True),
    ("pro_work", "site log", "See the progress", "Your contractor wrote a site report.", True),
    ("pro_work", "consultation", "See the time", "There is news on your consultation.", True),
    ("billing", "", "See my plan", "Thank you for your payment. Keep this email as your receipt.", False),
    ("verification", "", "See my verification", "Your verification was checked.", False),
    ("listing", "", "See my listing", "Your listing was checked.", False),
    ("complaint_opened", "", "Follow the complaint", "We have your complaint and a person will read it. We write to you here when something changes.", False),
    ("complaint", "resolved", "See the decision", "We have decided on your complaint.", False),
    ("complaint", "", "Read and answer", "There is a new answer on your complaint.", False),
    ("warning", "", "Read the rules", "Our moderators looked at something you posted.", False),
    ("cost_submission", "", "See my prices", "The price you sent was checked.", True),
]


def template_for(kind: str, title: str) -> Optional[Tuple[str, str, bool]]:
    t = (title or "").lower()
    return next(((b, s, o) for k, words, b, s, o in _RULES if k == kind and words in t), None)


def notice(name: str, kind: str, title: str, body: str, link: Optional[str]) -> Optional[Msg]:
    rule = template_for(kind, title)
    if rule is None:
        return None
    button, lead, optional = rule
    t, h = layout(name, _one_line(title, 200), [lead], button, link_to(link), quote=str(body or "")[:800], optional=optional,
                  why="You get this email because of your activity on ArchiCraft.")
    return _one_line(title, 150), t, h


# ----------------------------------------------------------------------------------------------------------- preferences
def prefs(user_id: int) -> Dict[str, bool]:
    with connect() as con:
        r = con.execute("SELECT designs, people FROM email_prefs WHERE user_id=?", (int(user_id),)).fetchone()
    return {"designs": bool(r["designs"]) if r else True, "people": bool(r["people"]) if r else True}


def save_prefs(user_id: int, designs: Any = None, people: Any = None) -> Dict[str, bool]:
    now = prefs(user_id)
    new = {"designs": now["designs"] if designs is None else bool(designs), "people": now["people"] if people is None else bool(people)}
    with connect() as con:
        con.execute("DELETE FROM email_prefs WHERE user_id=?", (int(user_id),))
        con.execute("INSERT INTO email_prefs (user_id, designs, people, updated_at) VALUES (?,?,?,?)",
                    (int(user_id), int(new["designs"]), int(new["people"]), time.time()))
    return new


# --------------------------------------------------------------------------------------------------------------- sending
_HOLD = {"message": 1800.0, "design_ready": 21600.0}        # seconds between two emails of this kind to one person
_last: Dict[Tuple[int, str], float] = {}
_queue: Deque[Callable[[], Any]] = deque(maxlen=500)
_lock = threading.Lock()
_worker: Optional[threading.Thread] = None


def ready() -> bool:
    from .web_auth import _smtp_ready
    return _smtp_ready()


def _held(uid: int, kind: str) -> bool:
    gap = _HOLD.get(kind)
    if not gap:
        return False
    now = time.monotonic()
    with _lock:
        if now - _last.get((uid, kind), -1e12) < gap:
            return True
        _last[(uid, kind)] = now
        if len(_last) > 20000:
            _last.clear()
    return False


def _run() -> None:
    global _worker
    while True:
        with _lock:
            if not _queue:
                _worker = None
                return
            job = _queue.popleft()
        try:
            job()
        except Exception as exc:
            print(f"[email] not sent: {type(exc).__name__}")


def queue(job: Callable[[], Any]) -> None:
    """Runs the sending job on the one email thread, in order."""
    global _worker
    with _lock:
        _queue.append(job)
        if _worker is None:
            _worker = threading.Thread(target=_run, name="email", daemon=True)
            _worker.start()


def for_notice(user_id: int, kind: str, title: str, body: str = "", link: Optional[str] = None) -> bool:
    """Queues the email that goes with a site notice. True when one was queued."""
    rule = template_for(kind, title)
    if rule is None or not ready():
        return False

    def _job() -> None:
        with connect() as con:
            r = con.execute("SELECT u.email, u.name, COALESCE(f.suspended, 0) AS off FROM users u LEFT JOIN user_flags f ON f.user_id=u.id WHERE u.id=?",
                            (int(user_id),)).fetchone()
        if not r or "@" not in str(r["email"] or "") or (r["off"] and kind != "warning"):
            return
        if rule[2] and not prefs(user_id)["designs" if kind in ("design_ready", "review", "design_review") else "people"]:
            return
        if _held(int(user_id), kind):
            return
        msg = notice(r["name"], kind, title, body, link)
        if msg:
            from . import web_auth
            web_auth._send_email(r["email"], msg[0], msg[1], html=msg[2])
    queue(_job)
    return True


def samples() -> Dict[str, Msg]:
    """One of each, with invented content, for `scripts/setup_email.py --preview` and the tests."""
    u = base_url()
    out = {"welcome": welcome("Ayesha", "homeowner", u + "/app"), "welcome_professional": welcome("Bilal", "contractor", u + "/app"),
           "confirm_email": confirm_email("Ayesha", u + "/verify-email#token=sample"), "reset_password": reset_password("Ayesha", u + "/reset-password#token=sample", 30),
           "password_changed": password_changed("Ayesha"), "account_deleted": account_deleted("Ayesha")}
    for key, a in {"message": ("message", "New message from Bilal", "Assalam o alaikum, I can visit the plot on Saturday at 11.", "/requests"),
                   "shared": ("share", "Ayesha shared a design with you", "10 marla house, Lahore", "/shared"),
                   "hired": ("share", "Ayesha hired you on a design", "10 marla house, Lahore", "/shared"),
                   "comment": ("review", "Bilal commented on 10 marla house", "Can the kitchen window be wider?", "/app"),
                   "design_ready": ("design_ready", "Your design is ready", "10 marla, 2 floors, 4 bedrooms", "/app"),
                   "review_request": ("design_review", "New design review request", "10 marla house, Lahore", "/app"),
                   "new_bid": ("pro_work", "New bid on Grey structure, 10 marla", "Bilal bid with a time of 120 days.", "/app"),
                   "bid_accepted": ("pro_work", "Your bid was accepted", "Job: Grey structure, 10 marla", "/app"),
                   "quotation": ("pro_work", "New quotation received", "Grey structure, 10 marla", "/app"),
                   "milestone": ("pro_work", "Milestone submitted: Ground floor slab", "Ready for your approval.", "/app"),
                   "site_log": ("pro_work", "New site log: Brickwork (40%)", "First floor walls started.", "/app"),
                   "consultation": ("pro_work", "Consultation requested", "Saturday, 11:00", "/app"),
                   "receipt": ("billing", "Payment receipt: Plot Pass", "Order AC-1024. Your plan is now active.", "/app"),
                   "verification": ("verification", "You are verified", "The badge is on your profile now.", "/verification"),
                   "listing": ("listing", "Your listing is live", "", "/my-listings"),
                   "complaint_opened": ("complaint_opened", "We received complaint CMP-1024", "Subject: late work", "/complaints/CMP-1024"),
                   "complaint_answer": ("complaint", "Update on complaint CMP-1024", "Please send the signed quotation.", "/complaints/CMP-1024"),
                   "complaint_resolved": ("complaint", "Complaint CMP-1024 resolved", "The contractor returned the advance.", "/complaints/CMP-1024"),
                   "warning": ("warning", "A warning from ArchiCraft moderators", "Please do not ask for payment outside the site.", "/")}.items():
        m = notice("Ayesha", *a)
        assert m is not None
        out[key] = m
    return out
