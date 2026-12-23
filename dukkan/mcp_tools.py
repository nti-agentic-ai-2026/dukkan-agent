"""Lab 3b: connect ADK agents to the Dukkan MCP server.

    order_toolset()    -> get_order_status (read-only)
    returns_toolset()  -> create_return_request, which ADK asks the customer to confirm
    inject_customer_id -> a before_tool_callback: puts the logged-in customer's ID
                          into every MCP call, so the model can't choose or spoof it

MCP_TRANSPORT=http (default) connects to a server you started yourself with
`python -m mcp_server.server`. MCP_TRANSPORT=stdio makes ADK start the server as
a child process, which is the fallback when ports or firewalls get in the way.
"""
from __future__ import annotations

import sys

from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams, StreamableHTTPConnectionParams
from mcp import StdioServerParameters

from dukkan import config

MCP_TOOLS_WITH_CUSTOMER = {"get_order_status", "create_return_request"}


def mcp_connection():
    if config.MCP_TRANSPORT == "stdio":
        return StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable, args=["-m", "mcp_server.server", "--stdio"], cwd=str(config.ROOT)
            ),
            timeout=30,
        )
    return StreamableHTTPConnectionParams(url=config.MCP_SERVER_URL, timeout=15)


def order_toolset() -> McpToolset:
    return McpToolset(connection_params=mcp_connection(), tool_filter=["get_order_status"])


def returns_toolset() -> McpToolset:
    return McpToolset(connection_params=mcp_connection(), tool_filter=["create_return_request"], require_confirmation=True)


def inject_customer_id(tool, args: dict, tool_context):
    """before_tool_callback: overwrite customer_id with the one from session state."""
    if getattr(tool, "name", "") in MCP_TOOLS_WITH_CUSTOMER:
        args["customer_id"] = tool_context.state.get("customer_id") or ""
    return None  # None = go ahead and call the tool with these args


def remember_order(tool, args: dict, tool_context, tool_response):
    """after_tool_callback: keep the order being discussed in state, as in Session 2."""
    if getattr(tool, "name", "") == "get_order_status" and isinstance(tool_response, dict) and "error" not in tool_response:
        oid = args.get("order_id")
        if oid:
            from dukkan.db import normalise_order_id

            tool_context.state["current_order"] = normalise_order_id(oid)
    return None
