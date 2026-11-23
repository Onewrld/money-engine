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


def outreach(lead: dict, agency: dict, preview_url: str) -> dict:
    name = lead["name"]
    first = (lead.get("owner") or "").split(" ")[0] or "there"
    rc, rt = lead["review_count"], lead["rating"]
    st = site_status(lead.get("website", ""))
    hook = (f"you've got {rc} Google reviews at {rt}★, which is better than most of your competitors, "
            if rc >= 8 and rt >= 4.3 else "")
    pain = {"none": "but when people search for you there's no website to land on, so a lot of them call whoever has one",
            "weak": "but your main link goes to a social or basic page, and that loses people who want to see services and prices fast",
            "has_site": "and I had some ideas to get more calls from your current site on mobile"}[st]
    sig = (f"{agency['owner']}\n{agency['name']} · {agency['phone']}\n{agency['address']}\n"
           f"Not interested? Reply \"unsubscribe\" and you won't hear from me again.")
    email_subject = f"I made {name} a website (free preview)"
    email = (f"Hi {first},\n\nI came across {name} on Google Maps. {hook.capitalize() if hook else ''}{pain}.\n\n"
             f"So I went ahead and built you a website preview, no strings attached:\n{preview_url}\n\n"
             f"It has click-to-call, a quote form and your reviews, and it's set up to show up in local search. "
             f"If you like it, I can have it live on your own domain this week for ${agency['setup_price']} "
             f"(${agency['monthly_price']}/mo covers hosting, updates and changes). If not, no worries, just ignore this.\n\n"
             f"Want me to put it live?\n\n{sig}")
    dm = (f"Hey! Love the work you're doing at {name}. I noticed you don't have a proper website yet, so I built "
          f"you a free preview: {preview_url}. If you want it live, I can set it up this week. "
          f"No pressure either way.")
    call = (f"\"Hi, is this the owner of {name}? My name's {agency['owner'].split(' ')[0]}. I'm local and build websites for "
            f"{lead.get('trade') or 'service'} businesses. I actually already built one for you as a free preview. "
            f"Could I text or email you the link so you can take a look? It takes 30 seconds.\"\n"
            f"  Yes → get their email or mobile, send the link while you're on the phone, and ask what they'd change.\n"
            f"  'Not interested' → \"Totally fair. Can I send it anyway? If it's not for you, you can just delete it.\"\n"
            f"  'How much?' → \"${agency['setup_price']} to launch and ${agency['monthly_price']} a month, and you can cancel anytime. "
            f"You only pay once you've seen it and you're happy with it.\"")
    followups = [
        ("Day 3", f"Hi {first}, just bumping this in case it got buried: {preview_url}. Happy to change colors, photos or wording."),
        ("Day 7", f"Hi {first}, I'll keep the preview for {name} up until Friday, then take it down. "
                  f"Let me know if you want it live: {preview_url}"),
        ("Day 14", f"Last note from me, {first}. If the timing's ever right for a website, reply here and I'll set it up. Thanks!"),
    ]
    return {"email_subject": email_subject, "email": email, "dm": dm, "call": call, "followups": followups}
