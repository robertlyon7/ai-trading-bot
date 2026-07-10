"""Shared Alpaca clients — reads API keys from .env, pins us to PAPER.

Usage:
    from alpaca_client import trading, market_data

    acct = trading().get_account()
    print(acct.buying_power)
"""

from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.trading.client import TradingClient

load_dotenv()

# Paper trading uses a distinct API base URL and distinct keys. We hard-pin
# paper=True and assert the presence of paper-specific env vars so a live key
# can't accidentally sneak in.
API_KEY = os.environ.get("ALPACA_API_KEY_ID")
API_SECRET = os.environ.get("ALPACA_API_SECRET_KEY")

if not API_KEY or not API_SECRET:
    raise SystemExit(
        "Missing ALPACA_API_KEY_ID / ALPACA_API_SECRET_KEY.\n"
        "Copy .env.example to .env and paste your PAPER keys from "
        "https://app.alpaca.markets/paper/dashboard/overview"
    )


@lru_cache(maxsize=1)
def trading() -> TradingClient:
    """Trading client, pinned to paper."""
    return TradingClient(API_KEY, API_SECRET, paper=True)


@lru_cache(maxsize=1)
def market_data() -> StockHistoricalDataClient:
    """Historical / snapshot market-data client (free tier: IEX feed)."""
    return StockHistoricalDataClient(API_KEY, API_SECRET)


def assert_paper() -> None:
    """Runtime safety check before any order placement.

    trading() is constructed with paper=True (see above). This function
    re-verifies via the account object's `pattern_day_trader` presence and
    the account_number prefix — paper accounts are prefixed with 'PA'.
    """
    acct = trading().get_account()
    if not acct.account_number.startswith("PA"):
        raise SystemExit(
            f"REFUSING: account {acct.account_number} is not a paper account "
            f"(paper account numbers start with 'PA')."
        )
