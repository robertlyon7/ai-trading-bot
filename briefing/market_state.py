"""Market state snapshot for the briefing.

Computes: recent moves for major tickers, current strategy signals,
current portfolio positions. Serves as objective grounding alongside the
subjective news feed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import pandas as pd

from alpaca.data.enums import DataFeed
from alpaca.data.requests import StockLatestQuoteRequest, StockLatestTradeRequest

from alpaca_client import market_data, trading
from backtest.data import get_prices
from backtest.strategies import DualMomentum, TrendFilteredBuyHold


BROAD = ["SPY", "QQQ", "IWM", "DIA"]
SECTORS = ["XLK", "XLF", "XLE", "XLV", "XLY", "XLI"]


@dataclass
class Move:
    symbol: str
    last: float
    prev_close: float
    change_pct: float
    vs_sma200_pct: float | None = None


@dataclass
class StrategySignal:
    name: str
    holds: dict[str, float]  # {symbol: weight}
    detail: str


@dataclass
class Position:
    symbol: str
    qty: float
    avg_entry: float
    market_price: float
    unrealized_pnl: float
    unrealized_pnl_pct: float


@dataclass
class MarketState:
    generated_at: datetime
    broad_moves: list[Move] = field(default_factory=list)
    sector_moves: list[Move] = field(default_factory=list)
    signals: list[StrategySignal] = field(default_factory=list)
    positions: list[Position] = field(default_factory=list)
    account_equity: float = 0.0
    account_cash: float = 0.0


def _moves_for(symbols: list[str], lookback_days: int = 250) -> list[Move]:
    """Compute latest price + change from prior close + distance from 200-SMA."""
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=lookback_days + 30)
    prices = get_prices(symbols, start, end)

    md = market_data()
    latest = md.get_stock_latest_trade(StockLatestTradeRequest(symbol_or_symbols=symbols))

    moves: list[Move] = []
    for sym in symbols:
        if sym not in prices.columns:
            continue
        series = prices[sym].dropna()
        if len(series) < 2:
            continue
        prev_close = float(series.iloc[-1])
        last = float(latest[sym].price) if sym in latest else prev_close
        change = last / prev_close - 1
        sma200 = None
        if len(series) >= 200:
            sma200_val = float(series.tail(200).mean())
            sma200 = last / sma200_val - 1
        moves.append(Move(
            symbol=sym, last=last, prev_close=prev_close,
            change_pct=change, vs_sma200_pct=sma200,
        ))
    return moves


def _current_signals() -> list[StrategySignal]:
    """Ask our two live strategies what they'd hold right now."""
    signals: list[StrategySignal] = []

    prices = get_prices(["SPY", "EFA", "AGG"], "2024-01-01")
    today = prices.index[-1]

    dm = DualMomentum()
    dm_weights = dm.target_weights(prices, today)
    # Explanation
    lookback = 252
    spy_ret = prices["SPY"].iloc[-1] / prices["SPY"].iloc[-1 - lookback] - 1
    efa_ret = prices["EFA"].iloc[-1] / prices["EFA"].iloc[-1 - lookback] - 1
    agg_ret = prices["AGG"].iloc[-1] / prices["AGG"].iloc[-1 - lookback] - 1
    dm_detail = (f"SPY 12mo {spy_ret:+.2%}, EFA {efa_ret:+.2%}, "
                 f"AGG {agg_ret:+.2%}. Absolute filter "
                 f"{'PASS' if spy_ret > 0 else 'FAIL (go to AGG)'}.")
    signals.append(StrategySignal(
        name="Dual Momentum",
        holds=dm_weights,
        detail=dm_detail,
    ))

    tf = TrendFilteredBuyHold()
    tf_weights = tf.target_weights(prices, today)
    spy = prices["SPY"].dropna()
    sma200 = float(spy.tail(200).mean())
    last = float(spy.iloc[-1])
    tf_detail = (f"SPY {last:.2f} vs 200-SMA {sma200:.2f} "
                 f"({(last/sma200 - 1):+.2%}); "
                 f"{'ABOVE' if last > sma200 else 'BELOW'} filter.")
    signals.append(StrategySignal(
        name="Trend-Filtered SPY",
        holds=tf_weights,
        detail=tf_detail,
    ))

    return signals


def _positions_and_account() -> tuple[list[Position], float, float]:
    """Current live positions from Alpaca."""
    client = trading()
    acct = client.get_account()
    positions_raw = client.get_all_positions()
    positions: list[Position] = []
    for p in positions_raw:
        positions.append(Position(
            symbol=p.symbol,
            qty=float(p.qty),
            avg_entry=float(p.avg_entry_price),
            market_price=float(p.current_price),
            unrealized_pnl=float(p.unrealized_pl),
            unrealized_pnl_pct=float(p.unrealized_plpc),
        ))
    return positions, float(acct.equity), float(acct.cash)


def snapshot() -> MarketState:
    positions, equity, cash = _positions_and_account()
    return MarketState(
        generated_at=datetime.now(timezone.utc),
        broad_moves=_moves_for(BROAD),
        sector_moves=_moves_for(SECTORS),
        signals=_current_signals(),
        positions=positions,
        account_equity=equity,
        account_cash=cash,
    )
