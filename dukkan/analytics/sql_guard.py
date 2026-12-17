"""Lab 3c: decide whether a query may run. Parse it; never string-match.

A query passes only if it is:
- exactly one statement (no "SELECT ...; DROP ..."),
- a SELECT (optionally with WITH ... or UNION of SELECTs), nothing that writes or changes settings,
- reading only the allowed tables.
A LIMIT is added when the query has none. The read-only connection and the
timeout in tools.py are the second line of defence if this check ever misses something.
"""
from __future__ import annotations

import sqlglot
from sqlglot import exp

from dukkan import config

ALLOWED_TABLES = {"orders", "order_items", "products", "deliveries", "returns"}


class QueryRejected(ValueError):
    pass


def check_query(query: str, limit: int | None = None) -> str:
    """Return the SQL that will run (with a LIMIT), or raise QueryRejected with a reason."""
    limit = limit or config.SQL_ROW_LIMIT

    # 1. parse (a parse error -> QueryRejected)
    try:
        statements = sqlglot.parse(query, read="sqlite")
    except sqlglot.errors.SqlglotError as e:
        raise QueryRejected(f"could not parse the query: {e}")

    # 2. exactly one statement
    if len(statements) != 1 or statements[0] is None:
        raise QueryRejected("exactly one statement is allowed")
    stmt = statements[0]

    # 3. SELECT (or UNION) only, and nothing that writes inside it
    if not isinstance(stmt, (exp.Select, exp.Union)):
        raise QueryRejected("only SELECT queries are allowed")
    bad = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create,
           exp.Alter, exp.Command, exp.Pragma)
    if stmt.find(*bad):
        raise QueryRejected("the query contains a statement that writes or changes settings")

    # 4. tables: only the allow-list, minus the names of the query's own CTEs
    ctes = {c.alias.lower() for c in stmt.find_all(exp.CTE)}
    if ctes & (ALLOWED_TABLES | {"customers"}):
        raise QueryRejected("a WITH name may not be the same as a real table name")
    tables = {t.name.lower() for t in stmt.find_all(exp.Table)} - ctes
    if tables - ALLOWED_TABLES:
        raise QueryRejected(f"not allowed: {', '.join(sorted(tables - ALLOWED_TABLES))}")

    # 5. add a LIMIT if there is none
    if not stmt.args.get("limit"):
        stmt = stmt.limit(limit)

    # 6. return the SQL that will run
    return stmt.sql(dialect="sqlite")