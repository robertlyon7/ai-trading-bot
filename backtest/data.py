"""Historical price data with local parquet cache.

Cache scheme: one parquet file per symbol at cache/bars/{SYMBOL}.parquet
holding all daily bars we've ever downloaded for that symbol. On request,
we serve from cache and only hit the API for missing date ranges.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from alpaca.data.enums import DataFeed
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from alpaca_client import market_data


CACHE_DIR = Path(__file__).resolve().parent.parent / "cache" / "bars"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _cache_path(symbol: str) -> Path:
    return CACHE_DIR / f"{symbol.upper()}.parquet"


def _load_cached(symbol: str) -> pd.DataFrame | None:
    path = _cache_path(symbol)
    if not path.exists():
        return None
    return pd.read_parquet(path)


def _save_cached(symbol: str, df: pd.DataFrame) -> None:
    df.to_parquet(_cache_path(symbol))


def _fetch_bars(symbol: str, start: datetime, end: datetime) -> pd.DataFrame:
    """Hit Alpaca for daily bars. Returns tz-aware DatetimeIndex."""
    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame(1, TimeFrameUnit.Day),
        start=start,
        end=end,
        feed=DataFeed.IEX,
    )
    resp = market_data().get_stock_bars(req)
    bars = resp.data.get(symbol, [])
    if not bars:
        return pd.DataFrame()

    df = pd.DataFrame([{
        "timestamp": b.timestamp,
        "open":   b.open,
        "high":   b.high,
        "low":    b.low,
        "close":  b.close,
        "volume": b.volume,
    } for b in bars])
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.set_index("timestamp").sort_index()
    return df


def get_prices(
    symbols: list[str],
    start: str | datetime,
    end: str | datetime | None = None,
) -> pd.DataFrame:
    """Get a wide DataFrame of adjusted close prices.

    Returns: DataFrame indexed by date (UTC), one column per symbol.
    Missing data is dropped so all symbols share the same index.
    """
    def _to_utc_ts(v) -> pd.Timestamp:
        ts = pd.Timestamp(v)
        if ts.tz is None:
            ts = ts.tz_localize("UTC")
        else:
            ts = ts.tz_convert("UTC")
        return ts

    start_ts = _to_utc_ts(start)
    end_ts = _to_utc_ts(end if end is not None else datetime.now(timezone.utc))

    start_py = start_ts.to_pydatetime()
    end_py = end_ts.to_pydatetime()

    closes: dict[str, pd.Series] = {}
    for sym in symbols:
        sym = sym.upper()
        cached = _load_cached(sym)

        need_fetch = True
        if cached is not None and not cached.empty:
            if cached.index.min() <= start_ts and cached.index.max() >= end_ts - pd.Timedelta(days=3):
                need_fetch = False

        if need_fetch:
            fresh = _fetch_bars(sym, start_py, end_py)
            if cached is not None and not cached.empty:
                combined = pd.concat([cached, fresh])
                combined = combined[~combined.index.duplicated(keep="last")].sort_index()
            else:
                combined = fresh
            if not combined.empty:
                _save_cached(sym, combined)
                cached = combined

        if cached is None or cached.empty:
            print(f"[data] WARN: no data for {sym}")
            continue

        window = cached.loc[
            (cached.index >= start_ts) & (cached.index <= end_ts)
        ]
        closes[sym] = window["close"]

    if not closes:
        raise RuntimeError("No price data returned for any symbol")

    df = pd.DataFrame(closes).dropna()
    return df
