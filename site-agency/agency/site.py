"""Generate a complete, fast, SEO-ready one-page website for a local business.

Output is a single static index.html (no build step, no JS framework): deploy it free on
Netlify / Cloudflare Pages / GitHub Pages. Includes LocalBusiness + FAQ structured data,
click-to-call, a Netlify-compatible quote form, and a "preview" mode for prospecting.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from . import trades

E = html.escape


def jsonld(obj) -> str:
    """JSON safe to embed in <script>: no '</script>' breakout, no HTML entities."""
    return json.dumps(obj).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def mailto(addr: str, subject: str) -> str:
    from urllib.parse import quote
    return E(f"mailto:{addr}?subject={quote(subject)}")


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def tel(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        digits = "1" + digits
    return "+" + digits if digits else ""


def _stars(rating: float) -> str:
    full = int(round(rating or 0))
    return "★" * full + "☆" * (5 - full)


def build_site(biz: dict, agency: dict, preview: bool = True) -> str:
    t = trades.get(biz.get("trade", ""))
    name = biz["name"].strip()
    city = biz.get("city", "your area").strip()
    phone = biz.get("phone", "").strip()
    phone_href = tel(phone)
    accent, deep = biz.get("accent") or t["accent"], biz.get("deep") or t["deep"]
    headline = biz.get("headline") or t["headline"].format(city=city)
    sub = biz.get("sub") or t["sub"]
    services = biz.get("services") or t["services"]
    services = [(s, "") if isinstance(s, str) else tuple(s) for s in services]
    faq = [(q, a.format(city=city)) for q, a in (biz.get("faq") or t["faq"])]
    rating = float(biz.get("rating") or 0)
    nrev = int(biz.get("review_count") or 0)
    reviews = biz.get("reviews") or []
    areas = biz.get("service_areas") or [city]
    years = biz.get("years_in_business")
    year = biz.get("year", 2026)
    from .motion import scene
    trade_key = next((k for k, v in trades.TRADES.items() if v is t), "")
    sig_svg, sig_css = scene(trade_key)

    trust = []
    if rating and nrev:
        trust.append(f"<li><strong>{rating:.1f}{'★'}</strong><span>{nrev} Google reviews</span></li>")
    if years:
        trust.append(f"<li><strong>{E(str(years))}+</strong><span>years serving {E(city)}</span></li>")
    trust.append("<li><strong>Free</strong><span>estimates</span></li>")
    trust.append("<li><strong>Local</strong><span>owned &amp; operated</span></li>")

    svc_html = "\n".join(
        f'<article class="card"><span class="num">{i:02d}</span><h3>{E(s)}</h3><p>{E(d)}</p></article>'
        for i, (s, d) in enumerate(services, 1))
    rev_html = "\n".join(
        f'<figure class="review"><div class="stars" aria-label="{r.get("stars", 5)} stars">{_stars(r.get("stars", 5))}</div>'
        f'<blockquote>{E(r["text"])}</blockquote><figcaption>{E(r.get("author", "Verified customer"))}</figcaption></figure>'
        for r in reviews[:3])
    faq_html = "\n".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in faq)
    area_html = "".join(f"<li>{E(a)}</li>" for a in areas)

    ld = {
        "@context": "https://schema.org", "@type": "LocalBusiness", "name": name,
        "telephone": phone_href or None, "areaServed": areas,
        "address": {"@type": "PostalAddress", "addressLocality": city,
                    "streetAddress": biz.get("address") or None},
    }
    if rating and nrev:
        ld["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": rating, "reviewCount": nrev}
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}

    banner = ""
    robots = '<meta name="robots" content="index,follow">'
    if preview:
        robots = '<meta name="robots" content="noindex,nofollow">'
        banner = (f'<div class="preview-bar">Free preview made for <b>{E(name)}</b> by {E(agency["name"])}. '
                  f'This page isn\'t live and isn\'t affiliated with the business. '
                  f'<a href="{mailto(agency["email"], "Website preview for " + name)}">Make it yours →</a></div>')

    call_btn = (f'<a class="btn primary" href="tel:{phone_href}">Call {E(phone)}</a>' if phone_href
                else '<a class="btn primary" href="#quote">Get a free quote</a>')
    hours = biz.get("hours")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(name)} | {E(t['label'])} in {E(city)}</title>
<meta name="description" content="{E(name)}: {E(sub)} Serving {E(', '.join(areas[:4]))}.">
{robots}
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;700;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<script type="application/ld+json">{jsonld(ld)}</script>
<script type="application/ld+json">{jsonld(faq_ld)}</script>
<style>
:root{{--accent:{accent};--deep:{deep};--ink:#16181d;--muted:#5b6170;--line:#e6e4df;--paper:#faf9f6;--card:#fff}}
*{{box-sizing:border-box;margin:0}}
html{{scroll-behavior:smooth}}
body{{font:16px/1.6 Inter,system-ui,sans-serif;color:var(--ink);background:var(--paper);-webkit-font-smoothing:antialiased}}
h1,h2,h3{{font-family:Archivo,Inter,sans-serif;line-height:1.1;letter-spacing:-.02em}}
a{{color:inherit}}
.wrap{{max-width:1120px;margin:0 auto;padding:0 20px}}
.preview-bar{{background:#111;color:#f5f5f5;font-size:13px;padding:9px 16px;text-align:center}}
.preview-bar a{{color:#fff;font-weight:600;margin-left:6px}}
header.top{{position:sticky;top:0;z-index:10;background:color-mix(in srgb,var(--paper) 88%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}}
header.top .wrap{{display:flex;align-items:center;justify-content:space-between;height:64px;gap:12px}}
.logo{{font-family:Archivo;font-weight:800;font-size:19px;text-decoration:none;display:flex;align-items:center;gap:10px}}
.logo i{{width:28px;height:28px;border-radius:7px;background:var(--accent);display:inline-grid;place-items:center;color:#fff;font-style:normal;font-size:15px}}
nav a{{text-decoration:none;color:var(--muted);font-size:14px;margin-left:22px}}
nav a:hover{{color:var(--ink)}}
.btn{{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:14px 22px;border-radius:10px;font-weight:600;text-decoration:none;font-size:15px;border:1.5px solid transparent;transition:transform .15s,box-shadow .15s}}
.btn:hover{{transform:translateY(-1px)}}
.btn.primary{{background:var(--accent);color:#fff;box-shadow:0 6px 20px -8px var(--accent)}}
.btn.ghost{{border-color:rgba(255,255,255,.35);color:#fff}}
.btn.sm{{padding:9px 14px;font-size:14px}}
.hero{{background:var(--deep);color:#fff;position:relative;overflow:hidden}}
.hero::before{{content:"";position:absolute;inset:0;background:radial-gradient(60% 80% at 85% 20%,color-mix(in srgb,var(--accent) 55%,transparent),transparent 70%),
 repeating-linear-gradient(135deg,rgba(255,255,255,.035) 0 2px,transparent 2px 22px)}}
.hero .wrap{{position:relative;display:grid;grid-template-columns:1.25fr .75fr;gap:48px;padding-top:88px;padding-bottom:88px;align-items:center}}
.eyebrow{{display:inline-block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:color-mix(in srgb,var(--accent) 45%,#fff);font-weight:600;margin-bottom:18px}}
.hero h1{{font-size:clamp(36px,5.4vw,62px);font-weight:800;margin-bottom:20px}}
.hero p.lead{{font-size:19px;color:rgba(255,255,255,.78);max-width:560px;margin-bottom:32px}}
.cta-row{{display:flex;flex-wrap:wrap;gap:12px}}
.hero-card{{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);border-radius:18px;padding:28px;backdrop-filter:blur(6px)}}
.hero-card .big{{font-family:Archivo;font-size:56px;font-weight:800;line-height:1}}
.hero-card .stars{{color:#fbbf24;font-size:22px;letter-spacing:2px;margin:8px 0 4px}}
.hero-card p{{color:rgba(255,255,255,.7);font-size:14px}}
.hero-card hr{{border:0;border-top:1px solid rgba(255,255,255,.14);margin:20px 0}}
.trust{{list-style:none;padding:0;display:grid;grid-template-columns:repeat(4,1fr);border-bottom:1px solid var(--line);background:var(--card)}}
.trust li{{padding:22px 20px;border-right:1px solid var(--line);display:flex;flex-direction:column}}
.trust li:last-child{{border-right:0}}
.trust strong{{font-family:Archivo;font-size:24px}}
.trust span{{color:var(--muted);font-size:14px}}
section{{padding:96px 0}}
.kicker{{color:var(--accent);font-weight:600;font-size:13px;letter-spacing:.08em;text-transform:uppercase;margin-bottom:12px}}
h2{{font-size:clamp(28px,3.6vw,42px);margin-bottom:16px;max-width:680px}}
.intro{{color:var(--muted);max-width:620px;margin-bottom:48px;font-size:17px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:28px;transition:border-color .2s,box-shadow .2s}}
.card:hover{{border-color:color-mix(in srgb,var(--accent) 40%,var(--line));box-shadow:0 12px 30px -18px rgba(0,0,0,.25)}}
.card .num{{font-family:Archivo;color:var(--accent);font-weight:700;font-size:14px}}
.card h3{{font-size:20px;margin:14px 0 8px}}
.card p{{color:var(--muted);font-size:15px}}
.steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:32px;counter-reset:s}}
.steps div{{border-top:2px solid var(--ink);padding-top:20px}}
.steps div::before{{counter-increment:s;content:"Step " counter(s);font-size:13px;color:var(--accent);font-weight:600}}
.steps h3{{font-size:20px;margin:8px 0}}
.steps p{{color:var(--muted)}}
.dark{{background:var(--deep);color:#fff}}
.dark .intro{{color:rgba(255,255,255,.7)}}
.reviews{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}}
.review{{background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.12);border-radius:16px;padding:28px}}
.review .stars{{color:#fbbf24;letter-spacing:2px}}
.review blockquote{{font-size:17px;margin:14px 0 18px;line-height:1.55}}
.review figcaption{{color:rgba(255,255,255,.6);font-size:14px}}
.split{{display:grid;grid-template-columns:1fr 1fr;gap:56px;align-items:start}}
details{{border-bottom:1px solid var(--line);padding:20px 0}}
summary{{font-weight:600;cursor:pointer;list-style:none;display:flex;justify-content:space-between;font-size:17px}}
summary::after{{content:"+";color:var(--accent);font-size:22px;line-height:1}}
details[open] summary::after{{content:"–"}}
details p{{color:var(--muted);margin-top:10px}}
.areas{{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px;margin-top:20px}}
.areas li{{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:6px 14px;font-size:14px}}
form{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:32px;display:grid;gap:14px}}
label{{font-size:14px;font-weight:500;display:grid;gap:6px}}
input,textarea,select{{font:inherit;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--paper);width:100%}}
input:focus,textarea:focus,select:focus{{outline:2px solid var(--accent);outline-offset:1px}}
form .btn{{border:0;cursor:pointer;width:100%}}
.fine{{font-size:13px;color:var(--muted)}}
footer{{background:#0d0e11;color:rgba(255,255,255,.65);padding:48px 0;font-size:14px}}
footer .wrap{{display:flex;justify-content:space-between;flex-wrap:wrap;gap:16px}}
footer b{{color:#fff}}
.mobile-call{{display:none}}
@media (max-width:860px){{
 nav{{display:none}}
 .hero .wrap,.split{{grid-template-columns:1fr;gap:32px}}
 .hero .wrap{{padding-top:56px;padding-bottom:64px}}
 .trust{{grid-template-columns:1fr 1fr!important}}
 header.top .btn{{display:none}}
 .trust li:nth-child(2n){{border-right:0}}
 .trust li:nth-child(-n+2){{border-bottom:1px solid var(--line)}}
 .steps{{grid-template-columns:1fr}}
 section{{padding:64px 0}}
 .mobile-call{{display:flex;position:fixed;left:12px;right:12px;bottom:12px;z-index:20;box-shadow:0 10px 30px -8px rgba(0,0,0,.45)}}
 footer{{padding-bottom:96px}}
}}
{sig_css}
.sig-wrap{{color:#fff;margin-bottom:22px}}
.hero-card{{transition:transform .25s ease-out;transform-style:preserve-3d}}
@media (prefers-reduced-motion:reduce){{*{{transition:none!important;scroll-behavior:auto!important}}}}
</style>
</head>
<body>
{banner}
<header class="top"><div class="wrap">
 <a class="logo" href="#"><i>{E(name[:1].upper())}</i>{E(name)}</a>
 <nav><a href="#services">Services</a>{'<a href="#reviews">Reviews</a>' if rev_html else ''}<a href="#faq">FAQ</a><a href="#quote">Free quote</a></nav>
 {f'<a class="btn primary sm" href="tel:{phone_href}">{E(phone)}</a>' if phone_href else ''}
</div></header>

<main>
<section class="hero" style="padding:0"><div class="wrap">
 <div>
  <div class="sig-wrap">{sig_svg}</div>
  <span class="eyebrow">{E(t['label'])} · {E(city)}</span>
  <h1>{E(headline)}</h1>
  <p class="lead">{E(sub)}</p>
  <div class="cta-row">{call_btn}<a class="btn ghost" href="#quote">Request a free quote</a></div>
 </div>
 <aside class="hero-card">
  {f'<div class="big">{rating:.1f}</div><div class="stars">{_stars(rating)}</div><p>Rated by {nrev} customers on Google</p><hr>' if rating and nrev else ''}
  <p style="color:#fff;font-weight:600;font-size:16px;margin-bottom:6px">Fast response, upfront pricing</p>
  <p>Tell us what you need and we'll get back to you{(' ' + E(hours)) if hours else ' quickly'}.</p>
 </aside>
</div></section>

<ul class="trust" style="grid-template-columns:repeat({len(trust)},1fr)">{''.join(trust)}</ul>

<section id="services"><div class="wrap">
 <div class="kicker">What we do</div>
 <h2>{E(t['label'])} services in {E(city)}</h2>
 <p class="intro">Every job gets the same standard: clear communication, fair pricing and work we're proud to put our name on.</p>
 <div class="grid">{svc_html}</div>
</div></section>

<section style="background:var(--card);border-top:1px solid var(--line);border-bottom:1px solid var(--line)"><div class="wrap">
 <div class="kicker">How it works</div>
 <h2>Simple from the first call</h2>
 <p class="intro">No runaround, no surprise invoices.</p>
 <div class="steps">
  <div><h3>Reach out</h3><p>Call or send the form. We'll answer and set a time that works for you.</p></div>
  <div><h3>Get a clear quote</h3><p>We assess the job and explain your options and the price before any work starts.</p></div>
  <div><h3>We get it done</h3><p>On time, cleaned up after, and we don't consider it finished until you're happy.</p></div>
 </div>
</div></section>

{f'''<section id="reviews" class="dark"><div class="wrap">
 <div class="kicker" style="color:color-mix(in srgb,var(--accent) 45%,#fff)">Reviews</div>
 <h2>What {E(city)} customers say</h2>
 <p class="intro">{f"{rating:.1f} stars from {nrev} reviews on Google." if rating and nrev else "Real feedback from real customers."}</p>
 <div class="reviews">{rev_html}</div>
</div></section>''' if rev_html else ''}

<section id="faq"><div class="wrap split">
 <div>
  <div class="kicker">FAQ</div>
  <h2>Questions, answered</h2>
  {faq_html}
  <h3 style="margin-top:40px;font-size:18px">Areas we serve</h3>
  <ul class="areas">{area_html}</ul>
 </div>
 <form id="quote" name="quote" method="POST" data-netlify="true" netlify-honeypot="company">
  <input type="hidden" name="form-name" value="quote">
  <p style="display:none"><label>Leave empty <input name="company"></label></p>
  <h3 style="font-size:24px">Request a free quote</h3>
  <p class="fine">We usually reply the same day.</p>
  <label>Name<input name="name" required autocomplete="name"></label>
  <label>Phone<input name="phone" type="tel" required autocomplete="tel"></label>
  <label>What do you need?<select name="service">{''.join(f'<option>{E(s)}</option>' for s, _ in services)}<option>Something else</option></select></label>
  <label>Details<textarea name="details" rows="4"></textarea></label>
  <button class="btn primary" type="submit">Send request</button>
  {f'<p class="fine">Prefer to talk? Call <a href="tel:{phone_href}">{E(phone)}</a>.</p>' if phone_href else ''}
 </form>
</div></section>
</main>

<footer><div class="wrap">
 <div><b>{E(name)}</b><br>{E(biz.get('address') or city)}{('<br>' + E(hours)) if hours else ''}</div>
 <div>{f'<a href="tel:{phone_href}">{E(phone)}</a><br>' if phone_href else ''}© {year} {E(name)}</div>
</div></footer>
{f'<a class="btn primary mobile-call" href="tel:{phone_href}">Call now · {E(phone)}</a>' if phone_href else ''}
<script>
// 3D tilt on the rating card only: it's the proof worth noticing. Desktop pointers only, never for reduced motion.
(function(){{
  var c=document.querySelector('.hero-card');
  if(!c||!matchMedia('(hover:hover) and (pointer:fine)').matches||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  var h=c.closest('.hero');
  h.addEventListener('pointermove',function(e){{
    var r=c.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
    c.style.transform='perspective(800px) rotateY('+(x*10).toFixed(2)+'deg) rotateX('+(-y*8).toFixed(2)+'deg)';
  }});
  h.addEventListener('pointerleave',function(){{c.style.transform='';}});
}})();
</script>
</body>
</html>
"""


def write_site(biz: dict, agency: dict, out_dir: Path, preview: bool = True) -> Path:
    d = out_dir / (biz.get("slug") or slugify(biz["name"]))
    d.mkdir(parents=True, exist_ok=True)
    p = d / "index.html"
    p.write_text(build_site(biz, agency, preview=preview), encoding="utf-8")
    return p


if __name__ == "__main__":
    # Build the LIVE (no preview banner, indexable) site for a client who said yes:
    #   python -m agency.site clients/summit-ridge.json
    import sys
    biz = json.loads(Path(sys.argv[1]).read_text())
    agency = json.loads(Path("agency.json").read_text())
    p = write_site(biz, agency, Path("output/live"), preview=False)
    print("Live site ->", p)
