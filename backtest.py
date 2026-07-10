"""Run a strategy backtest and compare against a benchmark.

Examples:
    # Passive baseline
    python backtest.py --strategy buy_hold --symbol SPY --start 2022-01-01

    # Original 20d/5d sector momentum (the one that failed)
    python backtest.py --strategy sector_momentum --start 2022-01-01

    # Slower sector rotation (6mo lookback, monthly rebal)
    python backtest.py --strategy long_sector --start 2022-01-01

    # Antonacci dual momentum
    python backtest.py --strategy dual_momentum --start 2022-01-01

    # SPY with 200-day trend filter
    python backtest.py --strategy trend_spy --start 2022-01-01
"""

from __future__ import annotations

import argparse

from backtest.data import get_prices
from backtest.simulator import run
from backtest.strategies import (
    BuyAndHold,
    DualMomentum,
    LongLookbackSectorRotation,
    SectorMomentum,
    TrendFilteredBuyHold,
)
from backtest.metrics import summary, print_summary, print_compare


DEFAULT_SECTORS = ["XLK", "XLF", "XLE", "XLV", "XLY", "XLI"]


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", default="sector_momentum",
                    choices=["sector_momentum", "long_sector", "dual_momentum",
                             "trend_spy", "buy_hold"])
    ap.add_argument("--start", default="2022-01-01")
    ap.add_argument("--end", default=None)
    ap.add_argument("--cash", type=float, default=100_000.0)
    ap.add_argument("--slippage-bps", type=float, default=5.0)

    # sector_momentum / long_sector
    ap.add_argument("--universe", nargs="+", default=DEFAULT_SECTORS)
    ap.add_argument("--lookback", type=int, default=None,
                    help="Overrides strategy default lookback in days")
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--rebal", type=int, default=5)
    ap.add_argument("--max-vol", type=float, default=None)

    # dual_momentum
    ap.add_argument("--equity-us", default="SPY")
    ap.add_argument("--equity-intl", default="EFA")
    ap.add_argument("--safe-asset", default="AGG")

    # trend_spy / buy_hold
    ap.add_argument("--symbol", default="SPY")
    ap.add_argument("--sma-days", type=int, default=200)

    ap.add_argument("--benchmark", default="SPY")
    return ap.parse_args()


def build_strategy(args) -> tuple[object, list[str]]:
    if args.strategy == "sector_momentum":
        strat = SectorMomentum(
            universe=args.universe,
            lookback_days=args.lookback or 20,
            top_k=args.top_k,
            rebal_days=args.rebal,
            max_vol=args.max_vol if args.max_vol is not None else 0.30,
        )
        return strat, args.universe

    if args.strategy == "long_sector":
        strat = LongLookbackSectorRotation(
            universe=args.universe,
            lookback_days=args.lookback or 126,
            top_k=args.top_k,
            max_vol=args.max_vol if args.max_vol is not None else 0.40,
        )
        return strat, args.universe

    if args.strategy == "dual_momentum":
        strat = DualMomentum(
            equity_us=args.equity_us,
            equity_intl=args.equity_intl,
            safe_asset=args.safe_asset,
            lookback_days=args.lookback or 252,
        )
        symbols = [args.equity_us, args.equity_intl, args.safe_asset]
        return strat, symbols

    if args.strategy == "trend_spy":
        strat = TrendFilteredBuyHold(
            symbol=args.symbol,
            sma_days=args.sma_days,
        )
        return strat, [args.symbol]

    # buy_hold
    return BuyAndHold(args.symbol), [args.symbol]


def main() -> None:
    args = parse_args()
    strat, symbols = build_strategy(args)

    prices = get_prices(symbols, args.start, args.end)
    print(f"Loaded {prices.shape[0]} days x {prices.shape[1]} symbols "
          f"({prices.index.min().date()} -> {prices.index.max().date()})")

    result = run(strat, prices, starting_cash=args.cash, slippage_bps=args.slippage_bps)
    label = args.strategy.replace("_", " ").title()
    strat_summary = summary(result["equity"], label)
    print_summary(strat_summary)

    if args.benchmark and args.benchmark.lower() != "none":
        bench_prices = get_prices([args.benchmark], args.start, args.end)
        bench_result = run(BuyAndHold(args.benchmark), bench_prices,
                           starting_cash=args.cash, slippage_bps=args.slippage_bps)
        bench_summary = summary(bench_result["equity"], f"{args.benchmark} B&H")
        print_summary(bench_summary)
        print_compare([strat_summary, bench_summary])


if __name__ == "__main__":
    main()
