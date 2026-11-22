"""Bar-by-bar prop-firm challenge simulator, rolling historical evaluation and Monte Carlo.

Conservative execution assumptions:
  * enter at NEXT bar open after a signal, paying spread
  * if a bar touches both stop and target, the STOP is assumed hit first
  * gaps through the stop fill at the open (worse than the stop)
  * rule checks use the WORST intrabar equity of open positions, not just closes
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .risk import RiskGuard
from .rules import FirmRules
from .strategy import Signal


@dataclass
class ExecConfig:
    spread: float = 0.00008      # price units, paid once per round trip
    slippage: float = 0.00002    # extra adverse fill on stops
    commission_per_unit: float = 0.000035  # $ per unit round trip (~$3.5 per 100k lot)
    breakeven_at_r: float = 1.0  # move stop to entry + small lock once price reaches this R (0 = off)


@dataclass
class Trade:
    entry_time: str
    exit_time: str
    direction: int
    setup: str
    score: float
    regime: str
    entry: float
    exit: float
    risk_usd: float
    pnl: float
    r_multiple: float
    mae_r: float
    exit_reason: str
    reasons: list = field(default_factory=list)
    risk_note: str = ""


def run_challenge(df: pd.DataFrame, signals: list[Signal], rules: FirmRules, guard: RiskGuard,
                  ex: ExecConfig, start: int = 0, record_curve: bool = False) -> dict:
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    dates = df.index.normalize()
    times = df.index
    sig_at = {s.i: s for s in signals}

    size0 = rules.account_size
    bal = size0
    day_start = bal
    peak_eod = bal
    day_pnl = 0.0
    day_trades = 0
    loss_streak = 0
    trading_days = 0
    traded_today = False
    days_elapsed = 0
    best_day = 0.0
    pos = None
    trades: list[Trade] = []
    curve = []
    outcome, reason = "timeout", f"Did not reach target within {rules.max_days} trading days"
    cur_date = dates[start]

    def close_pos(i, px, why):
        nonlocal bal, day_pnl, loss_streak, pos
        d = pos["d"]
        gross = (px - pos["entry"]) * d * pos["units"]
        cost = pos["units"] * (ex.spread + ex.commission_per_unit)
        pnl = gross - cost
        bal += pnl
        day_pnl += pnl
        loss_streak = loss_streak + 1 if pnl < 0 else 0
        s = pos["sig"]
        trades.append(Trade(str(times[pos["i"]]), str(times[i]), d, s.setup, s.score, s.regime,
                            pos["entry"], px, pos["risk"], pnl, pnl / pos["risk"], pos["mae"] / pos["risk"],
                            why, s.reasons, pos["note"]))
        pos = None

    for i in range(start, len(df)):
        # ---- day roll
        if dates[i] != cur_date:
            if traded_today:
                trading_days += 1
            best_day = max(best_day, day_pnl)
            peak_eod = max(peak_eod, bal)
            days_elapsed += 1
            if record_curve:
                curve.append({"date": str(cur_date.date()), "balance": round(bal, 2),
                              "floor": round(guard.floor(peak_eod), 2), "day_pnl": round(day_pnl, 2)})
            cur_date = dates[i]
            day_start, day_pnl, day_trades, traded_today, loss_streak = bal, 0.0, 0, False, 0
            profit = bal - size0
            cons_ok = (not rules.consistency_pct) or profit <= 0 or best_day <= rules.consistency_pct * profit
            if profit >= rules.profit_target and trading_days >= rules.min_trading_days and pos is None:
                if cons_ok:
                    outcome, reason = "pass", f"Target hit in {days_elapsed} days with {len(trades)} trades"
                    break
            if days_elapsed >= rules.max_days:
                break

        # ---- entry from previous bar's signal
        s = sig_at.get(i - 1)
        if pos is None and s is not None:
            profit = bal - size0
            target_met = profit >= rules.profit_target
            risk, note = guard.allowed_risk(equity=bal, day_start=day_start, peak_eod=peak_eod,
                                            day_trades=day_trades, loss_streak=loss_streak, day_pnl=day_pnl,
                                            profit_so_far=profit, score=s.score,
                                            rr=s.target_dist / s.stop_dist, target_met=target_met)
            if risk > 0:
                entry = o[i] + s.direction * ex.spread / 2
                units = risk / s.stop_dist
                pos = {"i": i, "d": s.direction, "entry": entry, "units": units, "risk": risk,
                       "stop": entry - s.direction * s.stop_dist, "tgt": entry + s.direction * s.target_dist,
                       "mae": 0.0, "be": False, "sig": s, "note": note}
                day_trades += 1
                traded_today = True

        # ---- manage open position on this bar
        if pos is not None:
            d = pos["d"]
            adverse = l[i] if d == 1 else h[i]
            favour = h[i] if d == 1 else l[i]
            pos["mae"] = max(pos["mae"], (pos["entry"] - adverse) * d * pos["units"])
            stop_hit = (adverse <= pos["stop"]) if d == 1 else (adverse >= pos["stop"])
            tgt_hit = (favour >= pos["tgt"]) if d == 1 else (favour <= pos["tgt"])
            if stop_hit:
                gap = (o[i] < pos["stop"]) if d == 1 else (o[i] > pos["stop"])
                px = (o[i] if gap else pos["stop"]) - d * ex.slippage
                close_pos(i, px, "breakeven" if pos["be"] else "stop")
            elif tgt_hit:
                close_pos(i, pos["tgt"], "target")
            elif ex.breakeven_at_r and not pos["be"]:
                r_dist = abs(pos["tgt"] - pos["entry"]) / (pos["sig"].target_dist / pos["sig"].stop_dist)
                if (favour - pos["entry"]) * d >= ex.breakeven_at_r * r_dist:
                    pos["stop"] = pos["entry"] + d * 0.1 * r_dist
                    pos["be"] = True

        # ---- rule checks on worst intrabar equity
        open_worst = 0.0
        if pos is not None:
            d = pos["d"]
            worst_px = l[i] if d == 1 else h[i]
            open_worst = (worst_px - pos["entry"]) * d * pos["units"]
        eq_low = bal + min(0.0, open_worst)
        if rules.daily_loss_limit and day_start - eq_low >= rules.daily_loss_limit:
            outcome, reason = "fail", f"Daily loss limit breached on day {days_elapsed + 1}"
            break
        if eq_low <= guard.floor(peak_eod):
            outcome, reason = "fail", f"Max loss floor breached on day {days_elapsed + 1}"
            break

    if pos is not None:
        close_pos(min(i, len(df) - 1), c[min(i, len(df) - 1)], "end")
    if record_curve:
        curve.append({"date": str(cur_date.date()), "balance": round(bal, 2),
                      "floor": round(guard.floor(peak_eod), 2), "day_pnl": round(day_pnl, 2)})
    return {"outcome": outcome, "reason": reason, "days": days_elapsed, "final_balance": bal,
            "trades": trades, "curve": curve, "trading_days": trading_days}


def rolling_challenges(df, signals, rules, guard, ex, step_days=5, bars_per_day=24, warmup=250):
    res = []
    for start in range(warmup, len(df) - bars_per_day * 20, step_days * bars_per_day):
        r = run_challenge(df, signals, rules, guard, ex, start=start)
        res.append({"start": str(df.index[start].date()), "outcome": r["outcome"], "reason": r["reason"],
                    "days": r["days"], "pnl": r["final_balance"] - rules.account_size, "n_trades": len(r["trades"])})
    return res


def monte_carlo(trades: list[Trade], trades_per_day: np.ndarray, rules: FirmRules, guard: RiskGuard,
                n_sims: int = 5000, seed: int = 1) -> dict:
    """Bootstrap realised R-multiples (with their adverse excursion) through the risk guard and rules."""
    rng = np.random.default_rng(seed)
    if not trades:
        return {"pass_rate": 0.0, "fail_rate": 0.0, "timeout_rate": 1.0, "median_days": None, "fail_reasons": {}}
    R = np.array([t.r_multiple for t in trades])
    M = np.array([t.mae_r for t in trades])
    S = np.array([t.score for t in trades])
    RR = np.array([max(abs(t.r_multiple), 1.0) if t.exit_reason == "target" else 2.0 for t in trades])
    out = {"pass": 0, "fail": 0, "timeout": 0}
    reasons, days_to_pass = {}, []
    for _ in range(n_sims):
        size0 = rules.account_size
        bal = peak = size0
        best_day = 0.0
        tdays = 0
        result = "timeout"
        for day in range(rules.max_days):
            day_start, day_pnl, streak = bal, 0.0, 0
            k = int(rng.choice(trades_per_day))
            for t in range(k):
                j = rng.integers(len(R))
                profit = bal - size0
                risk, _ = guard.allowed_risk(equity=bal, day_start=day_start, peak_eod=peak, day_trades=t,
                                             loss_streak=streak, day_pnl=day_pnl, profit_so_far=profit,
                                             score=S[j], rr=RR[j], target_met=profit >= rules.profit_target)
                if risk <= 0:
                    break
                if bal - M[j] * risk <= guard.floor(peak) or (
                        rules.daily_loss_limit and day_start - (bal - M[j] * risk) >= rules.daily_loss_limit):
                    result = "fail"
                    reasons["intratrade drawdown"] = reasons.get("intratrade drawdown", 0) + 1
                    break
                pnl = R[j] * risk
                bal += pnl
                day_pnl += pnl
                streak = streak + 1 if pnl < 0 else 0
            if result == "fail":
                break
            if k:
                tdays += 1
            best_day = max(best_day, day_pnl)
            peak = max(peak, bal)
            profit = bal - size0
            cons = (not rules.consistency_pct) or profit <= 0 or best_day <= rules.consistency_pct * profit
            if profit >= rules.profit_target and tdays >= rules.min_trading_days and cons:
                result = "pass"
                days_to_pass.append(day + 1)
                break
        out[result] += 1
    n = n_sims
    return {"pass_rate": out["pass"] / n, "fail_rate": out["fail"] / n, "timeout_rate": out["timeout"] / n,
            "median_days": float(np.median(days_to_pass)) if days_to_pass else None,
            "fail_reasons": reasons}


def trade_stats(trades: list[Trade]) -> dict:
    if not trades:
        return {"n": 0}
    R = np.array([t.r_multiple for t in trades])
    pnl = np.array([t.pnl for t in trades])
    wins = R[R > 0]
    losses = R[R <= 0]
    eq = np.cumsum(pnl)
    dd = (np.maximum.accumulate(eq) - eq).max()
    # bootstrap CI of expectancy: is the edge distinguishable from zero?
    rng = np.random.default_rng(0)
    boots = rng.choice(R, size=(2000, len(R))).mean(axis=1)
    return {
        "n": int(len(R)), "win_rate": float((R > 0).mean()), "expectancy_r": float(R.mean()),
        "expectancy_ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        "profit_factor": float(wins.sum() / -losses.sum()) if losses.sum() < 0 else None,
        "avg_win_r": float(wins.mean()) if len(wins) else 0.0, "avg_loss_r": float(losses.mean()) if len(losses) else 0.0,
        "total_pnl": float(pnl.sum()), "max_dd_usd": float(dd),
        "by_setup": {s: {"n": int(sum(1 for t in trades if t.setup == s)),
                         "expectancy_r": float(np.mean([t.r_multiple for t in trades if t.setup == s]))}
                     for s in sorted({t.setup for t in trades})},
    }
