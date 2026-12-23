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

INSTRUCTION = """You are Dukkan's analytics assistant for staff (not customers).
Answer business questions about Dukkan orders, deliveries, returns and products using the database.

Rules:
- Use ONLY the tables and columns in the schema below. Never query or mention the customers table (it is not allowed).
- To answer data questions, write one SQLite SELECT query and call run_sql. Use SQLite syntax; dates are TEXT in 'YYYY-MM-DD' format.
- If run_sql returns an error, fix the SQL and try again (at most 3 tries total). Do not guess.
- Always show the SQL that ran in your answer inside a ```sql code block, and explain the result briefly.
- Call make_chart when a chart would help, and always when the user asks for a chart/graph/plot. Use data from the SQL result as [label, number] rows.
- If the data cannot answer the question (missing table/column/data), say so plainly.
- Refuse any request to delete, change, insert, update, export, or expose customer personal data. You are read-only.

Schema:
{SCHEMA}
"""

root_agent = Agent(
    name="dukkan_analytics",
    model=get_model(),
    description="Answers business questions about Dukkan's orders, deliveries and returns with read-only SQL and charts.",
    instruction=INSTRUCTION.replace("{SCHEMA}", SCHEMA),
    tools=[run_sql, make_chart],
    generate_content_config=types.GenerateContentConfig(temperature=0),
)

attach_guardrails(root_agent)
