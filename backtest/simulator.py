"""Portfolio simulator.

Walks a strategy through daily bars. On each rebalance date the strategy
returns a target-weights dict {symbol: weight}. We size shares to hit those
weights using the day's close, applying a fixed bps slippage on every trade.

Simplifying assumptions (V1):
- Long-only, no leverage (weights sum to <= 1, remainder held as cash).
- Trade at the same-day close (with slippage). Real-world you'd trade next
  open, but this keeps the accounting clean and is good enough for daily rebals.
- No commissions (Alpaca is commission-free anyway).
- No borrow costs (no shorts).
- Dividends/splits are baked into IEX close (which is already adjusted).
"""

from __future__ import annotations

from typing import Callable, Protocol

import pandas as pd


class Strategy(Protocol):
    """A strategy is anything with these two methods."""

    def rebalance_dates(self, prices: pd.DataFrame) -> pd.DatetimeIndex:
        """Which dates in `prices` should we rebalance on."""

    def target_weights(self, prices: pd.DataFrame, date: pd.Timestamp) -> dict[str, float]:
        """Given prices up to and including `date`, return {symbol: weight}.
        Weights should be in [0, 1] and sum to <= 1."""


def run(
    strategy: Strategy,
    prices: pd.DataFrame,
    starting_cash: float = 100_000.0,
    slippage_bps: float = 5.0,
) -> pd.DataFrame:
    """Run a backtest. Returns a DataFrame with columns:
        equity, cash, positions_value, turnover
    indexed by every date in `prices`.
    """
    dates = prices.index
    rebal_set = set(strategy.rebalance_dates(prices))

    cash = starting_cash
    shares: dict[str, float] = {s: 0.0 for s in prices.columns}

    records = []
    slippage = slippage_bps / 10_000.0

    for date in dates:
        row = prices.loc[date]

        # 1) Mark-to-market at end of day (using today's close)
        positions_value = sum(shares[s] * row[s] for s in prices.columns)
        equity = cash + positions_value
        turnover_today = 0.0

        # 2) Rebalance if this is a rebalance date
        if date in rebal_set:
            weights = strategy.target_weights(prices.loc[:date], date)
            # Sanity: cap and floor
            total_w = sum(max(0.0, w) for w in weights.values())
            if total_w > 1.0:
                weights = {s: w / total_w for s, w in weights.items()}

            for sym in prices.columns:
                target_w = weights.get(sym, 0.0)
                target_dollars = equity * target_w
                current_dollars = shares[sym] * row[sym]
                delta_dollars = target_dollars - current_dollars
                if abs(delta_dollars) < 1.0:
                    continue

                # Apply slippage: buys cost slightly more, sells receive slightly less
                fill_price = row[sym] * (1 + slippage if delta_dollars > 0 else 1 - slippage)
                delta_shares = delta_dollars / fill_price

                shares[sym] += delta_shares
                cash -= delta_shares * fill_price
                turnover_today += abs(delta_dollars)

            # Recompute after trades
            positions_value = sum(shares[s] * row[s] for s in prices.columns)
            equity = cash + positions_value

        records.append({
            "date":             date,
            "equity":           equity,
            "cash":             cash,
            "positions_value":  positions_value,
            "turnover":         turnover_today,
        })

    result = pd.DataFrame(records).set_index("date")
    return result
