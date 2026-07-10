"""Show current paper-account positions, P&L, and open orders.

Usage:
    .venv\\Scripts\\python.exe portfolio.py
"""

from __future__ import annotations

from alpaca.trading.enums import QueryOrderStatus
from alpaca.trading.requests import GetOrdersRequest

from alpaca_client import trading


def main() -> None:
    client = trading()

    # --- Account summary ---
    a = client.get_account()
    print(f"Account: {a.account_number}   status={a.status}   paper=True\n")
    print("Summary")
    print("-" * 60)
    rows = [
        ("Equity",           f"${float(a.equity):,.2f}"),
        ("Cash",             f"${float(a.cash):,.2f}"),
        ("Buying power",     f"${float(a.buying_power):,.2f}"),
        ("Long market val",  f"${float(a.long_market_value):,.2f}"),
        ("Short market val", f"${float(a.short_market_value):,.2f}"),
        ("Last equity",      f"${float(a.last_equity):,.2f}"),
        ("Day P&L",          f"${float(a.equity) - float(a.last_equity):,.2f}"),
    ]
    for k, v in rows:
        print(f"  {k:<22} {v:>18}")

    # --- Positions ---
    positions = client.get_all_positions()
    print(f"\nPositions ({len(positions)})")
    print("-" * 72)
    if not positions:
        print("  (none)")
    else:
        print(f"  {'Symbol':<8} {'Qty':>10} {'AvgEntry':>12} "
              f"{'MktPx':>10} {'MktVal':>12} {'UnrPnL':>12}")
        for p in positions:
            print(f"  {p.symbol:<8} {float(p.qty):>10.2f} "
                  f"{float(p.avg_entry_price):>12.2f} "
                  f"{float(p.current_price):>10.2f} "
                  f"{float(p.market_value):>12.2f} "
                  f"{float(p.unrealized_pl):>12.2f}")

    # --- Open orders ---
    opens = client.get_orders(GetOrdersRequest(status=QueryOrderStatus.OPEN))
    print(f"\nOpen orders ({len(opens)})")
    print("-" * 72)
    if not opens:
        print("  (none)")
    else:
        for o in opens:
            px = o.limit_price or "MKT"
            print(f"  {str(o.id)[:8]}  {o.side} {o.qty} {o.symbol}  "
                  f"{o.order_type} {px}  status={o.status}")


if __name__ == "__main__":
    main()
