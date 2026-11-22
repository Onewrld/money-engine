"""Vectorised technical indicators (Wilder smoothing where standard)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def wilder(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1 / n, adjust=False).mean()


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return wilder(tr, n)


def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    d = s.diff()
    up = wilder(d.clip(lower=0), n)
    dn = wilder((-d).clip(lower=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def adx(df: pd.DataFrame, n: int = 14) -> pd.Series:
    upm = df["high"].diff()
    dnm = -df["low"].diff()
    plus = np.where((upm > dnm) & (upm > 0), upm, 0.0)
    minus = np.where((dnm > upm) & (dnm > 0), dnm, 0.0)
    a = atr(df, n)
    pdi = 100 * wilder(pd.Series(plus, index=df.index), n) / a
    mdi = 100 * wilder(pd.Series(minus, index=df.index), n) / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return wilder(dx.fillna(0), n)


def add_all(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    c = out["close"]
    out["ema20"] = ema(c, 20)
    out["ema50"] = ema(c, 50)
    out["ema200"] = ema(c, 200)
    out["atr"] = atr(out, 14)
    out["rsi"] = rsi(c, 14)
    out["adx"] = adx(out, 14)
    out["don_hi"] = out["high"].rolling(20).max().shift(1)
    out["don_lo"] = out["low"].rolling(20).min().shift(1)
    mid = c.rolling(20).mean()
    sd = c.rolling(20).std()
    out["bb_mid"], out["bb_up"], out["bb_lo"] = mid, mid + 2 * sd, mid - 2 * sd
    out["atr_pct"] = (out["atr"] / c).rolling(500, min_periods=100).rank(pct=True)
    return out
