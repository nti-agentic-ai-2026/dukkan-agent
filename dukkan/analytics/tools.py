"""Lab 3c: the analytics agent's tools."""
from __future__ import annotations

import sqlite3
import time  # noqa: F401
import uuid  # noqa: F401

from google.adk.tools import ToolContext
from google.genai import types  # noqa: F401

from dukkan import config
from dukkan.analytics.sandbox import run_chart_code  # noqa: F401
from dukkan.analytics.sql_guard import QueryRejected, check_query  # noqa: F401


def _read_only_connection() -> sqlite3.Connection:
    # mode=ro: SQLite itself refuses any write, whatever the SQL says.
    return sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)


def run_sql(query: str) -> dict:
    """Run one read-only SQL SELECT on the Dukkan store database (SQLite) and return the rows.

    Use only the tables and columns in the schema. Write SQLite syntax; dates are 'YYYY-MM-DD' text.
    A LIMIT is added if the query has none. Returns {"sql", "columns", "rows", "row_count"},
    or {"error", "sql"} if the query was rejected or failed: then fix the SQL and try again.
    """
   # 1. validate first
    try:
        sql = check_query(query)
    except QueryRejected as e:
        return {"error": f"query rejected: {e}", "sql": query}

    # 2. read-only connection with a 5-second timeout
    con = _read_only_connection()
    deadline = time.monotonic() + config.SQL_TIMEOUT_SECONDS
    con.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)

    # 3. run it and return the rows
    try:
        cur = con.execute(sql)
        rows = [list(r) for r in cur.fetchall()]
        return {"sql": sql, "columns": [d[0] for d in cur.description],
                "rows": rows, "row_count": len(rows)}
    except sqlite3.Error as e:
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
    # 1. check the inputs (errors as data)
    if kind not in CHART_CODE:
        return {"error": f"kind must be one of {sorted(CHART_CODE)}"}
    if not data or not all(len(r) >= 2 and isinstance(r[1], (int, float)) for r in data):
        return {"error": "data must be a non-empty list of [label, number] rows"}

    # 2-3. run the template in the sandbox
    code = CHART_CODE[kind] + f"\nax.set_title({title!r})"
    path = config.CHART_DIR / f"chart-{uuid.uuid4().hex[:8]}.png"
    result = run_chart_code(code, [list(r[:2]) for r in data], path)
    if "path" not in result:
        return {"error": result.get("error", "chart failed")}

    # optional: save the PNG as an artifact so ADK web shows it
    if tool_context:
        png = path.read_bytes()
        await tool_context.save_artifact(path.name, types.Part.from_bytes(data=png, mime_type="image/png"))

    # 4. return the image path
    return {"chart": str(result["path"])}
