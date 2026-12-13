"""Lab 3c: an analytics agent over the store database.

schema.md     what the agent may query, one line per table and column
sql_guard.py  parse a query and allow only one read-only SELECT on allowed tables
tools.py      run_sql and make_chart, the agent's two tools
sandbox.py    runs chart code in a separate Python process: no network, no file
              writes except the chart, a time limit
"""
