"""Monte Carlo simulation of the agency over 12 months.

Every uncertain input is a range, not a guess. Each of N runs draws one value per input,
then plays the business forward month by month, including bad events:
  * Gmail restricting the sender (sending paused for a stretch)
  * running out of reachable leads in the chosen market
  * clients cancelling the monthly plan
Outputs percentiles (bad / typical / good), the chance of zero clients early on,
and which inputs move the result most (sensitivity), so effort goes where it matters.

  python3 strategy/simulate.py --scenario email_only
  python3 strategy/simulate.py --scenario multichannel
  python3 strategy/simulate.py --all --json strategy/results.json
"""
from __future__ import annotations

import argparse
import json

import numpy as np

# ---- Ranges, with where each comes from (see strategy/RESEARCH.md for sources) ----
RANGES = {
    # Share of delivered cold emails that get a genuinely interested reply (not any reply).
    # Industry "any reply" averages are ~3-4.5%; roughly a third to a half of replies are positive.
    "interested_rate": (0.004, 0.025),
    "inbox_rate": (0.55, 0.90),            # share of sent mail that reaches the inbox for a new sender
    "close_rate": (0.12, 0.35),            # interested -> paid
    "monthly_churn": (0.02, 0.08),         # share of monthly clients cancelling each month
    "restriction_prob": (0.03, 0.15),      # chance per month that Gmail restricts the account
    "email_coverage": (0.25, 0.55),        # share of listed local businesses that publish an email
    "market_size": (300, 1200),            # qualified businesses reachable in the chosen metro + trades
    "call_conv": (0.010, 0.040),           # multichannel: share of phone-only leads that buy from calls/walk-ins
    "calls_per_week": (20, 60),            # multichannel: owner's calls/visits per week
}
SETUP, MONTHLY = 497.0, 49.0
STRIPE_PCT, STRIPE_FIXED = 0.029, 0.30
TOOLS_PER_MONTH = 0.0                      # Gmail, Netlify free tier, Stripe has no monthly fee
DAYS_PER_MONTH = 21


def ramp(month: int) -> int:
    """Daily send cap: 15/day in the first weeks, +5/day per week, capped at 40."""
    return min(40, 15 + 5 * 4 * month)


SCENARIOS = {
    # name: (inboxes, national email market, phone/walk-in channel, monthly tool cost, inbox-rate boost)
    "email_only": (1, False, False, 0.0, 0.0),          # one Gmail, one city
    "multichannel": (1, False, True, 0.0, 0.0),         # + owner's calls / walk-ins locally
    "gmail_national": (1, True, False, 0.0, 0.0),       # free start: one new Gmail, any US city
    "email_scaled": (3, True, False, 22.0, 0.08),       # 3 inboxes on a business domain (~$7/inbox + domain), any US city
    "scaled_plus_local": (3, True, True, 22.0, 0.08),   # both
}


def run(scenario: str, n: int = 10_000, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    draw = {k: rng.uniform(lo, hi, n) for k, (lo, hi) in RANGES.items()}
    inboxes, national, multichannel, tools, boost = SCENARIOS[scenario]
    draw["inbox_rate"] = np.minimum(draw["inbox_rate"] + boost, 0.95)  # authenticated own domain reaches inboxes more often

    mrr = np.zeros(n); clients = np.zeros(n); cash = np.zeros(n)
    reachable_email = draw["market_size"] * draw["email_coverage"]
    reachable_phone = draw["market_size"] * (1 - draw["email_coverage"])
    used_email = np.zeros(n); used_phone = np.zeros(n)
    first_client_month = np.full(n, 99)
    monthly_rev = np.zeros((12, n)); mrr_path = np.zeros((12, n))

    for m in range(12):
        # --- email channel
        restricted = rng.random(n) < draw["restriction_prob"]
        days = np.where(restricted, DAYS_PER_MONTH * 0.5, DAYS_PER_MONTH)   # half a month lost to a restriction
        # each lead gets up to 4 touches, so new leads per month = sends / 4
        capacity = inboxes * ramp(m) * days / 4
        left = np.inf if national else np.maximum(reachable_email - used_email, 0)
        new_email_leads = np.minimum(capacity, left)
        used_email += new_email_leads
        interested = rng.binomial(new_email_leads.astype(int), draw["inbox_rate"] * draw["interested_rate"])
        won = rng.binomial(interested, draw["close_rate"])
        # --- phone / walk-in channel (owner's time)
        if multichannel:
            calls = np.minimum(draw["calls_per_week"] * 4.3, np.maximum(reachable_phone - used_phone, 0))
            used_phone += calls
            won = won + rng.binomial(calls.astype(int), draw["call_conv"])
        # --- money
        churned = rng.binomial(clients.astype(int), draw["monthly_churn"])
        clients = clients - churned + won
        gross = won * SETUP + clients * MONTHLY
        fees = gross * STRIPE_PCT + (won + clients) * STRIPE_FIXED
        net = gross - fees - tools
        cash += net
        monthly_rev[m] = net
        mrr_path[m] = clients * MONTHLY
        first_client_month = np.where((first_client_month == 99) & (won > 0), m + 1, first_client_month)

    pct = lambda a: {p: round(float(np.percentile(a, q)), 0) for p, q in (("bad_p10", 10), ("typical_p50", 50), ("good_p90", 90))}
    # Sensitivity: correlation of each input with 12-month cash (rank-based, robust to scale)
    def rank(a): return np.argsort(np.argsort(a))
    cash_r = rank(cash)
    sens = {k: round(float(np.corrcoef(rank(v), cash_r)[0, 1]), 2) for k, v in draw.items()
            if (multichannel or k not in ("call_conv", "calls_per_week")) and not (national and k in ("market_size", "email_coverage") and not multichannel)}
    return {
        "scenario": scenario, "runs": n,
        "month1_net": pct(monthly_rev[0]), "month3_net": pct(monthly_rev[2]),
        "month12_net": pct(monthly_rev[11]), "cash_12_months": pct(cash),
        "mrr_month12": pct(mrr_path[11]), "clients_month12": pct(clients),
        "p_no_client_by_month1": round(float(np.mean(first_client_month > 1)), 3),
        "p_no_client_by_month3": round(float(np.mean(first_client_month > 3)), 3),
        "p_email_leads_exhausted_by_m12": 0.0 if national else round(float(np.mean(used_email >= reachable_email - 1)), 3),
        "sensitivity": dict(sorted(sens.items(), key=lambda kv: -abs(kv[1]))),
        "monthly_net_p50": [round(float(np.percentile(monthly_rev[m], 50)), 0) for m in range(12)],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="email_only", choices=list(SCENARIOS))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    out = [run(s) for s in (list(SCENARIOS) if a.all else [a.scenario])]
    for r in out:
        print(f"\n=== {r['scenario']} ({r['runs']} runs) ===")
        for k in ("month1_net", "month3_net", "month12_net", "cash_12_months", "mrr_month12", "clients_month12"):
            print(f"  {k:<16} {r[k]}")
        print(f"  no client by month 1: {r['p_no_client_by_month1']:.0%}   by month 3: {r['p_no_client_by_month3']:.0%}")
        print(f"  email leads used up within a year: {r['p_email_leads_exhausted_by_m12']:.0%}")
        print(f"  what matters most: {list(r['sensitivity'].items())[:5]}")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
