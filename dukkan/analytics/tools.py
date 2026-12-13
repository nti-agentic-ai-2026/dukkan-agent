"""Lab 3c: the analytics agent's tools."""
from __future__ import annotations

import sqlite3
import time
import uuid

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
    deadline = time.monotonic() + config.SQL_TIMEOUT_SECONDS
    # Called every 10,000 SQLite steps; a non-zero return aborts the query.
    con.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
    try:
        cur = con.execute(sql)
        columns = [d[0] for d in cur.description or []]
        rows = [list(r) for r in cur.fetchall()]
    except sqlite3.OperationalError as e:
        msg = "query took longer than the time limit" if "interrupted" in str(e) else str(e)
        return {"error": msg, "sql": sql}
    finally:
        con.close()
    return {"sql": sql, "columns": columns, "rows": rows, "row_count": len(rows)}


CHART_CODE = {
    "bar": "xs=[str(r[0]) for r in data]; ys=[r[1] for r in data]\nfig, ax = plt.subplots(figsize=(7,4)); ax.bar(xs, ys, color='#4A4D4E')\nax.spines[['top','right']].set_visible(False); plt.xticks(rotation=20, ha='right')",
    "barh": "xs=[str(r[0]) for r in data]; ys=[r[1] for r in data]\nfig, ax = plt.subplots(figsize=(7,4)); ax.barh(xs, ys, color='#4A4D4E')\nax.spines[['top','right']].set_visible(False)",
    "line": "xs=[str(r[0]) for r in data]; ys=[r[1] for r in data]\nfig, ax = plt.subplots(figsize=(7,4)); ax.plot(xs, ys, marker='o', color='#E60000')\nax.spines[['top','right']].set_visible(False); plt.xticks(rotation=20, ha='right')",
    "pie": "xs=[str(r[0]) for r in data]; ys=[r[1] for r in data]\nfig, ax = plt.subplots(figsize=(5,5)); ax.pie(ys, labels=xs, autopct='%1.0f%%')",
}


async def make_chart(data: list, kind: str, title: str, tool_context: ToolContext = None) -> dict:
    """Draw a chart from query results and save it as an image.

    data: rows of [label, value] pairs, e.g. [["NileExpress", 3.2], ["Sahm Delivery", 2.8]]
          (use the label column and one number column from run_sql's rows).
    kind: bar, barh, line or pie.
    title: a short chart title.
    Returns {"chart": path} or {"error": ...}. In ADK web the image also appears as an artifact.
    """
    if kind not in CHART_CODE:
        return {"error": f"kind must be one of {', '.join(CHART_CODE)}"}
    try:
        rows = [[r[0], float(r[1])] for r in data]
    except (TypeError, ValueError, IndexError):
        return {"error": "data must be a list of [label, number] pairs"}
    if not rows:
        return {"error": "no data to chart"}
    code = CHART_CODE[kind] + f"\nax.set_title({title!r})"
    name = f"chart-{uuid.uuid4().hex[:8]}.png"
    result = run_chart_code(code, rows, config.CHART_DIR / name)
    if not result["ok"]:
        return {"error": result["error"]}
    out = {"chart": result["path"]}
    if tool_context is not None:
        try:  # show the image in ADK web; skipped when there's no artifact service (tests, scripts)
            png = (config.CHART_DIR / name).read_bytes()
            await tool_context.save_artifact(name, types.Part.from_bytes(data=png, mime_type="image/png"))
            out["artifact"] = name
        except Exception:
            pass
    return out


def check_delivery_dates() -> dict:
    """Stretch task: a data-quality check. Find deliveries dated before their order was placed."""
    result = run_sql(
        "SELECT d.order_id, o.placed_date, d.delivered_date FROM deliveries d JOIN orders o ON o.order_id = d.order_id "
        "WHERE d.delivered_date IS NOT NULL AND date(d.delivered_date) < date(o.placed_date) ORDER BY d.order_id"
    )
    if "error" in result:
        return result
    return {"problem": "delivered before the order was placed", "count": result["row_count"], "rows": result["rows"], "sql": result["sql"]}
