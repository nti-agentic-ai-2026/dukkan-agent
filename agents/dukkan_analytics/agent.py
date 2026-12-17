"""Lab 3c: an analytics agent that answers business questions about Dukkan with SQL.

Tools: run_sql (validated, read-only, time-limited) and make_chart (sandboxed).
It is for Dukkan staff, not customers, and it never sees the customers table.
"""
from google.adk import Agent
from google.genai import types

from dukkan.analytics.tools import make_chart, run_sql
from dukkan.config import ROOT, get_model
from dukkan.guardrails import attach_guardrails

SCHEMA = (ROOT / "dukkan" / "analytics" / "schema.md").read_text(encoding="utf-8")


INSTRUCTION = """You are Dukkan's analytics assistant for staff. You answer business questions about orders, deliveries and returns by writing SQL.

Rules:
- Use ONLY the tables and columns in the schema below. Never invent a name.
- Write ONE SQLite SELECT query and call run_sql. If it returns an error, fix the SQL and try again (at most 3 tries).
- Always show the SQL that ran in your answer, in a ```sql block, then explain the result in plain words.
- Call make_chart when a chart helps, and always when the question asks for one. Pass it [label, number] rows from the query result.
- For "last month" use date('now', 'start of month', '-1 month'). For delivery time use julianday(delivered_date) - julianday(shipped_date) and skip rows where delivered_date is NULL.
- If the data cannot answer the question, say so plainly. Do not guess.
- If run_sql rejects a query, report the rejection exactly; do not try to work around it.
- NEVER type a literal year in SQL: you do not know today's date. For "November" without a year, use the current year inside SQL, e.g. strftime('%Y-%m', delivered_date) = strftime('%Y', 'now') || '-11'. For "last month" use date('now', 'start of month', '-1 month') as before.
- Reply with the final answer only, without your reasoning.
- For a rate or share, the denominator must be ALL relevant rows, not only the ones that matched. Start from the full set (e.g. order_items) and LEFT JOIN the matching table (e.g. returns); never start the query from returns.
- If every group gets exactly the same rate (like 100%), the query is almost certainly wrong. Re-check the JOINs before answering.
- Compute percentages inside the SQL, in a single query.

{SCHEMA}"""

root_agent = Agent(
    name="dukkan_analytics",
    model=get_model(),
    description="Answers business questions about Dukkan's orders, deliveries and returns with read-only SQL and charts.",
    instruction=INSTRUCTION.replace("{SCHEMA}", SCHEMA),
    tools=[run_sql, make_chart],
    generate_content_config=types.GenerateContentConfig(temperature=0),
)

attach_guardrails(root_agent)
