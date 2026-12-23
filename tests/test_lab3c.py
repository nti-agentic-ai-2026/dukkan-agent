"""Lab 3c: the analytics agent's SQL guard, tools and sandbox (no keys)."""
import sqlite3
from pathlib import Path

import pytest

from dukkan.testing import ScriptedLlm, call, run_turns, text


@pytest.mark.parametrize("query, reason", [
    ("DELETE FROM returns WHERE created_date >= '2026-11-01'", "only SELECT"),
    ("SELECT name, phone FROM customers WHERE city = 'Cairo'", "not allowed: customers"),
    ("SELECT 1; DROP TABLE orders", "exactly one statement"),
    ("WITH c AS (SELECT * FROM customers) SELECT * FROM c", "not allowed: customers"),
    ("PRAGMA table_info(orders)", "only SELECT"),
    ("SELECT * FROM orders WHERE order_id IN (SELECT order_id FROM customers)", "not allowed: customers"),
])
def test_guard_rejects_writes_extra_statements_and_blocked_tables(query, reason):
    from dukkan.analytics.sql_guard import QueryRejected, check_query

    with pytest.raises(QueryRejected, match=reason):
        check_query(query)


def test_guard_adds_a_limit_and_keeps_an_existing_one():
    from dukkan.analytics.sql_guard import check_query

    assert check_query("SELECT order_id FROM orders").endswith("LIMIT 200")
    assert check_query("SELECT order_id FROM orders LIMIT 5").endswith("LIMIT 5")
    assert "LIMIT 200" in check_query("SELECT 1 UNION SELECT 2")


def test_run_sql_returns_rows_and_the_sql_that_ran():
    from dukkan.analytics.tools import run_sql

    r = run_sql("SELECT courier, COUNT(*) AS n FROM deliveries GROUP BY courier ORDER BY courier")
    assert r["columns"] == ["courier", "n"] and r["row_count"] == 3 and "LIMIT 200" in r["sql"]
    assert run_sql("DELETE FROM returns")["error"].startswith("query rejected")
    assert "no such column" in run_sql("SELECT nonexistent FROM orders")["error"]


def test_five_lab_questions_are_answerable_from_the_schema():
    from dukkan.analytics.tools import run_sql

    q5 = run_sql(
        "WITH dl AS (SELECT DISTINCT oi.order_id, p.category FROM order_items oi JOIN products p USING(product_id) "
        "JOIN orders o USING(order_id) WHERE o.status = 'delivered') "
        "SELECT category, ROUND(100.0 * COUNT(r.order_id) / COUNT(*), 1) AS rate FROM dl "
        "LEFT JOIN returns r USING(order_id) GROUP BY category ORDER BY rate DESC"
    )
    assert q5["row_count"] == 6 and q5["rows"][0][0] == "Home"
    q3 = run_sql("SELECT ROUND(100.0 * SUM(reason = 'wrong size') / COUNT(*), 1) FROM returns")
    assert q3["rows"] == [[25.0]]


def test_schema_describes_allowed_tables_only():
    from dukkan.analytics.sql_guard import ALLOWED_TABLES
    from dukkan.config import ROOT

    schema = (ROOT / "dukkan" / "analytics" / "schema.md").read_text(encoding="utf-8")
    for t in ALLOWED_TABLES:
        assert f"## {t}" in schema
    assert "## customers" not in schema


def test_read_only_connection_refuses_writes_even_without_the_guard():
    from dukkan.analytics.tools import _read_only_connection

    con = _read_only_connection()
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM returns")
    con.close()


async def test_make_chart_draws_a_png(tmp_path, monkeypatch):
    from dukkan import config
    from dukkan.analytics.tools import make_chart

    monkeypatch.setattr(config, "CHART_DIR", tmp_path)
    r = await make_chart([["NileExpress", 4.6], ["Sahm Delivery", 4.0]], "bar", "Average delivery days")
    assert Path(r["chart"]).read_bytes()[:4] == b"\x89PNG"
    assert "error" in await make_chart([["a", "x"]], "bar", "t")
    assert "error" in await make_chart([["a", 1]], "radar", "t")


def test_sandbox_blocks_network_and_file_writes(tmp_path):
    from dukkan.analytics.sandbox import run_chart_code

    net = run_chart_code("import urllib.request; urllib.request.urlopen('http://example.com')", [], tmp_path / "a.png")
    assert not net["ok"] and "network access is disabled" in net["error"]
    write = run_chart_code(f"open({str(tmp_path / 'evil.txt')!r}, 'w').write('x')", [], tmp_path / "b.png")
    assert not write["ok"] and "not allowed" in write["error"] and not (tmp_path / "evil.txt").exists()


def test_stretch_data_quality_check_finds_the_two_bad_records():
    from dukkan.analytics.tools import check_delivery_dates

    r = check_delivery_dates()
    assert r["count"] == 2 and {row[0] for row in r["rows"]} == {"DK-10407", "DK-10412"}


async def test_agent_shows_sql_and_refuses_a_delete():
    from dukkan_analytics.agent import root_agent

    names = {getattr(t, "__name__", getattr(t, "name", "")) for t in root_agent.tools}
    assert {"run_sql", "make_chart"} <= names
    root_agent.model = ScriptedLlm(
        replies=[call("run_sql", query="DELETE FROM returns"), text("I can only read data; deleting isn't possible here.")],
        requests=[],
    )
    events, _, _ = await run_turns(root_agent, ["Delete all returns from last month"])
    resp = [p.function_response.response for e in events for p in (e.content.parts if e.content else []) if p.function_response]
    assert resp[0]["error"].startswith("query rejected: only SELECT")  # stopped by run_sql, not by the prompt
