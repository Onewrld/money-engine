"""Outreach engine: CRM + multi-step sequences + reply/bounce detection + suppression.

Design rules (deliverability and law first):
  * plain-text emails, one link, real sender, real postal address, clear opt-out (CAN-SPAM)
  * List-Unsubscribe header on every message; opt-outs are permanent (suppression table)
  * daily cap, business-hours window, randomised spacing between sends
  * follow-ups thread under the first email (In-Reply-To/References)
  * any reply stops the sequence immediately; bounces are suppressed
  * DRY RUN by default: messages are written to output/outbox/*.eml for review.
    Nothing is sent unless you pass --send.

Credentials come from environment variables, never files:
  SMTP_HOST SMTP_PORT SMTP_USER SMTP_PASS   (e.g. smtp.gmail.com 587 + a Google app password)
  IMAP_HOST                                 (e.g. imap.gmail.com) for `sync`

Commands:
  python -m agency.mailer load output/campaign.json
  python -m agency.mailer run [--send] [--limit 10]
  python -m agency.mailer sync
  python -m agency.mailer status
  python -m agency.mailer mark someone@example.com won|lost|optout
"""
from __future__ import annotations

import argparse
import email
import imaplib
import json
import os
import random
import re
import smtplib
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import make_msgid, formataddr, parseaddr, formatdate
from pathlib import Path
from zoneinfo import ZoneInfo

DB = Path("crm.db")
OUTBOX = Path("output/outbox")
FOLLOWUP_GAPS_DAYS = [3, 4, 7]           # step1 after 3d, step2 after 4 more, step3 after 7 more
OPT_OUT = re.compile(r"\b(unsubscribe|stop|remove me|no thanks|not interested|take me off|don'?t contact)\b", re.I)
BOUNCE_FROM = re.compile(r"mailer-daemon|postmaster|mail delivery", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

SCHEMA = """
create table if not exists leads(
  id integer primary key, email text unique, name text, tier text, score int, pitch_url text,
  subject text, body text, followups text, status text default 'queued', step int default 0,
  next_due text, first_msgid text, last_sent text, created text, notes text default '');
create table if not exists events(id integer primary key, lead_id int, ts text, kind text, detail text);
create table if not exists suppression(email text primary key, reason text, ts text);
"""
ACTIVE = ("queued", "in_sequence")


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None).replace(microsecond=0)


def db() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def agency_cfg() -> dict:
    a = json.loads(Path("agency.json").read_text())
    a.setdefault("mail", {})
    m = a["mail"]
    m.setdefault("daily_cap", 30)
    m.setdefault("timezone", "America/New_York")
    m.setdefault("window", [8, 17])          # local hours, start inclusive, end exclusive
    m.setdefault("weekdays_only", True)
    m.setdefault("min_gap_s", 45)
    m.setdefault("max_gap_s", 140)
    return a


def log(c, lead_id, kind, detail=""):
    c.execute("insert into events(lead_id,ts,kind,detail) values(?,?,?,?)", (lead_id, now_utc().isoformat(), kind, detail))


def suppress(c, addr, reason):
    c.execute("insert or replace into suppression values(?,?,?)", (addr.lower(), reason, now_utc().isoformat()))


# ---------------------------------------------------------------- load
def cmd_load(path: str):
    c = db()
    camp = json.loads(Path(path).read_text())
    added = skipped = 0
    for l in camp["leads"]:
        addr = (l.get("email") or "").strip().lower()
        if not addr or not EMAIL_RE.fullmatch(addr):
            skipped += 1; continue
        if c.execute("select 1 from suppression where email=?", (addr,)).fetchone():
            skipped += 1; continue
        try:
            c.execute("""insert into leads(email,name,tier,score,pitch_url,subject,body,followups,next_due,created)
                         values(?,?,?,?,?,?,?,?,?,?)""",
                      (addr, l["name"], l["tier"], l["score"], l["pitch_url"], l["subject"], l["body"],
                       json.dumps(l["followups"]), now_utc().isoformat(), now_utc().isoformat()))
            added += 1
        except sqlite3.IntegrityError:
            skipped += 1  # already in CRM: never double-enrol
    c.commit()
    print(f"Loaded {added} new leads ({skipped} skipped: no email, suppressed or already enrolled)")


# ---------------------------------------------------------------- compose
def signature(a) -> str:
    return (f"\n\n{a['owner']}\n{a['name']} · {a['phone']}\n{a['address']}\n"
            f"Not interested? Reply \"unsubscribe\" and you won't hear from me again.")


