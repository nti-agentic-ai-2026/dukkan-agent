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


def _cte_names(statement: exp.Expression) -> set[str]:
    names: set[str] = set()
    for cte in statement.find_all(exp.CTE):
        alias = cte.alias
        if alias:
            names.add(alias.lower())
    return names


def check_query(query: str, limit: int | None = None) -> str:
    """Return the SQL that will run (with a LIMIT), or raise QueryRejected with a reason."""
    limit = limit or config.SQL_ROW_LIMIT
    try:
        statements = sqlglot.parse(query, read="sqlite")
    except sqlglot.errors.ParseError as e:
        raise QueryRejected(f"could not parse SQL: {e}") from e

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise QueryRejected("exactly one statement is allowed")

    stmt = statements[0]
    forbidden = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command, exp.Pragma)
    if any(stmt.find(t) is not None for t in forbidden):
        raise QueryRejected("only SELECT queries are allowed")

    if isinstance(stmt, exp.Union):
        if any(not isinstance(part, exp.Select) for part in (stmt.left, stmt.right)):
            raise QueryRejected("only SELECT queries are allowed")
    elif not isinstance(stmt, exp.Select):
        raise QueryRejected("only SELECT queries are allowed")

    ctes = _cte_names(stmt)
    tables = {t.name.lower() for t in stmt.find_all(exp.Table) if t.name}
    bad = sorted(tables - ctes - ALLOWED_TABLES)
    if bad:
        raise QueryRejected(f"table not allowed: {', '.join(bad)}")

    has_limit = stmt.find(exp.Limit) is not None
    if not has_limit:
        stmt = stmt.limit(limit)
    return stmt.sql(dialect="sqlite")
