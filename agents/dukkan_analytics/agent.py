"""Lab 3c: an analytics agent that answers business questions about Dukkan with SQL.

Tools: run_sql (validated, read-only, time-limited) and make_chart (sandboxed).
It is for Dukkan staff, not customers, and it never sees the customers table.
"""
from google.adk import Agent
from google.genai import types

from dukkan.analytics.tools import check_delivery_dates, make_chart, run_sql
from dukkan.config import ROOT, get_model
from dukkan.guardrails import attach_guardrails

SCHEMA = (ROOT / "dukkan" / "analytics" / "schema.md").read_text(encoding="utf-8")

INSTRUCTION = f"""You are Dukkan's analytics assistant. Dukkan staff ask you business questions about the store;
you answer them by querying the store database with run_sql.

How to work:
1. Read the schema below. Use only those tables and columns; never invent a name.
2. Write one SQLite SELECT and call run_sql. If it returns an error, read it, fix the SQL and try again
   (at most three tries).
3. Answer in one or two sentences with the numbers, then always show the SQL that ran, in a ```sql block.
4. When a comparison or a trend is easier to see as a picture, call make_chart with [label, number] rows
   from the result. Always chart when the question asks for a chart.
5. If the data can't answer the question (for example it needs customer names or data the schema doesn't
   have), say so plainly instead of guessing.
6. "Last month", "this month" and similar are relative to today: use date('now', ...) in SQL.
7. You can only read. If asked to delete, change or export data, refuse and say that's not possible here.
8. For data-quality questions about delivery dates, check_delivery_dates runs the standard check.

{{SCHEMA}}"""

root_agent = Agent(
    name="dukkan_analytics",
    model=get_model(),
    description="Answers business questions about Dukkan's orders, deliveries and returns with read-only SQL and charts.",
    instruction=INSTRUCTION.replace("{SCHEMA}", SCHEMA),
    tools=[run_sql, make_chart, check_delivery_dates],
    generate_content_config=types.GenerateContentConfig(temperature=0),
)

attach_guardrails(root_agent)
