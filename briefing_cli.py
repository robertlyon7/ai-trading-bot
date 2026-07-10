"""Daily morning briefing.

Fetches news + market state, generates a briefing (LLM if ANTHROPIC_API_KEY
set, raw otherwise), prints to console, saves to briefings/YYYY-MM-DD.md.

Usage:
    .venv\\Scripts\\python.exe briefing_cli.py
    .venv\\Scripts\\python.exe briefing_cli.py --hours 48   # wider news window
    .venv\\Scripts\\python.exe briefing_cli.py --no-save     # print only
"""

from __future__ import annotations

import argparse
from pathlib import Path

from briefing.generator import format_output, generate_briefing
from briefing.market_state import snapshot
from briefing.news import fetch_news


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=24,
                    help="News lookback window in hours (default: 24)")
    ap.add_argument("--no-save", action="store_true",
                    help="Print only, don't write briefings/YYYY-MM-DD.md")
    args = ap.parse_args()

    print("Fetching market state...")
    state = snapshot()
    print(f"Fetching last {args.hours}h of news...")
    news = fetch_news(hours=args.hours)
    print(f"Generating briefing ({len(news)} news items)...")
    body, mode = generate_briefing(state, news)

    output = format_output(state, news, body, mode)
    print("\n" + "=" * 70)
    print(output)
    print("=" * 70)

    if not args.no_save:
        out_dir = Path(__file__).resolve().parent / "briefings"
        out_dir.mkdir(exist_ok=True)
        filename = state.generated_at.strftime("%Y-%m-%d") + ".md"
        path = out_dir / filename
        path.write_text(output, encoding="utf-8")
        print(f"\nSaved: {path}")


if __name__ == "__main__":
    main()
