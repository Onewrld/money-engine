import sys, unittest
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from propfirm.data import synthetic_market
from propfirm.engine import ExecConfig, run_challenge, monte_carlo, trade_stats, Trade
from propfirm.indicators import add_all
from propfirm.risk import RiskGuard, RiskConfig
from propfirm.rules import PRESETS
from propfirm.strategy import Signal, generate_signals

NOCOST = ExecConfig(spread=0, slippage=0, commission_per_unit=0, breakeven_at_r=0)
RULES = PRESETS["two_step_forex_100k"]


def flat(days=3, special=None):
    n = days * 24
    o = np.ones(n); h = np.ones(n); l = np.ones(n); c = np.ones(n)
    for i, (oo, hh, ll, cc) in (special or {}).items():
        o[i], h[i], l[i], c[i] = oo, hh, ll, cc
    idx = pd.date_range("2025-01-06", periods=n, freq="h")
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c}, index=idx)


def sig(i, d=1, stop=0.001, tgt=0.002):
    return Signal(i, d, "test", 80, stop, tgt, "test", [])


class FixedGuard(RiskGuard):
    def __init__(self, rules, risk):
        super().__init__(rules); self.risk = risk

    def allowed_risk(self, **kw):
        return (10.0 if kw["target_met"] else self.risk), "fixed"


class RuleTests(unittest.TestCase):
    def test_floors(self):
        g = RiskGuard(RULES)
        self.assertEqual(g.floor(150_000), 90_000)                       # static never moves
        t = RiskGuard(PRESETS["futures_50k"])
        self.assertEqual(t.floor(50_000), 48_000)
        self.assertEqual(t.floor(51_000), 49_000)                        # trails
        self.assertEqual(t.floor(60_000), 50_000)                        # locks at start balance

    def test_risk_guard_budgets(self):
        g = RiskGuard(RULES, RiskConfig(base_risk_pct=1.0))
        kw = dict(equity=100_000, day_start=100_000, peak_eod=100_000, day_trades=0, loss_streak=0,
                  day_pnl=0, profit_so_far=0, score=80, rr=2, target_met=False)
        risk, _ = g.allowed_risk(**kw)
        self.assertGreater(risk, 0)
        self.assertEqual(risk, 1000)
        self.assertLessEqual(risk, 0.35 * RULES.daily_loss_limit)
        # down 2.4k on the day: soft daily stop (50% of 5k) not yet, but budget shrinks
        r2, _ = g.allowed_risk(**{**kw, "equity": 97_600, "day_pnl": -2_400})
        self.assertAlmostEqual(r2, 0.35 * 2_600)  # daily budget now binds: 35% of what's left
        r3, why = g.allowed_risk(**{**kw, "equity": 97_400, "day_pnl": -2_600})
        self.assertEqual(r3, 0); self.assertIn("Soft daily stop", why)
        r4, why = g.allowed_risk(**{**kw, "loss_streak": 3})
        self.assertEqual(r4, 0)
        # glide: $300 from target with 2R -> risk about 150, not full size
        r5, _ = g.allowed_risk(**{**kw, "profit_so_far": 9_700})
        self.assertLess(r5, 200)


