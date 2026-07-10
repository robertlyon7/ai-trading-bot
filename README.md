# AI Trading Bot with Alpaca API

A systematic paper-trading system for US equities, built as a learning project.

Runs against a free Alpaca paper account, uses the free IEX data feed. Zero real money
at risk.

## What's inside

The project has three layers, each usable on its own:

### 1. Live trading toolkit

Command-line scripts for interacting with a paper account:

| Script | Purpose |
|---|---|
| `quote.py` | Latest bid/ask/trade for one or more symbols |
| `history.py` | Historical OHLCV bars, optional CSV export |
| `order.py` | Market or limit orders (paper-account guard hard-refuses non-`PA` accounts) |
| `portfolio.py` | Positions, cash, day P&L, open orders |

The `PA`-prefix guard means the same script can't accidentally trade a live
account even if a live key is pasted into `.env` by mistake.

### 2. Backtest engine

A small pandas-based backtester (`backtest/` package + `backtest.py` CLI)
with:

- Parquet-cached historical bar data (`backtest/data.py`)
- Metrics module — total return, CAGR, Sharpe, max drawdown, hit rate
  (`backtest/metrics.py`)
- Portfolio simulator with configurable slippage, driven by any strategy
  implementing a two-method interface (`backtest/simulator.py`)
- Strategy library including buy-and-hold, dual momentum, trend-filtered SPY,
  and sector rotation variants (`backtest/strategies.py`)
- Automatic SPY buy-and-hold benchmark comparison for every run

**Ruling principle: no strategy goes live until it beats SPY buy-and-hold on
both total return and Sharpe over the test window.** This rule caught the
first attempted strategy — sector momentum with a short lookback — which
would have underperformed SPY by 40+ percentage points over 2.5 years.

Example backtest run:

```
python backtest.py --strategy dual_momentum --start 2022-01-01
```

Sample output (2022-01 → 2026-07):

| Metric | Dual Momentum | SPY B&H |
|---|---|---|
| Total return | +67.05% | +56.52% |
| CAGR | +12.07% | +10.46% |
| Sharpe | 0.93 | 0.66 |
| Max drawdown | −18.98% | −25.38% |

### 3. Daily news briefing

`briefing_cli.py` produces a morning market briefing by:

1. Fetching the last 24 hours of financial news via Alpaca's Benzinga integration
2. Snapshotting current index moves, sector performance, and each strategy's
   current signal
3. Optionally summarizing everything through the Claude API into a structured
   briefing (overnight moves, top themes, watchlist highlights, calendar)
4. Falling back to a raw-formatted dump if no `ANTHROPIC_API_KEY` is set

**Design constraint: the briefing is explicitly forbidden from recommending
trades.** A system prompt keeps the LLM output in the "context" bucket, and
the strategy signals are labelled `do not override in briefing`. This keeps
the systematic strategies mechanical — news informs the human, not the bot.

The briefing writes to `briefings/YYYY-MM-DD.md` for later review, and can
be scheduled via Windows Task Scheduler (see
[`briefings/HOW_TO_SCHEDULE.md`](briefings/HOW_TO_SCHEDULE.md)).

## Quickstart

**Requires**: Python 3.11+, a free Alpaca account, and — depending on your
network — [Cloudflare WARP](https://1.1.1.1/) if your ISP blocks
`paper-api.alpaca.markets`.

```powershell
# 1. Clone and enter
git clone https://github.com/<you>/ai-trading-bot.git
cd ai-trading-bot

# 2. Set up venv and install deps
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Configure API keys
copy .env.example .env
# Edit .env: paste your Alpaca paper keys (get from
# https://app.alpaca.markets/paper/dashboard/overview)
# Optional: paste an Anthropic API key for LLM briefings

# 4. Smoke test — should print account summary
.venv\Scripts\python.exe portfolio.py
```

Then explore:

```powershell
# See a live quote
.venv\Scripts\python.exe quote.py SPY AAPL NVDA

# Backtest a strategy vs SPY
.venv\Scripts\python.exe backtest.py --strategy dual_momentum --start 2022-01-01

# Generate today's briefing
.venv\Scripts\python.exe briefing_cli.py

# Place a paper trade
.venv\Scripts\python.exe order.py buy SPY 10
```

## Structure

```
alpaca_client.py           Shared clients (trading + market data), reads .env
order.py, portfolio.py, quote.py, history.py    Live toolkit scripts

backtest/                  Backtest engine (package)
├── data.py                Historical bars with parquet cache
├── metrics.py             Sharpe, drawdown, CAGR, hit rate
├── simulator.py           Portfolio simulator with slippage
└── strategies.py          Strategy implementations
backtest.py                CLI runner

briefing/                  Morning briefing (package)
├── news.py                Alpaca News (Benzinga) fetcher
├── market_state.py        Index/sector moves + strategy signals + positions
└── generator.py           LLM briefing generator + raw fallback
briefing_cli.py            CLI runner
briefings/                 Saved daily briefings (YYYY-MM-DD.md)

cache/                     Local parquet bar cache (gitignored)
ibkr_legacy/               Archived first attempt on Interactive Brokers
```

## Design principles

A few decisions that shaped the codebase:

- **Backtest before deploying.** Nothing goes live without a backtest that
  beats SPY on both return and Sharpe. This is enforced by convention, not
  code — but the tooling makes it fast to check.
- **Strategies are systematic, not discretionary.** The daily briefing feeds
  the human, not the bot. Overriding a strategy on gut or news defeats the
  entire point of having tested rules.
- **Fail loudly on the wrong account.** A hardcoded `PA`-prefix check in
  every order script refuses non-paper accounts before submission — a last
  line of defense against a mis-pasted key.
- **Cache when the data doesn't change.** Historical bars are cached per
  symbol as parquet so repeated backtests don't hit the API.
- **Local storage over cloud state.** Briefings, cached bars, and env vars
  all live on disk; no external state to sync.

## Currently deployed strategies

Two strategies passed the backtest gate and are running live on paper (50/50
capital split):

- **Dual Momentum** — Antonacci-style. Every month, rotate between SPY, EFA,
  and AGG based on 12-month trailing return, subject to an absolute momentum
  filter (skip equities entirely if SPY's 12-month return is negative).
- **Trend-Filtered SPY** — Hold SPY when it trades above its 200-day SMA,
  otherwise sit in cash.

Both beat SPY on Sharpe over 2022–2026, with Dual Momentum also beating on
total return and Trend-Filtered SPY beating on max drawdown.

## Requirements

- Python 3.11+
- Alpaca paper account (free, no funding required)
- ~10 MB disk for parquet cache
- Cloudflare WARP if your ISP blocks Alpaca's API domain
- Optional: Anthropic API key for LLM briefings (~$0.01/day)

## Not included

Deliberately kept out of scope:

- Live money trading (paper only, by design)
- Options, futures, or crypto
- Real-time streaming quotes (uses snapshot + historical only)
- Web UI (command-line by design; use Alpaca's dashboard for the pretty view)
- Automatic rebalance execution (rebalance decisions are surfaced by the
  briefing / backtest CLI; the human executes the trade)

## Acknowledgements

- [alpaca-py](https://github.com/alpacahq/alpaca-py) for a clean broker SDK
- Gary Antonacci's *Dual Momentum Investing* for the DM implementation basis
- Free-tier IEX data via Alpaca made the backtest possible without a market
  data subscription

## Disclaimer

Paper trading only. Nothing in this repository is financial advice.
Backtest results are historical simulations and do not guarantee future
performance. Strategies that outperformed in a specific window may
underperform in different market regimes.
