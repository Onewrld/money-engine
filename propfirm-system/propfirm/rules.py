"""Prop-firm evaluation rule sets.

These presets APPROXIMATE common public rule structures. Firms change rules often:
always confirm the current rules of your firm and edit/create a preset to match.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class FirmRules:
    name: str
    account_size: float
    profit_target: float          # $ gain required to pass
    daily_loss_limit: float       # $ max loss in one day (0 = none)
    max_loss: float               # $ max overall drawdown
    trailing_drawdown: bool       # True: max loss trails end-of-day peak balance
    trailing_locks_at_start: bool # trailing floor stops rising once it reaches start balance
    min_trading_days: int
    max_days: int                 # evaluation time box in trading days (simulation horizon)
    consistency_pct: float = 0.0  # best day may not exceed this share of total profit (0 = off)

    def to_dict(self):
        return asdict(self)


PRESETS = {
    "two_step_forex_100k": FirmRules(
        name="2-Step Forex/CFD 100k (phase 1, static DD)",
        account_size=100_000, profit_target=10_000, daily_loss_limit=5_000, max_loss=10_000,
        trailing_drawdown=False, trailing_locks_at_start=False, min_trading_days=4, max_days=60,
    ),
    "one_step_forex_100k": FirmRules(
        name="1-Step Forex/CFD 100k (trailing DD)",
        account_size=100_000, profit_target=10_000, daily_loss_limit=3_000, max_loss=6_000,
        trailing_drawdown=True, trailing_locks_at_start=True, min_trading_days=3, max_days=60,
        consistency_pct=0.5,
    ),
    "futures_50k": FirmRules(
        name="Futures 50k combine (EOD trailing DD)",
        account_size=50_000, profit_target=3_000, daily_loss_limit=1_000, max_loss=2_000,
        trailing_drawdown=True, trailing_locks_at_start=True, min_trading_days=2, max_days=60,
        consistency_pct=0.5,
    ),
}
