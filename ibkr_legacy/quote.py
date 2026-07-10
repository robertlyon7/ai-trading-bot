"""Get a quote for a US stock symbol.

Usage:
    .venv\\Scripts\\python.exe quote.py AAPL
    .venv\\Scripts\\python.exe quote.py SPY --stream 10   # stream ticks for 10s

Uses delayed data (type 3) so you don't need a live-data subscription.
"""

from __future__ import annotations

import argparse
import time

from ib_async import Stock

from ibkr import connect


def qualify_stock(ib, symbol: str) -> Stock:
    contract = Stock(symbol, "SMART", "USD")
    [details] = ib.qualifyContracts(contract)
    return details


def _has_price(t) -> bool:
    import math
    for v in (t.last, t.close, t.bid, t.ask, t.marketPrice()):
        if v is not None and not (isinstance(v, float) and math.isnan(v)):
            return True
    return False


def snapshot(symbol: str) -> None:
    with connect(client_id=22) as ib:
        ib.reqMarketDataType(3)  # 1=live, 2=frozen, 3=delayed, 4=delayed-frozen
        contract = qualify_stock(ib, symbol)
        ticker = ib.reqMktData(contract, "", snapshot=False, regulatorySnapshot=False)

        # Delayed ticks can take 10-20s to first appear.
        for _ in range(100):
            ib.sleep(0.2)
            if _has_price(ticker):
                break

        print(f"\n{symbol}  ({contract.primaryExchange or contract.exchange})")
        print(f"  bid       : {ticker.bid}")
        print(f"  ask       : {ticker.ask}")
        print(f"  last      : {ticker.last}")
        print(f"  close     : {ticker.close}")
        print(f"  market px : {ticker.marketPrice()}")
        print(f"  volume    : {ticker.volume}")

        if not _has_price(ticker):
            print(
                "\nNo prices arrived. Likely causes:\n"
                "  1) Paper account isn't sharing market data with your live account.\n"
                "     Fix: log into https://www.interactivebrokers.com/portal\n"
                "     -> Settings -> Account Settings -> Paper Trading Account\n"
                "     -> 'Share market data subscriptions with paper account' = Yes.\n"
                "  2) Market is closed AND no delayed snapshot is cached.\n"
                "     Try running history.py instead for OHLCV bars.\n"
            )

        ib.cancelMktData(contract)


def stream(symbol: str, seconds: int) -> None:
    with connect(client_id=23) as ib:
        ib.reqMarketDataType(3)
        contract = qualify_stock(ib, symbol)
        ticker = ib.reqMktData(contract, "", snapshot=False, regulatorySnapshot=False)

        print(f"Streaming {symbol} for {seconds}s... (Ctrl+C to stop)\n")
        deadline = time.time() + seconds
        last_seen = None
        while time.time() < deadline:
            ib.sleep(0.5)
            price = ticker.marketPrice()
            if price and price != last_seen:
                print(f"  {time.strftime('%H:%M:%S')}  {symbol}  {price:.2f}  "
                      f"bid={ticker.bid} ask={ticker.ask} vol={ticker.volume}")
                last_seen = price

        ib.cancelMktData(contract)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("symbol", help="Ticker symbol, e.g. AAPL")
    ap.add_argument("--stream", type=int, default=0,
                    help="Stream ticks for N seconds (default: single snapshot)")
    args = ap.parse_args()

    if args.stream > 0:
        stream(args.symbol.upper(), args.stream)
    else:
        snapshot(args.symbol.upper())


if __name__ == "__main__":
    main()
