"""Shared IBKR connection helper.

Use as a context manager so scripts don't repeat connect/disconnect boilerplate:

    from ibkr import connect

    with connect() as ib:
        print(ib.accountSummary())
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from ib_async import IB

HOST = os.environ.get("IB_HOST", "127.0.0.1")
PORT = int(os.environ.get("IB_PORT", "7497"))  # 7497 = paper gateway/TWS


@contextmanager
def connect(client_id: int = 21, timeout: int = 10) -> Iterator[IB]:
    """Connect to IB, yield the client, always disconnect on exit."""
    ib = IB()
    ib.connect(HOST, PORT, clientId=client_id, timeout=timeout)
    try:
        yield ib
    finally:
        ib.disconnect()
