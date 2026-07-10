"""Fetch historical OHLCV bars for a US stock symbol.

Usage:
    .venv\\Scripts\\python.exe history.py AAPL
    .venv\\Scripts\\python.exe history.py SPY --days 30 --bar day
    .venv\\Scripts\\python.exe history.py QQQ --days 5 --bar 5min --csv qqq.csv

Bar sizes: 1min, 5min, 15min, 30min, 1hour, day, week
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone

from alpaca.data.enums import DataFeed
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from alpaca_client import market_data


BAR_MAP = {
    "1min":  TimeFrame(1, TimeFrameUnit.Minute),
    "5min":  TimeFrame(5, TimeFrameUnit.Minute),
    "15min": TimeFrame(15, TimeFrameUnit.Minute),
    "30min": TimeFrame(30, TimeFrameUnit.Minute),
    "1hour": TimeFrame(1, TimeFrameUnit.Hour),
    "day":   TimeFrame(1, TimeFrameUnit.Day),
    "week":  TimeFrame(1, TimeFrameUnit.Week),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("symbol")
    ap.add_argument("--days", type=int, default=30, help="Lookback in days (default: 30)")
    ap.add_argument("--bar", choices=list(BAR_MAP), default="day",
                    help="Bar size (default: day)")
    ap.add_argument("--csv", help="Optional path to write bars as CSV")
    args = ap.parse_args()

    symbol = args.symbol.upper()
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=args.days)

    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=BAR_MAP[args.bar],
        start=start,
        end=end,
        feed=DataFeed.IEX,   # free tier; SIP requires a paid subscription
    )
    resp = market_data().get_stock_bars(req)
    bars = resp.data.get(symbol, [])

    if not bars:
        print("No bars returned. Try a longer --days window or different --bar.")
        return

    print(f"\n{symbol}  {args.bar}  x {len(bars)} bars  (last {args.days}d)\n")
    for b in bars[-10:]:
        print(f"  {b.timestamp:%Y-%m-%d %H:%M}  "
              f"O={b.open:<8} H={b.high:<8} L={b.low:<8} C={b.close:<8} V={b.volume}")

    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["timestamp", "open", "high", "low", "close", "volume"])
            for b in bars:
                w.writerow([b.timestamp, b.open, b.high, b.low, b.close, b.volume])
        print(f"\nWrote {len(bars)} rows to {args.csv}")


if __name__ == "__main__":
    main()
