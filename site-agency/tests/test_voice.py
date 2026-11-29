import itertools, json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agency import voice, leads, osm

AGENCY = json.loads((ROOT / "agency.json").read_text())
MARKET = {"roofing": {"listed": 14, "with_site": 9, "no_site": 3, "weak_site": 2}}


class VoiceTests(unittest.TestCase):
    def test_every_variant_reads_human(self):
        names = ["Summit Ridge Roofing LLC", "Joe's Cuts", "A1 Plumbing & Drain Co.", "Ortiz Auto Repair", "Bright Clean"]
        trades = ["roofing", "barber", "plumbing", "auto_repair", "cleaning"]
        sites = ["", "https://facebook.com/x", "https://real-site.com"]
        n = 0
        for (nm, tr), site, owner, rc in itertools.product(zip(names, trades), sites, ["", "Ana Ruiz"], [0, 45]):
            l = {"name": nm, "trade": tr, "city": "Columbus", "website": site, "owner": owner,
                 "rating": 4.8 if rc else 0, "review_count": rc, "hours": "Mo-Sa 08:00-17:00"}
            o = leads.outreach(l, AGENCY, "https://x.netlify.app/pitch/s/", MARKET)
            for text in [o["email"], o["email_subject"], o["dm"]] + [f[1] for f in o["followups"]]:
                self.assertEqual(voice.lint(text), [], f"{nm}/{site}: {text}")
            self.assertEqual(o["email_subject"], o["email_subject"].lower())
            n += 1
        self.assertGreater(n, 50)

    def test_linter_catches_ai_tells(self):
        for bad in ["I hope this finds you well!", "Let's elevate your online presence — today",
                    "We offer a seamless, tailored solution.", "Great news!! \U0001F680", "Hi {first_name}", "Hi None,"]:
            self.assertTrue(voice.lint(bad), bad)

    def test_facts_are_only_from_data(self):
        l = {"name": "X Roofing", "trade": "roofing", "trade_key": "roofing", "city": "Columbus", "website": "",
             "review_count": 0, "rating": 0, "hours": ""}
        self.assertEqual(voice.facts(l, None), [])
        f = voice.facts(l, MARKET)
        self.assertIn("14 roofers", f[0]); self.assertIn("9 of them", f[0])

    def test_variants_are_stable_and_varied(self):
        a = voice.email({"name": "Fade Factory", "trade": "barber"}, AGENCY, "u")
        b = voice.email({"name": "Fade Factory", "trade": "barber"}, AGENCY, "u")
        self.assertEqual(a, b)
        subjects = {voice.email({"name": f"Shop {i}", "trade": "barber"}, AGENCY, "u")[0].split(" ")[0] for i in range(40)}
        self.assertGreater(len(subjects), 2)


class OsmTests(unittest.TestCase):
    def test_normalize_and_market(self):
        els = [{"type": "node", "id": 1, "lat": 40, "lon": -83, "tags": {"name": "Ace Roofing", "craft": "roofer", "phone": "+1 614 555 0100;+1 614 555 0101",
                 "addr:housenumber": "12", "addr:street": "High St", "addr:city": "Columbus", "opening_hours": "Mo-Fr 08:00-17:00"}},
               {"type": "way", "id": 2, "center": {"lat": 40, "lon": -83}, "tags": {"name": "Top Roof", "contact:website": "https://toproof.com", "contact:email": "hi@toproof.com"}},
               {"type": "node", "id": 3, "tags": {"craft": "roofer"}},
               {"type": "node", "id": 4, "tags": {"name": "Ace Roofing", "phone": "614-555-0100"}}]
        rows = osm.dedupe([r for r in (osm.normalize(e, "roofing", "Columbus") for e in els) if r])
        self.assertEqual([r["name"] for r in rows], ["Ace Roofing", "Top Roof"])
        self.assertEqual(rows[0]["phone"], "+1 614 555 0100"); self.assertEqual(rows[0]["address"], "12 High St, Columbus")
        self.assertEqual(rows[1]["email"], "hi@toproof.com")
        m = osm.market_stats(rows)["roofing"]
        self.assertEqual((m["listed"], m["with_site"], m["no_site"]), (2, 1, 1))


if __name__ == "__main__":
    unittest.main()
