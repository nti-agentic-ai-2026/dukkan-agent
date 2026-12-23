"""Lab 3b: the Dukkan MCP server, tested in-process with the official MCP client."""
import json
import sqlite3

from mcp import Client

from dukkan import config
from dukkan.testing import ScriptedLlm, call, run_turns, text


def _data(result) -> dict:
    """A tool result's JSON payload (MCP returns it as text content)."""
    return json.loads(result.content[0].text)


async def test_server_lists_both_tools_with_their_docstrings():
    from mcp_server.server import mcp

    async with Client(mcp) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    assert set(tools) == {"get_order_status", "create_return_request"}
    assert "Read-only" in tools["get_order_status"].description
    assert set(tools["create_return_request"].input_schema["properties"]) == {"order_id", "customer_id", "reason"}


async def test_lookup_checks_ownership_and_returns_errors_as_data():
    from mcp_server.server import mcp

    async with Client(mcp) as c:
        mine = _data(await c.call_tool("get_order_status", {"order_id": "dk 10533", "customer_id": "C-1001"}))
        theirs = _data(await c.call_tool("get_order_status", {"order_id": "DK-10402", "customer_id": "C-1001"}))
        missing = _data(await c.call_tool("get_order_status", {"order_id": "DK-99999", "customer_id": "C-1001"}))
    assert mine["order_id"] == "DK-10533" and "customer_id" not in mine
    assert mine["customer_note"]["untrusted_text"].startswith("Please call")
    assert theirs == {"error": "order DK-10402 not found"}  # same answer as a missing order
    assert missing == {"error": "order DK-99999 not found"}


async def test_return_request_is_only_ever_pending_approval():
    from mcp_server.server import mcp

    async with Client(mcp) as c:
        ok = _data(await c.call_tool("create_return_request", {"order_id": "DK-10490", "customer_id": "C-1001", "reason": "wrong size"}))
        not_delivered = _data(await c.call_tool("create_return_request", {"order_id": "DK-10482", "customer_id": "C-1001", "reason": "x"}))
        theirs = _data(await c.call_tool("create_return_request", {"order_id": "DK-10402", "customer_id": "C-1001", "reason": "x"}))
    assert ok["status"] == "pending_approval" and ok["request_id"].startswith("RR-")
    assert "only delivered" in not_delivered["error"] and "not found" in theirs["error"]
    with sqlite3.connect(config.REQUESTS_DB_PATH) as con:
        assert con.execute("SELECT status FROM return_requests WHERE request_id = ?", (ok["request_id"],)).fetchone() == ("pending_approval",)


def test_order_connection_is_read_only():
    import pytest

    from mcp_server.db import read_orders

    with read_orders() as con, pytest.raises(sqlite3.OperationalError):
        con.execute("UPDATE orders SET status = 'cancelled' WHERE order_id = 'DK-10533'")


async def test_stretch_policies_are_mcp_resources():
    from mcp_server.server import mcp

    async with Client(mcp) as c:
        templates = [t.uri_template for t in (await c.list_resource_templates()).resource_templates]
        text_ar = (await c.read_resource("policy://warranty/ar")).contents[0].text
    assert "policy://{topic}/{language}" in templates and "الضمان" in text_ar


async def test_agent_calls_the_server_and_cannot_choose_the_customer(mcp_server_url):
    """End to end over Streamable HTTP: the model tries another customer's ID; the callback overwrites it."""
    from google.adk import Agent

    from dukkan.guardrails import attach_guardrails
    from dukkan.mcp_tools import inject_customer_id, order_toolset, remember_order

    llm = ScriptedLlm(replies=[call("get_order_status", order_id="DK-10402", customer_id="C-1023"), text("Not found.")], requests=[])
    agent = attach_guardrails(Agent(name="orders", model=llm, instruction="x", tools=[order_toolset()],
                                    before_tool_callback=inject_customer_id, after_tool_callback=remember_order))
    events, sid, service = await run_turns(agent, ["What's in DK-10402?"])
    responses = [p.function_response.response for e in events for p in (e.content.parts if e.content else []) if p.function_response]
    assert "not found" in json.dumps(responses)  # C-1023 owns it, but the call ran as C-1001
