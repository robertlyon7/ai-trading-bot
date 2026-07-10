"""Fetch historical OHLCV bars for a US stock symbol.

Usage:
    .venv\\Scripts\\python.exe history.py AAPL
    .venv\\Scripts\\python.exe history.py SPY --duration "30 D" --bar "1 hour"
    .venv\\Scripts\\python.exe history.py QQQ --duration "5 D" --bar "5 mins" --csv qqq.csv

Duration units : S (seconds), D (days), W (weeks), M (months), Y (years)
Bar sizes      : "1 sec", "5 secs", "1 min", "5 mins", "15 mins", "1 hour", "1 day", ...
"""

from __future__ import annotations

import argparse
import csv

from ib_async import Stock

from ibkr import connect


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("symbol")
    ap.add_argument("--duration", default="30 D",
                    help='Lookback window, e.g. "30 D", "1 Y" (default: 30 D)')
    ap.add_argument("--bar", default="1 day",
                    help='Bar size, e.g. "1 day", "1 hour", "5 mins" (default: 1 day)')
    ap.add_argument("--what", default="TRADES",
                    help="TRADES | MIDPOINT | BID | ASK | BID_ASK (default: TRADES)")
    ap.add_argument("--rth", action="store_true",
                    help="Regular trading hours only")
    ap.add_argument("--csv", help="Optional path to write bars as CSV")
    args = ap.parse_args()

    symbol = args.symbol.upper()

    with connect(client_id=24) as ib:
        ib.reqMarketDataType(3)  # delayed OK for historical too
        [contract] = ib.qualifyContracts(Stock(symbol, "SMART", "USD"))

        bars = ib.reqHistoricalData(
            contract,
            endDateTime="",           # empty => now
            durationStr=args.duration,
            barSizeSetting=args.bar,
            whatToShow=args.what,
            useRTH=args.rth,
            formatDate=1,
        )

        if not bars:
            print("No bars returned. Try a different duration/bar combo.")
            return

        print(f"\n{symbol}  {args.bar}  x {len(bars)} bars  ({args.duration})\n")
        for b in bars[-10:]:
            print(f"  {b.date}  O={b.open:<8} H={b.high:<8} "
                  f"L={b.low:<8} C={b.close:<8} V={b.volume}")

        if args.csv:
            with open(args.csv, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["date", "open", "high", "low", "close", "volume"])
                for b in bars:
                    w.writerow([b.date, b.open, b.high, b.low, b.close, b.volume])
            print(f"\nWrote {len(bars)} rows to {args.csv}")


if __name__ == "__main__":
    main()
