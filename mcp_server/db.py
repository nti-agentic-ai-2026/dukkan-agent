"""The MCP server's two database connections, with the narrowest rights each job needs.

read_orders():     the store database, opened read-only by SQLite itself (mode=ro).
                   Nothing the server does can change orders, customers or deliveries.
write_requests():  a separate small database (data/requests.db) that holds only
                   return requests waiting for staff approval. The server can add
                   rows there; it can't approve them.
"""
from __future__ import annotations

import sqlite3

from dukkan import config

REQUESTS_SCHEMA = """CREATE TABLE IF NOT EXISTS return_requests (
    request_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status = 'pending_approval'),
    created_at TEXT NOT NULL
)"""


def read_orders() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def write_requests() -> sqlite3.Connection:
    config.REQUESTS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.REQUESTS_DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute(REQUESTS_SCHEMA)
    return con
