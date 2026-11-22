"""Prop-firm-aware risk guard.

Risk per trade is not fixed: it is the SMALLEST of several budgets, each derived from
how close the account is to a rule breach or to the target. Rules are never left to chance.
"""
from __future__ import annotations

from dataclasses import dataclass

from .rules import FirmRules


@dataclass
class RiskConfig:
    base_risk_pct: float = 0.5         # % of account size risked per trade at full confidence
    min_risk_pct: float = 0.05         # floor, below which we skip the trade instead
    daily_budget_frac: float = 0.35    # never risk more than this share of the remaining daily allowance
    max_dd_budget_frac: float = 0.20   # ...or this share of distance to the max-loss floor
    soft_daily_stop_frac: float = 0.5  # stop trading for the day after losing this share of daily limit
    max_trades_per_day: int = 3
    loss_streak_halve: int = 2         # halve risk after N consecutive losses
    loss_streak_stop_day: int = 3      # stop for the day after N consecutive losses
    score_scaling: bool = True         # scale risk by confluence score
    target_glide: bool = True          # shrink risk near target so one trade just finishes the job
    post_target_risk_pct: float = 0.01 # tiny risk used only to complete min trading days


class RiskGuard:
    def __init__(self, rules: FirmRules, cfg: RiskConfig | None = None):
        self.rules = rules
        self.cfg = cfg or RiskConfig()

    def floor(self, peak_eod_balance: float) -> float:
        r = self.rules
        if not r.trailing_drawdown:
            return r.account_size - r.max_loss
        f = peak_eod_balance - r.max_loss
        if r.trailing_locks_at_start:
            f = min(f, r.account_size)
        return f

    def allowed_risk(self, *, equity, day_start, peak_eod, day_trades, loss_streak,
                     day_pnl, profit_so_far, score, rr, target_met) -> tuple[float, str]:
        """Return ($ risk, reason). 0 risk means do not trade."""
        r, c = self.rules, self.cfg
        if target_met:
            return r.account_size * c.post_target_risk_pct / 100, "Target met: micro-size to complete min days"
        if day_trades >= c.max_trades_per_day:
            return 0.0, "Max trades per day reached"
        if loss_streak >= c.loss_streak_stop_day:
            return 0.0, f"{loss_streak} losses in a row: done for the day"
        if r.daily_loss_limit and day_pnl <= -c.soft_daily_stop_frac * r.daily_loss_limit:
            return 0.0, "Soft daily stop hit"
        if r.consistency_pct and day_pnl > 0:
            cap = r.consistency_pct * r.profit_target
            if day_pnl >= cap * 0.9:
                return 0.0, "Daily profit near consistency cap: protecting the rule"

        budgets = {"base": r.account_size * c.base_risk_pct / 100}
        if c.score_scaling:
            budgets["base"] *= min(1.25, max(0.5, (score - 50) / 30)) if score else 1.0
        if r.daily_loss_limit:
            remaining_daily = r.daily_loss_limit - (day_start - equity)
            budgets["daily"] = max(0.0, remaining_daily) * c.daily_budget_frac
        budgets["max_dd"] = max(0.0, equity - self.floor(peak_eod)) * c.max_dd_budget_frac
        if c.target_glide:
            needed = r.profit_target - profit_so_far
            if needed > 0:
                budgets["glide"] = max(needed / rr * 1.05, r.account_size * c.min_risk_pct / 100)
        risk = min(budgets.values())
        binding = min(budgets, key=budgets.get)
        if loss_streak >= c.loss_streak_halve:
            risk *= 0.5
            binding += "+streak_halved"
        if risk < r.account_size * c.min_risk_pct / 100:
            return 0.0, f"Risk budget too small ({binding})"
        return risk, f"Risk ${risk:,.0f} (binding: {binding})"
