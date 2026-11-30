"""Signature hero animations, one original scene per trade.

Rules:
  * The motion tells the trade's story in under ~2.5 s, then rests on a finished illustration.
  * Continuous motion only where movement IS the subject (airflow, a barber pole).
  * Every element's resting style is its final state; keyframes only animate FROM a start state,
    so the illustration is complete without CSS animation and for reduced-motion visitors.
  * Pure inline SVG + CSS: no libraries, no network, tiny.
Colours come from the page's --accent and currentColor (the hero text colour).
"""
from __future__ import annotations

SVG_OPEN = '<svg class="sig" viewBox="0 0 240 160" role="img" aria-label="{label}" fill="none" stroke-linecap="round" stroke-linejoin="round">'

SCENES = {
    "roofing": ("Roof being shingled", """
  <path class="draw" d="M30 92 L120 30 L210 92" stroke="currentColor" stroke-width="5"/>
  <rect class="chim" x="160" y="44" width="16" height="26" fill="currentColor" opacity=".9"/>
  <g class="rows">
    <path class="r1" d="M52 84 L120 38 L188 84" stroke="var(--accent)" stroke-width="7"/>
    <path class="r2" d="M64 98 L120 60 L176 98" stroke="var(--accent)" stroke-width="7" opacity=".85"/>
    <path class="r3" d="M76 112 L120 82 L164 112" stroke="var(--accent)" stroke-width="7" opacity=".7"/>
  </g>
  <path d="M60 96 V138 H180 V96" stroke="currentColor" stroke-width="4" opacity=".5"/>
  <rect x="108" y="112" width="24" height="26" stroke="currentColor" stroke-width="3" opacity=".5"/>""",
     """
.sig .draw{stroke-dasharray:240;animation:sig-draw .9s ease-out both}
.sig .chim{transform-origin:168px 70px;animation:sig-rise .5s .3s ease-out both}
.sig .rows path{animation:sig-drop .45s cubic-bezier(.2,.9,.3,1.3) both}
.sig .r1{animation-delay:.8s!important}.sig .r2{animation-delay:1.05s!important}.sig .r3{animation-delay:1.3s!important}
@keyframes sig-drop{from{transform:translateY(-34px);opacity:0}}
@keyframes sig-rise{from{transform:scaleY(0)}}"""),

    "plumbing": ("Pipe with a falling drop of water", """
  <path class="draw" d="M24 46 H120 Q140 46 140 66 V86" stroke="currentColor" stroke-width="10"/>
  <rect x="128" y="84" width="24" height="10" rx="2" fill="currentColor"/>
  <path class="drop" d="M140 104 C134 114 134 120 140 122 C146 120 146 114 140 104Z" fill="var(--accent)"/>
  <ellipse class="ripple" cx="140" cy="142" rx="34" ry="6" stroke="var(--accent)" stroke-width="3"/>
  <path d="M90 142 H190" stroke="currentColor" stroke-width="3" opacity=".35"/>""",
     """
.sig .draw{stroke-dasharray:200;animation:sig-draw 1s ease-out both}
.sig .drop{animation:sig-fall .7s 1s cubic-bezier(.5,0,1,.6) both}
.sig .ripple{transform-origin:140px 142px;animation:sig-ripple .7s 1.6s ease-out both}
@keyframes sig-fall{from{transform:translateY(-22px);opacity:0}}
@keyframes sig-ripple{from{transform:scale(.1);opacity:0}}"""),

    "electrician": ("Wire lighting up a bulb", """
  <path class="draw" d="M14 132 C60 132 60 92 100 92 S150 120 150 96 V84" stroke="currentColor" stroke-width="4"/>
  <circle class="glow" cx="160" cy="54" r="40" fill="var(--accent)" opacity=".22"/>
  <path d="M145 84 H175 M147 92 H173 M152 100 H168" stroke="currentColor" stroke-width="4"/>
  <path class="bulb" d="M160 22 C140 22 130 38 134 52 C137 62 146 68 146 80 H174 C174 68 183 62 186 52 C190 38 180 22 160 22Z" fill="var(--accent)" stroke="currentColor" stroke-width="3"/>""",
     """
.sig .draw{stroke-dasharray:240;animation:sig-draw 1s ease-in-out both}
.sig .bulb{animation:sig-on .35s 1s steps(2) both}
.sig .glow{transform-origin:160px 54px;animation:sig-glow .6s 1.2s ease-out both}
@keyframes sig-on{from{fill:transparent}}
@keyframes sig-glow{from{transform:scale(.3);opacity:0}}"""),

    "hvac": ("Air flowing from a unit", """
  <rect x="24" y="44" width="84" height="76" rx="8" stroke="currentColor" stroke-width="4"/>
  <circle cx="66" cy="82" r="24" stroke="currentColor" stroke-width="3" opacity=".6"/>
  <path class="fan" d="M66 82 L66 62 M66 82 L83 92 M66 82 L49 92" stroke="var(--accent)" stroke-width="5"/>
  <path class="air a1" d="M124 60 C150 50 170 70 214 56" stroke="var(--accent)" stroke-width="4"/>
  <path class="air a2" d="M124 82 C150 72 172 94 222 80" stroke="var(--accent)" stroke-width="4" opacity=".75"/>
  <path class="air a3" d="M124 104 C150 94 170 116 214 104" stroke="var(--accent)" stroke-width="4" opacity=".5"/>""",
     """
.sig .fan{transform-origin:66px 82px;animation:sig-spin 2.4s linear infinite}
.sig .air{stroke-dasharray:22 14;animation:sig-flow 1.6s linear infinite}
.sig .a2{animation-duration:1.9s}.sig .a3{animation-duration:2.2s}
@keyframes sig-spin{to{transform:rotate(360deg)}}
@keyframes sig-flow{to{stroke-dashoffset:-72}}"""),

    "landscaping": ("Grass growing", """
  <path d="M16 136 H224" stroke="currentColor" stroke-width="4"/>
  <g class="blades" stroke="var(--accent)" stroke-width="5">
    <path d="M40 136 Q38 110 30 92"/><path d="M60 136 Q62 104 72 84"/><path d="M84 136 Q80 112 74 100"/>
    <path d="M110 136 Q112 98 122 76"/><path d="M134 136 Q130 110 120 96"/><path d="M158 136 Q160 104 170 88"/>
    <path d="M182 136 Q178 114 170 104"/><path d="M204 136 Q206 110 214 96"/>
  </g>
  <path class="leaf" d="M150 52 C170 30 200 34 206 40 C200 60 172 70 150 52Z M150 52 L190 42" fill="var(--accent)" stroke="currentColor" stroke-width="2"/>""",
     """
.sig .blades path{transform-box:fill-box;transform-origin:50% 100%;animation:sig-grow .6s cubic-bezier(.3,1.4,.5,1) both}
.sig .blades path:nth-child(odd){animation-delay:.15s}.sig .blades path:nth-child(3n){animation-delay:.3s}
.sig .leaf{transform-origin:150px 52px;animation:sig-sway 1.2s .7s ease-out both}
@keyframes sig-grow{from{transform:scaleY(0)}}
@keyframes sig-sway{from{transform:rotate(-25deg);opacity:0}}"""),

    "cleaning": ("A window wiped clean", """
  <rect x="40" y="24" width="160" height="112" rx="4" stroke="currentColor" stroke-width="5"/>
  <path d="M120 24 V136 M40 80 H200" stroke="currentColor" stroke-width="3" opacity=".5"/>
  <rect class="grime" x="43" y="27" width="154" height="106" fill="currentColor" opacity="0"/>
  <g class="squeegee"><path d="M150 18 V142" stroke="var(--accent)" stroke-width="8"/><path d="M150 80 H182" stroke="currentColor" stroke-width="5"/></g>
  <path class="spark" d="M78 50 L82 60 L92 64 L82 68 L78 78 L74 68 L64 64 L74 60Z" fill="var(--accent)"/>""",
     """
.sig .grime{animation:sig-grime 1.2s .2s ease-in both}
.sig .squeegee{animation:sig-wipe 1.2s .2s ease-in-out both}
.sig .spark{transform-origin:78px 64px;animation:sig-pop .4s 1.4s ease-out both}
@keyframes sig-grime{from{opacity:.35}}
@keyframes sig-wipe{from{transform:translateX(-120px)}}
@keyframes sig-pop{from{transform:scale(0) rotate(-45deg)}}"""),

    "barber": ("A turning barber pole", """
  <rect x="96" y="20" width="48" height="12" rx="6" fill="currentColor"/>
  <rect x="96" y="128" width="48" height="12" rx="6" fill="currentColor"/>
  <clipPath id="pole"><rect x="102" y="32" width="36" height="96"/></clipPath>
  <g clip-path="url(#pole)"><rect x="102" y="32" width="36" height="96" fill="currentColor" opacity=".12"/>
    <g class="stripes" stroke="var(--accent)" stroke-width="9">
      <path d="M90 40 L150 10"/><path d="M90 64 L150 34"/><path d="M90 88 L150 58"/><path d="M90 112 L150 82"/>
      <path d="M90 136 L150 106"/><path d="M90 160 L150 130"/><path d="M90 184 L150 154"/>
    </g></g>
  <rect x="102" y="32" width="36" height="96" stroke="currentColor" stroke-width="3"/>""",
     """
.sig .stripes{animation:sig-pole 1.6s linear infinite}
@keyframes sig-pole{to{transform:translateY(-24px)}}"""),

    "auto_repair": ("A gauge needle sweeping up", """
  <path class="draw" d="M40 128 A80 80 0 0 1 200 128" stroke="currentColor" stroke-width="6"/>
  <path d="M60 128 A60 60 0 0 1 180 128" stroke="var(--accent)" stroke-width="3" stroke-dasharray="2 10" opacity=".7"/>
  <path class="needle" d="M120 128 L170 84" stroke="var(--accent)" stroke-width="6"/>
  <circle cx="120" cy="128" r="9" fill="currentColor"/>""",
     """
.sig .draw{stroke-dasharray:260;animation:sig-draw .8s ease-out both}
.sig .needle{transform-origin:120px 128px;animation:sig-needle 1.4s .6s cubic-bezier(.3,1.6,.5,1) both}
@keyframes sig-needle{from{transform:rotate(-95deg)}}"""),
}

DEFAULT = ("A check mark", """
  <circle cx="120" cy="80" r="56" stroke="currentColor" stroke-width="5" opacity=".5"/>
  <path class="draw" d="M92 82 L112 102 L152 60" stroke="var(--accent)" stroke-width="9"/>""",
           """.sig .draw{stroke-dasharray:110;animation:sig-draw .8s .2s ease-out both}""")

BASE_CSS = """
.sig{width:min(240px,60vw);height:auto;display:block;overflow:visible}
@keyframes sig-draw{from{stroke-dashoffset:260}}
"""


def scene(trade_key: str) -> tuple[str, str]:
    """Return (svg_markup, css) for a trade's signature animation."""
    label, body, css = SCENES.get(trade_key, DEFAULT)
    svg = SVG_OPEN.format(label=label) + body + "\n</svg>"
    # Animations only run when the visitor hasn't asked for reduced motion; resting state is the final frame.
    return svg, BASE_CSS + "@media (prefers-reduced-motion:no-preference){" + css + "}"
