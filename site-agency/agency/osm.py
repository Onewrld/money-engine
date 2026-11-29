"""Find local businesses in OpenStreetMap and research their market.

  python3 -m agency.osm "Columbus, Ohio" --trades roofing plumbing barber --out leads/columbus.csv

For each trade it also measures the local market (how many competitors, how many have a
website) so outreach can say something true and specific instead of something generic.
Data © OpenStreetMap contributors (ODbL). Free, no API key.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "local-site-research/1.0"
OVERPASS = "https://overpass-api.de/api/interpreter"
NOMINATIM = "https://nominatim.openstreetmap.org/search"

# OSM tag filters per trade (Overpass syntax), matched against craft/shop tags.
TRADE_TAGS = {
    "roofing": ['["craft"="roofer"]'],
    "plumbing": ['["craft"="plumber"]'],
    "hvac": ['["craft"="hvac"]', '["craft"="heating_engineer"]'],
    "electrician": ['["craft"="electrician"]'],
    "landscaping": ['["craft"="gardener"]', '["shop"="garden_centre"]["landscaping"="yes"]'],
    "cleaning": ['["craft"="cleaning"]', '["office"="cleaning"]'],
    "barber": ['["shop"="hairdresser"]["hairdresser"~"barber"]', '["shop"="barber"]'],
    "auto_repair": ['["shop"="car_repair"]'],
}

# What an OSM tag tells us about services (used for the per-business rundown).
SERVICE_HINTS = {
    "service:vehicle:brakes": "Brakes", "service:vehicle:tyres": "Tires", "service:vehicle:oil_change": "Oil changes",
    "service:vehicle:diagnostics": "Diagnostics", "service:vehicle:air_conditioning": "AC repair",
    "service:vehicle:transmission": "Transmission", "service:vehicle:inspection": "Inspections",
    "hairdresser:beard": "Beard trims", "male": "Men's cuts", "female": "Women's cuts", "children": "Kids' cuts",
    "wheelchair": "Wheelchair accessible", "payment:credit_cards": "Cards accepted",
}


def _get(url: str, params: dict, timeout=90) -> dict:
    q = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(q, headers={"User-Agent": UA})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except Exception as e:  # transient network / rate limit: back off and retry
            last = e
            time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"Request failed after retries: {last}")


def geocode(place: str) -> tuple[float, float, float, float]:
    res = _get(NOMINATIM, {"q": place, "format": "json", "limit": 1})
    if not res:
        raise ValueError(f"Couldn't find '{place}'")
    s, n, w, e = map(float, res[0]["boundingbox"])
    return s, w, n, e


def overpass(trade: str, bbox) -> list[dict]:
    s, w, n, e = bbox
    parts = "".join(f"nwr{f}({s},{w},{n},{e});" for f in TRADE_TAGS[trade])
    q = f"[out:json][timeout:60];({parts});out tags center;"
    return _get(OVERPASS, {"data": q}, timeout=120).get("elements", [])


def _t(tags, *keys):
    for k in keys:
        if tags.get(k):
            return tags[k].split(";")[0].strip()
    return ""


def normalize(el: dict, trade: str, city: str) -> dict | None:
    tags = el.get("tags", {})
    name = tags.get("name", "").strip()
    if not name:
        return None
    services = [label for k, label in SERVICE_HINTS.items() if tags.get(k) in ("yes", "only")]
    street = " ".join(x for x in (_t(tags, "addr:housenumber"), _t(tags, "addr:street")) if x)
    return {
        "name": name, "trade": trade, "city": _t(tags, "addr:city") or city,
        "phone": _t(tags, "phone", "contact:phone"), "email": _t(tags, "email", "contact:email"),
        "website": _t(tags, "website", "contact:website", "url", "contact:facebook"),
        "address": ", ".join(x for x in (street, _t(tags, "addr:city"), _t(tags, "addr:postcode")) if x),
        "hours": tags.get("opening_hours", ""), "owner": "", "rating": "", "reviews": "",
        "osm_services": "; ".join(services), "osm_id": f"{el.get('type')}/{el.get('id')}",
        "lat": (el.get("center") or el).get("lat", ""), "lon": (el.get("center") or el).get("lon", ""),
    }


def market_stats(rows: list[dict]) -> dict:
    """Per-trade facts we can state truthfully in outreach."""
    from .leads import site_status
    out = {}
    for r in rows:
        m = out.setdefault(r["trade"], {"listed": 0, "with_site": 0, "no_site": 0, "weak_site": 0})
        m["listed"] += 1
        st = site_status(r["website"])
        m["with_site" if st == "has_site" else "weak_site" if st == "weak" else "no_site"] += 1
    return out


def dedupe(rows: list[dict]) -> list[dict]:
    seen, out = set(), []
    for r in rows:
        digits = re.sub(r"\D", "", r["phone"])
        key = (re.sub(r"[^a-z0-9]", "", r["name"].lower()), digits[-10:] if digits else r["address"].lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("place")
    ap.add_argument("--trades", nargs="+", default=list(TRADE_TAGS))
    ap.add_argument("--out", default="leads/osm_leads.csv")
    a = ap.parse_args()
    city = a.place.split(",")[0].strip()
    bbox = geocode(a.place)
    rows = []
    for t in a.trades:
        els = overpass(t, bbox)
        rows += [r for r in (normalize(e, t, city) for e in els) if r]
        print(f"  {t:<12} {len(els)} found")
        time.sleep(2)  # be polite to the free public servers
    rows = dedupe(rows)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["name"])
        w.writeheader(); w.writerows(rows)
    stats = market_stats(rows)
    Path(a.out).with_suffix(".market.json").write_text(json.dumps({"place": a.place, "trades": stats}, indent=1))
    print(f"{len(rows)} businesses -> {a.out}")
    for t, m in stats.items():
        print(f"  {t:<12} {m['listed']:>3} listed, {m['no_site']} with no website, {m['weak_site']} with only a social page")


if __name__ == "__main__":
    main()
