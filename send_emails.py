#!/usr/bin/env python3
"""Interactive, confirmation-gated sender for the Hacktoberfest thank-you email."""
from __future__ import annotations

import argparse
import csv
import getpass
import html
import os
import re
import smtplib
import sys
import time
import webbrowser
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
from typing import Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
PARTICIPANTS_CSV = BASE_DIR / "participants.csv"
TEMPLATE_HTML = BASE_DIR / "email_template.html"
HERO_GIF = BASE_DIR / "assets" / "hacktoberfest_hero.gif"
SEND_LOG = BASE_DIR / "send_log.csv"
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def load_dotenv_file(path: Path = BASE_DIR / ".env") -> None:
    """Load simple KEY=VALUE settings without an external dependency."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def clean(value: object) -> str:
    if value is None:
        return ""
    s = str(value).strip()
    return "" if s.lower() in {"nan", "none", "null"} else s


def read_recipients(path: Path = PARTICIPANTS_CSV) -> Tuple[List[Dict[str, str]], int]:
    if not path.exists():
        raise FileNotFoundError(f"Recipient CSV not found: {path}")
    accepted: Dict[str, Dict[str, str]] = {}
    skipped = 0
    with path.open("r", newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fields = [str(k or "").strip().lower() for k in (reader.fieldnames or [])]
        if "email" not in fields:
            raise ValueError("participants.csv must contain an 'email' column.")
        status_present = "status" in fields
        for raw in reader:
            row = {str(k or "").strip().lower(): clean(v) for k, v in raw.items()}
            if status_present:
                norm_status = row.get("status", "").lower().replace("_", "-").replace(" ", "-")
                if norm_status not in {"checked-in", "checkedin"}:
                    skipped += 1
                    continue
            email = row.get("email", "").lower()
            if not EMAIL_RE.fullmatch(email):
                skipped += 1
                continue
            first = row.get("first_name", "") or row.get("name", "") or "there"
            last = row.get("last_name", "")
            candidate = {"first_name": first, "last_name": last, "email": email}
            if email not in accepted:
                accepted[email] = candidate
            else:
                # Merge a non-empty name into an otherwise empty duplicate row.
                for key in ("first_name", "last_name"):
                    if not accepted[email].get(key) and candidate.get(key):
                        accepted[email][key] = candidate[key]
    return sorted(accepted.values(), key=lambda item: item["email"]), skipped


def render_html(first_name: str, *, for_email: bool) -> str:
    template = TEMPLATE_HTML.read_text(encoding="utf-8")
    display_name = html.escape(clean(first_name) or "there")
    rendered = template.replace("{{first_name}}", display_name)
    if for_email:
        rendered = rendered.replace('src="assets/hacktoberfest_hero.gif"', 'src="cid:hacktoberfesthero"')
    return rendered


def generate_preview(recipients: List[Dict[str, str]]) -> Path:
    person = {"first_name": "Alex", "email": ""}  # use sample content, not a real attendee
    rendered = render_html(person.get("first_name", "Alex"), for_email=False)
    dest = BASE_DIR / "preview_email.html"
    dest.write_text(rendered, encoding="utf-8")
    try:
        webbrowser.open(dest.resolve().as_uri())
    except Exception:
        pass
    print(f"\nPreview saved to: {dest}")
    print("The animated banner is loaded from assets/hacktoberfest_hero.gif.")
    return dest


def prompt_config() -> Dict[str, str]:
    load_dotenv_file()
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip() or "smtp.gmail.com"
    port = os.getenv("SMTP_PORT", "587").strip() or "587"
    username = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    from_email = os.getenv("FROM_EMAIL", "").strip() or username
    from_name = os.getenv("FROM_NAME", "AWS Cloud Club — USCS").strip()

    print("\nEmail account setup (credentials are not printed or written to the send log).")
    if not username:
        username = input("SMTP/Gmail account email: ").strip()
    if not password:
        password = getpass.getpass("SMTP app password (input hidden): ").strip()
    if not from_email:
        from_email = input("From email address [same as SMTP account]: ").strip() or username
    if not from_name:
        from_name = "AWS Cloud Club — USCS"
    if not EMAIL_RE.fullmatch(username) or not EMAIL_RE.fullmatch(from_email):
        raise ValueError("SMTP_USER and FROM_EMAIL must be valid email addresses.")
    if not password:
        raise ValueError("SMTP password/app password is required.")
    try:
        port_num = int(port)
    except ValueError as exc:
        raise ValueError("SMTP_PORT must be a number, usually 587.") from exc
    return {"host": host, "port": str(port_num), "username": username, "password": password,
            "from_email": from_email, "from_name": from_name}


def build_message(to_email: str, first_name: str, config: Dict[str, str]) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = f"Thanks for building with us at Hacktoberfest Hack Day, {clean(first_name) or 'there'}!"
    msg["From"] = formataddr((config["from_name"], config["from_email"]))
    msg["To"] = to_email
    msg["Reply-To"] = config["from_email"]
    plain = (
        f"Hi {clean(first_name) or 'there'},\n\n"
        "Thank you for participating in MLH Hacktoberfest Hack Day — Dehradun 2026 at Uttaranchal University. "
        "Your curiosity, ideas, and community spirit made the event special.\n\n"
        "We have included partner offers and claim links in the HTML version of this email. Eligibility, expiry dates, "
        "availability and provider terms may apply.\n\n"
        "Keep building, keep learning, and stay connected.\n\n"
        "AWS Cloud Club — USCS\nUttaranchal University, Dehradun\naws-sbg@uscs.dr5t.tech\n"
    )
    msg.set_content(plain)
    html_part = render_html(first_name, for_email=True)
    msg.add_alternative(html_part, subtype="html")
    html_message = msg.get_payload()[-1]
    html_message.add_related(HERO_GIF.read_bytes(), maintype="image", subtype="gif", cid="<hacktoberfesthero>", filename="hacktoberfest_hero.gif")
    return msg


def connect_smtp(config: Dict[str, str]) -> smtplib.SMTP:
    server = smtplib.SMTP(config["host"], int(config["port"]), timeout=30)
    server.ehlo()
    server.starttls()
    server.ehlo()
    server.login(config["username"], config["password"])
    return server


def send_one(server: smtplib.SMTP, recipient: Dict[str, str], config: Dict[str, str]) -> None:
    msg = build_message(recipient["email"], recipient.get("first_name", "there"), config)
    server.send_message(msg)


def append_log(email: str, status: str, detail: str = "") -> None:
    exists = SEND_LOG.exists()
    with SEND_LOG.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["timestamp_utc", "email", "status", "detail"])
        if not exists:
            writer.writeheader()
        writer.writerow({"timestamp_utc": datetime.now(timezone.utc).isoformat(), "email": email,
                         "status": status, "detail": detail[:400]})


def test_send(recipients: List[Dict[str, str]]) -> None:
    destination = input("Send a test email to which address? ").strip().lower()
    if not EMAIL_RE.fullmatch(destination):
        print("That does not look like a valid email address. Nothing sent.")
        return
    sample = recipients[0] if recipients else {"first_name": "there"}
    recipient = {"email": destination, "first_name": sample.get("first_name", "there"), "last_name": ""}
    config = prompt_config()
    print(f"Connecting to {config['host']}:{config['port']}...")
    with connect_smtp(config) as server:
        send_one(server, recipient, config)
    print(f"Test message sent to {destination}. Check inbox and spam/promotions before bulk send.")


def bulk_send(recipients: List[Dict[str, str]]) -> None:
    if not recipients:
        print("No valid checked-in recipients found. Nothing sent.")
        return
    print(f"\nREADY TO SEND: {len(recipients)} individual emails")
    print("Each recipient will receive a separate message; other recipients will not be visible.")
    print("Recommended: run a test send first and verify image, links and mobile layout.")
    confirmation = input(f"To authorize bulk sending, type exactly SEND {len(recipients)}: ").strip()
    if confirmation != f"SEND {len(recipients)}":
        print("Confirmation did not match. No emails were sent.")
        return
    config = prompt_config()
    sent = failed = 0
    print(f"\nConnecting to {config['host']}:{config['port']}...")
    try:
        with connect_smtp(config) as server:
            for idx, person in enumerate(recipients, start=1):
                email = person["email"]
                try:
                    send_one(server, person, config)
                    append_log(email, "sent")
                    sent += 1
                    print(f"[{idx}/{len(recipients)}] SENT  {email}")
                except Exception as exc:
                    append_log(email, "failed", f"{type(exc).__name__}: {exc}")
                    failed += 1
                    print(f"[{idx}/{len(recipients)}] FAILED {email} — {type(exc).__name__}: {exc}")
                time.sleep(0.8)  # gentle pacing to reduce provider throttling
    except Exception as exc:
        print(f"SMTP connection/login failed: {type(exc).__name__}: {exc}")
        print("No bulk messages were sent unless the failure happened after sending began.")
        return
    print(f"\nFinished. Sent: {sent}. Failed: {failed}. Log: {SEND_LOG}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive Hacktoberfest thank-you email sender")
    parser.add_argument("--preview", action="store_true", help="Generate and open the HTML email preview, then exit")
    parser.add_argument("--count", action="store_true", help="Print unique checked-in recipient count, then exit")
    args = parser.parse_args()
    try:
        recipients, skipped = read_recipients()
    except Exception as exc:
        print(f"Could not load recipients: {exc}", file=sys.stderr)
        return 1
    if args.count:
        print(f"Unique valid checked-in email addresses: {len(recipients)}")
        if skipped:
            print(f"Skipped invalid/non-checked-in rows: {skipped}")
        return 0
    if args.preview:
        generate_preview(recipients)
        return 0
    print("=" * 64)
    print(" HACKTOBERFEST HACK DAY — THANK-YOU EMAIL SENDER")
    print(" AWS Cloud Club — USCS | Uttaranchal University")
    print("=" * 64)
    print(f"Recipient file : {PARTICIPANTS_CSV.name}")
    print(f"Unique emails  : {len(recipients)}")
    print(f"Skipped rows   : {skipped}")
    print("\n1. Preview email in browser")
    print("2. Show first 10 recipients")
    print("3. Send test email")
    print("4. Send to all checked-in recipients")
    print("5. Exit")
    while True:
        choice = input("\nChoose 1-5: ").strip()
        if choice == "1":
            generate_preview(recipients)
        elif choice == "2":
            for person in recipients[:10]:
                name = " ".join(part for part in [person.get("first_name", ""), person.get("last_name", "")] if part).strip() or "(name missing)"
                print(f"- {name} <{person['email']}>")
            if len(recipients) > 10:
                print(f"... and {len(recipients) - 10} more. See participants.csv for full list.")
        elif choice == "3":
            try:
                test_send(recipients)
            except Exception as exc:
                print(f"Test send failed: {type(exc).__name__}: {exc}")
        elif choice == "4":
            try:
                bulk_send(recipients)
            except KeyboardInterrupt:
                print("\nCancelled by user.")
        elif choice == "5":
            print("Exiting. No further emails will be sent.")
            return 0
        else:
            print("Enter a number from 1 to 5.")

if __name__ == "__main__":
    raise SystemExit(main())
