# Scheduling the daily briefing (Windows Task Scheduler)

Target: run `briefing_cli.py` every weekday at **20:00 WIB** (30 minutes
before US market open at 9:30 AM ET). Output lands in `briefings/YYYY-MM-DD.md`.

## One-time setup

1. Open **Task Scheduler** (press `Win`, type "Task Scheduler", Enter).
2. Right pane → **Create Basic Task…**
3. **Name**: `IBKR-Claude Morning Briefing`
4. **Trigger**:
   - Daily
   - Start time: `20:00`  (WIB — matches 30 min before US open in summer)
   - Recur every 1 day
5. **Action**: Start a program
6. **Program/script**:
   ```
   C:\IBKR-Claude\.venv\Scripts\python.exe
   ```
7. **Add arguments**:
   ```
   briefing_cli.py
   ```
8. **Start in**:
   ```
   C:\IBKR-Claude
   ```
9. Click Finish.

## Weekdays only

After creating: right-click the task → **Properties** → **Triggers** tab →
edit the trigger → **Weekly** → check Mon–Fri only. Also under **Conditions**,
uncheck "Start the task only if the computer is on AC power" if you're on
a laptop and want it to run on battery.

## Cloudflare WARP dependency

The briefing needs to reach both Alpaca (blocked at the ISP for us) and
Anthropic. WARP must be running when the task fires.

Options:
- Leave WARP toggled on all the time (simplest).
- Or configure WARP to auto-start with Windows: WARP app → Settings →
  Preferences → "Launch on system startup" = ON.

## US Daylight Saving edge case

- US EDT (summer, March–November): open = **20:30 WIB**, so schedule for 20:00.
- US EST (winter, November–March): open = **21:30 WIB**, so schedule for 21:00.

You'll want to nudge the trigger time by an hour twice a year. Or just leave
it at 20:00 all year — the briefing being an extra hour early in winter is
harmless.

## Test the schedule without waiting

Right-click the task → **Run**. Should complete in ~30 seconds, drop a file
in `briefings/`.

## What to do with the briefing each morning

1. Open the day's file (or check console output if you're at the machine).
2. Read the strategy signals — is anything different from yesterday?
3. Read the news themes — is there a regime-shift signal (Fed emergency,
   major geopolitical event, VIX spike)?
4. If yes: consider whether to manually override. Otherwise, let the
   systematic strategies do their thing.

The briefing is context, not a signal. If you're overriding it more than a
few times a year, either the strategies are wrong or you're being too
reactive.
