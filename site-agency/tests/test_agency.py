import csv, json, re, subprocess, sys, tempfile, unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agency import leads, site, pitch, trades

AGENCY = json.loads((ROOT / "agency.json").read_text())
EVIL = 'Bob\'s "Roofing" </script><script>alert(1)</script> & Sons'


class Balance(HTMLParser):
    """Checks tags are balanced and collects scripts/attributes."""
    VOID = {"meta", "link", "input", "br", "img", "hr", "source"}

    def __init__(self):
        super().__init__(); self.stack = []; self.errors = []; self.scripts = []; self._in = None; self.iframes = []

    def handle_starttag(self, tag, attrs):
        if tag == "iframe": self.iframes.append(dict(attrs).get("src"))
        if tag == "script": self._in = dict(attrs).get("type", "js"); self.scripts.append([self._in, ""])
        if tag not in self.VOID: self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "script": self._in = None
        if tag in self.VOID: return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unexpected </{tag}> (open: {self.stack[-3:]})")
        else:
            self.stack.pop()

    def handle_data(self, d):
        if self._in: self.scripts[-1][1] += d


def parse(html):
    p = Balance(); p.feed(html); p.close(); return p


def lead(**kw):
    base = {"name": "Test Plumbing", "trade": "plumbing", "city": "Austin", "phone": "512-555-0100",
            "email": "a@example.com", "website": "", "rating": 4.8, "review_count": 40, "reviews": []}
    base.update(kw); return base


class SiteTests(unittest.TestCase):
    def test_every_trade_builds_valid_html(self):
        for key in list(trades.TRADES) + ["unknown-trade"]:
            h = site.build_site(lead(trade=key, reviews=[{"text": "Great", "author": "A"}]), AGENCY)
            p = parse(h)
            self.assertEqual(p.errors, [], key); self.assertEqual(p.stack, [], key)
            for typ, body in p.scripts:
                if typ == "application/ld+json": json.loads(body)

    def test_injection_is_escaped_everywhere(self):
        for h in (site.build_site(lead(name=EVIL, city=EVIL, reviews=[{"text": EVIL, "author": EVIL}]), AGENCY),
                  pitch.build_pitch(lead(name=EVIL, city=EVIL, owner=EVIL), AGENCY)):
            self.assertNotIn("<script>alert(1)", h)
            p = parse(h)
            self.assertEqual(p.errors, [])
            for typ, body in p.scripts:
                self.assertNotIn("alert(1)</script>", body)
                if typ == "application/ld+json":
                    self.assertIn("Roofing", json.loads(body)["name"] if "name" in json.loads(body) else "Roofing")

    def test_preview_vs_live(self):
        pv = site.build_site(lead(), AGENCY, preview=True)
        lv = site.build_site(lead(), AGENCY, preview=False)
        self.assertIn('content="noindex,nofollow"', pv); self.assertIn("preview-bar", pv)
        self.assertIn('content="index,follow"', lv); self.assertNotIn('class="preview-bar"', lv)

    def test_missing_optional_fields(self):
        h = site.build_site({"name": "Bare Minimum"}, AGENCY)
        self.assertEqual(parse(h).errors, [])
        self.assertNotIn("None", re.sub(r"<script.*?</script>", "", h, flags=re.S))
        self.assertNotIn('href="tel:"', h)

    def test_phone_formats(self):
        self.assertEqual(site.tel("(512) 555-0100"), "+15125550100")
        self.assertEqual(site.tel("+44 20 7946 0958"), "+442079460958")
        self.assertEqual(site.tel(""), "")


class LeadTests(unittest.TestCase):
    def write(self, rows, header):
        f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="", encoding="utf-8")
        w = csv.writer(f); w.writerow(header); w.writerows(rows); f.close(); return f.name

    def test_aliases_messy_values_and_blank_rows(self):
        path = self.write([["Joe's Cuts", "Barber Shop", "4.6", "1,204", "", "Dallas"],
                           ["", "plumber", "", "", "", ""],
                           ["No Rating Co", "plumber", "", "n/a", "facebook.com/x", "Waco"]],
                          ["Business Name", "Category", "Stars", "Reviews", "Website", "Town"])
        ls = leads.read_leads(path)
        self.assertEqual(len(ls), 2)
        self.assertEqual(ls[0]["review_count"], 1204)
        self.assertEqual(ls[1]["review_count"], 0); self.assertEqual(ls[1]["rating"], 0.0)
        self.assertEqual(leads.site_status(ls[1]["website"]), "weak")

    def test_scoring_order(self):
        hot, _ = leads.score(lead(website="", trade="roofing"))
        weak, _ = leads.score(lead(website="https://x.business.site"))
        has, _ = leads.score(lead(website="https://realsite.com", review_count=2, rating=3.9, email=""))
        self.assertTrue(hot > weak > has)
        self.assertEqual(leads.tier(hot), "A"); self.assertEqual(leads.tier(has), "C")

    def test_outreach_complete_and_compliant(self):
        o = leads.outreach(lead(owner="Ana Ruiz"), AGENCY, "https://x/pitch/test/")
        for text in [o["email"], o["dm"], o["call"], o["email_subject"]] + [f[1] for f in o["followups"]]:
            self.assertNotRegex(text, r"\{[a-z_]+\}", "unfilled placeholder")
        self.assertIn("Hi Ana", o["email"]); self.assertIn(AGENCY["address"], o["email"])
        self.assertIn("unsubscribe", o["email"].lower()); self.assertIn("https://x/pitch/test/", o["email"])


class PipelineTests(unittest.TestCase):
    def test_end_to_end_and_duplicate_names(self):
        tmp = Path(tempfile.mkdtemp())
        src = (ROOT / "leads/sample_leads.csv").read_text(encoding="utf-8").splitlines()
        dup = src[1].replace("owner@example.com", "other@example.com").replace("(614) 555-0142", "(614) 555-0999")
        (tmp / "l.csv").write_text("\n".join(src + [dup]) + "\n", encoding="utf-8")
        r = subprocess.run([sys.executable, "-m", "agency.pipeline", str(tmp / "l.csv"), "--min-tier", "C",
                            "--out", str(tmp / "o")], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        camp = json.loads((tmp / "o/campaign.json").read_text())["leads"]
        urls = [c["pitch_url"] for c in camp]
        self.assertEqual(len(urls), len(set(urls)), "two businesses with the same name must get different pages")
        for c in camp:
            slug = c["pitch_url"].rstrip("/").split("/")[-1]
            ph = (tmp / "o/site/pitch" / slug / "index.html").read_text()
            for src_ in parse(ph).iframes:
                self.assertTrue((tmp / "o/site/pitch" / slug / src_).resolve().exists(), src_)
        with open(tmp / "o/tracker.csv") as f:
            self.assertEqual(len(list(csv.DictReader(f))), len(camp))


if __name__ == "__main__":
    unittest.main()


class MotionTests(unittest.TestCase):
    def test_every_trade_has_a_scene_that_rests_on_its_final_frame(self):
        from agency import motion
        for k in list(trades.TRADES) + ["unknown"]:
            svg, css = motion.scene(k)
            self.assertTrue(svg.startswith("<svg") and svg.endswith("</svg>"))
            self.assertIn('aria-label="', svg)
            # all animation lives behind the reduced-motion guard, so the resting state is the final frame
            head, _, guarded = css.partition("@media (prefers-reduced-motion:no-preference){")
            self.assertNotIn("animation:", head)
        self.assertNotEqual(motion.scene("roofing")[0], motion.scene("plumbing")[0])
