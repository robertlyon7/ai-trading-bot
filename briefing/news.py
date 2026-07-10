"""Fetch news for the watchlist from Alpaca News API (Benzinga feed)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

from alpaca.data.historical.news import NewsClient
from alpaca.data.requests import NewsRequest

load_dotenv()


# Everything we care about: broad market, our two strategies' universe,
# and the top single names that drive market mood.
DEFAULT_WATCHLIST = [
    "SPY", "QQQ", "IWM", "DIA",             # broad
    "EFA", "AGG",                            # dual momentum sleeves
    "XLK", "XLF", "XLE", "XLV", "XLY", "XLI",  # sectors (context, not traded)
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA",  # megacaps
]


@dataclass
class NewsItem:
    created_at: datetime
    headline: str
    summary: str
    symbols: list[str]
    source: str
    url: str


def _client() -> NewsClient:
    return NewsClient(
        os.environ["ALPACA_API_KEY_ID"],
        os.environ["ALPACA_API_SECRET_KEY"],
    )


def fetch_news(
    watchlist: list[str] | None = None,
    hours: int = 24,
    per_symbol_limit: int = 10,
) -> list[NewsItem]:
    """Fetch last `hours` of news for the watchlist. Deduped by URL."""
    watchlist = watchlist or DEFAULT_WATCHLIST
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=hours)

    # Alpaca supports comma-separated symbols in one call
    req = NewsRequest(
        symbols=",".join(watchlist),
        start=start,
        end=end,
        limit=per_symbol_limit * len(watchlist),
    )
    resp = _client().get_news(req)

    raw = resp.data.get("news", [])
    seen: set[str] = set()
    items: list[NewsItem] = []
    for r in raw:
        if r.url in seen:
            continue
        seen.add(r.url)
        items.append(NewsItem(
            created_at=r.created_at,
            headline=r.headline,
            summary=r.summary or "",
            symbols=list(r.symbols) if r.symbols else [],
            source=r.source or "",
            url=r.url or "",
        ))
    items.sort(key=lambda x: x.created_at, reverse=True)
    return items
