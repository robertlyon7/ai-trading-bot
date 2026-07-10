"""Get a quote for a US stock symbol.

Usage:
    .venv\\Scripts\\python.exe quote.py AAPL
    .venv\\Scripts\\python.exe quote.py SPY MSFT NVDA        # multiple

Uses IEX data (free tier). Data is 15-min delayed unless you have a paid feed.
"""

from __future__ import annotations

import argparse

from alpaca.data.requests import StockLatestQuoteRequest, StockLatestTradeRequest

from alpaca_client import market_data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("symbols", nargs="+", help="One or more tickers, e.g. AAPL SPY")
    args = ap.parse_args()

    symbols = [s.upper() for s in args.symbols]
    md = market_data()

    quotes = md.get_stock_latest_quote(StockLatestQuoteRequest(symbol_or_symbols=symbols))
    trades = md.get_stock_latest_trade(StockLatestTradeRequest(symbol_or_symbols=symbols))

    print(f"\n{'Symbol':<8} {'Bid':>10} {'Ask':>10} {'Last':>10} {'Time (UTC)':>22}")
    print("-" * 64)
    for sym in symbols:
        q = quotes.get(sym)
        t = trades.get(sym)
        bid = f"{q.bid_price:.2f}" if q else "-"
        ask = f"{q.ask_price:.2f}" if q else "-"
        last = f"{t.price:.2f}" if t else "-"
        ts = t.timestamp.strftime("%Y-%m-%d %H:%M:%S") if t else "-"
        print(f"{sym:<8} {bid:>10} {ask:>10} {last:>10} {ts:>22}")


if __name__ == "__main__":
    main()
