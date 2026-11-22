"""Full research pipeline -> output/report.json (consumed by the dashboard).

Usage:
  python run.py                                  # synthetic market, default preset
  python run.py --csv data/EURUSD_H1.csv --preset futures_50k
"""
from __future__ import annotations

import argparse
import json
from dataclasses import replace, asdict

import numpy as np
import pandas as pd

from propfirm.data import load_csv, synthetic_market
from propfirm.engine import ExecConfig, run_challenge, rolling_challenges, monte_carlo, trade_stats
from propfirm.risk import RiskConfig, RiskGuard
from propfirm.rules import PRESETS
from propfirm.strategy import StrategyConfig, generate_signals, random_signals


def research_backtest(df, sigs, rules, ex, risk_cfg):
    """Unconstrained run over the whole history to measure the raw edge."""
    big = 1e15
    open_rules = replace(rules, profit_target=big, daily_loss_limit=0, max_loss=big,
                         trailing_drawdown=False, max_days=10**9, consistency_pct=0)
    guard = RiskGuard(open_rules, replace(risk_cfg, target_glide=False, soft_daily_stop_frac=1e9,
                                          loss_streak_stop_day=10**9, loss_streak_halve=10**9))
    return run_challenge(df, sigs, open_rules, guard, ex, start=0, record_curve=True)


def trades_per_day_dist(trades, df):
    days = pd.Series(0, index=pd.Index(df.index.normalize().unique()))
    for t in trades:
        d = pd.Timestamp(t.entry_time).normalize()
        if d in days.index:
            days[d] += 1
    return days.iloc[11:].to_numpy()


def evaluate(df, sigs, rules, ex, risk_cfg, label, n_sims=4000):
    bt = research_backtest(df, sigs, rules, ex, risk_cfg)
    trades = bt["trades"]
    stats = trade_stats(trades)
    tpd = trades_per_day_dist(trades, df)
    guard = RiskGuard(rules, risk_cfg)
    roll = rolling_challenges(df, sigs, rules, guard, ex)
    roll_pass = np.mean([r["outcome"] == "pass" for r in roll]) if roll else 0
    mc = monte_carlo(trades, tpd, rules, guard, n_sims=n_sims)
    return {"label": label, "stats": stats, "rolling": roll, "rolling_pass_rate": float(roll_pass),
            "monte_carlo": mc, "trades": trades, "curve": bt["curve"], "tpd": tpd}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--preset", default="two_step_forex_100k", choices=list(PRESETS))
    ap.add_argument("--sims", type=int, default=4000)
    ap.add_argument("--out", default="output/report.json")
    a = ap.parse_args()

    rules = PRESETS[a.preset]
    ex, risk_cfg, strat = ExecConfig(), RiskConfig(), StrategyConfig()

    markets = {}
    if a.csv:
        markets["your_data"] = load_csv(a.csv)
    else:
        markets["synthetic_regime"] = synthetic_market(seed=7, trend_strength=1.0)
        markets["null_random_walk"] = synthetic_market(seed=11, trend_strength=0.0)

    report = {"rules": rules.to_dict(), "strategy_config": asdict(strat), "risk_config": asdict(risk_cfg),
              "exec_config": asdict(ex), "markets": {}}
    for name, df in markets.items():
        print(f"== {name}: {len(df)} bars")
        ind, sigs = generate_signals(df, strat)
        main_ev = evaluate(df, sigs, rules, ex, risk_cfg, "strategy", a.sims)
        base_ev = evaluate(df, random_signals(df, sigs, seed=3), rules, ex, risk_cfg, "random_baseline", a.sims)

        # walk-forward style split: is the edge stable out of sample?
        cut = df.index[int(len(df) * 0.6)]
        tr = main_ev["trades"]
        ins = [t for t in tr if pd.Timestamp(t.entry_time) < cut]
        oos = [t for t in tr if pd.Timestamp(t.entry_time) >= cut]

        # risk sweep: which base risk maximises pass probability?
        sweep = []
        for rp in (0.25, 0.5, 0.75, 1.0, 1.5, 2.0):
            g = RiskGuard(rules, replace(risk_cfg, base_risk_pct=rp))
            m = monte_carlo(tr, main_ev["tpd"], rules, g, n_sims=max(1000, a.sims // 3), seed=5)
            sweep.append({"risk_pct": rp, **{k: m[k] for k in ("pass_rate", "fail_rate", "timeout_rate", "median_days")}})
            print(f"   risk {rp:>4}% -> pass {m['pass_rate']:.1%} fail {m['fail_rate']:.1%}")

        # one example challenge with full decision trace
        guard = RiskGuard(rules, risk_cfg)
        example = None
        for r in main_ev["rolling"]:
            if r["outcome"] == "pass":
                start = df.index.get_indexer([pd.Timestamp(r["start"])], method="bfill")[0]
                example = run_challenge(df, sigs, rules, guard, ex, start=start, record_curve=True)
                break
        if example is None and main_ev["rolling"]:
            start = df.index.get_indexer([pd.Timestamp(main_ev["rolling"][0]["start"])], method="bfill")[0]
            example = run_challenge(df, sigs, rules, guard, ex, start=start, record_curve=True)

        regime_counts = {}
        for s in sigs:
            regime_counts[s.regime] = regime_counts.get(s.regime, 0) + 1

        def slim(ev):
            return {k: ev[k] for k in ("label", "stats", "rolling_pass_rate", "monte_carlo")} | {
                "rolling": ev["rolling"],
                "curve": ev["curve"][::5] if len(ev["curve"]) > 400 else ev["curve"]}

        report["markets"][name] = {
            "bars": len(df), "start": str(df.index[0]), "end": str(df.index[-1]),
            "strategy": slim(main_ev), "baseline": slim(base_ev),
            "in_sample": trade_stats(ins), "out_of_sample": trade_stats(oos),
            "risk_sweep": sweep, "signal_regimes": regime_counts,
            "example_challenge": None if example is None else {
                "outcome": example["outcome"], "reason": example["reason"], "days": example["days"],
                "curve": example["curve"], "trades": [asdict(t) for t in example["trades"]]},
            "recent_trades": [asdict(t) for t in tr[-40:]],
        }
        st, bs = main_ev["stats"], base_ev["stats"]
        print(f"   strategy: n={st.get('n')} exp={st.get('expectancy_r', 0):.3f}R CI={st.get('expectancy_ci95')} "
              f"MC pass={main_ev['monte_carlo']['pass_rate']:.1%} rolling pass={main_ev['rolling_pass_rate']:.1%}")
        print(f"   baseline: exp={bs.get('expectancy_r', 0):.3f}R MC pass={base_ev['monte_carlo']['pass_rate']:.1%}")
        print(f"   in-sample exp={report['markets'][name]['in_sample'].get('expectancy_r', 0):.3f}R  "
              f"out-of-sample exp={report['markets'][name]['out_of_sample'].get('expectancy_r', 0):.3f}R")

    with open(a.out, "w") as f:
        json.dump(report, f, default=float)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
