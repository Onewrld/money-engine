"""Lead scoring and personalised outreach generation.

Score = how likely this business is to BUY quickly and pay well:
  * no website (or only a Facebook/Linktree/free builder page) -> biggest pain
  * many good reviews -> established, has cash, cares about reputation
  * high-ticket trade -> one new customer pays for the site many times over
  * reachable by email -> cheapest channel
"""
from __future__ import annotations

import csv
import re

HIGH_TICKET = {"roofing", "hvac", "plumbing", "electrician", "auto_repair", "landscaping"}
WEAK_SITE = re.compile(r"facebook\.com|instagram\.com|linktr\.ee|business\.site|wixsite\.com|"
                       r"godaddysites\.com|square\.site|yelp\.com|weebly\.com|carrd\.co|sites\.google", re.I)

ALIASES = {"business": "name", "business_name": "name", "title": "name", "category": "trade",
           "type": "trade", "industry": "trade", "reviews": "review_count", "reviews_count": "review_count",
           "total_reviews": "review_count", "stars": "rating", "phone_number": "phone", "site": "website",
           "url": "website", "location": "city", "town": "city"}


def _num(v) -> float:
    """'1,204' -> 1204, '4.8 stars' -> 4.8, 'n/a' / '' -> 0."""
    m = re.search(r"\d[\d,]*\.?\d*", str(v or ""))
    return float(m.group().replace(",", "")) if m else 0.0


def read_leads(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        d = {}
        for k, v in r.items():
            k = (k or "").strip().lower().replace(" ", "_")
            d[ALIASES.get(k, k)] = (v or "").strip()
        if not d.get("name"):
            continue
        d["rating"] = min(5.0, max(0.0, _num(d.get("rating"))))
        d["review_count"] = int(_num(d.get("review_count")))
        d["reviews"] = [{"text": d[k], "author": d.get(k + "_author") or "Google review", "stars": 5}
                        for k in ("review1", "review2", "review3") if d.get(k)]
        out.append(d)
    return out


def site_status(url: str) -> str:
    if not url:
        return "none"
    if WEAK_SITE.search(url):
        return "weak"
    return "has_site"


def score(lead: dict) -> tuple[int, list[str]]:
    from .trades import get, TRADES
    pts, why = 0, []
    st = site_status(lead.get("website", ""))
    if st == "none":
        pts += 45; why.append("No website: losing customers who search Google")
    elif st == "weak":
        pts += 32; why.append("Only a social or free-builder page")
    else:
        pts += 5; why.append("Has a site (redesign pitch only)")
    rc, rt = lead["review_count"], lead["rating"]
    if rc >= 20 and rt >= 4.5:
        pts += 25; why.append(f"{rc} reviews at {rt}★: established and reputation-proud")
    elif rc >= 8 and rt >= 4.0:
        pts += 15; why.append(f"{rc} reviews: active business")
    elif rc > 0:
        pts += 6
    trade_key = next((k for k, v in TRADES.items() if v is get(lead.get("trade", ""))), "")
    if trade_key in HIGH_TICKET:
        pts += 15; why.append("High-ticket trade: one job pays for the site")
    else:
        pts += 8
    if lead.get("email"):
        pts += 10; why.append("Email available")
    if lead.get("phone"):
        pts += 5
    return min(pts, 100), why


def tier(s: int) -> str:
    return "A" if s >= 75 else "B" if s >= 55 else "C"


def outreach(lead: dict, agency: dict, preview_url: str, market: dict | None = None) -> dict:
    """All copy comes from agency.voice, which keeps it specific, true and human-sounding."""
    from . import voice
    from .trades import TRADES, get
    lead = dict(lead)
    lead["trade_key"] = next((k for k, v in TRADES.items() if v is get(lead.get("trade", ""))), lead.get("trade", ""))
    subject, body = voice.email(lead, agency, preview_url, market)
    me = agency["owner"].split(" ")[0]
    sn = voice.short_name(lead["name"])
    call = (f"\"Hi, is this the owner of {sn}? This is {me}, I'm local. I build websites for "
            f"{voice.PLURAL.get(lead['trade_key'], 'local businesses')} and I actually already made one for you. "
            f"Could I text or email you the link? Takes thirty seconds to look at.\"\n"
            f"  Yes: get their email or mobile, send it while you're on the phone, ask what they'd change.\n"
            f"  'Not interested': \"Totally fair. Mind if I send it anyway? If it's not for you, just delete it.\"\n"
            f"  'How much?': \"${agency['setup_price']} to set up, ${agency['monthly_price']} a month, cancel anytime. "
            f"You only pay once you're happy with it.\"")
    return {"email_subject": subject, "email": body, "dm": voice.dm(lead, preview_url), "call": call,
            "followups": voice.followups(lead, agency, preview_url)}
