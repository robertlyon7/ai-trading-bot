"""Place a paper-account order on a US stock.

Usage:
    .venv\\Scripts\\python.exe order.py buy AAPL 10
    .venv\\Scripts\\python.exe order.py sell SPY 5
    .venv\\Scripts\\python.exe order.py buy AAPL 10 --limit 180.00
    .venv\\Scripts\\python.exe order.py buy AAPL 10 --yes            # skip confirm
"""

from __future__ import annotations

import argparse

from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import LimitOrderRequest, MarketOrderRequest

from alpaca_client import assert_paper, trading


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("side", choices=["buy", "sell"])
    ap.add_argument("symbol")
    ap.add_argument("quantity", type=float, help="Shares (fractional OK for market orders)")
    ap.add_argument("--limit", type=float, default=None, help="Limit price")
    ap.add_argument("--tif", default="day", choices=["day", "gtc", "ioc", "fok"])
    ap.add_argument("--yes", action="store_true", help="Skip confirmation")
    args = ap.parse_args()

    assert_paper()
    client = trading()

    symbol = args.symbol.upper()
    side = OrderSide.BUY if args.side == "buy" else OrderSide.SELL
    tif = TimeInForce(args.tif)

    acct = client.get_account()
    print(f"Account : {acct.account_number}  status={acct.status}  paper={True}")
    print(f"Cash    : ${float(acct.cash):,.2f}   Buying power: ${float(acct.buying_power):,.2f}")

    if args.limit is not None:
        req = LimitOrderRequest(
            symbol=symbol, qty=args.quantity, side=side,
            time_in_force=tif, limit_price=args.limit,
        )
        desc = f"{args.side.upper()} {args.quantity} {symbol} @ LIMIT {args.limit}"
    else:
        req = MarketOrderRequest(
            symbol=symbol, qty=args.quantity, side=side, time_in_force=tif,
        )
        desc = f"{args.side.upper()} {args.quantity} {symbol} @ MARKET"

    print(f"Order   : {desc}  TIF={args.tif}")

    if not args.yes:
        resp = input("Proceed? [y/N] ").strip().lower()
        if resp != "y":
            print("Cancelled.")
            return

    order = client.submit_order(req)
    print(f"\nSubmitted. id={order.id}  status={order.status}")
    print(f"Symbol={order.symbol}  qty={order.qty}  side={order.side}  type={order.order_type}")
    if order.filled_qty and float(order.filled_qty) > 0:
        print(f"Filled  : {order.filled_qty} @ {order.filled_avg_price}")


if __name__ == "__main__":
    main()
