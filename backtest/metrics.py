"""Performance metrics — pure functions on an equity-curve Series.

Convention: `equity` is a pd.Series indexed by date, values are portfolio
value in dollars. All returns are simple (arithmetic) unless noted.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


TRADING_DAYS_PER_YEAR = 252


def daily_returns(equity: pd.Series) -> pd.Series:
    return equity.pct_change().dropna()


def total_return(equity: pd.Series) -> float:
    """Total return as a decimal, e.g. 0.35 = +35%."""
    return equity.iloc[-1] / equity.iloc[0] - 1


def cagr(equity: pd.Series) -> float:
    """Compound annual growth rate. Assumes calendar dates on the index."""
    n_days = (equity.index[-1] - equity.index[0]).days
    if n_days <= 0:
        return 0.0
    years = n_days / 365.25
    return (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1


def annualized_vol(equity: pd.Series) -> float:
    rets = daily_returns(equity)
    return rets.std() * np.sqrt(TRADING_DAYS_PER_YEAR)


def sharpe(equity: pd.Series, risk_free: float = 0.0) -> float:
    """Annualized Sharpe (excess return / vol). risk_free is annualized decimal."""
    rets = daily_returns(equity)
    if rets.std() == 0:
        return 0.0
    daily_rf = (1 + risk_free) ** (1 / TRADING_DAYS_PER_YEAR) - 1
    excess = rets - daily_rf
    return excess.mean() / rets.std() * np.sqrt(TRADING_DAYS_PER_YEAR)


def max_drawdown(equity: pd.Series) -> float:
    """Worst peak-to-trough drop as a negative decimal, e.g. -0.20 = -20%."""
    running_max = equity.cummax()
    dd = equity / running_max - 1
    return dd.min()


def hit_rate(equity: pd.Series) -> float:
    """Fraction of daily returns that are positive."""
    rets = daily_returns(equity)
    if len(rets) == 0:
        return 0.0
    return (rets > 0).mean()


def summary(equity: pd.Series, label: str = "Strategy") -> dict:
    return {
        "label":        label,
        "start":        equity.index[0].date().isoformat(),
        "end":          equity.index[-1].date().isoformat(),
        "days":         (equity.index[-1] - equity.index[0]).days,
        "total_return": total_return(equity),
        "cagr":         cagr(equity),
        "ann_vol":      annualized_vol(equity),
        "sharpe":       sharpe(equity),
        "max_dd":       max_drawdown(equity),
        "hit_rate":     hit_rate(equity),
        "final_equity": equity.iloc[-1],
    }


def print_summary(s: dict) -> None:
    print(f"\n=== {s['label']} ===")
    print(f"  Period       : {s['start']} -> {s['end']}  ({s['days']}d)")
    print(f"  Total return : {s['total_return']:+.2%}")
    print(f"  CAGR         : {s['cagr']:+.2%}")
    print(f"  Ann vol      : {s['ann_vol']:.2%}")
    print(f"  Sharpe       : {s['sharpe']:.2f}")
    print(f"  Max drawdown : {s['max_dd']:.2%}")
    print(f"  Hit rate     : {s['hit_rate']:.2%}")
    print(f"  Final equity : ${s['final_equity']:,.2f}")


def print_compare(rows: list[dict]) -> None:
    """Side-by-side comparison of multiple summaries."""
    keys = ["total_return", "cagr", "ann_vol", "sharpe", "max_dd", "hit_rate", "final_equity"]
    labels = ["TotalRet", "CAGR", "AnnVol", "Sharpe", "MaxDD", "HitRate", "FinalEq"]
    header = f"{'Metric':<10} " + " ".join(f"{r['label']:>14}" for r in rows)
    print("\n" + header)
    print("-" * len(header))
    for key, name in zip(keys, labels):
        row = f"{name:<10} "
        for r in rows:
            v = r[key]
            if key == "final_equity":
                row += f"{'$'+format(v, ',.0f'):>14}"
            elif key in ("sharpe",):
                row += f"{v:>14.2f}"
            else:
                row += f"{v:>13.2%} "
        print(row)
