"""Strategy implementations.

Each strategy has two methods:
    rebalance_dates(prices) -> DatetimeIndex
    target_weights(prices_up_to_date, date) -> dict[symbol, weight]
"""

from __future__ import annotations

import pandas as pd


def _monthly_rebalance_dates(prices: pd.DataFrame, warmup: int) -> pd.DatetimeIndex:
    """Return the first trading day of each new month, after `warmup` bars.
    Preserves the timezone of the original index."""
    if len(prices) <= warmup:
        return prices.index[:0]
    tail = prices.iloc[warmup:]
    month_key = tail.index.strftime("%Y-%m")
    is_first_of_month = month_key != pd.Series(month_key).shift(1).values
    return tail.index[is_first_of_month]


class BuyAndHold:
    """Buy `symbol` on day 1, hold forever. Useful as a benchmark."""

    def __init__(self, symbol: str) -> None:
        self.symbol = symbol

    def rebalance_dates(self, prices: pd.DataFrame) -> pd.DatetimeIndex:
        return prices.index[:1]

    def target_weights(self, prices: pd.DataFrame, date: pd.Timestamp) -> dict[str, float]:
        return {self.symbol: 1.0}


class SectorMomentum:
    """Rank a universe by trailing N-day return, buy the top K equal-weight,
    rebalance every N_rebal trading days.

    Optional volatility filter: skip any symbol with trailing annualized
    volatility > max_vol.
    """

    def __init__(
        self,
        universe: list[str],
        lookback_days: int = 20,
        top_k: int = 3,
        rebal_days: int = 5,
        max_vol: float | None = 0.30,
    ) -> None:
        self.universe = [s.upper() for s in universe]
        self.lookback = lookback_days
        self.top_k = top_k
        self.rebal_days = rebal_days
        self.max_vol = max_vol

    def rebalance_dates(self, prices: pd.DataFrame) -> pd.DatetimeIndex:
        # First rebal happens once we have enough history; then every rebal_days
        start_idx = self.lookback
        rebal_positions = range(start_idx, len(prices), self.rebal_days)
        return prices.index[list(rebal_positions)]

    def target_weights(self, prices: pd.DataFrame, date: pd.Timestamp) -> dict[str, float]:
        window = prices.loc[:date].tail(self.lookback + 1)
        if len(window) < self.lookback + 1:
            return {}

        # Score = trailing lookback-day return per symbol
        scores: dict[str, float] = {}
        for sym in self.universe:
            if sym not in window.columns:
                continue
            series = window[sym].dropna()
            if len(series) < self.lookback + 1:
                continue
            ret = series.iloc[-1] / series.iloc[-1 - self.lookback] - 1

            # Volatility gate
            if self.max_vol is not None:
                daily_rets = series.pct_change().dropna()
                ann_vol = daily_rets.std() * (252 ** 0.5)
                if ann_vol > self.max_vol:
                    continue

            scores[sym] = ret

        if not scores:
            return {}

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        picks = [sym for sym, _ in ranked[: self.top_k]]
        weight = 1.0 / len(picks)
        return {sym: weight for sym in picks}


class DualMomentum:
    """Antonacci's Global Equity Momentum (GEM).

    Every month:
      1) Absolute momentum filter: is SPY's 12-month return > 0?
         - If NO → hold safe_asset (default: AGG).
      2) Relative momentum: else pick the better performer between
         `equity_us` (SPY) and `equity_intl` (EFA) by 12-month return.
    """

    def __init__(
        self,
        equity_us: str = "SPY",
        equity_intl: str = "EFA",
        safe_asset: str = "AGG",
        lookback_days: int = 252,  # ~12 months of trading days
    ) -> None:
        self.equity_us = equity_us.upper()
        self.equity_intl = equity_intl.upper()
        self.safe_asset = safe_asset.upper()
        self.lookback = lookback_days

    def rebalance_dates(self, prices: pd.DataFrame) -> pd.DatetimeIndex:
        return _monthly_rebalance_dates(prices, warmup=self.lookback)

    def _trailing_return(self, prices: pd.DataFrame, sym: str) -> float | None:
        if sym not in prices.columns:
            return None
        series = prices[sym].dropna()
        if len(series) < self.lookback + 1:
            return None
        return series.iloc[-1] / series.iloc[-1 - self.lookback] - 1

    def target_weights(self, prices: pd.DataFrame, date: pd.Timestamp) -> dict[str, float]:
        window = prices.loc[:date]
        r_us = self._trailing_return(window, self.equity_us)
        r_intl = self._trailing_return(window, self.equity_intl)

        if r_us is None:
            return {}

        # Absolute momentum filter
        if r_us <= 0:
            return {self.safe_asset: 1.0} if self.safe_asset in window.columns else {}

        # Relative momentum
        if r_intl is not None and r_intl > r_us:
            return {self.equity_intl: 1.0}
        return {self.equity_us: 1.0}


class TrendFilteredBuyHold:
    """Own `symbol` when it's above its N-day SMA; otherwise sit in cash.

    Checks daily (or `check_days` interval) — small default check interval
    avoids whipsawing on tiny SMA crossings.
    """

    def __init__(
        self,
        symbol: str = "SPY",
        sma_days: int = 200,
        check_days: int = 5,  # only rebalance every 5 trading days
    ) -> None:
        self.symbol = symbol.upper()
        self.sma_days = sma_days
        self.check_days = check_days

    def rebalance_dates(self, prices: pd.DataFrame) -> pd.DatetimeIndex:
        if len(prices) <= self.sma_days:
            return prices.index[:0]
        idxs = range(self.sma_days, len(prices), self.check_days)
        return prices.index[list(idxs)]

    def target_weights(self, prices: pd.DataFrame, date: pd.Timestamp) -> dict[str, float]:
        window = prices.loc[:date]
        if self.symbol not in window.columns:
            return {}
        series = window[self.symbol].dropna()
        if len(series) < self.sma_days:
            return {}
        sma = series.tail(self.sma_days).mean()
        last = series.iloc[-1]
        return {self.symbol: 1.0} if last > sma else {}


class LongLookbackSectorRotation(SectorMomentum):
    """Same rules as SectorMomentum but tuned for slower signal:
    126-day (~6mo) lookback, monthly rebalance."""

    def __init__(
        self,
        universe: list[str],
        lookback_days: int = 126,
        top_k: int = 3,
        max_vol: float | None = 0.40,  # looser filter since window is longer
    ) -> None:
        super().__init__(
            universe=universe,
            lookback_days=lookback_days,
            top_k=top_k,
            rebal_days=21,  # placeholder, we override rebalance_dates below
            max_vol=max_vol,
        )

    def rebalance_dates(self, prices: pd.DataFrame) -> pd.DatetimeIndex:
        return _monthly_rebalance_dates(prices, warmup=self.lookback)
