"""Regime-aware, confluence-scored signal engine.

Every candidate trade gets:
  * a regime classification (trend-up / trend-down / range / volatile)
  * a setup type (trend pullback, breakout, range reversion)
  * a 0-100 confluence score built from independent evidence
  * a human-readable decision trace explaining WHY

Signals are evaluated on bar close and executed at the next bar's open (no lookahead).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .indicators import add_all


@dataclass
class StrategyConfig:
    min_score: float = 65.0
    adx_trend: float = 23.0
    adx_range: float = 18.0
    stop_atr: float = 1.5
    reward_risk: float = 2.0
    range_reward_risk: float = 1.3
    max_vol_pct: float = 0.95          # skip extreme-volatility bars (percentile of ATR%)
    session_hours: tuple = (7, 20)     # only enter inside liquid session hours (inclusive start, exclusive end)
    enable: tuple = ("pullback", "breakout", "reversion")


@dataclass
class Signal:
    i: int
    direction: int
    setup: str
    score: float
    stop_dist: float
    target_dist: float
    regime: str
    reasons: list = field(default_factory=list)


def classify_regime(row) -> str:
    if row.atr_pct > 0.95:
        return "volatile"
    if row.adx >= 23 and row.ema50 > row.ema200 and row.close > row.ema200:
        return "trend_up"
    if row.adx >= 23 and row.ema50 < row.ema200 and row.close < row.ema200:
        return "trend_down"
    if row.adx < 18:
        return "range"
    return "transition"


def generate_signals(raw: pd.DataFrame, cfg: StrategyConfig | None = None) -> tuple[pd.DataFrame, list[Signal]]:
    cfg = cfg or StrategyConfig()
    df = add_all(raw)
    sigs: list[Signal] = []
    rows = df.itertuples()
    prev = None
    for i, r in enumerate(rows):
        if i < 250 or prev is None or np.isnan(r.adx) or np.isnan(r.atr_pct):
            prev = r
            continue
        hour = r.Index.hour
        if not (cfg.session_hours[0] <= hour < cfg.session_hours[1]):
            prev = r
            continue
        regime = classify_regime(r)
        cands = []

        # --- Trend pullback: trade with trend after a dip to the 20 EMA that is rejected
        if "pullback" in cfg.enable and regime in ("trend_up", "trend_down"):
            d = 1 if regime == "trend_up" else -1
            touched = (r.low <= r.ema20) if d == 1 else (r.high >= r.ema20)
            rejected = (r.close > r.ema20 and r.close > r.open) if d == 1 else (r.close < r.ema20 and r.close < r.open)
            if touched and rejected:
                score, why = 40.0, [f"Regime {regime} (ADX {r.adx:.1f}, EMA50 {'>' if d==1 else '<'} EMA200)",
                                     "Pullback tagged EMA20 and closed back in trend direction"]
                if r.adx > prev.adx:
                    score += 10; why.append("ADX rising: trend strengthening")
                mom_ok = (45 <= r.rsi <= 65) if d == 1 else (35 <= r.rsi <= 55)
                if mom_ok:
                    score += 10; why.append(f"RSI {r.rsi:.0f} in healthy-momentum zone (not exhausted)")
                slope = (r.ema50 - prev.ema50) * d
                if slope > 0:
                    score += 10; why.append("EMA50 sloping with trend")
                if 0.2 <= r.atr_pct <= 0.85:
                    score += 10; why.append(f"Volatility normal (ATR pct {r.atr_pct:.2f})")
                dist200 = abs(r.close - r.ema200) / r.atr
                if dist200 < 6:
                    score += 5; why.append("Not over-extended from EMA200")
                cands.append(Signal(i, d, "pullback", score, cfg.stop_atr * r.atr,
                                    cfg.stop_atr * r.atr * cfg.reward_risk, regime, why))

        # --- Breakout: Donchian break in direction of the higher-timeframe trend
        if "breakout" in cfg.enable and regime in ("trend_up", "trend_down"):
            d = 1 if regime == "trend_up" else -1
            broke = (r.close > r.don_hi) if d == 1 else (r.close < r.don_lo)
            if broke:
                body = abs(r.close - r.open) / max(r.high - r.low, 1e-12)
                score, why = 35.0, [f"Regime {regime}", f"Close broke 20-bar {'high' if d==1 else 'low'}"]
                if body > 0.6:
                    score += 15; why.append(f"Strong-bodied breakout candle ({body:.0%} body)")
                if r.adx > prev.adx and r.adx > 25:
                    score += 10; why.append("ADX > 25 and rising")
                if r.atr_pct < 0.8:
                    score += 10; why.append("Breaking out of compressed volatility")
                if (d == 1 and r.rsi < 75) or (d == -1 and r.rsi > 25):
                    score += 5; why.append("RSI not at exhaustion extreme")
                cands.append(Signal(i, d, "breakout", score, 1.2 * cfg.stop_atr * r.atr,
                                    1.2 * cfg.stop_atr * r.atr * cfg.reward_risk, regime, why))

        # --- Range reversion: fade Bollinger extremes when market is non-trending
        if "reversion" in cfg.enable and regime == "range":
            d = 0
            if r.close < r.bb_lo and r.rsi < 30:
                d = 1
            elif r.close > r.bb_up and r.rsi > 70:
                d = -1
            if d:
                score, why = 40.0, [f"Range regime (ADX {r.adx:.1f} < 18)",
                                     f"Price outside {'lower' if d==1 else 'upper'} Bollinger band, RSI {r.rsi:.0f}"]
                if r.atr_pct < 0.7:
                    score += 15; why.append("Calm volatility favours mean reversion")
                if abs(r.ema50 - prev.ema50) / r.atr < 0.02:
                    score += 10; why.append("EMA50 flat: no hidden trend")
                if (d == 1 and r.close > r.open) or (d == -1 and r.close < r.open):
                    score += 10; why.append("Reversal candle confirms rejection")
                stop = cfg.stop_atr * r.atr
                tgt = max(abs(r.bb_mid - r.close), stop * cfg.range_reward_risk)
                cands.append(Signal(i, d, "reversion", score, stop, tgt, regime, why))

        if r.atr_pct > cfg.max_vol_pct:
            cands = []
        if cands:
            best = max(cands, key=lambda s: s.score)
            if best.score >= cfg.min_score:
                best.reasons.append(f"Confluence score {best.score:.0f} >= threshold {cfg.min_score:.0f}")
                sigs.append(best)
        prev = r
    return df, sigs


def random_signals(df: pd.DataFrame, template: list[Signal], seed: int = 0) -> list[Signal]:
    """Null-hypothesis baseline: same count, same stop/target geometry, random time & direction."""
    rng = np.random.default_rng(seed)
    if not template:
        return []
    idx = np.sort(rng.choice(np.arange(250, len(df) - 1), size=len(template), replace=False))
    out = []
    for k, i in enumerate(idx):
        t = template[k % len(template)]
        out.append(Signal(int(i), int(rng.choice([-1, 1])), "random", 0.0, t.stop_dist, t.target_dist,
                          "n/a", ["Random entry (baseline)"]))
    return out
