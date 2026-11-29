"""One command: leads CSV -> ranked leads, preview site + 3D pitch page per lead,
outreach pack, CRM-ready campaign file, tracker, and (optionally) a 3D mockup image per lead.

  python3 -m agency.pipeline leads/today.csv --top 30 [--mockups]

Upload output/site/ to Netlify. Each lead gets:
  <base>/<slug>/          the preview website
  <base>/pitch/<slug>/    the 3D pitch page (this is the link that goes in outreach)
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from .leads import read_leads, score, tier, outreach, site_status
from .pitch import write_pitch
from .site import write_site, slugify


def render_mockups(site_dir: Path, slugs: list[str], out_dir: Path):
    """Screenshot the 3D hero of each pitch page: a ready-made image for DMs and walk-ins."""
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:  # fall back to Node Playwright
        import shutil, subprocess
        if not shutil.which("node"):
            print("Playwright not available; skipping mockups."); return
        subprocess.run(["node", str(Path(__file__).with_name("mockup.js")), str(site_dir), str(out_dir), *slugs], check=True)
        return
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1400, "height": 900}, device_scale_factor=1)
        for s in slugs:
            pg.goto((site_dir / "pitch" / s / "index.html").resolve().as_uri())
            pg.wait_for_timeout(1200)
            pg.screenshot(path=str(out_dir / f"{s}.png"))
        b.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--agency", default="agency.json")
    ap.add_argument("--out", default="output")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--min-tier", default="B", choices=["A", "B", "C"])
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--mockups", action="store_true", help="Render a 3D mockup PNG per lead")
    a = ap.parse_args()

    agency = json.loads(Path(a.agency).read_text())
    base = (a.base_url or agency.get("preview_base_url") or "https://YOUR-PREVIEW-SITE.netlify.app").rstrip("/")
    out = Path(a.out)
    site_dir = out / "site"
    site_dir.mkdir(parents=True, exist_ok=True)

    leads = read_leads(a.csv)
    mpath = Path(a.csv).with_suffix(".market.json")
    market = json.loads(mpath.read_text())["trades"] if mpath.exists() else None
    for l in leads:
        l["score"], l["why"] = score(l)
        l["tier"] = tier(l["score"])
    order = "ABC"
    picked = [l for l in sorted(leads, key=lambda x: -x["score"])
              if order.index(l["tier"]) <= order.index(a.min_tier)][: a.top]

    used = set()
    for l in picked:  # two businesses with the same name must never overwrite each other
        cand = slugify(l["name"])
        if cand in used:
            cand = slugify(f"{l['name']} {l.get('city', '')}")
        base_slug, k = cand, 2
        while cand in used:
            cand, k = f"{base_slug}-{k}", k + 1
        used.add(cand)
        l["slug"] = cand

    md = [f"# Outreach pack: {len(picked)} leads\n",
          "Emails are sent by the mailer (`python3 -m agency.mailer`). Use this file for calls, DMs and walk-ins.\n"]
    rows, campaign = [], []
    for n, l in enumerate(picked, 1):
        slug = l["slug"]
        write_site(l, agency, site_dir, preview=True)
        write_pitch(l, agency, site_dir)
        url = f"{base}/pitch/{slug}/"
        o = outreach(l, agency, url, market)
        campaign.append({"name": l["name"], "email": l.get("email", ""), "tier": l["tier"], "score": l["score"],
                         "pitch_url": url, "subject": o["email_subject"], "body": o["email"],
                         "followups": o["followups"]})
        md += [f"\n---\n\n## {n}. {l['name']} · Tier {l['tier']} ({l['score']}/100)\n",
               f"**{l.get('trade','')} · {l.get('city','')} · {l.get('phone','')} · {l.get('email','') or 'no email: call or DM'}**  ",
               f"Why: {'; '.join(l['why'])}  ",
               f"Pitch page: {url}  ",
               f"Mockup image: output/mockups/{slug}.png\n" if a.mockups else "",
               f"### Social DM\n```\n{o['dm']}\n```\n",
               f"### Call script\n```\n{o['call']}\n```\n",
               f"### Email (sent automatically if an address exists)\n**Subject:** {o['email_subject']}\n\n```\n{o['email']}\n```\n"]
        rows.append({"rank": n, "name": l["name"], "tier": l["tier"], "score": l["score"], "trade": l.get("trade", ""),
                     "city": l.get("city", ""), "phone": l.get("phone", ""), "email": l.get("email", ""),
                     "site_status": site_status(l.get("website", "")), "pitch_url": url, "notes": ""})

    (out / "outreach.md").write_text("\n".join(md), encoding="utf-8")
    (out / "campaign.json").write_text(json.dumps({"base_url": base, "leads": campaign}, indent=1), encoding="utf-8")
    with open(out / "tracker.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["rank"])
        w.writeheader(); w.writerows(rows)
    if a.mockups:
        render_mockups(site_dir, [l["slug"] for l in picked], out / "mockups")

    with_email = sum(1 for c in campaign if c["email"])
    print(f"{len(leads)} leads scored, {len(picked)} selected ({with_email} with email, {len(picked)-with_email} call/DM)")
    for r in rows[:10]:
        print(f"  {r['rank']:>2}. [{r['tier']} {r['score']:>3}] {r['name']} ({r['site_status']})")
    print(f"\nUpload {site_dir}/ to Netlify, then:\n  python3 -m agency.mailer load {out/'campaign.json'}\n  python3 -m agency.mailer run          # dry run")


if __name__ == "__main__":
    main()
