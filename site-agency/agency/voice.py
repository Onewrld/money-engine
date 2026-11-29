"""Human-sounding outreach copy, plus a linter that rejects anything that reads as machine-written.

Principles (how a real local person writes a cold note):
  * short: 60-120 words, short sentences, contractions
  * one specific, TRUE detail about them (reviews, competitors, hours) - never invented
  * one ask, easy to answer
  * no marketing vocabulary, no em dashes, no emoji, at most one exclamation mark
  * lowercase, plain subject lines, like a person typed them
Variants are picked deterministically per business, so two neighbours never get the same email
and re-running the pipeline never changes what someone was already sent.
"""
from __future__ import annotations

import hashlib
import re

BANNED = [
    "i hope this finds you well", "i hope this email finds you", "i hope you're doing well", "hope you are well",
    "elevate", "leverage", "seamless", "seamlessly", "unlock", "game-changer", "game changer", "supercharge",
    "delve", "dive into", "tailored", "cutting-edge", "cutting edge", "robust", "streamline", "synergy",
    "in today's digital", "digital age", "next level", "take your business", "boost your", "skyrocket",
    "online presence", "digital presence", "revolutionize", "empower", "transform your", "unparalleled",
    "best-in-class", "world-class", "state-of-the-art", "look no further", "rest assured", "don't hesitate",
    "i wanted to reach out", "just reaching out", "touch base", "circle back", "value proposition",
    "as an ai", "certainly!", "absolutely!", "furthermore", "moreover", "additionally,", "in conclusion",
    "it's worth noting", "worth noting", "honest caveat", "stand out from the competition", "valued customer",
    "dear sir", "dear business owner", "to whom it may concern", "act now", "limited time", "100% free",
    "guarantee", "no obligation", "click here",
]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def lint(text: str, *, max_words: int = 140) -> list[str]:
    """Return a list of problems; empty means it reads like a person wrote it."""
    issues = []
    low = text.lower()
    for b in BANNED:
        if b in low:
            issues.append(f"phrase: '{b}'")
    if "—" in text or "–" in text:
        issues.append("em/en dash")
    if EMOJI.search(text):
        issues.append("emoji")
    if text.count("!") > 1:
        issues.append("too many exclamation marks")
    if re.search(r"\{[a-z_]+\}", text):
        issues.append("unfilled placeholder")
    if re.search(r"\b(None|nan|null)\b", text):
        issues.append("missing data leaked")
    body = text.split("\n\n--\n")[0]
    words = len(body.split())
    if words > max_words:
        issues.append(f"too long ({words} words)")
    for s in re.split(r"(?<=[.?!:])\s+|\n+", body):
        if len(s.split()) > 32:
            issues.append("sentence over 32 words")
            break
    return issues


def pick(options: list, key: str, salt: str):
    h = int(hashlib.sha256(f"{salt}:{key}".encode()).hexdigest(), 16)
    return options[h % len(options)]


PLURAL = {"roofing": "roofers", "plumbing": "plumbers", "hvac": "heating and AC companies",
          "electrician": "electricians", "landscaping": "landscapers", "cleaning": "cleaning companies",
          "barber": "barbershops", "auto_repair": "auto shops"}
SINGULAR = {"roofing": "roofer", "plumbing": "plumber", "hvac": "AC company", "electrician": "electrician",
            "landscaping": "landscaper", "cleaning": "cleaner", "barber": "barber", "auto_repair": "mechanic"}


