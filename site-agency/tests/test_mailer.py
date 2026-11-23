import json, os, shutil, tempfile, unittest
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
import sys; sys.path.insert(0, str(ROOT))
from agency import mailer


class FakeTransport:
    def __init__(self): self.sent = []
    def send(self, m): self.sent.append(m)
    def close(self): pass


def mk(frm, subject, body):
    m = EmailMessage(); m["From"] = frm; m["Subject"] = subject; m.set_content(body); return m


class MailerTest(unittest.TestCase):
    def setUp(self):
        self.old = os.getcwd(); self.tmp = tempfile.mkdtemp(); os.chdir(self.tmp)
        a = json.loads((ROOT / "agency.json").read_text()); a["mail"] = {"daily_cap": 2}
        Path("agency.json").write_text(json.dumps(a))
        import subprocess
        subprocess.run([sys.executable, "-m", "agency.pipeline", str(ROOT / "leads/sample_leads.csv"), "--min-tier", "C",
                        "--agency", str(ROOT / "agency.json"), "--out", str(Path(self.tmp) / "gen")],
                       cwd=ROOT, check=True, capture_output=True)
        Path("c.json").write_text((Path(self.tmp) / "gen/campaign.json").read_text())
        mailer.cmd_load("c.json")

    def tearDown(self):
        os.chdir(self.old); shutil.rmtree(self.tmp)

    def advance(self, days):
        c = mailer.db(); c.execute("update leads set next_due=?", ((datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)).isoformat(),)); c.commit()

    def test_sequence_threading_cap_and_reply_stop(self):
        t = FakeTransport()
        n = mailer.cmd_run(True, 10, ignore_window=True, transport=t, sleep=lambda s: None)
        self.assertEqual(n, 2, "daily cap of 2 respected")
        self.assertIn("List-Unsubscribe", t.sent[0])
        self.assertIn("unsubscribe", t.sent[0].get_content().lower())
        c = mailer.db(); c.execute("delete from events"); c.commit()   # new day
        n = mailer.cmd_run(True, 10, ignore_window=True, transport=t, sleep=lambda s: None)
        self.assertEqual(n, 1, "third lead gets its first email; follow-ups not due yet")
        c.execute("delete from events"); c.commit(); self.advance(3)
        first = t.sent[0]
        n = mailer.cmd_run(True, 10, ignore_window=True, transport=t, sleep=lambda s: None)
        fu = [m for m in t.sent[3:] if m["To"] == first["To"]][0]
        self.assertTrue(fu["Subject"].startswith("Re: "))
        self.assertEqual(fu["In-Reply-To"], first["Message-ID"], "follow-up threads under first email")
        # reply stops the sequence
        known = {r[0] for r in c.execute("select email from leads")}
        kind, addr = mailer.classify(mk(first["To"], "Re: x", "Sounds good, how do we start?"), known)
        self.assertEqual(kind, "replied"); mailer.apply_event(c, kind, addr); c.commit()
        c.execute("delete from events"); c.commit(); self.advance(10)
        before = len(t.sent)
        mailer.cmd_run(True, 10, ignore_window=True, transport=t, sleep=lambda s: None)
        self.assertFalse(any(m["To"] == addr for m in t.sent[before:]), "no follow-up after reply")

    def test_optout_and_bounce_suppress_forever(self):
        c = mailer.db(); known = {r[0] for r in c.execute("select email from leads")}
        a, b = sorted(known)[:2]
        self.assertEqual(mailer.classify(mk(a, "Re: preview", "No thanks, please remove me.\n\nOn Mon you wrote: ..."), known)[0], "opted_out")
        self.assertEqual(mailer.classify(mk("Mail Delivery Subsystem <mailer-daemon@x.com>", "Undeliverable",
                                            f"Delivery to {b} failed permanently."), known), ("bounced", b))
        self.assertIsNone(mailer.classify(mk("random@other.com", "hi", "hello"), known))
        # quoted "unsubscribe" in our own signature must NOT count as an opt-out
        self.assertEqual(mailer.classify(mk(a, "Re: x", "Yes interested!\n\nOn Tue you wrote:\n> Reply \"unsubscribe\" and..."), known)[0], "replied")
        mailer.apply_event(c, "opted_out", a); c.commit()
        mailer.cmd_load("c.json")  # re-import must not re-enrol
        self.assertEqual(c.execute("select status from leads where email=?", (a,)).fetchone()[0], "opted_out")
        self.assertTrue(c.execute("select 1 from suppression where email=?", (a,)).fetchone())

    def test_window(self):
        a = mailer.agency_cfg(); tz = ZoneInfo(a["mail"]["timezone"])
        self.assertTrue(mailer.in_window(a, datetime(2026, 11, 23, 10, tzinfo=tz)))   # Monday 10am
        self.assertFalse(mailer.in_window(a, datetime(2026, 11, 23, 21, tzinfo=tz)))  # Monday 9pm
        self.assertFalse(mailer.in_window(a, datetime(2026, 11, 22, 10, tzinfo=tz)))  # Sunday

    def test_dry_run_writes_eml(self):
        n = mailer.cmd_run(False, 10, ignore_window=True)
        self.assertEqual(n, 2); self.assertEqual(len(list(Path("output/outbox").glob("*.eml"))), 2)


if __name__ == "__main__":
    unittest.main()
