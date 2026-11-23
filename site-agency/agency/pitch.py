"""Personalised 3D pitch page per lead.

The prospect's own preview website runs live inside CSS-3D laptop and phone frames that
respond to pointer and scroll. Pure HTML/CSS/JS: no WebGL, no libraries, loads fast on phones.
Lives at  <base>/pitch/<slug>/  next to  <base>/<slug>/  (the preview itself).
"""
from __future__ import annotations

import html
from pathlib import Path

from .leads import site_status
from .site import slugify, tel, mailto
from . import trades

E = html.escape


def build_pitch(lead: dict, agency: dict) -> str:
    t = trades.get(lead.get("trade", ""))
    name = lead["name"]
    slug = lead.get("slug") or slugify(name)
    first = (lead.get("owner") or "").split(" ")[0]
    city = lead.get("city") or "your area"
    accent = t["accent"]
    st = site_status(lead.get("website", ""))
    rating, rc = float(lead.get("rating") or 0), int(lead.get("review_count") or 0)
    preview = f"../../{slug}/index.html"
    pay = agency.get("payment_link") or ""
    a_phone = agency.get("phone", "")

    today = {
        "none": ("Someone in {city} searches for a {trade}.",
                 "{name} shows up on Maps, but with no website button. They tap the next listing that has one.",
                 "A customer lost, and nobody knows it happened."),
        "weak": ("Someone in {city} searches for a {trade}.",
                 "They tap {name} and land on a social or basic page with no services, no quote form and no clear next step.",
                 "Many of them go back and call a competitor."),
        "has_site": ("Someone in {city} opens your site on their phone.",
                     "They have to pinch, zoom and hunt for the phone number.",
                     "Mobile visitors leave when it takes effort."),
    }[st]
    today = [s.format(city=city, trade=t["label"].lower(), name=name) for s in today]
    proof = f"{rating:.1f}★ from {rc} reviews" if rating and rc else "Your reviews, front and center"

    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{E(name)} · Website preview</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;700;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{{--accent:{accent};--bg:#0B0D12;--bg2:#12151C;--fg:#EEF0F4;--muted:#9AA1AE;--line:rgba(255,255,255,.1);--rx:0deg;--ry:0deg;--scroll:0}}
*{{box-sizing:border-box;margin:0}}
html{{scroll-behavior:smooth}}
body{{background:var(--bg);color:var(--fg);font:16px/1.6 Inter,system-ui,sans-serif;-webkit-font-smoothing:antialiased;overflow-x:hidden}}
h1,h2,h3{{font-family:Archivo,Inter,sans-serif;letter-spacing:-.02em;line-height:1.08;text-wrap:balance}}
.wrap{{max-width:1180px;margin:0 auto;padding:0 20px}}
.bar{{display:flex;justify-content:space-between;align-items:center;gap:16px;padding-block:18px;font-size:14px;color:var(--muted)}}
.bar b{{color:var(--fg);font-family:Archivo}}
.stage{{position:relative;padding:28px 0 100px;overflow:hidden}}
.glow{{position:absolute;inset:-20% -10% auto;height:120%;background:radial-gradient(40% 45% at 60% 45%,color-mix(in srgb,var(--accent) 38%,transparent),transparent 70%);pointer-events:none}}
.floor{{position:absolute;left:-50%;right:-50%;bottom:-10%;height:60%;transform:perspective(900px) rotateX(72deg);
  background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);background-size:60px 60px;
  mask-image:linear-gradient(to top,#000 10%,transparent 80%);-webkit-mask-image:linear-gradient(to top,#000 10%,transparent 80%);pointer-events:none}}
.intro{{position:relative;text-align:center;max-width:860px;margin:0 auto 36px}}
.tag{{display:inline-block;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:color-mix(in srgb,var(--accent) 55%,#fff);border:1px solid var(--line);padding:6px 12px;border-radius:999px;margin-bottom:22px}}
.intro h1{{font-size:clamp(32px,4.6vw,54px);font-weight:800;margin-bottom:18px}}
.intro h1 em{{font-style:normal;color:color-mix(in srgb,var(--accent) 60%,#fff)}}
.intro p{{color:var(--muted);font-size:18px}}
/* ---- 3D scene */
.scene{{position:relative;height:560px;perspective:1600px;perspective-origin:50% 30%}}
.rig{{position:absolute;inset:0;transform-style:preserve-3d;
  transform:rotateX(calc(var(--rx) + (1 - var(--scroll)) * 14deg)) rotateY(calc(var(--ry) + (1 - var(--scroll)) * -22deg));transition:transform .25s ease-out}}
.laptop{{position:absolute;left:50%;top:10px;width:760px;margin-left:-430px;transform-style:preserve-3d;transform:translateZ(0)}}
.lid{{width:760px;height:476px;background:#1b1e26;border-radius:18px 18px 6px 6px;padding:14px;box-shadow:0 0 0 1px #2c303b inset,0 40px 80px -30px rgba(0,0,0,.8)}}
.screen{{width:732px;height:448px;overflow:hidden;border-radius:6px;background:#fff;position:relative}}
.screen iframe{{width:1464px;height:896px;border:0;transform:scale(.5);transform-origin:0 0;pointer-events:none}}
.base{{width:860px;height:18px;margin-left:-50px;background:linear-gradient(#cfd3dc,#8d93a0);border-radius:0 0 18px 18px;transform:rotateX(60deg);transform-origin:top}}
.phone{{position:absolute;left:50%;top:120px;margin-left:250px;width:220px;height:450px;border-radius:36px;background:#111;padding:10px;
  box-shadow:0 0 0 2px #2a2d36,0 50px 90px -30px rgba(0,0,0,.9);transform:translateZ(140px) rotateY(-8deg)}}
.phone .screen{{width:200px;height:430px;border-radius:28px}}
.phone iframe{{width:390px;height:838px;transform:scale(.5128);}}
.chip{{position:absolute;padding:10px 14px;border-radius:12px;background:rgba(20,23,31,.82);border:1px solid var(--line);backdrop-filter:blur(8px);font-size:14px;white-space:nowrap;box-shadow:0 20px 40px -20px #000}}
.chip b{{display:block;font-family:Archivo;font-size:17px}}
.chip span{{color:var(--muted);font-size:12.5px}}
.c1{{left:9%;top:60px;transform:translateZ(220px)}}
.c2{{left:11%;top:330px;transform:translateZ(260px)}}
.c3{{right:9%;top:20px;transform:translateZ(200px)}}
.c4{{right:10%;bottom:70px;transform:translateZ(300px)}}
.open{{text-align:center;margin-top:28px;position:relative}}
.btn{{display:inline-flex;align-items:center;gap:8px;padding:14px 22px;border-radius:12px;font-weight:600;text-decoration:none;font-size:15px;border:1px solid var(--line);color:var(--fg);transition:transform .15s,background .15s}}
.btn:hover{{transform:translateY(-1px);background:rgba(255,255,255,.05)}}
.btn.primary{{background:var(--accent);border-color:transparent;color:#fff;box-shadow:0 10px 30px -10px var(--accent)}}
section.block{{padding:96px 0;border-top:1px solid var(--line)}}
.kick{{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:color-mix(in srgb,var(--accent) 55%,#fff);margin-bottom:12px}}
h2{{font-size:clamp(28px,3.8vw,44px);margin-bottom:40px;max-width:760px}}
.journey{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}
.col{{border:1px solid var(--line);border-radius:18px;padding:28px;background:var(--bg2)}}
.col h3{{font-size:15px;letter-spacing:.06em;text-transform:uppercase;margin-bottom:20px;color:var(--muted)}}
.col.after{{border-color:color-mix(in srgb,var(--accent) 50%,var(--line));background:linear-gradient(160deg,color-mix(in srgb,var(--accent) 14%,var(--bg2)),var(--bg2))}}
.col.after h3{{color:color-mix(in srgb,var(--accent) 55%,#fff)}}
.col ol{{list-style:none;padding:0;display:grid;gap:16px;counter-reset:j}}
.col li{{display:grid;grid-template-columns:28px 1fr;gap:12px}}
.col li::before{{counter-increment:j;content:counter(j);width:28px;height:28px;border-radius:50%;border:1px solid var(--line);display:grid;place-items:center;font-size:13px;color:var(--muted)}}
.col li.bad{{color:#f3a3a3}}
.col li.good{{color:#9be3c0}}
.feat{{display:grid;grid-template-columns:repeat(3,1fr);gap:1px;background:var(--line);border:1px solid var(--line);border-radius:18px;overflow:hidden}}
.feat div{{background:var(--bg);padding:26px}}
.feat h3{{font-size:18px;margin-bottom:6px}}
.feat p{{color:var(--muted);font-size:15px}}
.offer{{display:grid;grid-template-columns:1.1fr .9fr;gap:32px;align-items:center}}
.price{{border:1px solid var(--line);border-radius:22px;padding:34px;background:var(--bg2);transform:perspective(900px) rotateY(-6deg);transition:transform .4s}}
.price:hover{{transform:perspective(900px) rotateY(0)}}
.price .n{{font-family:Archivo;font-size:56px;font-weight:800}}
.price .n small{{font-size:18px;color:var(--muted);font-weight:500;font-family:Inter}}
.price ul{{list-style:none;padding:0;margin:20px 0 26px;display:grid;gap:10px;color:var(--muted)}}
.price li::before{{content:"✓";color:color-mix(in srgb,var(--accent) 60%,#fff);margin-right:10px}}
.steps{{display:grid;gap:14px;color:var(--muted);font-size:17px}}
.steps b{{color:var(--fg)}}
footer{{padding:48px 0;color:var(--muted);font-size:13px;border-top:1px solid var(--line)}}
@media (max-width:980px){{
  .scene{{height:420px}}
  .rig{{transform:scale(.62) rotateX(calc((1 - var(--scroll)) * 10deg)) rotateY(calc((1 - var(--scroll)) * -16deg));transform-origin:50% 0}}
  .chip{{display:none}}
  .journey,.offer{{grid-template-columns:1fr}}
  .feat{{grid-template-columns:1fr}}
}}
@media (max-width:620px){{
  .scene{{height:330px}}
  .rig{{transform:scale(.42) rotateY(-10deg);transform-origin:50% 0}}
  .laptop{{margin-left:-520px}}
  .phone{{margin-left:130px}}
  .stage{{padding-bottom:60px}}
}}
@media (prefers-reduced-motion:reduce){{.rig{{transition:none;transform:none!important}}html{{scroll-behavior:auto}}}}
</style></head>
<body>
<div class="wrap bar"><b>{E(agency['name'])}</b><span>Made for {E(name)}</span></div>

<div class="stage">
  <div class="glow"></div><div class="floor"></div>
  <div class="wrap intro">
    <span class="tag">Built for {E(name)} · {E(city)}</span>
    <h1>{E(first + ', h' if first else 'H')}ere's the website <em>{E(name)}</em> deserves.</h1>
    <p>It's already built and running live on the screens below. Look around, then decide.</p>
  </div>
  <div class="scene" id="scene">
    <div class="rig" id="rig">
      <div class="laptop"><div class="lid"><div class="screen"><iframe src="{preview}" title="Desktop preview of {E(name)}" loading="eager" tabindex="-1"></iframe></div></div><div class="base"></div></div>
      <div class="phone"><div class="screen"><iframe src="{preview}" title="Phone preview of {E(name)}" loading="eager" tabindex="-1"></iframe></div></div>
      <div class="chip c1"><b>{E(proof)}</b><span>pulled from your Google profile</span></div>
      <div class="chip c2"><b>One-tap calling</b><span>on every phone</span></div>
      <div class="chip c3"><b>Quote requests</b><span>sent straight to your inbox</span></div>
      <div class="chip c4"><b>Google-ready</b><span>local search structure built in</span></div>
    </div>
  </div>
  <div class="open"><a class="btn primary" href="{preview}" target="_blank" rel="noopener">Open the full preview →</a></div>
</div>

<section class="block"><div class="wrap">
  <div class="kick">What happens today vs. with this site</div>
  <h2>The customer you never hear about</h2>
  <div class="journey">
    <div class="col"><h3>Today</h3><ol><li>{E(today[0])}</li><li>{E(today[1])}</li><li class="bad">{E(today[2])}</li></ol></div>
    <div class="col after"><h3>With this site</h3><ol><li>{E(today[0])}</li><li>They land on a fast page with your reviews, services and a big call button.</li><li class="good">They call you, or send a quote request that lands in your inbox.</li></ol></div>
  </div>
</div></section>

<section class="block"><div class="wrap">
  <div class="kick">What's included</div>
  <h2>Everything a local {E(t['label'].lower())} business needs. Nothing it doesn't.</h2>
  <div class="feat">
    <div><h3>Built for phones</h3><p>Most local searches happen on a phone. A call button follows the visitor down the page.</p></div>
    <div><h3>Quote form</h3><p>Requests go to your email, with spam filtered out.</p></div>
    <div><h3>Your reviews, shown off</h3><p>Your best Google reviews and rating, in the first screen.</p></div>
    <div><h3>Local search structure</h3><p>Business details and FAQs marked up the way Google reads them.</p></div>
    <div><h3>Your domain, your ownership</h3><p>The domain is registered in your name. You're never locked in.</p></div>
    <div><h3>Changes included</h3><p>New photo, new service, new hours: send a text and it's done.</p></div>
  </div>
</div></section>

<section class="block"><div class="wrap offer">
  <div>
    <div class="kick">Next step</div>
    <h2 style="margin-bottom:24px">Live on your own domain in three days.</h2>
    <div class="steps">
      <p><b>1.</b> Reply to the email, or call {E(a_phone)}. Tell me anything you'd change.</p>
      <p><b>2.</b> I update the preview until you're happy with it. That's free.</p>
      <p><b>3.</b> You approve it, pay, and it goes live.</p>
    </div>
  </div>
  <div class="price">
    <div class="n">${agency['setup_price']} <small>one time</small></div>
    <div style="color:var(--muted)">then ${agency['monthly_price']}/mo for hosting, changes and support. Cancel anytime.</div>
    <ul><li>Everything you see in this preview</li><li>Your photos, logo and wording</li><li>Domain and email setup help</li><li>You pay only after you approve it</li></ul>
    {f'<a class="btn primary" href="{E(pay)}" target="_blank" rel="noopener">Approve &amp; go live</a>' if pay else f'<a class="btn primary" href="{mailto(agency["email"], "Yes, put " + name + " live")}">Yes, put it live</a>'}
  </div>
</div></section>

<footer><div class="wrap">Prepared for {E(name)} by {E(agency['owner'])}, {E(agency['name'])} · {E(agency['address'])}. This preview isn't affiliated with {E(name)} until you approve it.</div></footer>

<script>
(() => {{
  const root = document.documentElement, scene = document.getElementById('scene');
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {{ root.style.setProperty('--scroll', 1); return; }}
  let tx = 0, ty = 0;
  addEventListener('pointermove', e => {{
    const r = scene.getBoundingClientRect();
    tx = ((e.clientX - r.left) / r.width - .5) * 14;
    ty = ((e.clientY - r.top) / r.height - .5) * -10;
    root.style.setProperty('--ry', tx + 'deg'); root.style.setProperty('--rx', ty + 'deg');
  }}, {{passive: true}});
  const onScroll = () => {{
    const p = Math.min(1, Math.max(0, scrollY / (innerHeight * .6)));
    root.style.setProperty('--scroll', p.toFixed(3));
  }};
  addEventListener('scroll', onScroll, {{passive: true}}); onScroll();
}})();
</script>
</body></html>
"""


def write_pitch(lead: dict, agency: dict, out_dir: Path) -> Path:
    d = out_dir / "pitch" / (lead.get("slug") or slugify(lead["name"]))
    d.mkdir(parents=True, exist_ok=True)
    p = d / "index.html"
    p.write_text(build_pitch(lead, agency), encoding="utf-8")
    return p