def short_name(name: str) -> str:
    n = re.sub(r"\s*\(.*?\)\s*", " ", name)
    n = re.sub(r"\b(llc|inc|co\.?|company|ltd|corp\.?)\b\.?", "", n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip(" ,.&") or name


def facts(lead: dict, market: dict | None) -> list[str]:
    """True, specific observations, strongest first. Never invent anything."""
    from .leads import site_status
    out = []
    trade = lead.get("trade_key") or lead.get("trade", "")
    rc, rt = int(lead.get("review_count") or 0), float(lead.get("rating") or 0)
    st = site_status(lead.get("website", ""))
    m = (market or {}).get(trade)
    if m and m["listed"] >= 5 and st != "has_site":
        out.append(f"I went through the {m['listed']} {PLURAL.get(trade, 'businesses like yours')} I could find around "
                   f"{lead.get('city') or 'town'}, and {m['with_site']} of them have a proper website.")
    if rc >= 10 and rt >= 4.3:
        out.append(pick([f"{rc} reviews at {rt:g} stars is a lot of people vouching for you, with nowhere to send them.",
                         f"You've got {rc} reviews averaging {rt:g} stars, so people clearly like you."],
                        lead["name"].lower(), "reviews"))
    hrs = lead.get("hours", "")
    if re.search(r"\bSu\b", hrs):
        out.append("I noticed you're open Sundays, which most people searching on a weekend would want to know.")
    elif re.search(r"\bSa\b", hrs):
        out.append("I saw you're open Saturdays. That's worth putting front and center.")
    return out


def email(lead: dict, agency: dict, url: str, market: dict | None = None) -> tuple[str, str]:
    from .leads import site_status
    name, sn = lead["name"], short_name(lead["name"])
    key = name.lower()
    first = (lead.get("owner") or "").split(" ")[0]
    trade = lead.get("trade_key") or lead.get("trade", "")
    st = site_status(lead.get("website", ""))
    me = agency["owner"].split(" ")[0]
    city = lead.get("city") or "around here"
    f = facts(lead, market)

    greet = f"Hi {first}," if first else pick(["Hi,", "Hey there,", "Hi there,"], key, "greet")
    opener = {
        "none": pick([f"I was looking for a {SINGULAR.get(trade, 'local business')} in {city} and came across {sn}, but couldn't find a website for you.",
                      f"I came across {sn} on the map the other day and went looking for your website. Couldn't find one.",
                      f"Quick one. I was searching {PLURAL.get(trade, 'local businesses')} in {city} and {sn} didn't have a site I could click through to."],
                     key, "open-none"),
        "weak": pick([f"I came across {sn} and tapped through to your page. It's the social page, not a website, so there's no easy way to see what you do or get a quote.",
                      f"I was looking at {sn} online. The link goes to a social page, which is fine, but people on their phones usually bounce from those."],
                     key, "open-weak"),
        "has_site": pick([f"I was on the {sn} website from my phone and it was hard to find the number and what you charge.",
                          f"I had a look at the {sn} site on my phone. A few small changes would make it a lot easier for people to call you."],
                         key, "open-site"),
    }[st]
    fact = f[0] + " " if f else ""
    made = pick([f"So I put together what a site for you could look like. It's already built, with your name, your number and your services:\n{url}",
                 f"So I just went ahead and made one. Here's what it looks like with your details in it:\n{url}",
                 f"I mocked up a site for {sn} so you can see it rather than imagine it:\n{url}"], key, "made")
    terms = pick([f"If you like it, I can have it live on your own domain within a few days. It's ${agency['setup_price']} to set up and ${agency['monthly_price']} a month after that for hosting and any changes. If it's not for you, no problem.",
                  f"If you want it, it's ${agency['setup_price']} to put live and ${agency['monthly_price']} a month for hosting and changes, and you only pay once you're happy with it. If not, just ignore this.",
                  f"Cost is ${agency['setup_price']} one time and ${agency['monthly_price']} a month, which covers hosting and any updates you want. No pressure either way."],
                 key, "terms")
    ask = pick(["Is it worth a look?", "Want me to change anything on it?", "Did I get your services right?",
                "Should I put it live for you?"], key, "ask")
    body = f"{greet}\n\n{opener} {fact}\n\n{made}\n\n{terms}\n\n{ask}\n\n--\n{signature(agency)}"
    body = re.sub(r" +\n", "\n", body)
    subj = pick([f"{sn.lower()} website", f"made something for {sn.lower()}", f"quick question about {sn.lower()}",
                 f"website for {sn.lower()}?"], key, "subj")
    return subj, body


def signature(agency: dict) -> str:
    return (f"{agency['owner']}\n{agency['phone']}\n{agency['address']}\n"
            f"If you'd rather not hear from me, reply \"unsubscribe\" and I won't email again.")


def followups(lead: dict, agency: dict, url: str) -> list[tuple[str, str]]:
    sn, key = short_name(lead["name"]), lead["name"].lower()
    first = (lead.get("owner") or "").split(" ")[0]
    hi = f"Hi {first}, " if first else ""
    return [
        ("Day 3", pick([f"{hi}just making sure this didn't get buried. Here's the {sn} site again: {url}. Happy to swap photos, wording, anything.",
                        f"{hi}following up on the site I made for {sn}: {url}. If something's off, tell me and I'll fix it."], key, "f1")),
        ("Day 7", pick([f"{hi}I'll keep the {sn} preview up until the end of next week, then take it down. Let me know if you want it: {url}",
                        f"{hi}one more nudge on this: {url}. If now's a bad time, that's fine, just say so and I'll check back in a couple of months."], key, "f2")),
        ("Day 14", pick([f"{hi}I won't keep bugging you. If you ever want a site for {sn}, reply here and I'll set it up. Thanks for your time.",
                         f"{hi}last note from me. The offer stands if you want it later. Good luck with the busy season."], key, "f3")),
    ]


def dm(lead: dict, url: str) -> str:
    sn = short_name(lead["name"])
    return pick([f"Hey, I made {sn} a website. It's already built with your info, just wanted you to see it: {url}. If you want it live I can set it up this week.",
                 f"Hi! Couldn't find a website for {sn} so I made one. Take a look: {url}. Totally fine if it's not for you."],
                lead["name"].lower(), "dm")