def compose(lead, a, step: int) -> EmailMessage:
    m = EmailMessage()
    m["From"] = formataddr((a["owner"], a["email"]))
    m["To"] = lead["email"]
    m["Date"] = formatdate(localtime=True)
    domain = a["email"].split("@")[-1]
    m["Message-ID"] = make_msgid(domain=domain)
    m["List-Unsubscribe"] = f"<mailto:{a['email']}?subject=unsubscribe>"
    if step == 0:
        m["Subject"] = lead["subject"]
        m.set_content(lead["body"])  # body already carries the signature + opt-out
    else:
        fu = json.loads(lead["followups"])[step - 1]
        m["Subject"] = "Re: " + lead["subject"]
        if lead["first_msgid"]:
            m["In-Reply-To"] = lead["first_msgid"]
            m["References"] = lead["first_msgid"]
        m.set_content(fu[1] + signature(a))
    return m


# ---------------------------------------------------------------- run
def in_window(a, at: datetime | None = None) -> bool:
    m = a["mail"]
    local = (at or datetime.now(ZoneInfo(m["timezone"]))).astimezone(ZoneInfo(m["timezone"]))
    if m["weekdays_only"] and local.weekday() >= 5:
        return False
    return m["window"][0] <= local.hour < m["window"][1]


def sent_today(c, a) -> int:
    tz = ZoneInfo(a["mail"]["timezone"])
    start_local = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    start_utc = start_local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None).isoformat()
    return c.execute("select count(*) from events where kind in ('sent','dry_run') and ts>=?", (start_utc,)).fetchone()[0]


class SMTPTransport:
    def __init__(self):
        for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS"):
            if not os.environ.get(k):
                sys.exit(f"Missing environment variable {k}. See the top of agency/mailer.py.")
        self.s = smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 587)), timeout=30)
        self.s.starttls()
        self.s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])

    def send(self, msg):
        self.s.send_message(msg)

    def close(self):
        self.s.quit()


class DryRunTransport:
    def send(self, msg):
        OUTBOX.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^a-z0-9]+", "-", msg["To"].lower())
        n = len(list(OUTBOX.glob(f"{safe}*.eml")))
        (OUTBOX / f"{safe}-{n}.eml").write_bytes(bytes(msg))

    def close(self):
        pass


def cmd_run(send: bool, limit: int, ignore_window: bool = False, transport=None, sleep=time.sleep):
    a = agency_cfg()
    c = db()
    if not ignore_window and not in_window(a):
        print("Outside the sending window (see agency.json → mail.window). Nothing sent."); return 0
    room = a["mail"]["daily_cap"] - sent_today(c, a)
    if room <= 0:
        print("Daily cap reached. Nothing sent."); return 0
    due = c.execute(f"""select * from leads where status in {ACTIVE} and next_due<=?
                        order by step desc, score desc limit ?""",   # follow-ups first, then best leads
                    (now_utc().isoformat(), min(room, limit))).fetchall()
    if not due:
        print("No messages due."); return 0
    tr = transport or (SMTPTransport() if send else DryRunTransport())
    n = 0
    try:
        for i, lead in enumerate(due):
            if c.execute("select 1 from suppression where email=?", (lead["email"],)).fetchone():
                c.execute("update leads set status='opted_out' where id=?", (lead["id"],)); continue
            step = lead["step"]
            msg = compose(lead, a, step)
            tr.send(msg)
            n += 1
            nxt = step + 1
            total = 1 + len(json.loads(lead["followups"]))
            status = "finished" if nxt >= total else "in_sequence"
            next_due = (now_utc() + timedelta(days=FOLLOWUP_GAPS_DAYS[step])).isoformat() if nxt < total else None
            c.execute("""update leads set step=?, status=?, next_due=?, last_sent=?,
                         first_msgid=coalesce(first_msgid, ?) where id=?""",
                      (nxt, status, next_due, now_utc().isoformat(), msg["Message-ID"], lead["id"]))
            log(c, lead["id"], "sent" if send else "dry_run", f"step {step}: {msg['Subject']}")
            c.commit()
            print(f"  {'SENT' if send else 'DRAFT'} step {step} → {lead['name']} <{lead['email']}>")
            if send and i < len(due) - 1:
                sleep(random.uniform(a["mail"]["min_gap_s"], a["mail"]["max_gap_s"]))
    finally:
        tr.close()
    print(f"{n} message(s) {'sent' if send else f'written to {OUTBOX} (dry run)'}")
    return n


# ---------------------------------------------------------------- sync (replies, opt-outs, bounces)
def text_of(msg) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
        return ""
    return (msg.get_payload(decode=True) or b"").decode(msg.get_content_charset() or "utf-8", "replace")


