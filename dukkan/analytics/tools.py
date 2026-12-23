"""Lab 3c: the analytics agent's tools."""
from __future__ import annotations

import sqlite3
import time
import uuid
from pathlib import Path

from google.adk.tools import ToolContext
from google.genai import types

from dukkan import config
from dukkan.analytics.sandbox import run_chart_code
from dukkan.analytics.sql_guard import QueryRejected, check_query


def _read_only_connection() -> sqlite3.Connection:
    # mode=ro: SQLite itself refuses any write, whatever the SQL says.
    return sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)


def run_sql(query: str) -> dict:
    """Run one read-only SQL SELECT on the Dukkan store database (SQLite) and return the rows.

    Use only the tables and columns in the schema. Write SQLite syntax; dates are 'YYYY-MM-DD' text.
    A LIMIT is added if the query has none. Returns {"sql", "columns", "rows", "row_count"},
    or {"error", "sql"} if the query was rejected or failed: then fix the SQL and try again.
    """
    try:
        sql = check_query(query)
    except QueryRejected as e:
        return {"error": f"query rejected: {e}", "sql": query}

    con = _read_only_connection()
    con.row_factory = sqlite3.Row
    deadline = time.monotonic() + config.SQL_TIMEOUT_SECONDS
    con.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
    try:
        cur = con.execute(sql)
        rows = [list(r) for r in cur.fetchall()]
        columns = [d[0] for d in (cur.description or [])]
        return {"sql": sql, "columns": columns, "rows": rows, "row_count": len(rows)}
    except sqlite3.OperationalError as e:
        return {"error": str(e), "sql": sql}
    finally:
        con.close()


CHART_CODE = {
    "bar": "xs=[str(r[0]) for r in data]; ys=[r[1] for r in data]\nfig, ax = plt.subplots(figsize=(7,4)); ax.bar(xs, ys, color='#4A4D4E')\nax.spines[['top','right']].set_visible(False); plt.xticks(rotation=20, ha='right')",
    "barh": "xs=[str(r[0]) for r in data]; ys=[r[1] for r in data]\nfig, ax = plt.subplots(figsize=(7,4)); ax.barh(xs, ys, color='#4A4D4E')\nax.spines[['top','right']].set_visible(False)",
    "line": "xs=[str(r[0]) for r in data]; ys=[r[1] for r in data]\nfig, ax = plt.subplots(figsize=(7,4)); ax.plot(xs, ys, marker='o', color='#E60000')\nax.spines[['top','right']].set_visible(False); plt.xticks(rotation=20, ha='right')",
    "pie": "xs=[str(r[0]) for r in data]; ys=[r[1] for r in data]\nfig, ax = plt.subplots(figsize=(5,5)); ax.pie(ys, labels=xs, autopct='%1.0f%%')",
}


async def make_chart(data: list, kind: str, title: str, tool_context: ToolContext = None) -> dict:
    """Draw a chart from query results and save it as an image.

    data: rows of [label, value] pairs, e.g. [["NileExpress", 3.2], ["Sahm Delivery", 2.8]].
    kind: bar, barh, line or pie.
    title: a short chart title.
    Returns {"chart": path} or {"error": ...}.
    """
    if kind not in CHART_CODE:
        return {"error": f"unsupported chart kind '{kind}'. Use one of: {', '.join(CHART_CODE)}"}
    if not isinstance(data, list) or not data:
        return {"error": "data must be a non-empty list of [label, number] rows"}
    rows = []
    for row in data:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            return {"error": "each row must be [label, number]"}
        label, value = row
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return {"error": "each row value must be a number"}
        rows.append([label, float(value)])

    code = CHART_CODE[kind] + f"\nax.set_title({title!r})"
    out_path = Path(config.CHART_DIR) / f"chart-{uuid.uuid4().hex[:8]}.png"
    result = run_chart_code(code, rows, out_path)
    if not result.get("ok"):
        return {"error": result.get("error", "chart failed")}

    if tool_context is not None:
        try:
            png = out_path.read_bytes()
            await tool_context.save_artifact(
                out_path.name,
                types.Part.from_bytes(data=png, mime_type="image/png"),
            )
        except Exception:
            pass
    return {"chart": result["path"]}


def check_delivery_dates() -> dict:
    """Data-quality check: find delivered orders whose delivered_date is before shipped_date."""
    try:
        sql = check_query(
            "SELECT order_id, shipped_date, delivered_date FROM deliveries "
            "WHERE delivered_date IS NOT NULL AND shipped_date IS NOT NULL AND delivered_date < shipped_date "
            "ORDER BY order_id"
        )
    except QueryRejected as e:
        return {"error": f"query rejected: {e}"}

    con = _read_only_connection()
    con.row_factory = sqlite3.Row
    try:
        rows = [list(r) for r in con.execute(sql).fetchall()]
        return {"sql": sql, "columns": ["order_id", "shipped_date", "delivered_date"], "rows": rows, "count": len(rows)}
    except sqlite3.OperationalError as e:
        return {"error": str(e), "sql": sql}
    finally:
        con.close()
