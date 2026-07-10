"""Show current paper-account positions, P&L, and open orders.

Usage:
    .venv\\Scripts\\python.exe portfolio.py
"""

from __future__ import annotations

from ibkr import connect


def main() -> None:
    with connect(client_id=26) as ib:
        [account] = ib.managedAccounts()
        print(f"Account: {account}\n")

        # --- Account summary (key rows) ---
        wanted = {
            "NetLiquidation", "TotalCashValue", "BuyingPower",
            "UnrealizedPnL", "RealizedPnL", "GrossPositionValue",
        }
        rows = [r for r in ib.accountSummary() if r.tag in wanted]
        print("Summary")
        print("-" * 60)
        for r in rows:
            print(f"  {r.tag:<22} {r.value:>18} {r.currency}")

        # --- Positions ---
        positions = ib.positions()
        print(f"\nPositions ({len(positions)})")
        print("-" * 60)
        if not positions:
            print("  (none)")
        else:
            print(f"  {'Symbol':<10} {'Qty':>10} {'AvgCost':>12}")
            for p in positions:
                sym = p.contract.symbol
                print(f"  {sym:<10} {p.position:>10} {p.avgCost:>12.4f}")

        # --- Portfolio items (include market px + unrealized P&L) ---
        port = ib.portfolio()
        if port:
            print(f"\nPortfolio detail")
            print("-" * 60)
            print(f"  {'Symbol':<10} {'Qty':>8} {'MktPx':>10} "
                  f"{'MktVal':>12} {'UnrPnL':>12}")
            for p in port:
                print(f"  {p.contract.symbol:<10} {p.position:>8} "
                      f"{p.marketPrice:>10.2f} {p.marketValue:>12.2f} "
                      f"{p.unrealizedPNL:>12.2f}")

        # --- Open orders ---
        opens = ib.openTrades()
        print(f"\nOpen orders ({len(opens)})")
        print("-" * 60)
        if not opens:
            print("  (none)")
        else:
            for t in opens:
                o = t.order
                c = t.contract
                px = o.lmtPrice if o.orderType == "LMT" else "MKT"
                print(f"  #{o.orderId}  {o.action} {o.totalQuantity} "
                      f"{c.symbol}  {o.orderType} {px}  "
                      f"status={t.orderStatus.status}")


if __name__ == "__main__":
    main()
