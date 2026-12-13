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
    try:
        statements = [s for s in sqlglot.parse(query or "", read="sqlite") if s is not None]
    except sqlglot.errors.ParseError as e:
        raise QueryRejected(f"could not parse the SQL: {str(e).splitlines()[0]}")
    if len(statements) != 1:
        raise QueryRejected(f"exactly one statement is allowed, got {len(statements)}")
    stmt = statements[0]
    if not isinstance(stmt, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise QueryRejected(f"only SELECT queries are allowed, got {stmt.key.upper()}")
    if any(isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command, exp.Pragma))
           for node in stmt.walk()):
        raise QueryRejected("the query contains a statement that writes or changes the database")

    cte_names = {cte.alias_or_name.lower() for cte in stmt.find_all(exp.CTE)}
    tables = {t.name.lower() for t in stmt.find_all(exp.Table)} - cte_names
    blocked = sorted(tables - ALLOWED_TABLES)
    if blocked:
        raise QueryRejected(f"table not allowed: {', '.join(blocked)}. Allowed: {', '.join(sorted(ALLOWED_TABLES))}")

    if isinstance(stmt, exp.Select) and stmt.args.get("limit") is None:
        stmt = stmt.limit(limit)
    elif not isinstance(stmt, exp.Select):
        stmt = exp.select("*").from_(stmt.subquery("q")).limit(limit)
    return stmt.sql(dialect="sqlite")
