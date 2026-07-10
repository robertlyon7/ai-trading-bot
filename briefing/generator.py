"""Turn raw news + market state into a briefing.

Two modes:
- LLM mode: uses Claude to synthesize a morning briefing. Costs pennies per day.
- Raw mode: pretty-formats the inputs. Free. Fallback when no ANTHROPIC_API_KEY.

Design note: the briefing NEVER emits buy/sell suggestions. Its job is to
help Bobby understand the context, not to override the systematic strategies.
"""

from __future__ import annotations

import os
from datetime import datetime

from briefing.market_state import MarketState
from briefing.news import NewsItem


CLAUDE_MODEL = "claude-haiku-4-5-20251001"  # cheap, plenty smart for this
MAX_NEWS_ITEMS = 40  # cap sent to LLM to control cost


BRIEFING_SYSTEM_PROMPT = """You are a concise morning briefing generator for a
paper-trading learner. Your ONLY job is to give context — never trading advice,
never buy/sell recommendations. Facts and observations only.

The user runs two systematic strategies (Dual Momentum and Trend-Filtered SPY)
that trade based on rules. Your briefing is educational context; the strategies
decide what to trade, not you.

Structure your briefing exactly like this:

## Overnight & pre-market
2-3 sentence readout of key overnight moves and macro drivers.

## Top themes
3-5 short bullets naming the most consequential news themes from the past 24h.
Each bullet: one sentence, no fluff.

## Watchlist highlights
Any single-stock news worth knowing for names on our watchlist. Skip if nothing
material. Max 3 bullets.

## Calendar & regime notes
Anything scheduled for today (earnings, econ data, Fed) that could move markets.
Note any regime-shift signals (VIX spikes, yield curve moves) that might matter
for our strategies' assumptions.

Be brutally concise. If a section has nothing worth saying, write "Nothing
notable." Do NOT invent facts. Do NOT recommend trades."""


def _format_news_for_prompt(items: list[NewsItem]) -> str:
    lines = []
    for it in items[:MAX_NEWS_ITEMS]:
        ts = it.created_at.strftime("%m-%d %H:%M")
        syms = ",".join(it.symbols[:5])
        lines.append(f"[{ts}] ({syms}) {it.headline}")
        if it.summary and len(it.summary) < 300:
            lines.append(f"   {it.summary.strip()}")
    return "\n".join(lines)


def _format_market_state_for_prompt(s: MarketState) -> str:
    lines = ["## Broad indexes", ""]
    for m in s.broad_moves:
        sma = f", vs200SMA {m.vs_sma200_pct:+.2%}" if m.vs_sma200_pct is not None else ""
        lines.append(f"- {m.symbol}: ${m.last:.2f} ({m.change_pct:+.2%}){sma}")
    lines += ["", "## Sector ETFs", ""]
    for m in s.sector_moves:
        lines.append(f"- {m.symbol}: ${m.last:.2f} ({m.change_pct:+.2%})")
    lines += ["", "## Strategy signals (systematic — do not override in briefing)", ""]
    for sig in s.signals:
        holds = ", ".join(f"{k}={v:.0%}" for k, v in sig.holds.items()) or "CASH"
        lines.append(f"- {sig.name}: holds {holds}")
        lines.append(f"  reason: {sig.detail}")
    lines += ["", "## Current portfolio", ""]
    lines.append(f"- Equity ${s.account_equity:,.2f}, Cash ${s.account_cash:,.2f}")
    if s.positions:
        for p in s.positions:
            lines.append(f"- {p.symbol} x{p.qty:g} @ ${p.avg_entry:.2f}  "
                         f"unr P&L ${p.unrealized_pnl:+.2f} ({p.unrealized_pnl_pct:+.2%})")
    else:
        lines.append("- No open positions")
    return "\n".join(lines)


def _llm_briefing(state: MarketState, news: list[NewsItem]) -> str:
    from anthropic import Anthropic
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    user_content = (
        f"# Market state\n\n{_format_market_state_for_prompt(state)}\n\n"
        f"# Last 24h news ({len(news)} items, top {min(MAX_NEWS_ITEMS, len(news))} shown)\n\n"
        f"{_format_news_for_prompt(news)}"
    )

    resp = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1200,
        system=BRIEFING_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
    )
    return resp.content[0].text.strip()


def _raw_briefing(state: MarketState, news: list[NewsItem]) -> str:
    """No-LLM fallback: pretty-print inputs verbatim."""
    lines = [
        "# Raw briefing (no LLM summary — set ANTHROPIC_API_KEY for smart mode)",
        "",
        _format_market_state_for_prompt(state),
        "",
        "## Top news (last 24h)",
        "",
    ]
    for it in news[:20]:
        ts = it.created_at.strftime("%m-%d %H:%M")
        lines.append(f"- [{ts}] ({','.join(it.symbols[:3])}) {it.headline}")
    return "\n".join(lines)


def generate_briefing(state: MarketState, news: list[NewsItem]) -> tuple[str, str]:
    """Returns (briefing_text, mode) where mode is 'llm' or 'raw'."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return _llm_briefing(state, news), "llm"
        except Exception as e:
            print(f"[briefing] LLM call failed ({e}), falling back to raw dump")
    return _raw_briefing(state, news), "raw"


def format_output(state: MarketState, news: list[NewsItem], body: str, mode: str) -> str:
    header = [
        f"# Morning Briefing — {state.generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
        f"Mode: {mode}   |   News items in window: {len(news)}",
        "",
        "---",
        "",
    ]
    return "\n".join(header) + body + "\n"
