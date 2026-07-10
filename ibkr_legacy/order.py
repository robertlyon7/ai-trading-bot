"""Place a paper-account order on a US stock.

Usage:
    .venv\\Scripts\\python.exe order.py buy AAPL 10                      # market buy 10 shares
    .venv\\Scripts\\python.exe order.py sell SPY 5                       # market sell 5 shares
    .venv\\Scripts\\python.exe order.py buy AAPL 10 --limit 180.00      # limit order
    .venv\\Scripts\\python.exe order.py buy AAPL 10 --yes                # skip confirmation

Refuses to run against a live account (any account starting with 'U') as a
safety net. Paper account ids start with 'D'.
"""

from __future__ import annotations

import argparse
import sys

from ib_async import LimitOrder, MarketOrder, Stock

from ibkr import connect


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("side", choices=["buy", "sell"])
    ap.add_argument("symbol")
    ap.add_argument("quantity", type=int)
    ap.add_argument("--limit", type=float, default=None,
                    help="Limit price (default: market order)")
    ap.add_argument("--tif", default="DAY",
                    help="Time in force: DAY, GTC, IOC (default: DAY)")
    ap.add_argument("--yes", action="store_true",
                    help="Skip interactive confirmation")
    args = ap.parse_args()

    symbol = args.symbol.upper()
    action = args.side.upper()

    with connect(client_id=25) as ib:
        [account] = ib.managedAccounts()
        if not account.startswith("D"):
            print(f"REFUSING: account {account} is not a paper account "
                  f"(paper ids start with 'D').")
            sys.exit(2)

        ib.reqMarketDataType(3)
        [contract] = ib.qualifyContracts(Stock(symbol, "SMART", "USD"))

        if args.limit is not None:
            order = LimitOrder(action, args.quantity, args.limit, tif=args.tif)
            desc = f"{action} {args.quantity} {symbol} @ LIMIT {args.limit}"
        else:
            order = MarketOrder(action, args.quantity, tif=args.tif)
            desc = f"{action} {args.quantity} {symbol} @ MARKET"

        print(f"Account : {account}  (paper)")
        print(f"Order   : {desc}  TIF={args.tif}")

        if not args.yes:
            resp = input("Proceed? [y/N] ").strip().lower()
            if resp != "y":
                print("Cancelled.")
                return

        trade = ib.placeOrder(contract, order)
        print(f"\nSubmitted. orderId={trade.order.orderId}  status={trade.orderStatus.status}")

        # Poll a few seconds to catch immediate fills / rejections
        for _ in range(20):
            ib.sleep(0.5)
            status = trade.orderStatus.status
            if status in {"Filled", "Cancelled", "ApiCancelled", "Inactive"}:
                break

        print(f"\nFinal status : {trade.orderStatus.status}")
        print(f"Filled qty   : {trade.orderStatus.filled}")
        print(f"Avg fill px  : {trade.orderStatus.avgFillPrice}")
        if trade.log:
            print("\nLog:")
            for entry in trade.log:
                print(f"  {entry.time:%H:%M:%S}  {entry.status}  {entry.message}")


if __name__ == "__main__":
    main()
