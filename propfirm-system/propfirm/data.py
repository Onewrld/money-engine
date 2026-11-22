"""Market data: CSV loader and a regime-switching synthetic market generator.

CSV format: columns time,open,high,low,close[,volume] (any case). One row per bar.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def load_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    tcol = next(c for c in df.columns if c in ("time", "date", "datetime", "timestamp"))
    df["time"] = pd.to_datetime(df[tcol])
    df = df.set_index("time").sort_index()
    return df[["open", "high", "low", "close"]].astype(float)


def synthetic_market(
    days: int = 750,
    bars_per_day: int = 24,
    start_price: float = 1.1000,
    seed: int = 7,
    trend_strength: float = 1.0,
) -> pd.DataFrame:
    """Hourly OHLC with Markov regime switching (trend-up, trend-down, range, shock).

    trend_strength=0 produces a driftless random walk with volatility clustering,
    the "no edge exists" null market used to sanity-check strategies.
    """
    rng = np.random.default_rng(seed)
    n = days * bars_per_day
    # regimes: 0 range, 1 up-trend, 2 down-trend, 3 high-vol shock
    trans = np.array([
        [0.990, 0.004, 0.004, 0.002],
        [0.008, 0.990, 0.000, 0.002],
        [0.008, 0.000, 0.990, 0.002],
        [0.150, 0.050, 0.050, 0.750],
    ])
    drift = np.array([0.0, 0.00012, -0.00012, 0.0]) * trend_strength
    vol = np.array([0.0011, 0.0013, 0.0013, 0.0035])
    # intraday volatility seasonality (London/NY sessions busier)
    hours = np.arange(bars_per_day)
    season = 0.7 + 0.6 * np.exp(-((hours - 14) ** 2) / 18.0)

    regime = np.empty(n, dtype=int)
    r = 0
    for i in range(n):
        r = rng.choice(4, p=trans[r])
        regime[i] = r
    s = season[np.arange(n) % bars_per_day]
    # mean-reversion pull in range regime (Ornstein-Uhlenbeck-ish around rolling anchor)
    rets = np.empty(n)
    logp = np.log(start_price)
    anchor = logp
    closes = np.empty(n)
    for i in range(n):
        g = regime[i]
        eps = rng.standard_t(5) / np.sqrt(5 / 3)  # fat tails, unit variance
        mr = -0.02 * (logp - anchor) * trend_strength if g == 0 else 0.0
        rets[i] = drift[g] + mr + vol[g] * s[i] * eps
        logp += rets[i]
        anchor = 0.995 * anchor + 0.005 * logp
        closes[i] = np.exp(logp)

    opens = np.concatenate([[start_price], closes[:-1]])
    wick = np.abs(rng.normal(0, 1, (n, 2))) * (vol[regime] * s)[:, None] * closes[:, None] * 0.6
    highs = np.maximum(opens, closes) + wick[:, 0]
    lows = np.minimum(opens, closes) - wick[:, 1]

    bdays = pd.bdate_range("2023-01-02", periods=days)
    idx = (bdays.repeat(bars_per_day) + pd.to_timedelta(np.tile(hours, days), unit="h"))
    df = pd.DataFrame({"open": opens, "high": highs, "low": lows, "close": closes}, index=idx)
    df.index.name = "time"
    return df