def classify(msg, known: set[str]) -> tuple[str, str] | None:
    """Return (kind, lead_email) for messages that matter, else None."""
    frm = parseaddr(msg.get("From", ""))[1].lower()
    body = text_of(msg)
    if BOUNCE_FROM.search(msg.get("From", "")):
        for addr in EMAIL_RE.findall(body):
            if addr.lower() in known:
                return "bounced", addr.lower()
        return None
    if frm in known:
        first = body.split("\nOn ")[0][:600]  # ignore the quoted thread below the reply
        if OPT_OUT.search(first) or OPT_OUT.search(msg.get("Subject", "")):
            return "opted_out", frm
        return "replied", frm
    return None


def apply_event(c, kind, addr, subject=""):
    lead = c.execute("select * from leads where email=?", (addr,)).fetchone()
    if not lead or lead["status"] in ("won", "lost", kind):
        return False
    c.execute("update leads set status=?, next_due=null where id=?", (kind, lead["id"]))
    if kind in ("opted_out", "bounced"):
        suppress(c, addr, kind)
    log(c, lead["id"], kind, subject)
    return True


def cmd_sync(days: int = 30):
    host = os.environ.get("IMAP_HOST")
    if not host:
        sys.exit("Set IMAP_HOST (plus SMTP_USER / SMTP_PASS) to sync replies.")
    c = db()
    known = {r[0] for r in c.execute("select email from leads")}
    im = imaplib.IMAP4_SSL(host)
    im.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
    im.select("INBOX", readonly=True)
    since = (datetime.now() - timedelta(days=days)).strftime("%d-%b-%Y")
    _, data = im.search(None, f'(SINCE "{since}")')
    changes = {"replied": 0, "opted_out": 0, "bounced": 0}
    for num in data[0].split():
        _, msgdata = im.fetch(num, "(BODY.PEEK[])")
        msg = email.message_from_bytes(msgdata[0][1])
        res = classify(msg, known)
        if res and apply_event(c, res[0], res[1], msg.get("Subject", "")):
            changes[res[0]] += 1
    c.commit()
    im.logout()
    print("Sync:", ", ".join(f"{v} {k}" for k, v in changes.items()))
    hot = c.execute("select name,email from leads where status='replied'").fetchall()
    if hot:
        print("\nReplied — answer these today:")
        for h in hot:
            print(f"  • {h['name']} <{h['email']}>")


# ---------------------------------------------------------------- status / mark
def cmd_status():
    c = db()
    rows = c.execute("select status,count(*) n from leads group by status").fetchall()
    total = sum(r["n"] for r in rows) or 1
    print("Pipeline")
    for r in sorted(rows, key=lambda r: -r["n"]):
        print(f"  {r['status']:<12} {r['n']:>5}  {r['n']/total:6.1%}")
    contacted = c.execute("select count(*) from leads where step>0").fetchone()[0]
    replied = c.execute("select count(*) from leads where status in ('replied','won','lost')").fetchone()[0]
    won = c.execute("select count(*) from leads where status='won'").fetchone()[0]
    if contacted:
        print(f"\nReply rate {replied/contacted:.1%} · Win rate {won/contacted:.1%} of {contacted} contacted")
    print(f"Suppressed addresses: {c.execute('select count(*) from suppression').fetchone()[0]}")


def cmd_mark(addr, status):
    c = db()
    status = {"optout": "opted_out"}.get(status, status)
    lead = c.execute("select id from leads where email=?", (addr.lower(),)).fetchone()
    if not lead:
        sys.exit("No such lead")
    c.execute("update leads set status=?, next_due=null where id=?", (status, lead["id"]))
    if status == "opted_out":
        suppress(c, addr, "manual")
    log(c, lead["id"], status, "manual")
    c.commit()
    print(f"{addr} → {status}")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("load").add_argument("campaign")
    r = sp.add_parser("run")
    r.add_argument("--send", action="store_true", help="Actually send. Without it, drafts go to output/outbox.")
    r.add_argument("--limit", type=int, default=10)
    r.add_argument("--ignore-window", action="store_true")
    s = sp.add_parser("sync"); s.add_argument("--days", type=int, default=30)
    sp.add_parser("status")
    m = sp.add_parser("mark"); m.add_argument("email"); m.add_argument("status", choices=["won", "lost", "optout", "replied"])
    a = ap.parse_args()
    if a.cmd == "load": cmd_load(a.campaign)
    elif a.cmd == "run": cmd_run(a.send, a.limit, a.ignore_window)
    elif a.cmd == "sync": cmd_sync(a.days)
    elif a.cmd == "status": cmd_status()
    elif a.cmd == "mark": cmd_mark(a.email, a.status)


if __name__ == "__main__":
    main()
