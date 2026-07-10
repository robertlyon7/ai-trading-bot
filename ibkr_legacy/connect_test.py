"""Smoke test: connect to IB Gateway/TWS paper account and print account summary.

Run IB Gateway (paper) first with API enabled on port 7497, then:
    .venv\Scripts\python.exe connect_test.py
"""

from ib_async import IB, util

HOST = "127.0.0.1"
PORT = 7497          # 7497 = paper Gateway, 7496 = live, 7495/4 = TWS paper/live
CLIENT_ID = 11       # any unique small int


def main() -> None:
    ib = IB()
    print(f"Connecting to {HOST}:{PORT} (clientId={CLIENT_ID})...")
    ib.connect(HOST, PORT, clientId=CLIENT_ID, timeout=10)
    print(f"Connected. Server version: {ib.client.serverVersion()}")

    accounts = ib.managedAccounts()
    print(f"Managed accounts: {accounts}")

    summary = ib.accountSummary()
    if not summary:
        print("No account summary returned.")
    else:
        print("\nAccount summary (first 10 rows):")
        for row in summary[:10]:
            print(f"  {row.tag:<25} {row.value:<20} {row.currency}")

    ib.disconnect()
    print("\nDisconnected cleanly.")


if __name__ == "__main__":
    util.logToConsole(level="WARNING")
    main()