class EngineTests(unittest.TestCase):
    def test_stop_assumed_before_target_on_same_bar(self):
        df = flat(special={1: (1.0, 1.003, 0.998, 1.0)})
        r = run_challenge(df, [sig(0)], RULES, FixedGuard(RULES, 1000), NOCOST)
        t = r["trades"][0]
        self.assertEqual(t.exit_reason, "stop"); self.assertAlmostEqual(t.pnl, -1000, places=4)

    def test_gap_through_stop_fills_at_open(self):
        df = flat(special={2: (0.997, 0.997, 0.996, 0.997)})  # entry bar 1 at 1.0, gap on bar 2
        r = run_challenge(df, [sig(0)], RULES, FixedGuard(RULES, 1000), NOCOST)
        self.assertAlmostEqual(r["trades"][0].r_multiple, -3.0, places=4)

    def test_entry_is_next_bar_open_no_lookahead(self):
        df = flat(special={1: (1.01, 1.01, 1.01, 1.01)})
        r = run_challenge(df, [sig(0)], RULES, FixedGuard(RULES, 1000), NOCOST)
        self.assertAlmostEqual(r["trades"][0].entry, 1.01)

    def test_intrabar_daily_loss_breach(self):
        # 6k risk on a 5k daily limit: price wicks through 90% of the stop, closes flat
        df = flat(special={1: (1.0, 1.0, 0.9991, 1.0)})
        r = run_challenge(df, [sig(0)], RULES, FixedGuard(RULES, 6000), NOCOST)
        self.assertEqual(r["outcome"], "fail"); self.assertIn("Daily loss", r["reason"])

    def test_pass_requires_min_trading_days(self):
        rules = replace(RULES, min_trading_days=2)
        df = flat(days=4, special={3: (1.0, 1.0025, 1.0, 1.002), 28: (1.0, 1.0025, 1.0, 1.002)})
        r = run_challenge(df, [sig(2), sig(26)], rules, FixedGuard(rules, 5000), NOCOST)
        self.assertEqual(r["outcome"], "pass")
        self.assertEqual(r["trading_days"], 2)
        r1 = run_challenge(df, [sig(2)], rules, FixedGuard(rules, 5000), NOCOST)
        self.assertNotEqual(r1["outcome"], "pass", "target alone on day 1 must not pass with min 2 days")

    def test_costs_reduce_pnl(self):
        df = flat(special={1: (1.0, 1.0025, 1.0, 1.002)})
        free = run_challenge(df, [sig(0)], RULES, FixedGuard(RULES, 1000), NOCOST)["trades"][0].pnl
        paid = run_challenge(df, [sig(0)], RULES, FixedGuard(RULES, 1000), ExecConfig(breakeven_at_r=0))["trades"][0].pnl
        self.assertLess(paid, free)


class StrategyTests(unittest.TestCase):
    def test_indicators_in_range(self):
        x = add_all(synthetic_market(days=60, seed=3)).dropna()
        self.assertTrue(((x.rsi >= 0) & (x.rsi <= 100)).all())
        self.assertTrue((x.atr > 0).all()); self.assertTrue(((x.adx >= 0) & (x.adx <= 100)).all())

    def test_signals_never_use_future_bars(self):
        df = synthetic_market(days=120, seed=5)
        _, full = generate_signals(df)
        cut = len(df) * 2 // 3
        _, part = generate_signals(df.iloc[:cut])
        a = [(s.i, s.direction, s.setup, round(s.score, 6)) for s in full if s.i < cut]
        b = [(s.i, s.direction, s.setup, round(s.score, 6)) for s in part]
        self.assertEqual(a, b)
        self.assertGreater(len(a), 0)

    def test_monte_carlo_rates_and_determinism(self):
        trades = [Trade("", "", 1, "t", 80, "r", 1, 1, 500, 1000 if k % 2 else -500, 2.0 if k % 2 else -1.0,
                        0.5 if k % 2 else 1.0, "target" if k % 2 else "stop") for k in range(40)]
        g = RiskGuard(RULES)
        a = monte_carlo(trades, np.array([0, 1, 2]), RULES, g, n_sims=400, seed=9)
        b = monte_carlo(trades, np.array([0, 1, 2]), RULES, g, n_sims=400, seed=9)
        self.assertEqual(a, b)
        self.assertAlmostEqual(a["pass_rate"] + a["fail_rate"] + a["timeout_rate"], 1.0)
        self.assertGreater(a["pass_rate"], 0.3, "a +0.5R/trade edge should pass often")
        s = trade_stats(trades)
        self.assertAlmostEqual(s["expectancy_r"], 0.5)


if __name__ == "__main__":
    unittest.main()
