"""
Turns on the site's emails (password reset, welcome, messages, quotations, receipts ...).

Run it yourself, on the computer or server where the site runs. It asks for the mailbox and its app password, writes them to
.env (never committed) and sends one test email. The password is never shown.

    python scripts/setup_email.py                       ask everything
    python scripts/setup_email.py --from-file "smtp app password.txt" --user you@gmail.com --test you@gmail.com
    python scripts/setup_email.py --test you@gmail.com  only send a test with the settings already in .env
    python scripts/setup_email.py --preview emails/     write one of each email as a page to look at
"""
from __future__ import annotations

import argparse
import getpass
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = os.path.join(ROOT, ".env")
MAIL = re.compile(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+")


def read_env() -> dict:
    out = {}
    if os.path.exists(ENV):
        with open(ENV, encoding="utf-8-sig") as f:
            for line in f:
                m = re.match(r"\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$", line)
                if m:
                    out[m.group(1)] = m.group(2).strip("\"'")
    return out


def write_env(new: dict) -> None:
    """Changes only our own lines in .env; every other line, comment and line ending stays as it is."""
    raw = ""
    if os.path.exists(ENV):
        with open(ENV, encoding="utf-8-sig", newline="") as f:
            raw = f.read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    left, lines = dict(new), []
    for line in raw.splitlines():
        m = re.match(r"\s*([A-Z0-9_]+)\s*=", line)
        if m and m.group(1) in new:
            if m.group(1) in left:
                lines.append(f"{m.group(1)}={left.pop(m.group(1))}")
            continue
        lines.append(line)
    if left:
        if lines and lines[-1].strip():
            lines.append("")
        lines += ["# email (written by scripts/setup_email.py)"] + [f"{k}={v}" for k, v in left.items()]
    tmp = ENV + ".new"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(nl.join(lines) + nl)
    os.replace(tmp, ENV)


def password_from(path: str) -> str:
    """The 16-letter Google app password in a text file, with or without its spaces."""
    with open(path, encoding="utf-8-sig", errors="ignore") as f:
        text = f.read()
    m = re.search(r"(?<![A-Za-z])((?:[A-Za-z]{4}[ \t\u00a0-]){3}[A-Za-z]{4}|[A-Za-z]{16})(?![A-Za-z])", text)
    return re.sub(r"[^A-Za-z]", "", m.group(1)) if m else ""


def send_test(to: str) -> bool:
    for k, v in read_env().items():
        if k.startswith("ARCHAI_SMTP"):
            os.environ[k] = v
    os.environ.setdefault("ARCHAI_PUBLIC_URL", "https://archicraft.site")
    sys.path.insert(0, ROOT)
    from store import emails, web_auth
    text, html = emails.layout("", "Email works", ["This is the test email from ArchiCraft.",
                                                   "From now on the site can send password resets, messages, quotations and receipts."],
                               "Open ArchiCraft", emails.base_url(), why="Sent by scripts/setup_email.py.")
    return web_auth._send_email(to, "ArchiCraft test email", text, html=html)


def main() -> int:
    ap = argparse.ArgumentParser(description="Turn on the site's emails")
    ap.add_argument("--from-file", help="text file that holds the app password")
    ap.add_argument("--user", help="the mailbox that sends, for example you@gmail.com")
    ap.add_argument("--host", default="smtp.gmail.com")
    ap.add_argument("--port", default="587")
    ap.add_argument("--test", metavar="EMAIL", help="send a test email to this address")
    ap.add_argument("--preview", metavar="FOLDER", help="write every email as an HTML page")
    a = ap.parse_args()

    if a.preview:
        sys.path.insert(0, ROOT)
        from store import emails
        os.makedirs(a.preview, exist_ok=True)
        for key, (subject, _text, html) in emails.samples().items():
            with open(os.path.join(a.preview, key + ".html"), "w", encoding="utf-8") as f:
                f.write(html)
            print(f"{key:22} {subject}")
        return 0

    have = read_env()
    only_test = bool(a.test and not a.user and not a.from_file and have.get("ARCHAI_SMTP_HOST"))
    if not only_test:
        user = a.user or input("Gmail address that sends the emails: ").strip()
        if not MAIL.fullmatch(user):
            print("That is not an email address.")
            return 1
        found = a.from_file or next(iter(glob.glob(os.path.join(ROOT, "*[Ss][Mm][Tt][Pp]*[Pp]assword*.txt"))), "")
        pw = password_from(found) if found and os.path.exists(found) else ""
        if pw:
            print(f"App password read from {os.path.basename(found)}.")
        else:
            if found:
                print(f"No 16-letter app password in {os.path.basename(found)}.")
            pw = re.sub(r"\s", "", getpass.getpass("App password (nothing is shown while you type): "))
        if len(pw) < 8:
            print("No password given. Nothing was changed.")
            return 1
        write_env({"ARCHAI_SMTP_HOST": a.host, "ARCHAI_SMTP_PORT": a.port, "ARCHAI_SMTP_USER": user, "ARCHAI_SMTP_PASSWORD": pw,
                   "ARCHAI_SMTP_FROM": f"ArchiCraft <{user}>"})
        print("Saved in .env.")
        a.test = a.test or user
    print(f"Sending a test email to {a.test} ...")
    if send_test(a.test):
        print("Sent. Look in the inbox, and in Spam the first time. Restart the site so that it uses the new settings.")
        return 0
    print("The email was not sent. The reason is in the line above. With Gmail you need 2-Step Verification and an app password:")
    print("https://myaccount.google.com/apppasswords")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
